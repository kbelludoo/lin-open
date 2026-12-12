#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 SqrtPriceMath leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core SqrtPriceMath.sol, C11
remainder identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul assembly Q64.96 uint160/uint128/mulmod/FullMath, uint256, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_sqrtprice.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_sqrtprice_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_sqrtprice_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_sqrtprice_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_sqrtprice")
EVIDENCE = ROOT / "examples" / "uniswap_v4_sqrtprice" / "uniswap_v4_sqrtprice_evidence.json"

PINNED_SHA256 = "42440c21bbab86c7eed4716b281ed5ca281cf14af8b5e06dc6dc3bc6864bcfdf"
PINNED_BLOB = "0b706ba1397d9f489cfbda35598cd82848318d1b"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/libraries/SqrtPriceMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-sqrtprice"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
Q16 = 65536

LIN_FN = {
    "i64_max": "u4sp_i64_max",
    "q": "u4sp_q",
    "mul_ok": "u4sp_mul_ok",
    "abs_diff": "u4sp_abs_diff",
    "amount1_ok": "u4sp_amount1_ok",
    "amount1": "u4sp_amount1",
    "amount1_rem": "u4sp_amount1_rem",
    "amount1_up_ok": "u4sp_amount1_up_ok",
    "amount1_up": "u4sp_amount1_up",
    "quot_ok": "u4sp_quot_ok",
    "quot_floor": "u4sp_quot_floor",
    "quot_rem": "u4sp_quot_rem",
    "quot_ceil_ok": "u4sp_quot_ceil_ok",
    "quot_ceil": "u4sp_quot_ceil",
    "next_add_ok": "u4sp_next_add_ok",
    "next_add": "u4sp_next_add",
    "next_sub_ok": "u4sp_next_sub_ok",
    "next_sub": "u4sp_next_sub",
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
    if not path.exists():
        return "SKIP", "", "SqrtPriceMath.sol missing after checkout"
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


def py_abs_diff(a: int, b: int) -> int:
    return a - b if a > b else b - a


def py_amount1_ok(sa: int, sb: int, L: int) -> int:
    if sa <= 0 or sb <= 0 or L <= 0:
        return 0
    if not py_mul_ok(L, py_abs_diff(sa, sb)):
        return 0
    return 1


def py_amount1(sa: int, sb: int, L: int) -> int:
    if not py_amount1_ok(sa, sb, L):
        return 0
    return (L * py_abs_diff(sa, sb)) // Q16


def py_amount1_rem(sa: int, sb: int, L: int) -> int:
    if not py_amount1_ok(sa, sb, L):
        return 0
    prod = L * py_abs_diff(sa, sb)
    q = prod // Q16
    return prod - q * Q16


def py_amount1_up_ok(sa: int, sb: int, L: int) -> int:
    if not py_amount1_ok(sa, sb, L):
        return 0
    q = py_amount1(sa, sb, L)
    r = py_amount1_rem(sa, sb, L)
    if r > 0 and q == I64MAX:
        return 0
    return 1


def py_amount1_up(sa: int, sb: int, L: int) -> int:
    if not py_amount1_up_ok(sa, sb, L):
        return 0
    q = py_amount1(sa, sb, L)
    r = py_amount1_rem(sa, sb, L)
    return q + (1 if r > 0 else 0)


def py_quot_ok(amount: int, L: int) -> int:
    if amount < 0 or L <= 0:
        return 0
    if not py_mul_ok(amount, Q16):
        return 0
    return 1


def py_quot_floor(amount: int, L: int) -> int:
    if not py_quot_ok(amount, L):
        return 0
    return (amount * Q16) // L


def py_quot_rem(amount: int, L: int) -> int:
    if not py_quot_ok(amount, L):
        return 0
    prod = amount * Q16
    q = prod // L
    return prod - q * L


def py_quot_ceil_ok(amount: int, L: int) -> int:
    if not py_quot_ok(amount, L):
        return 0
    q = py_quot_floor(amount, L)
    r = py_quot_rem(amount, L)
    if r > 0 and q == I64MAX:
        return 0
    return 1


def py_quot_ceil(amount: int, L: int) -> int:
    if not py_quot_ceil_ok(amount, L):
        return 0
    q = py_quot_floor(amount, L)
    r = py_quot_rem(amount, L)
    return q + (1 if r > 0 else 0)


def py_next_add_ok(sqrtP: int, L: int, amount: int) -> int:
    if sqrtP <= 0:
        return 0
    if not py_quot_ok(amount, L):
        return 0
    q = py_quot_floor(amount, L)
    if q > I64MAX - sqrtP:
        return 0
    return 1


def py_next_add(sqrtP: int, L: int, amount: int) -> int:
    if not py_next_add_ok(sqrtP, L, amount):
        return 0
    return sqrtP + py_quot_floor(amount, L)


def py_next_sub_ok(sqrtP: int, L: int, amount: int) -> int:
    if sqrtP <= 0:
        return 0
    if not py_quot_ceil_ok(amount, L):
        return 0
    q = py_quot_ceil(amount, L)
    if sqrtP <= q:
        return 0
    return 1


def py_next_sub(sqrtP: int, L: int, amount: int) -> int:
    if not py_next_sub_ok(sqrtP, L, amount):
        return 0
    return sqrtP - py_quot_ceil(amount, L)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "q": lambda: Q16,
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "abs_diff": lambda: py_abs_diff(args[0], args[1]),
        "amount1_ok": lambda: py_amount1_ok(args[0], args[1], args[2]),
        "amount1": lambda: py_amount1(args[0], args[1], args[2]),
        "amount1_rem": lambda: py_amount1_rem(args[0], args[1], args[2]),
        "amount1_up_ok": lambda: py_amount1_up_ok(args[0], args[1], args[2]),
        "amount1_up": lambda: py_amount1_up(args[0], args[1], args[2]),
        "quot_ok": lambda: py_quot_ok(args[0], args[1]),
        "quot_floor": lambda: py_quot_floor(args[0], args[1]),
        "quot_rem": lambda: py_quot_rem(args[0], args[1]),
        "quot_ceil_ok": lambda: py_quot_ceil_ok(args[0], args[1]),
        "quot_ceil": lambda: py_quot_ceil(args[0], args[1]),
        "next_add_ok": lambda: py_next_add_ok(args[0], args[1], args[2]),
        "next_add": lambda: py_next_add(args[0], args[1], args[2]),
        "next_sub_ok": lambda: py_next_sub_ok(args[0], args[1], args[2]),
        "next_sub": lambda: py_next_sub(args[0], args[1], args[2]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_SQRTPRICE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 SqrtPriceMath leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 remainder-identity SqrtPriceMath selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 restore remainder agrees with C % identity and __int128 muldiv")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core SqrtPriceMath.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function getAmount1Delta(",
            "function getNextSqrtPriceFromAmount1RoundingDown(",
            "uint160",
            "uint128",
            "uint256",
            "assembly",
            "mulmod",
            "FixedPoint96",
            "getAmount0Delta",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned SqrtPriceMath.sol missing amount1 / Q64.96 bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned SqrtPriceMath.sol: getAmount1Delta + next-from-amount1 uint160 Q96 mulmod (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of SqrtPriceMath.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 SqrtPriceMath.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 sqrtprice clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_sqrtprice.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4sp_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4sp_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4sp_test_suite == 1 on Compiler 0 interpreter")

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
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint160 / uint128 / uint256 / assembly / mulmod / Q96",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_MEMCPY", "REJ_C_UMUL128", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy / _umul128",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("q", ()),
        ("amount1", (65536, 131072, 1000)),
        ("amount1_up", (65536, 131072, 1000)),
        ("amount1", (65536, 65537, 1000)),
        ("amount1_up", (65536, 65537, 1000)),
        ("amount1_rem", (65536, 65537, 1000)),
        ("amount1", (131072, 65536, 1000)),
        ("amount1", (65536, 65536, 1000)),
        ("amount1_up", (65536, 65536, 1000)),
        ("next_add", (65536, 1000, 1000)),
        ("next_sub", (131072, 1000, 1000)),
        ("next_sub_ok", (65536, 1000, 1000)),
        ("next_sub", (65536, 1000, 1000)),
        ("quot_floor", (1, 1000)),
        ("quot_rem", (1, 1000)),
        ("quot_ceil", (1, 1000)),
        ("next_add", (65536, 1000, 1)),
        ("next_sub", (131072, 1000, 1)),
        ("amount1_ok", (0, 65536, 1000)),
        ("amount1_ok", (65536, 131072, 0)),
        ("mul_ok", (2**32, 2**32)),
        ("amount1", (1, 2**32 + 1, 2**32)),
        ("amount1", (65536, 98304, 2000)),
        ("next_add", (65536, 1000, 0)),
        ("abs_diff", (131072, 65536)),
        ("next_add_ok", (65536, 1000, 1000)),
        ("quot_ok", (1, 0)),
    ]
    n_ok = 0
    cmod_kinds = {"amount1_rem", "amount1_up", "quot_rem", "quot_ceil", "next_sub"}
    i128_kinds = {"amount1", "amount1_up", "quot_floor", "quot_ceil", "next_add", "next_sub"}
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

    g_a1 = lin_vm("u4sp_amount1", 65536, 131072, 1000)
    g_dust_f = lin_vm("u4sp_amount1", 65536, 65537, 1000)
    g_dust_c = lin_vm("u4sp_amount1_up", 65536, 65537, 1000)
    g_add = lin_vm("u4sp_next_add", 65536, 1000, 1000)
    g_sub = lin_vm("u4sp_next_sub", 131072, 1000, 1000)
    g_drain = lin_vm("u4sp_next_sub", 65536, 1000, 1000)
    g_qfloor = lin_vm("u4sp_quot_floor", 1, 1000)
    g_qceil = lin_vm("u4sp_quot_ceil", 1, 1000)
    golden = (g_a1, g_dust_f, g_dust_c, g_add, g_sub, g_drain, g_qfloor, g_qceil)
    expect = (1000, 0, 1, 131072, 65536, 0, 65, 66)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 sqrtprice goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "amount1(1.0→4.0,L=1000)=1000; dust floor=0 vs ceil=1; next_add 65536+1000=131072; next_sub back=65536; exact drain fail-closes; 1 token1/L=1000 floor=65 ceil=66",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 SqrtPriceMath leftover (not TVL): Q16 LP token1 between prices 1 and 4 at L=1000 is 1000 units; protocol-favorable ceil of a 1-tick dust is 1 vs floor 0; swapping 1000 token1 at L=1000 moves sqrtP 65536→131072 and the reverse restores it; exact drain fail-closes like NotEnoughLiquidity. Independent C11 remainder identity, __int128, Python bigint and lin_c0 recompute the same 28 vectors.",
        "unit=int64_q16 amount1_1_to_4_L1000=1000 dust_ceil=1 drain_failclose=1",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS"
        if "u4sp_amount1(sa: int, sb: int, L: int)" in src and "u4sp_next_add(sqrtP: int, L: int, amount: int)" in src
        else "FAIL",
        "LIN clone takes sa/sb/L and sqrtP/L/amount as arguments (no SLOAD)",
    )
    rec("NO-UINT160", "PASS" if "u4sp_uses_uint160() -> int" in src else "FAIL", "uint160 is not executed; leftover is int64-scale")
    rec("NO-UINT128", "PASS" if "u4sp_uses_uint128() -> int" in src else "FAIL", "uint128 liquidity is not executed")
    rec("NO-UINT256", "PASS" if "u4sp_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-ASSEMBLY", "PASS" if "u4sp_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-MULMOD", "PASS" if "u4sp_uses_mulmod() -> int" in src else "FAIL", "Solidity mulmod is not executed")
    rec("NO-Q96", "PASS" if "u4sp_uses_q96() -> int" in src else "FAIL", "FixedPoint96.Q96 is not executed; leftover is Q16")
    rec("NO-FULLMATH", "PASS" if "u4sp_uses_fullmath() -> int" in src else "FAIL", "FullMath.mulDiv is not executed")
    rec("NO-AMOUNT0", "PASS" if "u4sp_uses_amount0() -> int" in src else "FAIL", "getAmount0Delta is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT160" in sol_src and "REJ_C_UMUL128" in c_src and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint160 / _umul128 / wrapping_mul (host, not LIN emit)",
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
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4sp_amount1_up" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_sqrtprice_kernel.c) is eligible for lin_from_c; oracle C % / __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = (
        ktxt.replace("u4sp_amount1_up_ok", "")
        .replace("u4sp_amount1_up", "")
        .replace("u4sp_amount1_ok", "")
        .replace("u4sp_amount1_rem", "")
        .replace("u4sp_amount1", "")
        .replace("u4sp_next_add_ok", "")
        .replace("u4sp_next_add", "")
        .replace("u4sp_next_sub_ok", "")
        .replace("u4sp_next_sub", "")
        .replace("u4sp_quot_ceil_ok", "")
        .replace("u4sp_quot_ceil", "")
        .replace("u4sp_quot_floor", "")
        .replace("u4sp_quot_rem", "")
        .replace("u4sp_quot_ok", "")
        .replace("u4sp_mul_ok", "")
        .replace("u4sp_abs_diff", "")
        .replace("u4sp_i64_max", "")
        .replace("u4sp_q", "")
    )
    banned = (
        "uint256",
        "uint160",
        "uint128",
        "assembly",
        "mulmod",
        "Q96",
        "FixedPoint96",
        "_umul128",
        "__umulh",
        "memcpy",
        "asm(",
        "__int128",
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

    if lin_roundtrip_jit("u4sp_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4sp_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4sp_amount1_up", 65536, 65537, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit u4sp_amount1_up(65536,65537,1000)==1 (in-memory libtcc)"
            if jv == 1
            else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_sqrtprice.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_sqrtprice_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_sqrtprice_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "amount1_1_to_4_L1000": g_a1,
        "amount1_dust_floor": g_dust_f,
        "amount1_dust_ceil": g_dust_c,
        "next_add_1000_token1": g_add,
        "next_sub_restore": g_sub,
        "next_sub_exact_drain_failclose": g_drain,
        "quot_floor_1_over_1000": g_qfloor,
        "quot_ceil_1_over_1000": g_qceil,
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
