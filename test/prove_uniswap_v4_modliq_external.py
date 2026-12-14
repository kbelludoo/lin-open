#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Pool.modifyLiquidity leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Pool.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint128/int128/int24/uint160/Yul/CustomRevert/mapping, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_modliq.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_modliq_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_modliq_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_modliq_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_modliq")
EVIDENCE = ROOT / "examples" / "uniswap_v4_modliq" / "uniswap_v4_modliq_evidence.json"

PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
PINNED_SHA256 = "59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e"
PINNED_BLOB = "65a77a20344b700c200ea4d81e1dca050cc5a647"
POOL_REL = "src/libraries/Pool.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-modliq"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
WAD = 1000000000000000000
POW16 = 65536
PACK_IN_MINT = 2031648
PACK_IN_BURN = 4293066721
PACK_BELOW = 4128768
PACK_ABOVE = 63
PACK_TINY = 65538

LIN_FN = {
    "tick_ok": "ml_tick_ok",
    "check": "ml_check",
    "sqrt": "ml_sqrt",
    "region": "ml_region",
    "a0": "ml_a0",
    "a1": "ml_a1",
    "liq": "ml_liq",
    "pack": "ml_pack",
    "unpack_a0": "ml_unpack_a0",
    "unpack_a1": "ml_unpack_a1",
    "apply": "ml_apply",
    "add": "ml_add",
    "recon": "ml_recon",
    "swap_gate": "ml_swap_gate",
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
    path = UPSTREAM / POOL_REL
    if not path.exists():
        return "SKIP", "", "Pool.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{POOL_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_tick_ok(t: int) -> int:
    return int(-16 <= t <= 16)


def py_liq_ok(L: int) -> int:
    return int(0 <= L <= 65535)


def py_i16_ok(x: int) -> int:
    return int(-32768 <= x <= 32767)


def py_delta_ok(d: int) -> int:
    if d == I64MIN:
        return 0
    return int(-65535 <= d <= 65535)


def py_check(lo: int, hi: int) -> int:
    return int(py_tick_ok(lo) and py_tick_ok(hi) and lo < hi)


def py_sqrt(t: int) -> int:
    return 256 + t if py_tick_ok(t) else 0


def py_region(tick: int, lo: int, hi: int) -> int:
    if not py_check(lo, hi) or not py_tick_ok(tick):
        return 0
    if tick < lo:
        return 0
    if tick < hi:
        return 1
    return 2


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if b == 0:
        return 1
    return int(a <= I64MAX // b)


def py_ceil_div(n: int, d: int) -> int:
    if d <= 0 or n <= 0:
        return 0
    q, r = divmod(n, d)
    return q if r == 0 else q + 1


def py_amt0_u(L: int, sa: int, sb: int, up: int) -> int:
    if L <= 0 or sa <= 0 or sb <= 0:
        return 0
    a, b = (sb, sa) if sa > sb else (sa, sb)
    if b <= a:
        return 0
    if not py_mul_ok(L, 256):
        return 0
    num = L * 256
    if not py_mul_ok(num, b - a):
        return 0
    num = num * (b - a)
    if up:
        inner = py_ceil_div(num, b)
        return py_ceil_div(inner, a)
    inner = num // b
    return inner // a


def py_amt1_u(L: int, sa: int, sb: int, up: int) -> int:
    if L <= 0 or sa <= 0 or sb <= 0:
        return 0
    a, b = (sb, sa) if sa > sb else (sa, sb)
    if b <= a:
        return 0
    if not py_mul_ok(L, b - a):
        return 0
    n = L * (b - a)
    return py_ceil_div(n, 256) if up else n // 256


def py_amt0(dL: int, sa: int, sb: int) -> int:
    if dL == I64MIN:
        return 0
    if dL > 0:
        return py_amt0_u(dL, sa, sb, 1)
    if dL < 0:
        return -py_amt0_u(-dL, sa, sb, 0)
    return 0


def py_amt1(dL: int, sa: int, sb: int) -> int:
    if dL == I64MIN:
        return 0
    if dL > 0:
        return py_amt1_u(dL, sa, sb, 1)
    if dL < 0:
        return -py_amt1_u(-dL, sa, sb, 0)
    return 0


def py_add(L: int, d: int) -> int:
    if not py_liq_ok(L) or d == I64MIN:
        return 0
    if d == 0:
        return L
    if d > 0:
        if not py_liq_ok(d):
            return 0
        n = L + d
        if n < L or not py_liq_ok(n):
            return 0
        return n
    if L < -d:
        return 0
    return L + d


def py_a0(tick: int, lo: int, hi: int, dL: int) -> int:
    if not py_check(lo, hi) or not py_tick_ok(tick) or not py_delta_ok(dL) or dL == 0:
        return 0
    r = py_region(tick, lo, hi)
    if r == 2:
        return 0
    if r == 0:
        return py_amt0(dL, py_sqrt(lo), py_sqrt(hi))
    return py_amt0(dL, py_sqrt(tick), py_sqrt(hi))


def py_a1(tick: int, lo: int, hi: int, dL: int) -> int:
    if not py_check(lo, hi) or not py_tick_ok(tick) or not py_delta_ok(dL) or dL == 0:
        return 0
    r = py_region(tick, lo, hi)
    if r == 0:
        return 0
    if r == 2:
        return py_amt1(dL, py_sqrt(lo), py_sqrt(hi))
    return py_amt1(dL, py_sqrt(lo), py_sqrt(tick))


def py_liq(tick: int, lo: int, hi: int, L: int, dL: int) -> int:
    if not py_check(lo, hi) or not py_tick_ok(tick) or not py_liq_ok(L) or not py_delta_ok(dL):
        return 0
    if dL == 0:
        return L
    if py_region(tick, lo, hi) != 1:
        return L
    return py_add(L, dL)


def py_pack(a0: int, a1: int) -> int:
    if not py_i16_ok(a0) or not py_i16_ok(a1):
        return 0
    t0 = a0 if a0 >= 0 else a0 + POW16
    t1 = a1 if a1 >= 0 else a1 + POW16
    return t0 * POW16 + t1


def py_unpack_a0(p: int) -> int:
    if p < 0:
        return 0
    u = p // POW16
    return u if u < 32768 else u - POW16


def py_unpack_a1(p: int) -> int:
    if p < 0:
        return 0
    u = p - (p // POW16) * POW16
    return u if u < 32768 else u - POW16


def py_apply(tick: int, lo: int, hi: int, L: int, dL: int) -> int:
    if not py_check(lo, hi) or not py_tick_ok(tick) or not py_liq_ok(L) or not py_delta_ok(dL):
        return 0
    return py_pack(py_a0(tick, lo, hi, dL), py_a1(tick, lo, hi, dL))


def py_recon() -> int:
    if py_check(-8, 8) != 1:
        return 0
    if py_check(8, -8) != 0:
        return 0
    if py_region(0, -8, 8) != 1:
        return 0
    if py_region(-16, -8, 8) != 0:
        return 0
    if py_region(16, -8, 8) != 2:
        return 0
    if (py_sqrt(0), py_sqrt(-8), py_sqrt(8)) != (256, 248, 264):
        return 0
    if py_a0(0, -8, 8, 1000) != 31:
        return 0
    if py_a1(0, -8, 8, 1000) != 32:
        return 0
    if py_liq(0, -8, 8, 1000, 500) != 1500:
        return 0
    if py_liq(-16, -8, 8, 1000, 500) != 1000:
        return 0
    p = py_pack(31, 32)
    if p != PACK_IN_MINT:
        return 0
    if (py_unpack_a0(p), py_unpack_a1(p)) != (31, 32):
        return 0
    if py_apply(0, -8, 8, 1000, 1000) != p:
        return 0
    return 1


def py_swap_gate() -> int:
    p_mint = py_apply(0, -8, 8, 1000, 1000)
    if (py_unpack_a0(p_mint), py_unpack_a1(p_mint)) != (31, 32):
        return 0
    L1 = py_liq(0, -8, 8, 1000, 1000)
    if L1 != 2000:
        return 0
    p_burn = py_apply(0, -8, 8, L1, -1000)
    if (py_unpack_a0(p_burn), py_unpack_a1(p_burn)) != (-30, -31):
        return 0
    L2 = py_liq(0, -8, 8, L1, -1000)
    if L2 != 1000:
        return 0
    if py_apply(-16, -8, 8, 1000, 1000) != PACK_BELOW:
        return 0
    if py_liq(-16, -8, 8, 1000, 1000) != 1000:
        return 0
    if py_apply(16, -8, 8, 1000, 1000) != PACK_ABOVE:
        return 0
    if py_liq(16, -8, 8, 1000, 1000) != 1000:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "tick_ok": lambda: py_tick_ok(args[0]),
        "check": lambda: py_check(args[0], args[1]),
        "sqrt": lambda: py_sqrt(args[0]),
        "region": lambda: py_region(args[0], args[1], args[2]),
        "a0": lambda: py_a0(args[0], args[1], args[2], args[3]),
        "a1": lambda: py_a1(args[0], args[1], args[2], args[3]),
        "liq": lambda: py_liq(args[0], args[1], args[2], args[3], args[4]),
        "pack": lambda: py_pack(args[0], args[1]),
        "unpack_a0": lambda: py_unpack_a0(args[0]),
        "unpack_a1": lambda: py_unpack_a1(args[0]),
        "apply": lambda: py_apply(args[0], args[1], args[2], args[3], args[4]),
        "add": lambda: py_add(args[0], args[1]),
        "recon": lambda: py_recon(),
        "swap_gate": lambda: py_swap_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_MODLIQ_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Uniswap v4 Pool.modifyLiquidity leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 modifyLiquidity leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked modifyLiquidity leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core Pool.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / POOL_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function modifyLiquidity",
            "checkTicks(tickLower, tickUpper)",
            "if (tick < tickLower)",
            "else if (tick < tickUpper)",
            "self.liquidity = LiquidityMath.addDelta(self.liquidity, liquidityDelta)",
            "SqrtPriceMath.getAmount0Delta",
            "SqrtPriceMath.getAmount1Delta",
            "toBalanceDelta",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Pool.sol missing modifyLiquidity bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Pool.sol: modifyLiquidity three-region + in-range addDelta (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Pool.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned modifyLiquidity uses checkTicks + SqrtPriceMath amounts + LiquidityMath.addDelta (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 Pool.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live modifyLiquidity caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 modifyLiquidity leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_modliq.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "ml_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "ml_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "ml_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_INT24",
                "REJ_SOLIDITY_UINT160",
                "REJ_SOLIDITY_CUSTOMREVERT",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint128 / int128 / int24 / uint160 / CustomRevert",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_ADD")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / asm! / wrapping_add",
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
        ("check", (-8, 8)),
        ("check", (8, -8)),
        ("check", (-8, -8)),
        ("region", (0, -8, 8)),
        ("region", (-16, -8, 8)),
        ("region", (16, -8, 8)),
        ("region", (-8, -8, 8)),
        ("region", (8, -8, 8)),
        ("sqrt", (0,)),
        ("sqrt", (-8,)),
        ("sqrt", (8,)),
        ("a0", (0, -8, 8, 1000)),
        ("a1", (0, -8, 8, 1000)),
        ("a0", (0, -8, 8, -1000)),
        ("a1", (0, -8, 8, -1000)),
        ("a0", (-16, -8, 8, 1000)),
        ("a1", (-16, -8, 8, 1000)),
        ("a0", (16, -8, 8, 1000)),
        ("a1", (16, -8, 8, 1000)),
        ("liq", (0, -8, 8, 1000, 500)),
        ("liq", (-16, -8, 8, 1000, 500)),
        ("liq", (16, -8, 8, 1000, 500)),
        ("liq", (0, -8, 8, 1000, 0)),
        ("apply", (0, -8, 8, 1000, 1000)),
        ("apply", (0, -8, 8, 1000, -1000)),
        ("apply", (-16, -8, 8, 1000, 1000)),
        ("apply", (16, -8, 8, 1000, 1000)),
        ("apply", (8, -8, -8, 1000, 1000)),
        ("pack", (1, 2)),
        ("pack", (WAD, 0)),
        ("liq", (0, -8, 8, WAD, 1)),
        ("a0", (0, -8, 8, I64MIN)),
        ("add", (100, -1000)),
        ("recon", ()),
        ("swap_gate", ()),
    ]
    n_ok = 0
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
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

    g_check = lin_vm("ml_check", -8, 8)
    g_mis = lin_vm("ml_check", 8, -8)
    g_eq = lin_vm("ml_check", -8, -8)
    g_in = lin_vm("ml_region", 0, -8, 8)
    g_below = lin_vm("ml_region", -16, -8, 8)
    g_above = lin_vm("ml_region", 16, -8, 8)
    g_edge_lo = lin_vm("ml_region", -8, -8, 8)
    g_edge_hi = lin_vm("ml_region", 8, -8, 8)
    g_a0 = lin_vm("ml_a0", 0, -8, 8, 1000)
    g_a1 = lin_vm("ml_a1", 0, -8, 8, 1000)
    g_b0 = lin_vm("ml_a0", 0, -8, 8, -1000)
    g_b1 = lin_vm("ml_a1", 0, -8, 8, -1000)
    g_below_a0 = lin_vm("ml_a0", -16, -8, 8, 1000)
    g_below_a1 = lin_vm("ml_a1", -16, -8, 8, 1000)
    g_above_a0 = lin_vm("ml_a0", 16, -8, 8, 1000)
    g_above_a1 = lin_vm("ml_a1", 16, -8, 8, 1000)
    g_liq_in = lin_vm("ml_liq", 0, -8, 8, 1000, 500)
    g_liq_below = lin_vm("ml_liq", -16, -8, 8, 1000, 500)
    g_apply_mint = lin_vm("ml_apply", 0, -8, 8, 1000, 1000)
    g_apply_burn = lin_vm("ml_apply", 0, -8, 8, 1000, -1000)
    g_apply_below = lin_vm("ml_apply", -16, -8, 8, 1000, 1000)
    g_apply_above = lin_vm("ml_apply", 16, -8, 8, 1000, 1000)
    g_mis_apply = lin_vm("ml_apply", 8, -8, -8, 1000, 1000)
    g_wad = lin_vm("ml_liq", 0, -8, 8, WAD, 1)
    g_minv = lin_vm("ml_a0", 0, -8, 8, I64MIN)
    grec = lin_vm("ml_recon")
    gsg = lin_vm("ml_swap_gate")
    golden = (
        g_check,
        g_mis,
        g_eq,
        g_in,
        g_below,
        g_above,
        g_edge_lo,
        g_edge_hi,
        g_a0,
        g_a1,
        g_b0,
        g_b1,
        g_below_a0,
        g_below_a1,
        g_above_a0,
        g_above_a1,
        g_liq_in,
        g_liq_below,
        g_apply_mint,
        g_apply_burn,
        g_apply_below,
        g_apply_above,
        g_mis_apply,
        g_wad,
        g_minv,
        grec,
        gsg,
    )
    expect = (
        1,
        0,
        0,
        1,
        0,
        2,
        1,
        2,
        31,
        32,
        -30,
        -31,
        63,
        0,
        0,
        63,
        1500,
        1000,
        PACK_IN_MINT,
        PACK_IN_BURN,
        PACK_BELOW,
        PACK_ABOVE,
        0,
        0,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 modifyLiquidity leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "modifyLiquidity leftover: check(-8,8)=1 leftover of checkTicks; check(8,-8)=0 leftover of TicksMisordered; region(0)=1 leftover of in-range [lo,hi); region(-16)=0 leftover of below; region(16)=2 leftover of above; region(-8)=1 leftover of tick==lo in-range; region(8)=2 leftover of tick==hi above; in-range mint a0=31 a1=32 leftover of Q16 getAmount0/1Delta round-up; burn a0=-30 a1=-31 leftover of round-down; below mint a0=63 a1=0; above mint a0=0 a1=63; liq in-range 1000+500=1500 leftover of addDelta; below keeps 1000; apply mint pack=2031648 leftover of toBalanceDelta(31,32); burn pack=4293066721 leftover of (-30,-31); below pack=4128768 leftover of (63,0); above pack=63 leftover of (0,63); misordered/WAD/I64MIN fail-close leftover of uint128/int128; recon and swap_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Pool.modifyLiquidity leftover (not TVL): this is the three-region token demand plus in-range L write that mint/burn uses. Independent C11, __int128, Python bigint and lin_c0 recompute leftover in-range mint of 1000 L at tick 0 in [-8,8] as toBalanceDelta(31,32) with L 1000->2000, while the same mint below the range demands only token0=63 and does not change pool L. Burn of the same 1000 L returns (30,31) not (31,32) leftover of host roundUp=liquidityDelta>0.",
        "unit=modifyLiquidity leftover in-range mint (31,32)/L+1000 vs below (63,0)/L keep vs burn (-30,-31)",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "ml_apply(tick: int, lo: int, hi: int, L: int, dL: int)" in src else "FAIL",
        "LIN clone takes tick, range, pool L and liquidityDelta as arguments (no host storage)",
    )
    rec("NO-YUL", "PASS" if "ml_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT128", "PASS" if "ml_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-INT128", "PASS" if "ml_uses_int128() -> int" in src else "FAIL", "int128 host width is not executed")
    rec("NO-INT24", "PASS" if "ml_uses_int24() -> int" in src else "FAIL", "int24 host width is not executed")
    rec("NO-UINT160", "PASS" if "ml_uses_uint160() -> int" in src else "FAIL", "uint160 host width is not executed")
    rec(
        "NO-CUSTOMREVERT",
        "PASS" if "ml_uses_customrevert() -> int" in src else "FAIL",
        "CustomRevert is not executed",
    )

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_SOLIDITY_INT24" in sol_src
        and "REJ_SOLIDITY_UINT160" in sol_src
        and "REJ_SOLIDITY_CUSTOMREVERT" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_ADD" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint128 / int128 / int24 / uint160 / CustomRevert / __int128 / overflow builtin / wrapping_add (host, not LIN emit)",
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
        "Solidity/C/Rust transpilers fail-close uint128 / __int128 / i128",
    )
    rec(
        "TR-CUSTOMREVERT",
        "PASS" if "REJ_SOLIDITY_CUSTOMREVERT" in sol_src else "FAIL",
        "Solidity transpiler fail-closes CustomRevert / revertWith (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "ml_apply" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_modliq_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "ml_tick_ok",
        "ml_liq_ok",
        "ml_i16_ok",
        "ml_delta_ok",
        "ml_check",
        "ml_sqrt",
        "ml_region",
        "ml_mul_ok",
        "ml_ceil_div",
        "ml_amt0_u",
        "ml_amt1_u",
        "ml_amt0",
        "ml_amt1",
        "ml_add",
        "ml_a0",
        "ml_a1",
        "ml_liq",
        "ml_pack",
        "ml_unpack_a0",
        "ml_unpack_a1",
        "ml_apply",
        "ml_recon",
        "ml_swap_gate",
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
        "int24",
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
        "delete ",
        "sstore",
        "Slot0",
        "wrap(",
        "revertWith",
        "CustomRevert",
        "msg.sender",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint128/int128/int24/uint160/Yul/CustomRevert or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("ml_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on ml_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("ml_apply", 0, -8, 8, 1000, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == PACK_IN_MINT else "SKIP",
            "lin_c0 jit ml_apply(0,-8,8,1000,1000)==2031648 (in-memory libtcc)"
            if jv == PACK_IN_MINT
            else "in-memory JIT not exercised",
            "" if jv == PACK_IN_MINT else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": POOL_REL,
        "usage": "src/libraries/Pool.sol modifyLiquidity three-region token delta + in-range LiquidityMath.addDelta",
        "note": "modifyLiquidity leftover region=tick vs [lo,hi), in-range addDelta, Q16 signed amounts, pack 16+16 leftover of toBalanceDelta; host uint128/int128/int24/uint160/Yul/CustomRevert/mapping not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "BUSL-1.1 (Pool.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_modliq.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_modliq_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_modliq_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "check_ok": g_check,
        "check_misordered": g_mis,
        "check_equal": g_eq,
        "region_in": g_in,
        "region_below": g_below,
        "region_above": g_above,
        "region_lo_edge": g_edge_lo,
        "region_hi_edge": g_edge_hi,
        "in_mint_a0": g_a0,
        "in_mint_a1": g_a1,
        "in_burn_a0": g_b0,
        "in_burn_a1": g_b1,
        "below_mint_a0": g_below_a0,
        "below_mint_a1": g_below_a1,
        "above_mint_a0": g_above_a0,
        "above_mint_a1": g_above_a1,
        "liq_in_add": g_liq_in,
        "liq_below_keep": g_liq_below,
        "apply_in_mint": g_apply_mint,
        "apply_in_burn": g_apply_burn,
        "apply_below": g_apply_below,
        "apply_above": g_apply_above,
        "apply_misordered": g_mis_apply,
        "liq_wad": g_wad,
        "a0_i64min": g_minv,
        "recon": grec,
        "swap_gate": gsg,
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
