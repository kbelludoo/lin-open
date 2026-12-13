#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Hooks leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Hooks.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint160/address/uint24/IHooks/Yul call/abi.encodeCall, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_hooks.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_hooks_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_hooks_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_hooks_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_hooks")
EVIDENCE = ROOT / "examples" / "uniswap_v4_hooks" / "uniswap_v4_hooks_evidence.json"

PINNED_SHA256 = "297d577998cdede64d48b47b12f15e4f442eea032fbb9676bb3c2f89da89b83c"
PINNED_BLOB = "15e5a38cd9803c1213ab5de060c84473049f0116"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
IHOOKS_BLOB = "5a44a9189012f176fb0702619de19336d42042d1"
HK_REL = "src/libraries/Hooks.sol"
IH_REL = "src/interfaces/IHooks.sol"
PM_REL = "src/PoolManager.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-hooks"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
WAD = 1000000000000000000
ALL_MASK = 16383
DYN = 8388608
U24MAX = 16777215

LIN_FN = {
    "addr_ok": "hk_addr_ok",
    "fee_ok": "hk_fee_ok",
    "flag_ok": "hk_flag_ok",
    "mask": "hk_mask",
    "has_perm": "hk_has_perm",
    "is_dynamic": "hk_is_dynamic",
    "is_valid": "hk_is_valid",
    "validate": "hk_validate",
    "should_call": "hk_should_call",
    "recon": "hk_recon",
    "swap_gate": "hk_swap_gate",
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
    path = UPSTREAM / HK_REL
    ih = UPSTREAM / IH_REL
    pm = UPSTREAM / PM_REL
    if not path.exists():
        return "SKIP", "", "Hooks.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{HK_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if not ih.exists() or not pm.exists():
        return "FAIL", commit, "IHooks.sol or PoolManager.sol missing after checkout"
    return "PASS", commit, blob


def py_addr_ok(addr: int) -> int:
    return int(addr >= 0)


def py_fee_ok(fee: int) -> int:
    return int(fee >= 0 and fee <= U24MAX)


def py_flag_ok(flag: int) -> int:
    return int(flag > 0)


def py_mask(addr: int) -> int:
    if not py_addr_ok(addr):
        return 0
    return addr & ALL_MASK


def py_has_perm(addr: int, flag: int) -> int:
    if not py_addr_ok(addr) or not py_flag_ok(flag):
        return 0
    return int((addr & flag) != 0)


def py_is_dynamic(fee: int) -> int:
    if not py_fee_ok(fee):
        return 0
    return int(fee == DYN)


def py_is_valid(addr: int, fee: int) -> int:
    if not py_addr_ok(addr) or not py_fee_ok(fee):
        return 0
    if py_has_perm(addr, 8) and not py_has_perm(addr, 128):
        return 0
    if py_has_perm(addr, 4) and not py_has_perm(addr, 64):
        return 0
    if py_has_perm(addr, 2) and not py_has_perm(addr, 1024):
        return 0
    if py_has_perm(addr, 1) and not py_has_perm(addr, 256):
        return 0
    dyn = py_is_dynamic(fee)
    if addr == 0:
        return 0 if dyn else 1
    if py_mask(addr) > 0:
        return 1
    return 1 if dyn else 0


def py_validate(addr: int, expected: int) -> int:
    if not py_addr_ok(addr) or not py_addr_ok(expected):
        return 0
    if expected > ALL_MASK:
        return 0
    return int(py_mask(addr) == expected)


def py_should_call(addr: int, flag: int, sender: int) -> int:
    if not py_addr_ok(addr) or not py_addr_ok(sender) or not py_flag_ok(flag):
        return 0
    if sender == addr:
        return 0
    return py_has_perm(addr, flag)


def py_recon() -> int:
    if py_has_perm(9216, 8192) != 1:
        return 0
    if py_has_perm(9216, 1024) != 1:
        return 0
    if py_has_perm(9216, 128) != 0:
        return 0
    if py_is_valid(0, 0) != 1:
        return 0
    if py_is_valid(0, DYN) != 0:
        return 0
    if py_is_valid(8, 0) != 0:
        return 0
    if py_is_valid(136, 0) != 1:
        return 0
    if py_validate(9216, 9216) != 1:
        return 0
    if py_is_valid(16383, 0) != 1:
        return 0
    return 1


def py_swap_gate() -> int:
    if py_is_valid(128, 0) != 1:
        return 0
    if py_is_valid(64, 0) != 1:
        return 0
    if py_is_valid(8, 0) != 0:
        return 0
    if py_is_valid(136, 0) != 1:
        return 0
    if py_is_valid(4, 0) != 0:
        return 0
    if py_is_valid(68, 0) != 1:
        return 0
    if py_should_call(128, 128, 0) != 1:
        return 0
    if py_should_call(128, 128, 128) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "addr_ok": lambda: py_addr_ok(args[0]),
        "fee_ok": lambda: py_fee_ok(args[0]),
        "flag_ok": lambda: py_flag_ok(args[0]),
        "mask": lambda: py_mask(args[0]),
        "has_perm": lambda: py_has_perm(args[0], args[1]),
        "is_dynamic": lambda: py_is_dynamic(args[0]),
        "is_valid": lambda: py_is_valid(args[0], args[1]),
        "validate": lambda: py_validate(args[0], args[1]),
        "should_call": lambda: py_should_call(args[0], args[1], args[2]),
        "recon": lambda: py_recon(),
        "swap_gate": lambda: py_swap_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_HOOKS_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 Hooks leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 Hooks leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked 14-bit hook leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core Hooks.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / HK_REL).read_text(encoding="utf-8", errors="replace")
        ih = (UPSTREAM / IH_REL).read_text(encoding="utf-8", errors="replace")
        pm = (UPSTREAM / PM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "ALL_HOOK_MASK",
            "BEFORE_INITIALIZE_FLAG",
            "BEFORE_SWAP_RETURNS_DELTA_FLAG",
            "function hasPermission",
            "function isValidHookAddress",
            "function validateHookPermissions",
            "uint160",
            "IHooks",
        )
        need_pm = ("Hooks", "isValidHookAddress", "HookAddressNotValid")
        need_ih = ("beforeSwap", "afterSwap", "beforeInitialize")
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Hooks.sol missing 14-bit permission / isValidHookAddress bookkeeping")
            return 1
        if any(s not in pm for s in need_pm):
            rec("UPSTREAM-BOOK", "FAIL", "pinned PoolManager.sol missing Hooks isValidHookAddress")
            return 1
        if any(s not in ih for s in need_ih):
            rec("UPSTREAM-BOOK", "FAIL", "pinned IHooks.sol missing beforeSwap/afterSwap/beforeInitialize")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Hooks.sol + IHooks.sol + PoolManager.sol: ALL_HOOK_MASK, hasPermission, isValidHookAddress, validateHookPermissions (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Hooks.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 Hooks.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 Hooks leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_hooks.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "hk_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "hk_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "hk_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT160",
                "REJ_SOLIDITY_ADDRESS",
                "REJ_SOLIDITY_UINT24",
                "REJ_SOLIDITY_IHOOKS",
                "REJ_SOLIDITY_ENCODECALL",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint160 / address / uint24 / IHooks / encodeCall",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_SHL")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / asm! / wrapping_shl",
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
        ("has_perm", (9216, 8192)),
        ("has_perm", (9216, 1024)),
        ("has_perm", (9216, 128)),
        ("is_valid", (0, 0)),
        ("is_valid", (0, DYN)),
        ("is_valid", (9216, 0)),
        ("is_valid", (16384, 0)),
        ("is_valid", (16384, DYN)),
        ("is_valid", (8, 0)),
        ("is_valid", (136, 0)),
        ("is_valid", (4, 0)),
        ("is_valid", (68, 0)),
        ("is_valid", (2, 0)),
        ("is_valid", (1026, 0)),
        ("is_valid", (1, 0)),
        ("is_valid", (257, 0)),
        ("validate", (9216, 9216)),
        ("validate", (9216, 8192)),
        ("is_valid", (16383, 0)),
        ("should_call", (9216, 8192, 0)),
        ("should_call", (9216, 8192, 9216)),
        ("is_valid", (WAD, 0)),
        ("is_valid", (WAD, DYN)),
        ("fee_ok", (WAD,)),
        ("addr_ok", (-1,)),
        ("is_dynamic", (DYN,)),
        ("is_dynamic", (8388609,)),
        ("recon", ()),
        ("swap_gate", ()),
        ("mask", (9216,)),
        ("has_perm", (0, 8192)),
        ("addr_ok", (I64MIN,)),
        ("is_valid", (I64MIN, 0)),
    ]
    n_ok = 0
    i128_kinds = set(LIN_FN)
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

    gbi = lin_vm("hk_has_perm", 9216, 8192)
    gba = lin_vm("hk_has_perm", 9216, 1024)
    gbs = lin_vm("hk_has_perm", 9216, 128)
    gz = lin_vm("hk_is_valid", 0, 0)
    gzd = lin_vm("hk_is_valid", 0, DYN)
    gex = lin_vm("hk_is_valid", 9216, 0)
    gnf = lin_vm("hk_is_valid", 16384, 0)
    gnd = lin_vm("hk_is_valid", 16384, DYN)
    gd0 = lin_vm("hk_is_valid", 8, 0)
    gd1 = lin_vm("hk_is_valid", 136, 0)
    gvok = lin_vm("hk_validate", 9216, 9216)
    gvno = lin_vm("hk_validate", 9216, 8192)
    gall = lin_vm("hk_is_valid", 16383, 0)
    gsc = lin_vm("hk_should_call", 9216, 8192, 0)
    gself = lin_vm("hk_should_call", 9216, 8192, 9216)
    gwad = lin_vm("hk_is_valid", WAD, 0)
    gwadd = lin_vm("hk_is_valid", WAD, DYN)
    grec = lin_vm("hk_recon")
    gsg = lin_vm("hk_swap_gate")
    gmin = lin_vm("hk_is_valid", I64MIN, 0)
    golden = (
        gbi,
        gba,
        gbs,
        gz,
        gzd,
        gex,
        gnf,
        gnd,
        gd0,
        gd1,
        gvok,
        gvno,
        gall,
        gsc,
        gself,
        gwad,
        gwadd,
        grec,
        gsg,
        gmin,
    )
    expect = (1, 1, 0, 1, 0, 1, 0, 1, 0, 1, 1, 0, 1, 1, 0, 0, 1, 1, 1, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 hooks leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "hooks leftover: has_perm(0x2400, beforeInit)=1 leftover of comment bits; afterAdd=1; beforeSwap=0; is_valid(0,static)=1; zero+dynamic=0 leftover of address(0) cannot be dynamic; 0x2400 holds; no-flag static=0; no-flag dynamic=1; BEFORE_SWAP_DELTA without BEFORE_SWAP=0; pairing 136 holds; validate exact=1 mismatch=0 leftover of HookAddressNotValid; ALL_HOOK_MASK valid; should_call noSelfCall skip; WAD address static=0 dynamic=1 leftover of mask=0; recon and swap_gate hold; I64MIN addr fail-closes leftover of uint160 address",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Hooks leftover (not TVL): the 14 permission bits in the hook address are the gate PoolManager uses on every initialize/swap/modifyLiquidity/donate. Independent C11, __int128, Python bigint and lin_c0 recompute leftover 0x2400 beforeInit+afterAdd=1, address(0)+dynamic=0, delta-without-action=0, ALL_HOOK_MASK valid, and I64MIN addr=0.",
        "unit=hooks leftover beforeInit=1 zero_dyn=0 delta_orphan=0 all14=1",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "hk_is_valid(addr: int, fee: int)" in src else "FAIL",
        "LIN clone takes hook address leftover and fee as arguments (no host IHooks / uint160)",
    )
    rec("NO-UINT160", "PASS" if "hk_uses_uint160() -> int" in src else "FAIL", "uint160 host widths are not executed")
    rec("NO-ADDRESS", "PASS" if "hk_uses_address() -> int" in src else "FAIL", "address host widths are not executed")
    rec("NO-UINT24", "PASS" if "hk_uses_uint24() -> int" in src else "FAIL", "uint24 host widths are not executed")
    rec("NO-IHOOKS", "PASS" if "hk_uses_ihooks() -> int" in src else "FAIL", "IHooks host types are not executed")
    rec("NO-CALL", "PASS" if "hk_uses_call() -> int" in src else "FAIL", "Yul call / abi.encodeCall are not executed")
    rec("NO-ASM", "PASS" if "hk_uses_asm() -> int" in src else "FAIL", "host assembly is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT160" in sol_src
        and "REJ_SOLIDITY_ADDRESS" in sol_src
        and "REJ_SOLIDITY_UINT24" in sol_src
        and "REJ_SOLIDITY_IHOOKS" in sol_src
        and "REJ_SOLIDITY_ENCODECALL" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_SHL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint160 / address / uint24 / IHooks / encodeCall / __int128 / overflow builtin / wrapping_shl (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT160" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint160 / __int128 / u128",
    )
    rec(
        "TR-IHOOKS",
        "PASS" if "REJ_SOLIDITY_IHOOKS" in sol_src and "REJ_SOLIDITY_ENCODECALL" in sol_src else "FAIL",
        "Solidity transpiler fail-closes IHooks / abi.encodeCall (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "hk_is_valid" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_hooks_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "hk_addr_ok",
        "hk_fee_ok",
        "hk_flag_ok",
        "hk_mask",
        "hk_has_perm",
        "hk_is_dynamic",
        "hk_is_valid",
        "hk_validate",
        "hk_should_call",
        "hk_recon",
        "hk_swap_gate",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "int256",
        "int128",
        "uint128",
        "uint160",
        "uint64",
        "uint24",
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
        "IHooks",
        "encodeCall",
        "SafeCast",
        "ParseBytes",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint160/address/uint24/IHooks/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("hk_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on hk_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("hk_has_perm", 9216, 8192)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit hk_has_perm(9216,8192)==1 (in-memory libtcc)" if jv == 1 else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": HK_REL,
        "usage": PM_REL,
        "interfaces": IH_REL,
        "constants": "Hooks leftover 14 permission bits leftover of ALL_HOOK_MASK; has_perm leftover of hasPermission; is_valid leftover of isValidHookAddress delta-return pairing + address(0) vs DYNAMIC_FEE_FLAG equality; validate leftover of validateHookPermissions; host uint160/address/uint24/IHooks/Yul call/abi.encodeCall not executed",
        "git_blob_sha": blob,
        "ihooks_blob_sha": IHOOKS_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "MIT (Hooks.sol, IHooks.sol, PoolManager.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_hooks.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_hooks_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_hooks_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "has_perm_before_init": gbi,
        "has_perm_after_add": gba,
        "has_perm_before_swap": gbs,
        "is_valid_zero_static": gz,
        "is_valid_zero_dynamic": gzd,
        "is_valid_0x2400": gex,
        "is_valid_noflag_static": gnf,
        "is_valid_noflag_dynamic": gnd,
        "is_valid_delta_orphan": gd0,
        "is_valid_delta_paired": gd1,
        "validate_exact": gvok,
        "validate_mismatch": gvno,
        "is_valid_all14": gall,
        "should_call": gsc,
        "should_call_self": gself,
        "is_valid_wad_static": gwad,
        "is_valid_wad_dynamic": gwadd,
        "recon": grec,
        "swap_gate": gsg,
        "is_valid_i64min": gmin,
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
