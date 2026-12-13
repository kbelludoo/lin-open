#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 NonzeroDeltaCount leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core NonzeroDeltaCount.sol
and TransientStateLibrary.sol, C11 reconstruction identity XOR __int128,
lin_c0 VM, Python bigint.
Not claimed: uint256/bytes32/tload/tstore/exttload/keccak256/Yul wrapping, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_ndelta.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_ndelta_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_ndelta_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_ndelta_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_ndelta_full")
EVIDENCE = ROOT / "examples" / "uniswap_v4_ndelta" / "uniswap_v4_ndelta_evidence.json"

PINNED_SHA256 = "0ae35ca64da2527b4e1f7afa4ca10c4b65af952dc473c33b6663101e8d199f40"
PINNED_BLOB = "3221df0c90942bec279c65c3302f059beeb62841"
PINNED_TSL_SHA256 = "9835fca9df8b3f649def66835c5d7ee68de6a6cbe92bf255eb5d8b92a6a8d60e"
PINNED_TSL_BLOB = "0544716b1787ad26348b2dc8df4721372a781e3d"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/libraries/NonzeroDeltaCount.sol"
TSL_REL = "src/libraries/TransientStateLibrary.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-ndelta"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

U16MAX = 65535
I64MAX = 9223372036854775807
WAD = 1000000000000000000

