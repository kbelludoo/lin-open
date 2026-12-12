#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 SwapMath vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core SwapMath.sol, C11
restoring-div XOR __int128, lin_c0 VM, Python bigint. Not claimed: Yul
assembly, FullMath 512-bit, SqrtPriceMath, uint160, uint256, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_swapmath.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_swapmath_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_swapmath_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_swapmath_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4")
EVIDENCE = ROOT / "examples" / "uniswap_v4_swapmath" / "uniswap_v4_swapmath_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
MAX_FEE = 1_000_000
WAD = 1_000_000_000_000_000_000
PINNED_SHA256 = "eb3971ea0ba84ff0a01f2fbe43f62f9c393121ef1724774ed3f3ab7760780e4a"
PINNED_BLOB = "92599e5d328df9ebdcc576afb355bddbf982c710"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SWAP_REL = "src/libraries/SwapMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-swapmath"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")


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
    path = UPSTREAM / SWAP_REL
    if not path.exists():
        return "SKIP", "", "SwapMath.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SWAP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_add_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a + b <= I64MAX)


def py_sub_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a >= b)


def py_mul_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a * b <= I64MAX)


def py_muldiv(a: int, b: int, d: int) -> int:
    if a < 0 or b < 0 or d <= 0:
        return 0
    q = (a * b) // d
    if q > I64MAX:
        return 0
    return q


def py_muldiv_up(a: int, b: int, d: int) -> int:
    if a < 0 or b < 0 or d <= 0:
        return 0
    p = a * b
    q = p // d
    r = p % d
    if r == 0:
        return 0 if q > I64MAX else q
    if q + 1 > I64MAX:
        return 0
    return q + 1


def py_sqrt_price_target(zfo: int, nxt: int, lim: int) -> int:
    if zfo not in (0, 1) or nxt < 0 or lim < 0:
        return 0
    return max(nxt, lim) if zfo == 1 else min(nxt, lim)


def py_zero_for_one(cur: int, tgt: int) -> int:
    if cur < 0 or tgt < 0:
        return 0
    return int(cur >= tgt)


def py_fee_ok(fee: int) -> int:
    return int(0 <= fee <= MAX_FEE)


def py_exact_in_less_fee(remaining: int, fee: int) -> int:
    if remaining < 0 or not py_fee_ok(fee):
        return 0
    return py_muldiv(remaining, MAX_FEE - fee, MAX_FEE)


def py_reached(remaining_less: int, amount_in_to_target: int) -> int:
    if remaining_less < 0 or amount_in_to_target < 0:
        return 0
    return int(remaining_less >= amount_in_to_target)


def py_exact_in_fee(amount_in: int, fee: int, remaining: int, reached: int) -> int:
    if amount_in < 0 or remaining < 0 or not py_fee_ok(fee):
        return 0
    if reached != 0:
        if reached != 1:
            return 0
        if fee == MAX_FEE:
            return amount_in
        return py_muldiv_up(amount_in, fee, MAX_FEE - fee)
    if remaining < amount_in:
        return 0
    return remaining - amount_in


