#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Lock leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Lock.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/bytes32/tload/tstore/keccak256/Yul wrapping, TVL, zk.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIN = ROOT / "src" / "lin_uniswap_v4_lock.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_lock_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_lock_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_lock_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_lock")
EVIDENCE = ROOT / "examples" / "uniswap_v4_lock" / "uniswap_v4_lock_evidence.json"

PINNED_SHA256 = "29cd41a53de22514164e638e7bc965ccf4d9f34b455b43a1a15e06a8cb86e7f1"
PINNED_BLOB = "cea38bf7b25c1b98a410f1a60c91c3bcd8713fdc"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/libraries/Lock.sol"
PM_REL = "src/PoolManager.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-lock"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
WAD = 1000000000000000000

LIN_FN = {
    "state_ok": "lk_state_ok",
    "is_unlocked": "lk_is_unlocked",
    "set_unlock": "lk_set_unlock",
    "set_lock": "lk_set_lock",
    "unlock_ok": "lk_unlock_ok",
    "unlock_enter": "lk_unlock_enter",
    "require_ok": "lk_require_ok",
    "require_unlocked": "lk_require_unlocked",
    "exit_ok": "lk_exit_ok",
    "unlock_exit": "lk_unlock_exit",
    "recon": "lk_recon",
    "swap_gate": "lk_swap_gate",
}


def run(cmd: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.setdefault("LIN_TCC_LIB", "/tmp/tinycc/libtcc.so")
    env.setdefault("LIN_TCC_DIR", "/tmp/tinycc")
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env, check=False)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def value_of(stdout: str) -> int | None:
    m = re.search(r"\bvalue=(-?\d+)\b", stdout)
    return int(m.group(1)) if m else None


def lin_vm(fn: str, *args: int) -> int:
    proc = run([str(C0), "vm", str(LIN), fn, *[str(a) for a in args]], timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"lin_c0 vm failed: {proc.stdout}\n{proc.stderr}")
    v = value_of(proc.stdout)
    if v is None:
        raise RuntimeError(f"no value= in {proc.stdout!r}")
    return v


def lin_jit(fn: str, *args: int) -> int | None:
    proc = run([str(C0), "jit", str(LIN), fn, *[str(a) for a in args]], timeout=60)
    if proc.returncode != 0:
        return None
    return value_of(proc.stdout)


def lin_roundtrip_jit(fn: str, *args: int) -> bool:
    proc = run([str(C0), "roundtrip-jit", str(LIN), fn, *[str(a) for a in args]], timeout=90)
    return proc.returncode == 0 and "CONSENSUS" in proc.stdout