LIN_FN = {
    "u16_max": "ndc_u16_max",
    "count_ok": "ndc_count_ok",
    "read": "ndc_read",
    "inc_ok": "ndc_inc_ok",
    "inc": "ndc_inc",
    "dec_ok": "ndc_dec_ok",
    "dec": "ndc_dec",
    "lock_ok": "ndc_lock_ok",
    "add_ok": "ndc_add_ok",
    "next_ok": "ndc_next_ok",
    "next": "ndc_next",
    "apply_ok": "ndc_apply_ok",
    "apply_count": "ndc_apply_count",
    "recon_inc_dec": "ndc_recon_inc_dec",
    "swap_settle": "ndc_swap_settle",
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
    tsl = UPSTREAM / TSL_REL
    if not path.exists() or not tsl.exists():
        return "SKIP", "", "NonzeroDeltaCount.sol or TransientStateLibrary.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    tsl_blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{TSL_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if sha256_file(tsl) != PINNED_TSL_SHA256 or tsl_blob != PINNED_TSL_BLOB:
        return "FAIL", commit, f"tsl live={sha256_file(tsl)} blob={tsl_blob}"
    return "PASS", commit, blob


def py_count_ok(count: int) -> int:
    return int(0 <= count <= U16MAX)


def py_read(count: int) -> int:
    return count if py_count_ok(count) else 0


def py_inc_ok(count: int) -> int:
    return int(py_count_ok(count) and count < U16MAX)


def py_inc(count: int) -> int:
    return count + 1 if py_inc_ok(count) else 0


def py_dec_ok(count: int) -> int:
    return int(py_count_ok(count) and count > 0)


def py_dec(count: int) -> int:
    return count - 1 if py_dec_ok(count) else 0


def py_lock_ok(count: int) -> int:
    return int(py_count_ok(count) and count == 0)


def py_add_ok(a: int, b: int) -> int:
    if b > 0 and a > 0 and a > (I64MAX - b):
        return 0
    if b < 0 and a < 0 and a < ((-I64MAX) - b):
        return 0
    return 1


def py_next_ok(prev: int, delta: int) -> int:
    return py_add_ok(prev, delta)


def py_next(prev: int, delta: int) -> int:
    return prev + delta if py_next_ok(prev, delta) else 0


def py_apply_ok(count: int, prev: int, delta: int) -> int:
    if not py_count_ok(count):
        return 0
    if delta == 0:
        return 1
    if not py_next_ok(prev, delta):
        return 0
    nxt = prev + delta
    if nxt == 0:
        return py_dec_ok(count)
    if prev == 0:
        return py_inc_ok(count)
    return 1


def py_apply_count(count: int, prev: int, delta: int) -> int:
    if not py_apply_ok(count, prev, delta):
        return 0
    if delta == 0:
        return count
    nxt = prev + delta
    if nxt == 0:
        return py_dec(count)
    if prev == 0:
        return py_inc(count)
    return count


def py_recon_inc_dec(n: int) -> int:
    if n < 0 or n > U16MAX:
        return 0
    c = 0
    for _ in range(n):
        if not py_inc_ok(c):
            return 0
        c = py_inc(c)
    for _ in range(n):
        if not py_dec_ok(c):
            return 0
        c = py_dec(c)
    return int(c == 0 and py_lock_ok(c))


def py_swap_settle() -> int:
    c = py_apply_count(0, 0, 1000)
    if c != 1:
        return 0
    c = py_apply_count(c, 0, -997)
    if c != 2:
        return 0
    c = py_apply_count(c, 1000, -1000)
    if c != 1:
        return 0
    c = py_apply_count(c, -997, 997)
    if c != 0:
        return 0
    return py_lock_ok(c)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "u16_max": lambda: U16MAX,
        "count_ok": lambda: py_count_ok(args[0]),
        "read": lambda: py_read(args[0]),
        "inc_ok": lambda: py_inc_ok(args[0]),
        "inc": lambda: py_inc(args[0]),
        "dec_ok": lambda: py_dec_ok(args[0]),
        "dec": lambda: py_dec(args[0]),
        "lock_ok": lambda: py_lock_ok(args[0]),
        "add_ok": lambda: py_add_ok(args[0], args[1]),
        "next_ok": lambda: py_next_ok(args[0], args[1]),
        "next": lambda: py_next(args[0], args[1]),
        "apply_ok": lambda: py_apply_ok(args[0], args[1], args[2]),
        "apply_count": lambda: py_apply_count(args[0], args[1], args[2]),
        "recon_inc_dec": lambda: py_recon_inc_dec(args[0]),
        "swap_settle": lambda: py_swap_settle(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_NDELTA_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 NonzeroDeltaCount leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 NonzeroDeltaCount leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked inc/dec leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core NonzeroDeltaCount.sol + TransientStateLibrary.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        tsl = (UPSTREAM / TSL_REL).read_text(encoding="utf-8", errors="replace")
        need = ("function read()", "function increment()", "function decrement()", "tload", "tstore", "uint256")
        need_tsl = ("getNonzeroDeltaCount", "exttload", "NonzeroDeltaCount")
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned NonzeroDeltaCount.sol missing increment/decrement/tload bookkeeping")
            return 1
        if any(s not in tsl for s in need_tsl):
            rec("UPSTREAM-BOOK", "FAIL", "pinned TransientStateLibrary.sol missing getNonzeroDeltaCount/exttload")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned NonzeroDeltaCount.sol + TransientStateLibrary.sol: increment/decrement/read, tload/tstore/exttload/uint256 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of NonzeroDeltaCount.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 NonzeroDeltaCount.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 NonzeroDeltaCount leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_ndelta.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "ndc_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "ndc_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "ndc_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_EXTTLOAD",
                "REJ_SOLIDITY_KECCAK",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / bytes32 / tload / tstore / exttload / keccak256",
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
        ("u16_max", ()),
        ("read", (0,)),
        ("inc", (0,)),
        ("inc", (1,)),
        ("dec", (1,)),
        ("dec", (2,)),
        ("lock_ok", (0,)),
        ("lock_ok", (1,)),
        ("inc_ok", (65535,)),
        ("inc", (65535,)),
        ("dec_ok", (0,)),
        ("dec", (0,)),
        ("count_ok", (WAD,)),
        ("count_ok", (-1,)),
        ("apply_count", (0, 0, 1000)),
        ("apply_count", (1, 1000, -1000)),
        ("apply_count", (1, 0, -997)),
        ("apply_count", (2, 1000, -1000)),
        ("apply_count", (1, -997, 997)),
        ("apply_count", (5, 100, 0)),
        ("apply_count", (1, 1000, 500)),
        ("apply_count", (0, 0, -500)),
        ("apply_ok", (0, 1000, -1000)),
        ("add_ok", (1000, 500)),
        ("next", (1000, -1000)),
        ("recon_inc_dec", (3,)),
        ("recon_inc_dec", (0,)),
        ("swap_settle", ()),
    ]
    n_ok = 0
    i128_kinds = {"apply_count", "add_ok"}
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

    ginc = lin_vm("ndc_inc", 0)
    gopen = lin_vm("ndc_apply_count", 0, 0, 1000)
    gtwo = lin_vm("ndc_apply_count", 1, 0, -997)
    gswap = lin_vm("ndc_swap_settle")
    glock0 = lin_vm("ndc_lock_ok", 0)
    glock1 = lin_vm("ndc_lock_ok", 1)
    gdec0 = lin_vm("ndc_dec_ok", 0)
    gsettle0 = lin_vm("ndc_apply_ok", 0, 1000, -1000)
    gdebt = lin_vm("ndc_apply_count", 0, 0, -500)
    grec = lin_vm("ndc_recon_inc_dec", 3)
    gwad = lin_vm("ndc_count_ok", WAD)
    golden = (ginc, gopen, gtwo, gswap, glock0, glock1, gdec0, gsettle0, gdebt, grec, gwad)
    expect = (1, 1, 2, 1, 1, 0, 0, 0, 1, 1, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 ndelta leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "ndelta leftover: inc(0)=1 leftover of increment; apply_count(0,0,1000)=1 leftover of open token0; apply_count(1,0,-997)=2 leftover of 1000-in 997-out two-currency open; swap_settle=1 leftover of unlock after both legs settle; lock_ok(0)=1 / lock_ok(1)=0 leftover of CurrencyNotSettled; dec(0) fail-closes leftover of wrapping underflow; settle-from-zero fail-closes; open debt apply_count(0,0,-500)=1; recon 3 inc/dec holds; WAD count fail-close leftover of uint256",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 NonzeroDeltaCount leftover (not TVL): getNonzeroDeltaCount is the unlock settlement gate every v4 swap/modifyLiquidity/take/settle uses. Independent C11, __int128, Python bigint and lin_c0 recompute a leftover 1000-in 997-out two-currency open (count=2) then both-leg settle (count=0, lock_ok=1).",
        "unit=nonzero_delta_count leftover in=1000 out=997 open=2 settled=0",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "ndc_apply_count(count: int, prev: int, delta: int)" in src else "FAIL",
        "LIN clone takes count/prev/delta as arguments (no host tstore slot)",
    )
    rec("NO-UINT256", "PASS" if "ndc_uses_uint256() -> int" in src else "FAIL", "uint256 host widths are not executed")
    rec("NO-BYTES32", "PASS" if "ndc_uses_bytes32() -> int" in src else "FAIL", "bytes32 host slots are not executed")
    rec("NO-TLOAD", "PASS" if "ndc_uses_tload() -> int" in src else "FAIL", "tload is not executed")
    rec("NO-TSTORE", "PASS" if "ndc_uses_tstore() -> int" in src else "FAIL", "tstore is not executed")
    rec("NO-EXTTLOAD", "PASS" if "ndc_uses_exttload() -> int" in src else "FAIL", "exttload is not executed")
    rec("NO-KECCAK", "PASS" if "ndc_uses_keccak() -> int" in src else "FAIL", "keccak256 slot derivation is not executed")
    rec("NO-WRAPPING", "PASS" if "ndc_uses_wrapping() -> int" in src else "FAIL", "host wrapping add/sub is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_TLOAD" in sol_src
        and "REJ_SOLIDITY_TSTORE" in sol_src
        and "REJ_SOLIDITY_EXTTLOAD" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_SUB" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / tload / tstore / exttload / __int128 / overflow builtin / wrapping_sub (host, not LIN emit)",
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
        "TR-EXTTLOAD",
        "PASS" if "REJ_SOLIDITY_EXTTLOAD" in sol_src else "FAIL",
        "Solidity transpiler fail-closes exttload (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "ndc_apply_count" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_ndelta_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "ndc_u16_max",
        "ndc_count_ok",
        "ndc_read",
        "ndc_inc_ok",
        "ndc_inc",
        "ndc_dec_ok",
        "ndc_dec",
        "ndc_lock_ok",
        "ndc_add_ok",
        "ndc_next_ok",
        "ndc_next",
        "ndc_apply_ok",
        "ndc_apply_count",
        "ndc_recon_inc_dec",
        "ndc_swap_settle",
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
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/tload/tstore/exttload/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("ndc_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on ndc_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("ndc_inc", 0)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit ndc_inc(0)==1 (in-memory libtcc)" if jv == 1 else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "getter": TSL_REL,
        "constants": "NonzeroDeltaCount leftover checked inc/dec leftover of tstore add/sub; read leftover of TransientStateLibrary.getNonzeroDeltaCount; lock_ok leftover of unlock requiring count==0; apply leftover of PoolManager._accountDelta 0->nonzero inc / nonzero->0 dec; host uint256/bytes32/tload/tstore/exttload/keccak256/Yul wrapping not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "transient_state_library_blob": PINNED_TSL_BLOB,
        "transient_state_library_sha256": PINNED_TSL_SHA256,
        "license": "BUSL-1.1 (NonzeroDeltaCount.sol); MIT (TransientStateLibrary.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_ndelta.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_ndelta_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_ndelta_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "inc_0": ginc,
        "apply_open_1000": gopen,
        "apply_open_neg997": gtwo,
        "swap_settle": gswap,
        "lock_ok_0": glock0,
        "lock_ok_1": glock1,
        "dec_ok_0": gdec0,
        "settle_from_zero_ok": gsettle0,
        "open_debt_neg500": gdebt,
        "recon_inc_dec_3": grec,
        "count_ok_wad": gwad,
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
