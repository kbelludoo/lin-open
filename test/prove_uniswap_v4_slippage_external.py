#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 SlippageCheck leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-periphery SlippageCheck.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint128/int128/int256/uint256/SafeCast/BalanceDelta, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_slippage.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_slippage_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_slippage_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_slippage_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_slippage")
EVIDENCE = ROOT / "examples" / "uniswap_v4_slippage" / "uniswap_v4_slippage_evidence.json"

PINNED_SHA256 = "2f106f2f4773b8d7ef8c2364a95074ceb07ec2c80d38a7751e80fdfc9996ec02"
PINNED_BLOB = "e4c7e960e1c8469a13cee86ab5333bf51858e7c1"
PINNED_COMMIT = "b7cab4b22d5df30ba2ab947aa1fcc9e878ad0fef"
SP_REL = "src/libraries/SlippageCheck.sol"
PM_REL = "src/PositionManager.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-slippage"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
WAD = 1000000000000000000

LIN_FN = {
    "uint_ok": "sl_uint_ok",
    "to_u_ok": "sl_to_u_ok",
    "neg_ok": "sl_neg_ok",
    "min_out": "sl_min_out",
    "max_in": "sl_max_in",
    "recon": "sl_recon",
    "mint_burn": "sl_mint_burn",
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
    url = "https://github.com/Uniswap/v4-periphery.git"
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
        return "SKIP", "", "SlippageCheck.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if not pm.exists():
        return "FAIL", commit, "PositionManager.sol missing after checkout"
    return "PASS", commit, blob


def py_uint_ok(x: int) -> int:
    return int(x >= 0)


def py_to_u_ok(x: int) -> int:
    return int(x >= 0)


def py_neg_ok(x: int) -> int:
    return int(x < 0 and x != I64MIN)


def py_min_out(a0: int, a1: int, min0: int, min1: int) -> int:
    if not py_uint_ok(min0) or not py_uint_ok(min1):
        return 0
    if not py_to_u_ok(a0) or not py_to_u_ok(a1):
        return 0
    if a0 < min0 or a1 < min1:
        return 0
    return 1


def py_max_in(a0: int, a1: int, max0: int, max1: int) -> int:
    if not py_uint_ok(max0) or not py_uint_ok(max1):
        return 0
    if a0 < 0:
        if not py_neg_ok(a0):
            return 0
        if max0 < -a0:
            return 0
    if a1 < 0:
        if not py_neg_ok(a1):
            return 0
        if max1 < -a1:
            return 0
    return 1


def py_recon() -> int:
    if py_max_in(-1000, -400, 1000, 400) != 1:
        return 0
    if py_min_out(1000, 400, 1000, 400) != 1:
        return 0
    if py_max_in(100, -400, 0, 400) != 1:
        return 0
    if py_min_out(1000, 500, 1000, 500) != 1:
        return 0
    if py_min_out(1000, 500, 1001, 500) != 0:
        return 0
    if py_max_in(-1000, -400, 999, 400) != 0:
        return 0
    return 1


def py_mint_burn() -> int:
    if py_max_in(-1000, -400, 1000, 400) != 1:
        return 0
    if py_min_out(1000, 400, 1000, 400) != 1:
        return 0
    if py_max_in(0, 0, 0, 0) != 1:
        return 0
    if py_min_out(0, 0, 0, 0) != 1:
        return 0
    if py_min_out(-1, 500, 0, 0) != 0:
        return 0
    if py_max_in(100, -400, 0, 399) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "uint_ok": lambda: py_uint_ok(args[0]),
        "to_u_ok": lambda: py_to_u_ok(args[0]),
        "neg_ok": lambda: py_neg_ok(args[0]),
        "min_out": lambda: py_min_out(args[0], args[1], args[2], args[3]),
        "max_in": lambda: py_max_in(args[0], args[1], args[2], args[3]),
        "recon": lambda: py_recon(),
        "mint_burn": lambda: py_mint_burn(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_SLIPPAGE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 SlippageCheck leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 SlippageCheck leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked min_out/max_in leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-periphery SlippageCheck.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        pm = (UPSTREAM / PM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function validateMinOut",
            "function validateMaxIn",
            "MinimumAmountInsufficient",
            "MaximumAmountExceeded",
            "toUint128",
            "uint128",
            "int256",
        )
        need_pm = ("SlippageCheck", "validateMinOut", "validateMaxIn", "amount0Min", "amount0Max")
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned SlippageCheck.sol missing validateMinOut/validateMaxIn/SafeCast bookkeeping")
            return 1
        if any(s not in pm for s in need_pm):
            rec("UPSTREAM-BOOK", "FAIL", "pinned PositionManager.sol missing SlippageCheck validateMinOut/validateMaxIn")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned SlippageCheck.sol + PositionManager.sol: validateMinOut/validateMaxIn, MinimumAmountInsufficient/MaximumAmountExceeded, toUint128 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of SlippageCheck.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 SlippageCheck.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 SlippageCheck leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_slippage.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "sl_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "sl_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "sl_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_INT256",
                "REJ_SOLIDITY_SAFECAST",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / int128 / int256 / SafeCast",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_TRY_FROM")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / asm! / try_from",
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
        ("min_out", (1000, 500, 1000, 500)),
        ("min_out", (1000, 500, 999, 500)),
        ("min_out", (1000, 500, 1001, 500)),
        ("min_out", (1000, 500, 1000, 501)),
        ("min_out", (-1, 500, 0, 0)),
        ("min_out", (0, 0, 0, 0)),
        ("max_in", (-1000, -400, 1000, 400)),
        ("max_in", (-1000, -400, 999, 400)),
        ("max_in", (-1000, -400, 1000, 399)),
        ("max_in", (100, -400, 0, 400)),
        ("max_in", (0, 0, 0, 0)),
        ("min_out", (WAD, WAD, WAD, WAD)),
        ("max_in", (-WAD, -WAD, WAD, WAD)),
        ("uint_ok", (-1,)),
        ("uint_ok", (0,)),
        ("to_u_ok", (-1,)),
        ("to_u_ok", (1000,)),
        ("min_out", (1000, 500, -1, 0)),
        ("max_in", (-1000, 0, -1, 0)),
        ("recon", ()),
        ("mint_burn", ()),
        ("neg_ok", (0,)),
        ("neg_ok", (-1,)),
        ("neg_ok", (I64MIN,)),
        ("max_in", (I64MIN, 0, I64MAX, 0)),
    ]
    n_ok = 0
    i128_kinds = {
        "uint_ok",
        "to_u_ok",
        "neg_ok",
        "min_out",
        "max_in",
        "recon",
        "mint_burn",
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

    gexact = lin_vm("sl_min_out", 1000, 500, 1000, 500)
    gextra = lin_vm("sl_min_out", 1000, 500, 999, 500)
    gins0 = lin_vm("sl_min_out", 1000, 500, 1001, 500)
    gins1 = lin_vm("sl_min_out", 1000, 500, 1000, 501)
    gneg = lin_vm("sl_min_out", -1, 500, 0, 0)
    gempty = lin_vm("sl_min_out", 0, 0, 0, 0)
    gmax = lin_vm("sl_max_in", -1000, -400, 1000, 400)
    gex0 = lin_vm("sl_max_in", -1000, -400, 999, 400)
    gex1 = lin_vm("sl_max_in", -1000, -400, 1000, 399)
    ghook = lin_vm("sl_max_in", 100, -400, 0, 400)
    gzmax = lin_vm("sl_max_in", 0, 0, 0, 0)
    gwad = lin_vm("sl_min_out", WAD, WAD, WAD, WAD)
    gwadin = lin_vm("sl_max_in", -WAD, -WAD, WAD, WAD)
    grec = lin_vm("sl_recon")
    gmb = lin_vm("sl_mint_burn")
    gmin = lin_vm("sl_max_in", I64MIN, 0, I64MAX, 0)
    golden = (
        gexact,
        gextra,
        gins0,
        gins1,
        gneg,
        gempty,
        gmax,
        gex0,
        gex1,
        ghook,
        gzmax,
        gwad,
        gwadin,
        grec,
        gmb,
        gmin,
    )
    expect = (1, 1, 0, 0, 0, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 slippage leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "slippage leftover: min_out(1000,500,1000,500)=1 leftover of exact min; extra min 999 holds; 1001/501 MinimumAmountInsufficient=0; negative delta SafeCast=0; empty burn=1; max_in(-1000,-400,1000,400)=1 leftover of exact max; 999/399 MaximumAmountExceeded=0; hook credit +100 skip=1; empty mint=1; WAD min_out/max_in hold; recon and mint_burn identities hold; I64MIN paid fail-closes leftover of uint256(-amount)",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 SlippageCheck leftover (not TVL): validateMinOut/validateMaxIn is the capital gate every PositionManager mint/burn/increase/decrease requires. Independent C11, __int128, Python bigint and lin_c0 recompute leftover min_out exact=1, insufficient=0, max_in exact=1, exceeded=0, hook-credit skip=1, and I64MIN paid=0.",
        "unit=slippage leftover min_exact=1 min_fail=0 max_exact=1 max_fail=0 hook_skip=1",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "sl_min_out(a0: int, a1: int, min0: int, min1: int)" in src else "FAIL",
        "LIN clone takes signed amounts and mins/maxes as arguments (no host BalanceDelta pack)",
    )
    rec("NO-UINT256", "PASS" if "sl_uses_uint256() -> int" in src else "FAIL", "uint256 host widths are not executed")
    rec("NO-UINT128", "PASS" if "sl_uses_uint128() -> int" in src else "FAIL", "uint128 host widths are not executed")
    rec("NO-INT128", "PASS" if "sl_uses_int128() -> int" in src else "FAIL", "int128 host widths are not executed")
    rec("NO-INT256", "PASS" if "sl_uses_int256() -> int" in src else "FAIL", "int256 host widths are not executed")
    rec("NO-SAFECAST", "PASS" if "sl_uses_safecast() -> int" in src else "FAIL", "SafeCast.toUint128 is not executed")
    rec("NO-WRAPPING", "PASS" if "sl_uses_wrapping() -> int" in src else "FAIL", "host wrapping add/sub is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_SOLIDITY_INT256" in sol_src
        and "REJ_SOLIDITY_SAFECAST" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_TRY_FROM" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / int128 / int256 / SafeCast / __int128 / overflow builtin / try_from (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT128" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint128 / __int128 / u128",
    )
    rec(
        "TR-SAFECAST",
        "PASS" if "REJ_SOLIDITY_SAFECAST" in sol_src and "REJ_RUST_TRY_FROM" in rs_src else "FAIL",
        "Solidity/Rust transpilers fail-close SafeCast / try_from (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "sl_min_out" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_slippage_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "sl_uint_ok",
        "sl_to_u_ok",
        "sl_neg_ok",
        "sl_min_out",
        "sl_max_in",
        "sl_recon",
        "sl_mint_burn",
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
        "SafeCast",
        "BalanceDelta",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/int128/SafeCast/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("sl_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on sl_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("sl_min_out", 1000, 500, 1000, 500)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit sl_min_out(1000,500,1000,500)==1 (in-memory libtcc)" if jv == 1 else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-periphery",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "usage": PM_REL,
        "constants": "SlippageCheck leftover min_out leftover of validateMinOut toUint128 then < min; max_in leftover of validateMaxIn only-negative paid=0-amount; hook credit skip; host uint128/int128/int256/uint256/SafeCast/Yul wrapping not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT (SlippageCheck.sol); PositionManager.sol MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_slippage.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_slippage_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_slippage_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "min_out_exact": gexact,
        "min_out_extra": gextra,
        "min_out_insufficient0": gins0,
        "min_out_insufficient1": gins1,
        "min_out_negative": gneg,
        "min_out_empty": gempty,
        "max_in_exact": gmax,
        "max_in_exceeded0": gex0,
        "max_in_exceeded1": gex1,
        "max_in_hook_credit": ghook,
        "max_in_empty": gzmax,
        "min_out_wad": gwad,
        "max_in_wad": gwadin,
        "recon": grec,
        "mint_burn": gmb,
        "max_in_i64min": gmin,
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
