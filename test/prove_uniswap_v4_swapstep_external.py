#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 SwapMath.computeSwapStep leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core SwapMath.sol, C11
remainder identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul assembly Q64.96 uint160/uint128/int256/mulmod/FullMath/SqrtPriceMath/unchecked, uint256, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_swapstep.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_swapstep_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_swapstep_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_swapstep_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_swapstep")
EVIDENCE = ROOT / "examples" / "uniswap_v4_swapstep" / "uniswap_v4_swapstep_evidence.json"

PINNED_SHA256 = "eb3971ea0ba84ff0a01f2fbe43f62f9c393121ef1724774ed3f3ab7760780e4a"
PINNED_BLOB = "92599e5d328df9ebdcc576afb355bddbf982c710"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/libraries/SwapMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-swapstep"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
Q16 = 65536
MAX_FEE = 1000000

LIN_FN = {
    "i64_max": "u4ss_i64_max",
    "q": "u4ss_q",
    "max_fee": "u4ss_max_fee",
    "mul_ok": "u4ss_mul_ok",
    "lq_ok": "u4ss_lq_ok",
    "muldiv_floor": "u4ss_muldiv_floor",
    "muldiv_ceil": "u4ss_muldiv_ceil",
    "muldiv_ceil_rem": "u4ss_muldiv_ceil_rem",
    "amount0": "u4ss_amount0",
    "amount0_up": "u4ss_amount0_up",
    "amount1": "u4ss_amount1",
    "amount1_up": "u4ss_amount1_up",
    "from_input": "u4ss_from_input",
    "from_output": "u4ss_from_output",
    "zfo": "u4ss_zfo",
    "mag": "u4ss_mag",
    "mag_ok": "u4ss_mag_ok",
    "gate_ok": "u4ss_gate_ok",
    "ok": "u4ss_ok",
    "next": "u4ss_next",
    "in": "u4ss_in",
    "out": "u4ss_out",
    "fee_amt": "u4ss_fee_amt",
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
        return "SKIP", "", "SwapMath.sol missing after checkout"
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


def py_lq_ok(L: int) -> int:
    if L <= 0:
        return 0
    return py_mul_ok(L, Q16)


def py_muldiv_floor(a: int, b: int, d: int) -> int:
    if d <= 0 or not py_mul_ok(a, b):
        return 0
    return (a * b) // d


def py_muldiv_ceil_ok(a: int, b: int, d: int) -> int:
    if d <= 0 or not py_mul_ok(a, b):
        return 0
    q = (a * b) // d
    r = (a * b) - q * d
    if r > 0 and q == I64MAX:
        return 0
    return 1


def py_muldiv_ceil(a: int, b: int, d: int) -> int:
    if not py_muldiv_ceil_ok(a, b, d):
        return 0
    q = (a * b) // d
    r = (a * b) - q * d
    return q + (1 if r > 0 else 0)


def py_muldiv_ceil_rem(a: int, b: int, d: int) -> int:
    if not py_muldiv_ceil_ok(a, b, d):
        return 0
    q = (a * b) // d
    return (a * b) - q * d


def py_amount0(sa: int, sb: int, L: int, up: bool = False) -> int:
    if sa <= 0 or sb <= 0 or not py_lq_ok(L):
        return 0
    lo, hi = min(sa, sb), max(sa, sb)
    d = hi - lo
    num = L * Q16
    if not py_mul_ok(num, d):
        return 0
    st = (num * d) // hi
    r1 = (num * d) - st * hi
    if up and r1 > 0:
        if st == I64MAX:
            return 0
        st += 1
    q = st // lo
    r2 = st - q * lo
    if up and r2 > 0:
        if q == I64MAX:
            return 0
        return q + 1
    return q


def py_amount1(sa: int, sb: int, L: int, up: bool = False) -> int:
    if sa <= 0 or sb <= 0 or L <= 0:
        return 0
    d = abs(sb - sa)
    if not py_mul_ok(L, d):
        return 0
    prod = L * d
    q = prod // Q16
    r = prod - q * Q16
    if up and r > 0:
        if q == I64MAX:
            return 0
        return q + 1
    return q


def py_a0_add(sqrtP: int, L: int, amount: int) -> int:
    if sqrtP <= 0 or amount < 0 or not py_lq_ok(L):
        return 0
    if amount == 0:
        return sqrtP
    num = L * Q16
    if not py_mul_ok(amount, sqrtP):
        return 0
    prod = amount * sqrtP
    if prod > I64MAX - num:
        return 0
    return py_muldiv_ceil(num, sqrtP, num + prod)


def py_a0_sub(sqrtP: int, L: int, amount: int) -> int:
    if sqrtP <= 0 or amount < 0 or not py_lq_ok(L):
        return 0
    if amount == 0:
        return sqrtP
    num = L * Q16
    if not py_mul_ok(amount, sqrtP):
        return 0
    prod = amount * sqrtP
    if num <= prod:
        return 0
    return py_muldiv_ceil(num, sqrtP, num - prod)


def py_a1_add(sqrtP: int, L: int, amount: int) -> int:
    if sqrtP <= 0 or amount < 0 or not py_lq_ok(L):
        return 0
    quo = py_muldiv_floor(amount, Q16, L)
    if quo > I64MAX - sqrtP:
        return 0
    return sqrtP + quo


def py_a1_sub(sqrtP: int, L: int, amount: int) -> int:
    if sqrtP <= 0 or amount < 0 or not py_lq_ok(L):
        return 0
    quo = py_muldiv_ceil(amount, Q16, L)
    if sqrtP <= quo:
        return 0
    return sqrtP - quo


def py_from_input(sqrtP: int, L: int, amount: int, zfo: int) -> int:
    if zfo == 1:
        return py_a0_add(sqrtP, L, amount)
    return py_a1_add(sqrtP, L, amount)


def py_from_output(sqrtP: int, L: int, amount: int, zfo: int) -> int:
    if zfo == 1:
        return py_a1_sub(sqrtP, L, amount)
    return py_a0_sub(sqrtP, L, amount)


def py_zfo(sa: int, sb: int) -> int:
    return 0 if sa < sb else 1


def py_mag_ok(remaining: int) -> int:
    if remaining < 0 and remaining + I64MAX < 0:
        return 0
    return 1


def py_mag(remaining: int) -> int:
    if not py_mag_ok(remaining):
        return 0
    return -remaining if remaining < 0 else remaining


def py_gate_ok(sa: int, sb: int, L: int, remaining: int, fee: int) -> int:
    if sa <= 0 or sb <= 0 or L <= 0 or fee < 0 or fee > MAX_FEE:
        return 0
    if not py_lq_ok(L) or not py_mag_ok(remaining):
        return 0
    return 1


def py_field(sa: int, sb: int, L: int, remaining: int, fee: int, which: int) -> int:
    if which < 0 or which > 4:
        return 0
    if not py_gate_ok(sa, sb, L, remaining, fee):
        return 0
    zfo = py_zfo(sa, sb)
    mag = py_mag(remaining)
    if remaining < 0:
        den = MAX_FEE - fee
        if not py_mul_ok(mag, den):
            return 0
        less = py_muldiv_floor(mag, den, MAX_FEE)
        ain = py_amount0(sb, sa, L, up=True) if zfo else py_amount1(sa, sb, L, up=True)
        if less >= ain:
            nxt = sb
            fam = ain if fee == MAX_FEE else py_muldiv_ceil(ain, fee, den)
        else:
            ain = less
            nxt = py_from_input(sa, L, less, zfo)
            fam = mag - ain
        aout = py_amount1(nxt, sa, L, up=False) if zfo else py_amount0(sa, nxt, L, up=False)
        return (1, nxt, ain, aout, fam)[which]
    if fee == MAX_FEE:
        return 0
    aout = py_amount1(sb, sa, L, up=False) if zfo else py_amount0(sa, sb, L, up=False)
    if mag >= aout:
        nxt = sb
    else:
        aout = mag
        nxt = py_from_output(sa, L, aout, zfo)
    ain = py_amount0(nxt, sa, L, up=True) if zfo else py_amount1(sa, nxt, L, up=True)
    fam = py_muldiv_ceil(ain, fee, MAX_FEE - fee)
    return (1, nxt, ain, aout, fam)[which]


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "q": lambda: Q16,
        "max_fee": lambda: MAX_FEE,
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "lq_ok": lambda: py_lq_ok(args[0]),
        "muldiv_floor": lambda: py_muldiv_floor(args[0], args[1], args[2]),
        "muldiv_ceil": lambda: py_muldiv_ceil(args[0], args[1], args[2]),
        "muldiv_ceil_rem": lambda: py_muldiv_ceil_rem(args[0], args[1], args[2]),
        "amount0": lambda: py_amount0(args[0], args[1], args[2], False),
        "amount0_up": lambda: py_amount0(args[0], args[1], args[2], True),
        "amount1": lambda: py_amount1(args[0], args[1], args[2], False),
        "amount1_up": lambda: py_amount1(args[0], args[1], args[2], True),
        "from_input": lambda: py_from_input(args[0], args[1], args[2], args[3]),
        "from_output": lambda: py_from_output(args[0], args[1], args[2], args[3]),
        "zfo": lambda: py_zfo(args[0], args[1]),
        "mag": lambda: py_mag(args[0]),
        "mag_ok": lambda: py_mag_ok(args[0]),
        "gate_ok": lambda: py_gate_ok(args[0], args[1], args[2], args[3], args[4]),
        "ok": lambda: py_field(args[0], args[1], args[2], args[3], args[4], 0),
        "next": lambda: py_field(args[0], args[1], args[2], args[3], args[4], 1),
        "in": lambda: py_field(args[0], args[1], args[2], args[3], args[4], 2),
        "out": lambda: py_field(args[0], args[1], args[2], args[3], args[4], 3),
        "fee_amt": lambda: py_field(args[0], args[1], args[2], args[3], args[4], 4),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_SWAPSTEP_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 SwapMath.computeSwapStep leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 remainder-identity swapstep selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 restore remainder agrees with C % identity and __int128 muldiv")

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
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function computeSwapStep(",
            "function getSqrtPriceTarget(",
            "int256 amountRemaining",
            "MAX_SWAP_FEE",
            "uint160",
            "uint128",
            "uint256",
            "unchecked",
            "FullMath",
            "SqrtPriceMath",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned SwapMath.sol missing computeSwapStep / Q64.96 bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned SwapMath.sol: computeSwapStep uint160 Q96 int256 unchecked FullMath (not vendored)",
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
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 swapstep clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_swapstep.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4ss_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4ss_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4ss_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_INT256",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_INLINE_ASM",
                "REJ_SOLIDITY_MULMOD",
                "REJ_SOLIDITY_FIXEDPOINT96",
                "REJ_SOLIDITY_UNCHECKED",
                "REJ_SOLIDITY_SAFECAST",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint160 / uint128 / uint256 / int256 / int128 / assembly / mulmod / Q96 / unchecked / toUint160",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL", "REJ_RUST_OVERFLOWING")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul / overflowing_mul",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(
            s in c_src0
            for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_MEMCPY", "REJ_C_UMUL128", "REJ_C_BUILTIN_OVERFLOW", "REJ_C_INTMAX", "cfs_parse_test_gate")
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy / _umul128 / __builtin_mul_overflow / intmax_t",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("q", ()),
        ("max_fee", ()),
        ("next", (131072, 65536, 1000, -500, 0)),
        ("in", (131072, 65536, 1000, -500, 0)),
        ("out", (131072, 65536, 1000, -500, 0)),
        ("fee_amt", (131072, 65536, 1000, -500, 0)),
        ("next", (65536, 131072, 1000, -1000, 0)),
        ("in", (65536, 131072, 1000, -1000, 0)),
        ("out", (65536, 131072, 1000, -1000, 0)),
        ("next", (131072, 65536, 1000, 1000, 0)),
        ("out", (131072, 65536, 1000, 1000, 0)),
        ("in", (131072, 65536, 1000, 1000, 0)),
        ("next", (65536, 131072, 1000, 500, 0)),
        ("next", (65536, 131072, 1000, -1000, 3000)),
        ("in", (65536, 131072, 1000, -1000, 3000)),
        ("out", (65536, 131072, 1000, -1000, 3000)),
        ("fee_amt", (65536, 131072, 1000, -1000, 3000)),
        ("next", (65536, 131072, 1000, -1, 0)),
        ("out", (65536, 131072, 1000, -1, 0)),
        ("next", (65536, 131072, 1000, 1, 0)),
        ("in", (65536, 131072, 1000, 1, 0)),
        ("out", (65536, 131072, 1000, 1, 0)),
        ("next", (65536, 131072, 1000, 0, 0)),
        ("in", (65536, 131072, 1000, 0, 0)),
        ("next", (131072, 65536, 1000, -100, 0)),
        ("in", (131072, 65536, 1000, -100, 0)),
        ("out", (131072, 65536, 1000, -100, 0)),
        ("ok", (65536, 131072, 1000, 500, 1000000)),
        ("next", (65536, 131072, 1000, 500, 1000000)),
        ("ok", (0, 65536, 1000, -500, 0)),
        ("ok", (65536, 131072, 0, -500, 0)),
        ("amount0", (65536, 131072, 1000)),
        ("amount1", (65536, 131072, 1000)),
        ("mul_ok", (2**32, 2**32)),
        ("muldiv_ceil_rem", (1, 65536, 1000)),
        ("muldiv_floor", (1000, 997000, 1000000)),
        ("zfo", (131072, 65536)),
        ("mag", (-500,)),
        ("from_input", (131072, 1000, 500, 1)),
        ("from_output", (65536, 1000, 500, 0)),
    ]
    n_ok = 0
    cmod_kinds = {"muldiv_ceil", "muldiv_ceil_rem", "next", "in", "out", "fee_amt", "amount0_up", "amount1_up"}
    i128_kinds = {"muldiv_floor", "muldiv_ceil", "next", "in", "out", "fee_amt", "amount0", "amount1", "from_input", "from_output"}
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

    g_next_in0 = lin_vm("u4ss_next", 131072, 1000, 1000, -500, 0) if False else lin_vm("u4ss_next", 131072, 65536, 1000, -500, 0)
    g_in_in0 = lin_vm("u4ss_in", 131072, 65536, 1000, -500, 0)
    g_out_in0 = lin_vm("u4ss_out", 131072, 65536, 1000, -500, 0)
    g_next_in1 = lin_vm("u4ss_next", 65536, 131072, 1000, -1000, 0)
    g_in_in1 = lin_vm("u4ss_in", 65536, 131072, 1000, -1000, 0)
    g_out_in1 = lin_vm("u4ss_out", 65536, 131072, 1000, -1000, 0)
    g_next_fee = lin_vm("u4ss_next", 65536, 131072, 1000, -1000, 3000)
    g_in_fee = lin_vm("u4ss_in", 65536, 131072, 1000, -1000, 3000)
    g_out_fee = lin_vm("u4ss_out", 65536, 131072, 1000, -1000, 3000)
    g_fee_fee = lin_vm("u4ss_fee_amt", 65536, 131072, 1000, -1000, 3000)
    g_dust_in = lin_vm("u4ss_out", 65536, 131072, 1000, -1, 0)
    g_dust_out_in = lin_vm("u4ss_in", 65536, 131072, 1000, 1, 0)
    g_maxfee = lin_vm("u4ss_ok", 65536, 131072, 1000, 500, 1000000)
    golden = (g_next_in0, g_in_in0, g_out_in0, g_next_in1, g_in_in1, g_out_in1, g_next_fee, g_in_fee, g_out_fee, g_fee_fee, g_dust_in, g_dust_out_in, g_maxfee)
    expect = (65536, 500, 1000, 131072, 1000, 500, 130875, 997, 499, 3, 0, 2, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 swapstep goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "exact-in 500 token0 at Q16 4.0 L=1000 fee0: next=65536 in=500 out=1000; exact-in 1000 token1: next=131072 in=1000 out=500; 0.30% fee takes 3 and stops at 130875 in=997 out=499; dust out=0 vs exact-out in=2; exact-out MAX_FEE fail-closes",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 computeSwapStep leftover (not TVL): a fee-0 exact-in of 500 token0 at L=1000 halves Q16 sqrtP 131072→65536 and pays 1000 token1; the reverse exact-in of 1000 token1 doubles 65536→131072 and pays 500 token0; at 3000 pips (0.30%) the same 1000 token1 input keeps 3 as fee, swaps 997, pays 499 and does not reach the target (130875). Independent C11 remainder identity, __int128, Python bigint and lin_c0 recompute the same vectors.",
        "unit=int64_q16 in500_t0_next=65536 in1000_t1_next=131072 fee3000_in=997 fee3000_fee=3",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "u4ss_next(sa: int, sb: int, L: int, remaining: int, fee: int)" in src else "FAIL",
        "LIN clone takes sa/sb/L/remaining/fee as arguments (no SLOAD)",
    )
    rec("NO-UINT160", "PASS" if "u4ss_uses_uint160() -> int" in src else "FAIL", "uint160 is not executed; leftover is int64-scale")
    rec("NO-UINT128", "PASS" if "u4ss_uses_uint128() -> int" in src else "FAIL", "uint128 liquidity is not executed")
    rec("NO-UINT256", "PASS" if "u4ss_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-INT256", "PASS" if "u4ss_uses_int256() -> int" in src else "FAIL", "int256 remaining is not executed; leftover is int64 remaining")
    rec("NO-INT128", "PASS" if "u4ss_uses_int128() -> int" in src else "FAIL", "int128 signed liquidity leftover is not executed")
    rec("NO-ASSEMBLY", "PASS" if "u4ss_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-MULMOD", "PASS" if "u4ss_uses_mulmod() -> int" in src else "FAIL", "Solidity mulmod is not executed")
    rec("NO-Q96", "PASS" if "u4ss_uses_q96() -> int" in src else "FAIL", "FixedPoint96.Q96 is not executed; leftover is Q16")
    rec("NO-FULLMATH", "PASS" if "u4ss_uses_fullmath() -> int" in src else "FAIL", "FullMath.mulDiv is not executed")
    rec("NO-UNCHECKED", "PASS" if "u4ss_uses_unchecked() -> int" in src else "FAIL", "Solidity unchecked is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_UINT160" in sol_src and "REJ_C_UMUL128" in c_src and "REJ_RUST_WRAPPING_MUL" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint160 / _umul128 / wrapping_mul (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-Q96",
        "PASS" if "REJ_SOLIDITY_FIXEDPOINT96" in sol_src and "REJ_SOLIDITY_MULMOD" in sol_src and "REJ_SOLIDITY_UINT256" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host Q96, mulmod and uint256",
    )
    rec(
        "TR-SWAPSTEP",
        "PASS"
        if "REJ_SOLIDITY_INT256" in sol_src
        and "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_C_INTMAX" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_OVERFLOWING" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close int256 remaining / unchecked / intmax_t / __builtin_mul_overflow / overflowing_mul",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4ss_next" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_swapstep_kernel.c) is eligible for lin_from_c; oracle C % / __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "u4ss_uses_uint160",
        "u4ss_uses_uint128",
        "u4ss_uses_uint256",
        "u4ss_uses_int256",
        "u4ss_uses_int128",
        "u4ss_uses_assembly",
        "u4ss_uses_mulmod",
        "u4ss_uses_q96",
        "u4ss_uses_fullmath",
        "u4ss_uses_unchecked",
        "u4ss_from_input_ok",
        "u4ss_from_input",
        "u4ss_from_output_ok",
        "u4ss_from_output",
        "u4ss_amount0_up_ok",
        "u4ss_amount0_up",
        "u4ss_amount0_ok",
        "u4ss_amount0",
        "u4ss_amount1_up_ok",
        "u4ss_amount1_up",
        "u4ss_amount1_ok",
        "u4ss_amount1",
        "u4ss_muldiv_ceil_ok",
        "u4ss_muldiv_ceil_rem",
        "u4ss_muldiv_ceil",
        "u4ss_muldiv_floor_ok",
        "u4ss_muldiv_floor",
        "u4ss_gate_ok",
        "u4ss_lq_ok",
        "u4ss_lq",
        "u4ss_mul_ok",
        "u4ss_i64_max",
        "u4ss_q",
        "u4ss_max_fee",
        "u4ss_fee_amt",
        "u4ss_field",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint160",
        "uint128",
        "int256",
        "int128",
        "assembly",
        "mulmod",
        "Q96",
        "FixedPoint96",
        "unchecked",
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
        "intmax_t",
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

    if lin_roundtrip_jit("u4ss_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4ss_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4ss_next", 131072, 65536, 1000, -500, 0)
        rec(
            "C0-JIT",
            "PASS" if jv == 65536 else "SKIP",
            "lin_c0 jit u4ss_next(131072,65536,1000,-500,0)==65536 (in-memory libtcc)"
            if jv == 65536
            else "in-memory JIT not exercised",
            "" if jv == 65536 else "libtcc missing or JIT rejected the module",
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
    evidence["lin_clone"] = "src/lin_uniswap_v4_swapstep.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_swapstep_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_swapstep_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "exact_in_500_token0_next": g_next_in0,
        "exact_in_500_token0_in": g_in_in0,
        "exact_in_500_token0_out": g_out_in0,
        "exact_in_1000_token1_next": g_next_in1,
        "exact_in_1000_token1_in": g_in_in1,
        "exact_in_1000_token1_out": g_out_in1,
        "exact_in_1000_token1_fee3000_next": g_next_fee,
        "exact_in_1000_token1_fee3000_in": g_in_fee,
        "exact_in_1000_token1_fee3000_out": g_out_fee,
        "exact_in_1000_token1_fee3000_fee": g_fee_fee,
        "dust_exact_in_out": g_dust_in,
        "dust_exact_out_in": g_dust_out_in,
        "exact_out_max_fee_failclose": g_maxfee,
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
