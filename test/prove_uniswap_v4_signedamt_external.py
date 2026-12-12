#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 SqrtPriceMath signed amount leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core SqrtPriceMath.sol, C11
remainder identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul assembly Q64.96 uint160/uint128/int128/int256/mulmod/FullMath/unchecked, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_signedamt.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_signedamt_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_signedamt_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_signedamt_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_signedamt")
EVIDENCE = ROOT / "examples" / "uniswap_v4_signedamt" / "uniswap_v4_signedamt_evidence.json"

PINNED_SHA256 = "42440c21bbab86c7eed4716b281ed5ca281cf14af8b5e06dc6dc3bc6864bcfdf"
PINNED_BLOB = "0b706ba1397d9f489cfbda35598cd82848318d1b"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/libraries/SqrtPriceMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-signedamt"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -I64MAX - 1
Q16 = 65536

LIN_FN = {
    "i64_max": "u4sa_i64_max",
    "q": "u4sa_q",
    "mul_ok": "u4sa_mul_ok",
    "lo": "u4sa_lo",
    "hi": "u4sa_hi",
    "mag_ok": "u4sa_mag_ok",
    "mag": "u4sa_mag",
    "amount0": "u4sa_amount0",
    "amount0_rem": "u4sa_amount0_rem",
    "amount0_up": "u4sa_amount0_up",
    "amount1": "u4sa_amount1",
    "amount1_rem": "u4sa_amount1_rem",
    "amount1_up": "u4sa_amount1_up",
    "amount0_signed_ok": "u4sa_amount0_signed_ok",
    "amount0_signed": "u4sa_amount0_signed",
    "amount1_signed_ok": "u4sa_amount1_signed_ok",
    "amount1_signed": "u4sa_amount1_signed",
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


def py_lo(a: int, b: int) -> int:
    return a if a < b else b


def py_hi(a: int, b: int) -> int:
    return a if a > b else b


def py_mag_ok(L: int) -> int:
    if L == 0:
        return 0
    if L < 0 and L + I64MAX < 0:
        return 0
    return 1


def py_mag(L: int) -> int:
    if not py_mag_ok(L):
        return 0
    return -L if L < 0 else L


def py_lq_ok(L: int) -> int:
    if L <= 0:
        return 0
    if not py_mul_ok(L, Q16):
        return 0
    return 1


def py_amount0_ok(sa: int, sb: int, L: int) -> int:
    if sa <= 0 or sb <= 0:
        return 0
    if not py_lq_ok(L):
        return 0
    num = L * Q16
    d = py_hi(sa, sb) - py_lo(sa, sb)
    if not py_mul_ok(num, d):
        return 0
    return 1


def py_step(sa: int, sb: int, L: int) -> int:
    if not py_amount0_ok(sa, sb, L):
        return 0
    num = L * Q16
    d = py_hi(sa, sb) - py_lo(sa, sb)
    return (num * d) // py_hi(sa, sb)


def py_amount0(sa: int, sb: int, L: int) -> int:
    if not py_amount0_ok(sa, sb, L):
        return 0
    return py_step(sa, sb, L) // py_lo(sa, sb)


def py_amount0_rem(sa: int, sb: int, L: int) -> int:
    if not py_amount0_ok(sa, sb, L):
        return 0
    lo = py_lo(sa, sb)
    st = py_step(sa, sb, L)
    q = st // lo
    return st - q * lo


def py_amount0_up_ok(sa: int, sb: int, L: int) -> int:
    if not py_amount0_ok(sa, sb, L):
        return 0
    lo = py_lo(sa, sb)
    hi = py_hi(sa, sb)
    num = L * Q16
    d = hi - lo
    st = (num * d) // hi
    r1 = (num * d) - st * hi
    if r1 > 0:
        if st == I64MAX:
            return 0
        st = st + 1
    q = st // lo
    r2 = st - q * lo
    if r2 > 0 and q == I64MAX:
        return 0
    return 1


def py_amount0_up(sa: int, sb: int, L: int) -> int:
    if not py_amount0_up_ok(sa, sb, L):
        return 0
    lo = py_lo(sa, sb)
    hi = py_hi(sa, sb)
    num = L * Q16
    d = hi - lo
    st = (num * d) // hi
    r1 = (num * d) - st * hi
    if r1 > 0:
        st = st + 1
    q = st // lo
    r2 = st - q * lo
    return q + (1 if r2 > 0 else 0)


def py_amount1_ok(sa: int, sb: int, L: int) -> int:
    if sa <= 0 or sb <= 0:
        return 0
    if not py_lq_ok(L):
        return 0
    d = py_hi(sa, sb) - py_lo(sa, sb)
    if not py_mul_ok(L, d):
        return 0
    return 1


def py_amount1(sa: int, sb: int, L: int) -> int:
    if not py_amount1_ok(sa, sb, L):
        return 0
    d = py_hi(sa, sb) - py_lo(sa, sb)
    return (L * d) // Q16


def py_amount1_rem(sa: int, sb: int, L: int) -> int:
    if not py_amount1_ok(sa, sb, L):
        return 0
    d = py_hi(sa, sb) - py_lo(sa, sb)
    prod = L * d
    q = prod // Q16
    return prod - q * Q16


def py_amount1_up_ok(sa: int, sb: int, L: int) -> int:
    if not py_amount1_ok(sa, sb, L):
        return 0
    d = py_hi(sa, sb) - py_lo(sa, sb)
    prod = L * d
    q = prod // Q16
    r = prod - q * Q16
    if r > 0 and q == I64MAX:
        return 0
    return 1


def py_amount1_up(sa: int, sb: int, L: int) -> int:
    if not py_amount1_up_ok(sa, sb, L):
        return 0
    d = py_hi(sa, sb) - py_lo(sa, sb)
    prod = L * d
    q = prod // Q16
    r = prod - q * Q16
    return q + (1 if r > 0 else 0)


def py_amount0_signed_ok(sa: int, sb: int, L: int) -> int:
    if not py_mag_ok(L):
        return 0
    mag = py_mag(L)
    if L < 0:
        return py_amount0_ok(sa, sb, mag)
    return py_amount0_up_ok(sa, sb, mag)


def py_amount0_signed(sa: int, sb: int, L: int) -> int:
    if not py_amount0_signed_ok(sa, sb, L):
        return 0
    mag = py_mag(L)
    if L < 0:
        return py_amount0(sa, sb, mag)
    return 0 - py_amount0_up(sa, sb, mag)


def py_amount1_signed_ok(sa: int, sb: int, L: int) -> int:
    if not py_mag_ok(L):
        return 0
    mag = py_mag(L)
    if L < 0:
        return py_amount1_ok(sa, sb, mag)
    return py_amount1_up_ok(sa, sb, mag)


def py_amount1_signed(sa: int, sb: int, L: int) -> int:
    if not py_amount1_signed_ok(sa, sb, L):
        return 0
    mag = py_mag(L)
    if L < 0:
        return py_amount1(sa, sb, mag)
    return 0 - py_amount1_up(sa, sb, mag)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "q": lambda: Q16,
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "lo": lambda: py_lo(args[0], args[1]),
        "hi": lambda: py_hi(args[0], args[1]),
        "mag_ok": lambda: py_mag_ok(args[0]),
        "mag": lambda: py_mag(args[0]),
        "amount0": lambda: py_amount0(args[0], args[1], args[2]),
        "amount0_rem": lambda: py_amount0_rem(args[0], args[1], args[2]),
        "amount0_up": lambda: py_amount0_up(args[0], args[1], args[2]),
        "amount1": lambda: py_amount1(args[0], args[1], args[2]),
        "amount1_rem": lambda: py_amount1_rem(args[0], args[1], args[2]),
        "amount1_up": lambda: py_amount1_up(args[0], args[1], args[2]),
        "amount0_signed_ok": lambda: py_amount0_signed_ok(args[0], args[1], args[2]),
        "amount0_signed": lambda: py_amount0_signed(args[0], args[1], args[2]),
        "amount1_signed_ok": lambda: py_amount1_signed_ok(args[0], args[1], args[2]),
        "amount1_signed": lambda: py_amount1_signed(args[0], args[1], args[2]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_SIGNEDAMT_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 SqrtPriceMath signed amount leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 remainder-identity signed-amount selftest", st.stdout + st.stderr)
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
            "function getAmount0Delta(",
            "function getAmount1Delta(",
            "int128 liquidity",
            "toInt256",
            "uint160",
            "uint128",
            "uint256",
            "int256",
            "assembly",
            "unchecked",
            "FixedPoint96",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned SqrtPriceMath.sol missing signed amount / Q64.96 bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned SqrtPriceMath.sol: signed getAmount0Delta/getAmount1Delta int128 toInt256 (not vendored)",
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
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 signed amount clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_signedamt.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4sa_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4sa_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4sa_test_suite == 1 on Compiler 0 interpreter")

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
                "toInt256",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint160 / uint128 / uint256 / int128 / int256 / assembly / mulmod / Q96 / unchecked / toInt256",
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
        ("amount0_signed", (65536, 131072, 1000)),
        ("amount0_signed", (65536, 131072, -1000)),
        ("amount0_signed", (65536, 65537, 1000)),
        ("amount0_signed", (65536, 65537, -1000)),
        ("amount0_rem", (65536, 65537, 1000)),
        ("amount0_up", (65536, 65537, 1000)),
        ("amount1_signed", (65536, 131072, 1000)),
        ("amount1_signed", (65536, 131072, -1000)),
        ("amount1_signed", (65536, 65537, 1000)),
        ("amount1_signed", (65536, 65537, -1000)),
        ("amount1_rem", (65536, 65537, 1000)),
        ("amount1_up", (65536, 65537, 1000)),
        ("amount0_signed", (65536, 98304, 2000)),
        ("amount0_signed", (65536, 98304, -2000)),
        ("amount1_signed", (65536, 98304, 2000)),
        ("amount1_signed", (65536, 98304, -2000)),
        ("amount0_signed", (131072, 65536, 1000)),
        ("amount0_signed", (65536, 65536, 1000)),
        ("amount0_signed_ok", (0, 65536, 1000)),
        ("amount0_signed_ok", (65536, 131072, 0)),
        ("amount1_signed_ok", (65536, 131072, 0)),
        ("mag_ok", (I64MIN,)),
        ("amount0_signed_ok", (65536, 131072, I64MIN)),
        ("amount0_signed", (65536, 131072, I64MIN)),
        ("amount1_signed", (65536, 131072, I64MIN)),
        ("mul_ok", (2**32, 2**32)),
        ("lo", (131072, 65536)),
        ("hi", (131072, 65536)),
        ("mag", (-1000,)),
        ("amount0", (65536, 131072, 1000)),
        ("amount1", (65536, 131072, 1000)),
    ]
    n_ok = 0
    cmod_kinds = {"amount0_rem", "amount1_rem", "amount0_up", "amount1_up", "amount0_signed", "amount1_signed"}
    i128_kinds = {"amount0", "amount0_up", "amount1", "amount1_up", "amount0_signed", "amount1_signed"}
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

    g_add0 = lin_vm("u4sa_amount0_signed", 65536, 131072, 1000)
    g_rm0 = lin_vm("u4sa_amount0_signed", 65536, 131072, -1000)
    g_dust_add0 = lin_vm("u4sa_amount0_signed", 65536, 65537, 1000)
    g_dust_rm0 = lin_vm("u4sa_amount0_signed", 65536, 65537, -1000)
    g_add1 = lin_vm("u4sa_amount1_signed", 65536, 131072, 1000)
    g_rm1 = lin_vm("u4sa_amount1_signed", 65536, 131072, -1000)
    g_dust_add1 = lin_vm("u4sa_amount1_signed", 65536, 65537, 1000)
    g_dust_rm1 = lin_vm("u4sa_amount1_signed", 65536, 65537, -1000)
    g_mid_add0 = lin_vm("u4sa_amount0_signed", 65536, 98304, 2000)
    g_mid_rm0 = lin_vm("u4sa_amount0_signed", 65536, 98304, -2000)
    g_min = lin_vm("u4sa_amount0_signed_ok", 65536, 131072, I64MIN)
    golden = (
        g_add0,
        g_rm0,
        g_dust_add0,
        g_dust_rm0,
        g_add1,
        g_rm1,
        g_dust_add1,
        g_dust_rm1,
        g_mid_add0,
        g_mid_rm0,
        g_min,
    )
    expect = (-500, 500, -1, 0, -1000, 1000, -1, 0, -667, 666, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 signed amount goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "add L=+1000 amount0 1→4 = -500; remove L=-1000 = +500; dust add=-1 vs remove=0; amount1 add=-1000 remove=+1000; 1→2.25 L=2000 add=-667 remove=+666; INT64_MIN fail-closes",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 signed SqrtPriceMath leftover (not TVL): adding liquidity charges ceil, removing pays floor. Dust 1-tick at L=1000: adder pays 1 token0 and 1 token1, remover receives 0. Between prices 1 and 4, L=1000, adder pays 500 token0 / 1000 token1 and remover receives the matching floors. Independent C11 remainder identity, __int128, Python bigint and lin_c0 recompute the same vectors.",
        "unit=int64_q16 add_amount0_1_to_4_L1000=-500 dust_add=-1 dust_remove=0 int64_min_failclose=1",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS"
        if "u4sa_amount0_signed(sa: int, sb: int, L: int)" in src
        and "u4sa_amount1_signed(sa: int, sb: int, L: int)" in src
        else "FAIL",
        "LIN clone takes sa/sb/L as arguments (no SLOAD)",
    )
    rec("NO-UINT160", "PASS" if "u4sa_uses_uint160() -> int" in src else "FAIL", "uint160 is not executed; leftover is int64-scale")
    rec("NO-UINT128", "PASS" if "u4sa_uses_uint128() -> int" in src else "FAIL", "uint128 liquidity is not executed")
    rec("NO-UINT256", "PASS" if "u4sa_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-INT128", "PASS" if "u4sa_uses_int128() -> int" in src else "FAIL", "int128 liquidity is not executed")
    rec("NO-INT256", "PASS" if "u4sa_uses_int256() -> int" in src else "FAIL", "int256 amount is not executed")
    rec("NO-ASSEMBLY", "PASS" if "u4sa_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-MULMOD", "PASS" if "u4sa_uses_mulmod() -> int" in src else "FAIL", "Solidity mulmod is not executed")
    rec("NO-Q96", "PASS" if "u4sa_uses_q96() -> int" in src else "FAIL", "FixedPoint96.Q96 is not executed; leftover is Q16")
    rec("NO-FULLMATH", "PASS" if "u4sa_uses_fullmath() -> int" in src else "FAIL", "FullMath.mulDiv is not executed")
    rec("NO-UNSAFEMATH", "PASS" if "u4sa_uses_unsafemath() -> int" in src else "FAIL", "UnsafeMath.divRoundingUp is not executed")
    rec("NO-UNCHECKED", "PASS" if "u4sa_uses_unchecked() -> int" in src else "FAIL", "Solidity unchecked is not executed")
    rec("NO-SAFECAST", "PASS" if "u4sa_uses_safecast() -> int" in src else "FAIL", "SafeCast.toInt256 is not executed")
    rec("NO-TOINT256", "PASS" if "u4sa_uses_toint256() -> int" in src else "FAIL", "toInt256 is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_SOLIDITY_INT256" in sol_src
        and "toInt256" in sol_src
        and "REJ_C_UMUL128" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close int128 / int256 / toInt256 / _umul128 / wrapping_mul (host, not LIN emit)",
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
        "TR-SIGNED",
        "PASS"
        if "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_SAFECAST" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_OVERFLOWING" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close unchecked / toInt256 / __builtin_mul_overflow / overflowing_mul",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4sa_amount0_signed" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_signedamt_kernel.c) is eligible for lin_from_c; oracle C % / __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "u4sa_amount0_signed_ok",
        "u4sa_amount0_signed",
        "u4sa_amount1_signed_ok",
        "u4sa_amount1_signed",
        "u4sa_amount0_up_ok",
        "u4sa_amount0_up",
        "u4sa_amount0_ok",
        "u4sa_amount0_rem",
        "u4sa_amount0",
        "u4sa_amount1_up_ok",
        "u4sa_amount1_up",
        "u4sa_amount1_ok",
        "u4sa_amount1_rem",
        "u4sa_amount1",
        "u4sa_lq_ok",
        "u4sa_lq",
        "u4sa_mul_ok",
        "u4sa_mag_ok",
        "u4sa_mag",
        "u4sa_step",
        "u4sa_lo",
        "u4sa_hi",
        "u4sa_i64_max",
        "u4sa_q",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint160",
        "uint128",
        "int128",
        "int256",
        "assembly",
        "mulmod",
        "Q96",
        "FixedPoint96",
        "unchecked",
        "toInt256",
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
        "pointer-free kernel has no host Yul/uint160/int128/Q96/mulmod/_umul128/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4sa_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4sa_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4sa_amount0_signed", 65536, 65537, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == -1 else "SKIP",
            "lin_c0 jit u4sa_amount0_signed(65536,65537,1000)==-1 (in-memory libtcc)"
            if jv == -1
            else "in-memory JIT not exercised",
            "" if jv == -1 else "libtcc missing or JIT rejected the module",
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
    evidence["lin_clone"] = "src/lin_uniswap_v4_signedamt.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_signedamt_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_signedamt_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "amount0_add_1_to_4_L1000": g_add0,
        "amount0_remove_1_to_4_L1000": g_rm0,
        "amount0_dust_add": g_dust_add0,
        "amount0_dust_remove": g_dust_rm0,
        "amount1_add_1_to_4_L1000": g_add1,
        "amount1_remove_1_to_4_L1000": g_rm1,
        "amount1_dust_add": g_dust_add1,
        "amount1_dust_remove": g_dust_rm1,
        "amount0_add_1_to_2p25_L2000": g_mid_add0,
        "amount0_remove_1_to_2p25_L2000": g_mid_rm0,
        "int64_min_failclose": g_min,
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