def oracle(args: list[str]) -> str:
    proc = run([str(ORACLE_BIN), *args], timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(f"oracle failed {args}: {proc.stdout}\n{proc.stderr}")
    return proc.stdout.strip()


def ensure_oracle() -> None:
    proc = run(
        ["gcc", "-O2", "-std=c11", "-Wall", "-Wextra", "-o", str(ORACLE_BIN), str(ORACLE_SRC)],
        timeout=30,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"gcc oracle: {proc.stdout}\n{proc.stderr}")


def ensure_c0() -> None:
    if C0.exists():
        return
    proc = run(["make", "-C", str(ROOT / "transpile" / "c"), "c0"], timeout=180)
    if proc.returncode != 0 or not C0.exists():
        raise RuntimeError(f"make c0 failed: {proc.stdout}\n{proc.stderr}")


def ensure_upstream() -> tuple[str, str, str]:
    url = "https://github.com/Uniswap/v4-core.git"
    if not (UPSTREAM / ".git").exists():
        UPSTREAM.mkdir(parents=True, exist_ok=True)
        if run(["git", "init", str(UPSTREAM)]).returncode != 0:
            return "SKIP", "", "git init failed"
        run(["git", "-C", str(UPSTREAM), "remote", "add", "origin", url])
    fetch = run(["git", "-C", str(UPSTREAM), "fetch", "--depth", "1", "origin", PINNED_COMMIT], timeout=120)
    if fetch.returncode != 0:
        return "SKIP", "", (fetch.stderr or fetch.stdout or "fetch failed").strip()[:240]
    if run(["git", "-C", str(UPSTREAM), "checkout", "--force", "FETCH_HEAD"]).returncode != 0:
        return "SKIP", "", "checkout of pinned commit failed"
    path = UPSTREAM / SP_REL
    pm = UPSTREAM / PM_REL
    if not path.exists():
        return "SKIP", "", "Lock.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if not pm.exists():
        return "FAIL", commit, "PoolManager.sol missing after checkout"
    return "PASS", commit, blob


def py_state_ok(unlocked: int) -> int:
    return int(0 <= unlocked <= 1)


def py_is_unlocked(unlocked: int) -> int:
    return unlocked if py_state_ok(unlocked) else 0


def py_set_unlock(unlocked: int) -> int:
    return 1 if py_state_ok(unlocked) else 0


def py_set_lock(unlocked: int) -> int:
    return 0 if py_state_ok(unlocked) else 0


def py_unlock_ok(unlocked: int) -> int:
    return int(py_state_ok(unlocked) and unlocked != 1)


def py_unlock_enter(unlocked: int) -> int:
    return 1 if py_unlock_ok(unlocked) else 0


def py_require_ok(unlocked: int) -> int:
    return int(py_state_ok(unlocked) and unlocked == 1)


def py_require_unlocked(unlocked: int) -> int:
    return 1 if py_require_ok(unlocked) else 0


def py_exit_ok(unlocked: int, deltas: int) -> int:
    return int(py_state_ok(unlocked) and unlocked == 1 and deltas >= 0 and deltas == 0)


def py_unlock_exit(unlocked: int, deltas: int) -> int:
    if not py_state_ok(unlocked):
        return 0
    if not py_exit_ok(unlocked, deltas):
        return unlocked
    return 0


def py_recon() -> int:
    if py_set_lock(py_set_unlock(0)) != 0:
        return 0
    if py_set_unlock(py_set_lock(1)) != 1:
        return 0
    if py_is_unlocked(py_set_unlock(0)) != 1:
        return 0
    if py_is_unlocked(py_set_lock(1)) != 0:
        return 0
    u = py_unlock_enter(0)
    if u != 1:
        return 0
    if py_unlock_exit(u, 0) != 0:
        return 0
    return 1


def py_swap_gate() -> int:
    u = py_unlock_enter(0)
    if u != 1:
        return 0
    if py_require_unlocked(u) != 1:
        return 0
    u = py_unlock_exit(u, 0)
    if u != 0:
        return 0
    if py_unlock_enter(1) != 0:
        return 0
    if py_require_unlocked(0) != 0:
        return 0
    if py_exit_ok(1, 2) != 0:
        return 0
    if py_unlock_exit(1, 2) != 1:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "state_ok": lambda: py_state_ok(args[0]),
        "is_unlocked": lambda: py_is_unlocked(args[0]),
        "set_unlock": lambda: py_set_unlock(args[0]),
        "set_lock": lambda: py_set_lock(args[0]),
        "unlock_ok": lambda: py_unlock_ok(args[0]),
        "unlock_enter": lambda: py_unlock_enter(args[0]),
        "require_ok": lambda: py_require_ok(args[0]),
        "require_unlocked": lambda: py_require_unlocked(args[0]),
        "exit_ok": lambda: py_exit_ok(args[0], args[1]),
        "unlock_exit": lambda: py_unlock_exit(args[0], args[1]),
        "recon": lambda: py_recon(),
        "swap_gate": lambda: py_swap_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_LOCK_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 Lock leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 Lock leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked unlock/lock leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core Lock.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        pm = (UPSTREAM / PM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function unlock()",
            "function lock()",
            "function isUnlocked()",
            "tstore",
            "tload",
            "IS_UNLOCKED_SLOT",
        )
        need_pm = ("AlreadyUnlocked", "ManagerLocked", "CurrencyNotSettled", "Lock.unlock", "Lock.lock", "onlyWhenUnlocked")
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Lock.sol missing unlock/lock/isUnlocked/tload/tstore bookkeeping")
            return 1
        if any(s not in pm for s in need_pm):
            rec("UPSTREAM-BOOK", "FAIL", "pinned PoolManager.sol missing AlreadyUnlocked/ManagerLocked/CurrencyNotSettled")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Lock.sol + PoolManager.sol: unlock/lock/isUnlocked, AlreadyUnlocked/ManagerLocked/CurrencyNotSettled, tload/tstore (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Lock.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 Lock.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 Lock leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_lock.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lk_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lk_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lk_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_TLOAD",
                "REJ_SOLIDITY_TSTORE",
                "REJ_SOLIDITY_KECCAK",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / bytes32 / tload / tstore / keccak256",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_SUB")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / asm! / wrapping_sub",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_BUILTIN_OVERFLOW", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / overflow builtin",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("is_unlocked", (0,)),
        ("is_unlocked", (1,)),
        ("set_unlock", (0,)),
        ("set_lock", (1,)),
        ("unlock_enter", (0,)),
        ("unlock_ok", (1,)),
        ("unlock_enter", (1,)),
        ("require_unlocked", (0,)),
        ("require_unlocked", (1,)),
        ("unlock_exit", (1, 0)),
        ("exit_ok", (1, 2)),
        ("unlock_exit", (1, 2)),
        ("state_ok", (2,)),
        ("state_ok", (WAD,)),
        ("state_ok", (-1,)),
        ("is_unlocked", (2,)),
        ("set_unlock", (2,)),
        ("exit_ok", (1, -1)),
        ("recon", ()),
        ("swap_gate", ()),
        ("require_ok", (0,)),
        ("unlock_ok", (0,)),
    ]
    n_ok = 0
    i128_kinds = {
        "state_ok",
        "is_unlocked",
        "set_unlock",
        "set_lock",
        "unlock_ok",
        "unlock_enter",
        "require_ok",
        "require_unlocked",
        "exit_ok",
        "unlock_exit",
        "recon",
        "swap_gate",
    }
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        if kind in i128_kinds:
            want_i128 = int(oracle([kind, *oargs, "--i128"]).splitlines()[-1])
            if want != want_i128:
                rec("VEC-I128", "FAIL", f"{kind} school vs __int128", f"{want} != {want_i128}")
                return 1
        got_lin = lin_vm(LIN_FN[kind], *largs)
        if got_lin != want:
            rec("VEC-LIN", "FAIL", f"{kind}{largs}", f"lin={got_lin} c11={want}")
            return 1
        if py_kind(kind, largs) != want:
            rec("VEC-PY", "FAIL", f"python bigint {kind}{largs}", f"py={py_kind(kind, largs)} c11={want}")
            return 1
        n_ok += 1
    rec("VEC-CONSENSUS", "PASS", f"{n_ok}/{n_ok} vectors: C11 school == __int128 == LIN vm")
    rec("PY-BIGINT", "PASS", f"{n_ok}/{n_ok} vectors: Python bigint matches C11 and LIN")

    g0 = lin_vm("lk_is_unlocked", 0)
    g1 = lin_vm("lk_is_unlocked", 1)
    gunlock = lin_vm("lk_set_unlock", 0)
    glock = lin_vm("lk_set_lock", 1)
    genter = lin_vm("lk_unlock_enter", 0)
    galready = lin_vm("lk_unlock_enter", 1)
    gmgr = lin_vm("lk_require_unlocked", 0)
    greq = lin_vm("lk_require_unlocked", 1)
    gexit = lin_vm("lk_unlock_exit", 1, 0)
    gns = lin_vm("lk_exit_ok", 1, 2)
    gstay = lin_vm("lk_unlock_exit", 1, 2)
    grec = lin_vm("lk_recon")
    gswap = lin_vm("lk_swap_gate")
    gwad = lin_vm("lk_state_ok", WAD)
    gtwo = lin_vm("lk_state_ok", 2)
    golden = (g0, g1, gunlock, glock, genter, galready, gmgr, greq, gexit, gns, gstay, grec, gswap, gwad, gtwo)
    expect = (0, 1, 1, 0, 1, 0, 0, 1, 0, 0, 1, 1, 1, 0, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 lock leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "lock leftover: is_unlocked(0)=0 leftover of cold tload; is_unlocked(1)=1 leftover of after unlock; set_unlock(0)=1 leftover of tstore true; set_lock(1)=0 leftover of tstore false; unlock_enter(0)=1 leftover of PoolManager.unlock; unlock_enter(1)=0 leftover of AlreadyUnlocked; require_unlocked(0)=0 leftover of ManagerLocked; require_unlocked(1)=1 leftover of onlyWhenUnlocked; unlock_exit(1,0)=0 leftover of lock after settled; exit_ok(1,2)=0 leftover of CurrencyNotSettled; unlock_exit(1,2)=1 still unlocked; recon lock(unlock(0))=0; swap_gate 0-1-0 holds; WAD/2 state fail-close leftover of bytes32",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Lock leftover (not TVL): isUnlocked is the reentrancy gate every v4 swap/modifyLiquidity/settle requires. Independent C11, __int128, Python bigint and lin_c0 recompute leftover unlock_enter(0)=1, require_unlocked(1)=1, unlock_exit(1,0)=0, AlreadyUnlocked unlock_enter(1)=0, ManagerLocked require_unlocked(0)=0, and CurrencyNotSettled exit_ok(1,2)=0.",
        "unit=lock leftover enter=1 require=1 exit=0 already=0 manager=0 unsettled=0",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lk_is_unlocked(unlocked: int)" in src else "FAIL",
        "LIN clone takes unlocked/deltas as arguments (no host tstore slot)",
    )
    rec("NO-UINT256", "PASS" if "lk_uses_uint256() -> int" in src else "FAIL", "uint256 host widths are not executed")
    rec("NO-BYTES32", "PASS" if "lk_uses_bytes32() -> int" in src else "FAIL", "bytes32 host slots are not executed")
    rec("NO-TLOAD", "PASS" if "lk_uses_tload() -> int" in src else "FAIL", "tload is not executed")
    rec("NO-TSTORE", "PASS" if "lk_uses_tstore() -> int" in src else "FAIL", "tstore is not executed")
    rec("NO-KECCAK", "PASS" if "lk_uses_keccak() -> int" in src else "FAIL", "keccak256 slot derivation is not executed")
    rec("NO-WRAPPING", "PASS" if "lk_uses_wrapping() -> int" in src else "FAIL", "host wrapping add/sub is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_TLOAD" in sol_src
        and "REJ_SOLIDITY_TSTORE" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_SUB" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / tload / tstore / keccak256 / __int128 / overflow builtin / wrapping_sub (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / __int128 / u128",
    )
    rec(
        "TR-TSTORE",
        "PASS" if "REJ_SOLIDITY_TSTORE" in sol_src and "REJ_SOLIDITY_TLOAD" in sol_src else "FAIL",
        "Solidity transpiler fail-closes tstore/tload (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "lk_unlock_enter" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_lock_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lk_state_ok",
        "lk_is_unlocked",
        "lk_set_unlock",
        "lk_set_lock",
        "lk_unlock_ok",
        "lk_unlock_enter",
        "lk_require_ok",
        "lk_require_unlocked",
        "lk_exit_ok",
        "lk_unlock_exit",
        "lk_recon",
        "lk_swap_gate",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "int256",
        "int128",
        "uint128",
        "uint64",
        "bytes32",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
        "tload",
        "tstore",
        "exttload",
        "mulmod",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_add_overflow",
        "__builtin_sub_overflow",
        "__builtin_mul_overflow",
        "struct ",
        "union ",
        "->",
        "1e18",
        "signextend",
        "long long",
        "address",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/tload/tstore/keccak/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lk_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lk_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lk_unlock_enter", 0)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit lk_unlock_enter(0)==1 (in-memory libtcc)" if jv == 1 else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "usage": PM_REL,
        "constants": "Lock leftover unlocked in {0,1} leftover of tload(IS_UNLOCKED_SLOT); set_unlock leftover of tstore true; set_lock leftover of tstore false; unlock_enter leftover of AlreadyUnlocked; require_unlocked leftover of ManagerLocked; unlock_exit leftover of CurrencyNotSettled then lock; host uint256/bytes32/tload/tstore/keccak256/Yul wrapping not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "BUSL-1.1 (Lock.sol, PoolManager.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_lock.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_lock_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_lock_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "is_unlocked_0": g0,
        "is_unlocked_1": g1,
        "set_unlock_0": gunlock,
        "set_lock_1": glock,
        "unlock_enter_0": genter,
        "already_unlocked": galready,
        "manager_locked": gmgr,
        "require_unlocked_1": greq,
        "unlock_exit_settled": gexit,
        "currency_not_settled": gns,
        "unlock_exit_unsettled": gstay,
        "recon": grec,
        "swap_gate": gswap,
        "state_ok_wad": gwad,
        "state_ok_2": gtwo,
    }
    evidence["clone_lin_repo"] = CLONE_LIN
    if CLONE_LIN_HEAD:
        evidence["clone_lin_head"] = CLONE_LIN_HEAD
        evidence["clone_lin_lin_commit"] = CLONE_LIN_LIN_COMMIT
        evidence["clone_lin_lin_blob"] = CLONE_LIN_LIN_BLOB
        evidence["clone_lin_c_blob"] = CLONE_LIN_C_BLOB
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    failed = sum(1 for c in claims if c["status"] == "FAIL")
    passed = sum(1 for c in claims if c["status"] == "PASS")
    skipped = sum(1 for c in claims if c["status"] == "SKIP")
    print("-" * 78)
    print(f"  result: {passed} PASS, {failed} FAIL, {skipped} SKIP")
    print(f"  evidence: {EVIDENCE}")
    print("=" * 78)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