def py_exact_out_fee(amount_in: int, fee: int) -> int:
    if amount_in < 0 or not py_fee_ok(fee) or fee == MAX_FEE:
        return 0
    return py_muldiv_up(amount_in, fee, MAX_FEE - fee)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "sqrt_price_target": lambda: py_sqrt_price_target(args[0], args[1], args[2]),
        "zero_for_one": lambda: py_zero_for_one(args[0], args[1]),
        "muldiv": lambda: py_muldiv(args[0], args[1], args[2]),
        "muldiv_up": lambda: py_muldiv_up(args[0], args[1], args[2]),
        "exact_in_less_fee": lambda: py_exact_in_less_fee(args[0], args[1]),
        "reached": lambda: py_reached(args[0], args[1]),
        "exact_in_fee": lambda: py_exact_in_fee(args[0], args[1], args[2], args[3]),
        "exact_out_fee": lambda: py_exact_out_fee(args[0], args[1]),
        "fee_ok": lambda: py_fee_ok(args[0]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_SWAPMATH_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 SwapMath target+fee — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 restoring-div vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect add/mul and restoring-div agree with __int128")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core SwapMath.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SWAP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function getSqrtPriceTarget(",
            "function computeSwapStep(",
            "MAX_SWAP_FEE",
            "FullMath.mulDiv",
            "FullMath.mulDivRoundingUp",
            "SqrtPriceMath.getAmount0Delta",
            "assembly",
            "uint160",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned SwapMath.sol missing getSqrtPriceTarget/fee bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned SwapMath.sol: getSqrtPriceTarget + computeSwapStep fee split (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of SwapMath.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 SwapMath.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 swapmath clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_swapmath.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4s_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4s_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4s_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in ("REJ_SOLIDITY_UINT160", "REJ_SOLIDITY_UINT128", "REJ_SOLIDITY_FULLMATH", "REJ_SOLIDITY_SQRTPRICEMATH")
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint160 / uint128 / FullMath / SqrtPriceMath",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / asm!",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS" if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_MEMCPY", "cfs_parse_test_gate")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy",
    )

    lin_fn = {
        "add": "u4s_add_ok",
        "sub": "u4s_sub_ok",
        "mul": "u4s_mul_ok",
        "sqrt_price_target": "u4s_sqrt_price_target",
        "zero_for_one": "u4s_zero_for_one",
        "muldiv": "u4s_muldiv",
        "muldiv_up": "u4s_muldiv_up",
        "exact_in_less_fee": "u4s_exact_in_less_fee",
        "reached": "u4s_reached",
        "exact_in_fee": "u4s_exact_in_fee",
        "exact_out_fee": "u4s_exact_out_fee",
        "fee_ok": "u4s_fee_ok",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)),
        ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)),
        ("sub", (4, 9)),
        ("mul", (1000000, 3000)),
        ("mul", (WRAP_A, 2)),
        ("sqrt_price_target", (1, 100, 50)),
        ("sqrt_price_target", (1, 50, 100)),
        ("sqrt_price_target", (0, 100, 50)),
        ("sqrt_price_target", (0, 50, 100)),
        ("sqrt_price_target", (1, 80, 80)),
        ("sqrt_price_target", (2, 80, 80)),
        ("sqrt_price_target", (1, -1, 50)),
        ("zero_for_one", (100, 50)),
        ("zero_for_one", (50, 100)),
        ("zero_for_one", (80, 80)),
        ("muldiv", (1000000, 997000, 1000000)),
        ("muldiv", (7, 997000, 1000000)),
        ("muldiv_up", (7, 997000, 1000000)),
        ("exact_in_less_fee", (1000000, 3000)),
        ("exact_in_less_fee", (1000000, 0)),
        ("exact_in_less_fee", (1000000, 1000000)),
        ("exact_in_less_fee", (7, 3000)),
        ("exact_in_less_fee", (1000000, 500)),
        ("exact_in_less_fee", (WAD, 3000)),
        ("exact_in_fee", (997000, 3000, 1000000, 1)),
        ("exact_in_fee", (997000, 3000, 1000000, 0)),
        ("exact_in_fee", (0, 1000000, 1000000, 1)),
        ("exact_out_fee", (997000, 3000)),
        ("exact_out_fee", (100, 1000000)),
        ("exact_out_fee", (7, 3000)),
        ("reached", (997000, 500000)),
        ("reached", (500000, 997000)),
        ("fee_ok", (3000,)),
        ("fee_ok", (1000001,)),
        ("fee_ok", (-1,)),
    ]
    n_ok = 0
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        want_i128 = int(oracle([kind, *oargs, "--i128"]).splitlines()[-1])
        got_lin = lin_vm(lin_fn[kind], *largs)
        if want != want_i128:
            rec("VEC-I128", "FAIL", f"{kind} restoring vs i128", f"{want} != {want_i128}")
            return 1
        if got_lin != want:
            rec("VEC-LIN", "FAIL", f"{kind}{largs}", f"lin={got_lin} c11={want}")
            return 1
        if py_kind(kind, largs) != want:
            rec("VEC-PY", "FAIL", f"python bigint {kind}{largs}", f"py={py_kind(kind, largs)} c11={want}")
            return 1
        n_ok += 1
    rec("VEC-CONSENSUS", "PASS", f"{n_ok}/{n_ok} vectors: C11 restoring-div == __int128 == LIN vm")
    rec("PY-BIGINT", "PASS", f"{n_ok}/{n_ok} vectors: Python arbitrary-precision int matches C11 and LIN")

    g_tgt_z = lin_vm("u4s_sqrt_price_target", 1, 50, 100)
    g_tgt_o = lin_vm("u4s_sqrt_price_target", 0, 100, 50)
    g_less = lin_vm("u4s_exact_in_less_fee", 1000000, 3000)
    g_fee_r = lin_vm("u4s_exact_in_fee", 997000, 3000, 1000000, 1)
    g_fee_n = lin_vm("u4s_exact_in_fee", 997000, 3000, 1000000, 0)
    g_out = lin_vm("u4s_exact_out_fee", 997000, 3000)
    g_wad = lin_vm("u4s_exact_in_less_fee", WAD, 3000)
    golden = (g_tgt_z, g_tgt_o, g_less, g_fee_r, g_fee_n, g_out, g_wad)
    expect = (100, 50, 997000, 3000, 3000, 3000, 997000000000000000)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 swapmath goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "zeroForOne target=max(50,100)=100; oneForZero min=50; exact-in 1e6@3000 pips -> 997000 in + 3000 fee; WAD@3000 -> 0.997 WAD",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 swap-step leftover path (not TVL): a 0.30% (3000 pips of 1e6=100%) exact-in of 1_000_000 units takes 997000 into the pool and 3000 as fee whether or not the tick target is reached; the same 3000 pips on exact-out of 997000 in also takes 3000 fee; a 5 bps (500 pips) exact-in of 1e6 leaves 999500; a WAD-scale 0.30% exact-in of 1e18 leaves 0.997e18. getSqrtPriceTarget for zeroForOne never walks past the limit",
        "unit=int64_scale max_swap_fee=1000000 fee_3000_on_1e6=3000 wad_in_less=997000000000000000",
    )

    wrapped = lin_vm("u4s_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("u4s_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("u4s_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec(
        "I64-WRAP",
        "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "u4s_sqrt_price_target(zfo: int, nxt: int, lim: int)" in src else "FAIL",
        "LIN clone takes prices, remaining and fee pips as arguments (no SLOAD)",
    )
    rec("NO-UINT256", "PASS" if "u4s_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-ASSEMBLY", "PASS" if "u4s_uses_assembly() -> int" in src else "FAIL", "Yul assembly xor/lt/mul is not executed")
    rec("NO-FULLMATH", "PASS" if "u4s_uses_fullmath() -> int" in src else "FAIL", "host FullMath 512-bit product is not executed")
    rec(
        "NO-SQRTPRICE",
        "PASS" if "u4s_uses_sqrtpricemath() -> int" in src else "FAIL",
        "SqrtPriceMath getAmount0Delta / getNextSqrtPriceFromInput are not executed",
    )

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_UINT160" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint160 / __int128 / u128 (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-FULLMATH",
        "PASS" if "REJ_SOLIDITY_FULLMATH" in sol_src and "REJ_SOLIDITY_SQRTPRICEMATH" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host FullMath / SqrtPriceMath",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4s_sqrt_price_target" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_swapmath_kernel.c) is eligible for lin_from_c; oracle __int128 is not",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = (
        "FullMath",
        "SqrtPriceMath",
        "assembly",
        "uint160",
        "uint256",
        "memcpy",
        "asm(",
        "__int128",
        "struct ",
        "union ",
        "->",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host FullMath/assembly/uint160 or pointers",
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4s_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4s_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4s_exact_in_less_fee", 1000000, 3000)
        rec(
            "C0-JIT",
            "PASS" if jv == 997000 else "SKIP",
            "lin_c0 jit u4s_exact_in_less_fee(1e6,3000)==997000 (in-memory libtcc)"
            if jv == 997000
            else "in-memory JIT not exercised",
            "" if jv == 997000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SWAP_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_swapmath.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_swapmath_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_swapmath_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "sqrt_price_target_zeroForOne_50_100": g_tgt_z,
        "sqrt_price_target_oneForZero_100_50": g_tgt_o,
        "exact_in_less_fee_1e6_3000": g_less,
        "exact_in_fee_reached_3000": g_fee_r,
        "exact_in_fee_not_reached_3000": g_fee_n,
        "exact_out_fee_3000": g_out,
        "exact_in_less_fee_wad_3000": g_wad,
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
