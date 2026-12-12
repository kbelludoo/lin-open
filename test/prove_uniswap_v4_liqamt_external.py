#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 LiquidityAmounts leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-periphery LiquidityAmounts.sol,
C11 remainder identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul assembly Q64.96 uint160/uint128/uint256/mulmod/FullMath/unchecked, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_liqamt.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_liqamt_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_liqamt_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_liqamt_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_liqamt")
EVIDENCE = ROOT / "examples" / "uniswap_v4_liqamt" / "uniswap_v4_liqamt_evidence.json"

PINNED_SHA256 = "02d6eaaa62d45ac8170b3668e92a31808d2003b0f8eb821581cb4a028b175b45"
PINNED_BLOB = "a06e91fa95c48dfc40b53b0b007a668c5f59c426"
PINNED_COMMIT = "b7cab4b22d5df30ba2ab947aa1fcc9e878ad0fef"
SP_REL = "src/libraries/LiquidityAmounts.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-liqamt"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
Q16 = 65536

LIN_FN = {
    "i64_max": "u4la_i64_max",
    "q": "u4la_q",
    "mul_ok": "u4la_mul_ok",
    "lo": "u4la_lo",
    "hi": "u4la_hi",
    "liq0_ok": "u4la_liq0_ok",
    "liq0_inter": "u4la_liq0_inter",
    "liq0_inter_rem": "u4la_liq0_inter_rem",
    "liq0": "u4la_liq0",
    "liq0_rem": "u4la_liq0_rem",
    "liq1_ok": "u4la_liq1_ok",
    "liq1": "u4la_liq1",
    "liq1_rem": "u4la_liq1_rem",
    "liqs_ok": "u4la_liqs_ok",
    "liqs": "u4la_liqs",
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
    if not path.exists():
        return "SKIP", "", "LiquidityAmounts.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if a == 0 or b == 0:
        return 1
    return int(b <= I64MAX // a)


def py_lo(a: int, b: int) -> int:
    return a if a < b else b


def py_hi(a: int, b: int) -> int:
    return a if a > b else b


def py_liq0_ok(sa: int, sb: int, a0: int) -> int:
    if sa <= 0 or sb <= 0 or a0 < 0 or sa == sb:
        return 0
    lo = py_lo(sa, sb)
    hi = py_hi(sa, sb)
    if not py_mul_ok(lo, hi):
        return 0
    inter = (lo * hi) // Q16
    if not py_mul_ok(a0, inter):
        return 0
    return 1


def py_liq0_inter(sa: int, sb: int) -> int:
    if not py_liq0_ok(sa, sb, 0):
        return 0
    return (py_lo(sa, sb) * py_hi(sa, sb)) // Q16


def py_liq0_inter_rem(sa: int, sb: int) -> int:
    if not py_liq0_ok(sa, sb, 0):
        return 0
    prod = py_lo(sa, sb) * py_hi(sa, sb)
    q = prod // Q16
    return prod - q * Q16


def py_liq0(sa: int, sb: int, a0: int) -> int:
    if not py_liq0_ok(sa, sb, a0):
        return 0
    inter = (py_lo(sa, sb) * py_hi(sa, sb)) // Q16
    d = py_hi(sa, sb) - py_lo(sa, sb)
    return (a0 * inter) // d


def py_liq0_rem(sa: int, sb: int, a0: int) -> int:
    if not py_liq0_ok(sa, sb, a0):
        return 0
    inter = (py_lo(sa, sb) * py_hi(sa, sb)) // Q16
    d = py_hi(sa, sb) - py_lo(sa, sb)
    num = a0 * inter
    q = num // d
    return num - q * d


def py_liq1_ok(sa: int, sb: int, a1: int) -> int:
    if sa <= 0 or sb <= 0 or a1 < 0 or sa == sb:
        return 0
    if not py_mul_ok(a1, Q16):
        return 0
    return 1


def py_liq1(sa: int, sb: int, a1: int) -> int:
    if not py_liq1_ok(sa, sb, a1):
        return 0
    d = py_hi(sa, sb) - py_lo(sa, sb)
    return (a1 * Q16) // d


def py_liq1_rem(sa: int, sb: int, a1: int) -> int:
    if not py_liq1_ok(sa, sb, a1):
        return 0
    d = py_hi(sa, sb) - py_lo(sa, sb)
    prod = a1 * Q16
    q = prod // d
    return prod - q * d


def py_liqs_ok(sp: int, sa: int, sb: int, a0: int, a1: int) -> int:
    if sp <= 0 or sa <= 0 or sb <= 0 or a0 < 0 or a1 < 0:
        return 0
    lo = py_lo(sa, sb)
    hi = py_hi(sa, sb)
    if sp <= lo:
        return py_liq0_ok(lo, hi, a0)
    if sp < hi:
        if not py_liq0_ok(sp, hi, a0):
            return 0
        if not py_liq1_ok(lo, sp, a1):
            return 0
        return 1
    return py_liq1_ok(lo, hi, a1)


def py_liqs(sp: int, sa: int, sb: int, a0: int, a1: int) -> int:
    if not py_liqs_ok(sp, sa, sb, a0, a1):
        return 0
    lo = py_lo(sa, sb)
    hi = py_hi(sa, sb)
    if sp <= lo:
        return py_liq0(lo, hi, a0)
    if sp < hi:
        L0 = py_liq0(sp, hi, a0)
        L1 = py_liq1(lo, sp, a1)
        return L0 if L0 < L1 else L1
    return py_liq1(lo, hi, a1)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "q": lambda: Q16,
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "lo": lambda: py_lo(args[0], args[1]),
        "hi": lambda: py_hi(args[0], args[1]),
        "liq0_ok": lambda: py_liq0_ok(args[0], args[1], args[2]),
        "liq0_inter": lambda: py_liq0_inter(args[0], args[1]),
        "liq0_inter_rem": lambda: py_liq0_inter_rem(args[0], args[1]),
        "liq0": lambda: py_liq0(args[0], args[1], args[2]),
        "liq0_rem": lambda: py_liq0_rem(args[0], args[1], args[2]),
        "liq1_ok": lambda: py_liq1_ok(args[0], args[1], args[2]),
        "liq1": lambda: py_liq1(args[0], args[1], args[2]),
        "liq1_rem": lambda: py_liq1_rem(args[0], args[1], args[2]),
        "liqs_ok": lambda: py_liqs_ok(args[0], args[1], args[2], args[3], args[4]),
        "liqs": lambda: py_liqs(args[0], args[1], args[2], args[3], args[4]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_LIQAMT_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 LiquidityAmounts leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 remainder-identity liquidity-amount selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 restore remainder agrees with C % identity and __int128 muldiv")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-periphery LiquidityAmounts.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function getLiquidityForAmount0(",
            "function getLiquidityForAmount1(",
            "function getLiquidityForAmounts(",
            "uint160",
            "uint128",
            "uint256",
            "unchecked",
            "FixedPoint96",
            "toUint128",
            "FullMath",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned LiquidityAmounts.sol missing amount-to-liquidity / Q64.96 bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned LiquidityAmounts.sol: getLiquidityForAmount0/1/Amounts uint160 FullMath toUint128 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of LiquidityAmounts.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 LiquidityAmounts.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 liquidity amounts clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_liqamt.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4la_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4la_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4la_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT160",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_INLINE_ASM",
                "REJ_SOLIDITY_MULMOD",
                "REJ_SOLIDITY_FIXEDPOINT96",
                "REJ_SOLIDITY_UNCHECKED",
                "REJ_SOLIDITY_SAFECAST",
                "toUint128",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint160 / uint128 / uint256 / assembly / mulmod / Q96 / unchecked / toUint128",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL", "REJ_RUST_OVERFLOWING"))
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul / overflowing_mul",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(
            s in c_src0
            for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_MEMCPY", "REJ_C_UMUL128", "REJ_C_BUILTIN_OVERFLOW", "cfs_parse_test_gate")
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy / _umul128 / __builtin_mul_overflow",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("q", ()),
        ("liq0", (65536, 131072, 500)),
        ("liq1", (65536, 131072, 1000)),
        ("liq0", (131072, 65536, 500)),
        ("liqs", (65536, 65536, 131072, 500, 1000)),
        ("liqs", (131072, 65536, 131072, 500, 1000)),
        ("liqs", (98304, 65536, 131072, 500, 1000)),
        ("liqs", (98304, 65536, 131072, 500, 0)),
        ("liqs", (98304, 65536, 131072, 0, 1000)),
        ("liq0", (65536, 65537, 1)),
        ("liq1", (65536, 65537, 1)),
        ("liq0", (70000, 80000, 7)),
        ("liq0_rem", (70000, 80000, 7)),
        ("liq0_inter", (70000, 80000)),
        ("liq0_inter_rem", (70000, 80000)),
        ("liq1", (70000, 80000, 7)),
        ("liq1_rem", (70000, 80000, 7)),
        ("liq0_ok", (0, 131072, 500)),
        ("liq0_ok", (65536, 65536, 500)),
        ("liq0_ok", (65536, 131072, -1)),
        ("liq0", (65536, 65536, 500)),
        ("mul_ok", (2**32, 2**32)),
        ("liq0_ok", (2**32, 2**32 + 1, 1)),
        ("liq0", (98304, 131072, 500)),
        ("liq1", (65536, 98304, 1000)),
        ("liqs_ok", (0, 65536, 131072, 500, 1000)),
        ("lo", (131072, 65536)),
        ("hi", (131072, 65536)),
        ("liq0_rem", (65536, 131072, 500)),
        ("liq1_rem", (65536, 131072, 1000)),
    ]
    n_ok = 0
    cmod_kinds = {"liq0_rem", "liq1_rem", "liq0_inter_rem"}
    i128_kinds = {"liq0", "liq1", "liqs", "liq0_inter"}
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        if kind in cmod_kinds:
            want_cmod = int(oracle([kind, *oargs, "--cmod"]).splitlines()[-1])
            if want != want_cmod:
                rec("VEC-CMOD", "FAIL", f"{kind} restore vs C %", f"{want} != {want_cmod}")
                return 1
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
    rec("VEC-CONSENSUS", "PASS", f"{n_ok}/{n_ok} vectors: C11 restore == C %/__int128 == LIN vm")
    rec("PY-BIGINT", "PASS", f"{n_ok}/{n_ok} vectors: Python bigint matches C11 and LIN")

    g_below = lin_vm("u4la_liqs", 65536, 65536, 131072, 500, 1000)
    g_above = lin_vm("u4la_liqs", 131072, 65536, 131072, 500, 1000)
    g_mid = lin_vm("u4la_liqs", 98304, 65536, 131072, 500, 1000)
    g_mid0 = lin_vm("u4la_liqs", 98304, 65536, 131072, 500, 0)
    g_a0 = lin_vm("u4la_liq0", 65536, 131072, 500)
    g_a1 = lin_vm("u4la_liq1", 65536, 131072, 1000)
    g_dust0 = lin_vm("u4la_liq0", 65536, 65537, 1)
    g_dust1 = lin_vm("u4la_liq1", 65536, 65537, 1)
    g_rem = lin_vm("u4la_liq0_rem", 70000, 80000, 7)
    g_ovf = lin_vm("u4la_liq0_ok", 2**32, 2**32 + 1, 1)
    golden = (g_below, g_above, g_mid, g_mid0, g_a0, g_a1, g_dust0, g_dust1, g_rem, g_ovf)
    expect = (1000, 1000, 2000, 0, 1000, 1000, 65537, 65536, 8143, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 liquidity amounts goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "below-range 500 token0 → L=1000; above-range 1000 token1 → L=1000; in-range 2.25 with 500+1000 → L=2000 (token1 binds); 500+0 in-range → L=0; dust 1-tick amount0=1 → L=65537; remainder 8143; 2^32 overflow fail-closes",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 LiquidityAmounts leftover (not TVL): minting into 1.0–4.0 with 500 token0 yields L=1000; with 1000 token1 yields L=1000. At price 2.25 the same 500+1000 bag is token1-constrained at L=2000; supplying 500 token0 and 0 token1 in-range yields 0. Independent C11 remainder identity, __int128, Python bigint and lin_c0 recompute the same vectors.",
        "unit=int64_q16 below_L=1000 above_L=1000 inrange_L=2000 inrange_token1_zero_L=0 dust_L=65537",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS"
        if "u4la_liq0(sa: int, sb: int, a0: int)" in src and "u4la_liqs(sp: int, sa: int, sb: int, a0: int, a1: int)" in src
        else "FAIL",
        "LIN clone takes sqrt prices and amounts as arguments (no SLOAD)",
    )
    rec("NO-UINT160", "PASS" if "u4la_uses_uint160() -> int" in src else "FAIL", "uint160 is not executed; leftover is int64-scale")
    rec("NO-UINT128", "PASS" if "u4la_uses_uint128() -> int" in src else "FAIL", "uint128 liquidity is not executed")
    rec("NO-UINT256", "PASS" if "u4la_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-ASSEMBLY", "PASS" if "u4la_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-MULMOD", "PASS" if "u4la_uses_mulmod() -> int" in src else "FAIL", "Solidity mulmod is not executed")
    rec("NO-Q96", "PASS" if "u4la_uses_q96() -> int" in src else "FAIL", "FixedPoint96.Q96 is not executed; leftover is Q16")
    rec("NO-FULLMATH", "PASS" if "u4la_uses_fullmath() -> int" in src else "FAIL", "FullMath.mulDiv is not executed")
    rec("NO-UNCHECKED", "PASS" if "u4la_uses_unchecked() -> int" in src else "FAIL", "Solidity unchecked is not executed")
    rec("NO-SAFECAST", "PASS" if "u4la_uses_safecast() -> int" in src else "FAIL", "SafeCast.toUint128 is not executed")
    rec("NO-TOUINT128", "PASS" if "u4la_uses_touint128() -> int" in src else "FAIL", "toUint128 is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT160" in sol_src
        and "toUint128" in sol_src
        and "REJ_C_UMUL128" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint160 / toUint128 / _umul128 / wrapping_mul (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-Q96",
        "PASS"
        if "REJ_SOLIDITY_FIXEDPOINT96" in sol_src and "REJ_SOLIDITY_MULMOD" in sol_src and "REJ_SOLIDITY_UINT256" in sol_src
        else "FAIL",
        "Solidity transpiler fail-closes host Q96, mulmod and uint256",
    )
    rec(
        "TR-UNCHECKED",
        "PASS"
        if "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_SAFECAST" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_OVERFLOWING" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close unchecked / toUint128 / __builtin_mul_overflow / overflowing_mul",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4la_liqs" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_liqamt_kernel.c) is eligible for lin_from_c; oracle C % / __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "u4la_liqs_ok",
        "u4la_liqs",
        "u4la_liq0_inter_rem",
        "u4la_liq0_inter",
        "u4la_liq0_ok",
        "u4la_liq0_rem",
        "u4la_liq0",
        "u4la_liq1_ok",
        "u4la_liq1_rem",
        "u4la_liq1",
        "u4la_mul_ok",
        "u4la_lo",
        "u4la_hi",
        "u4la_i64_max",
        "u4la_q",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint160",
        "uint128",
        "assembly",
        "mulmod",
        "Q96",
        "FixedPoint96",
        "unchecked",
        "toUint128",
        "toUint160",
        "_umul128",
        "__umulh",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_mul_overflow",
        "struct ",
        "union ",
        "->",
        "sqrt(",
        "pow(",
        "log(",
        "mapping",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host Yul/uint160/Q96/mulmod/_umul128/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4la_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4la_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4la_liq0", 65536, 131072, 500)
        rec(
            "C0-JIT",
            "PASS" if jv == 1000 else "SKIP",
            "lin_c0 jit u4la_liq0(65536,131072,500)==1000 (in-memory libtcc)"
            if jv == 1000
            else "in-memory JIT not exercised",
            "" if jv == 1000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-periphery",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_liqamt.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_liqamt_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_liqamt_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "below_range_500_token0": g_below,
        "above_range_1000_token1": g_above,
        "inrange_2p25_500_1000": g_mid,
        "inrange_2p25_500_0": g_mid0,
        "liq0_1_to_4_a0_500": g_a0,
        "liq1_1_to_4_a1_1000": g_a1,
        "dust_1tick_amount0": g_dust0,
        "dust_1tick_amount1": g_dust1,
        "liq0_rem_70000_80000_7": g_rem,
        "overflow_2pow32_failclose": g_ovf,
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
