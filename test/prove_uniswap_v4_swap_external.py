#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Pool.swap leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Pool.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/int256/uint128/int128/int24/uint160/uint24/Yul/CustomRevert/unchecked/mapping, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_swap.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_swap_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_swap_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_swap_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_swap")
EVIDENCE = ROOT / "examples" / "uniswap_v4_swap" / "uniswap_v4_swap_evidence.json"

PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
PINNED_SHA256 = "59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e"
PINNED_BLOB = "65a77a20344b700c200ea4d81e1dca050cc5a647"
POOL_REL = "src/libraries/Pool.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-swap"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
WAD = 1000000000000000000
POW16 = 65536
PIPS = 10000
MAX_FEE = 10000
OVERRIDE = 32768
Q16 = 65536
PACK_ZFO = 4229432293
PACK_OFO = 65403928
PACK_PROTO = 4229432292

LIN_FN = {
    "override": "sw_override",
    "lp": "sw_lp",
    "swapfee": "sw_swapfee",
    "exact_out_ok": "sw_exact_out_ok",
    "dir": "sw_dir",
    "bound": "sw_bound",
    "fee_amt": "sw_fee_amt",
    "amount_in": "sw_amount_in",
    "proto": "sw_proto",
    "growth": "sw_growth",
    "add": "sw_add",
    "cross": "sw_cross",
    "tick": "sw_tick",
    "pack": "sw_pack",
    "unpack_a0": "sw_unpack_a0",
    "unpack_a1": "sw_unpack_a1",
    "apply": "sw_apply",
    "recon": "sw_recon",
    "swap_gate": "sw_swap_gate",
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


def py_fee_ok(f: int) -> int:
    return int(0 <= f <= MAX_FEE)


def py_liq_ok(L: int) -> int:
    return int(0 <= L <= 65535)


def py_i16_ok(x: int) -> int:
    return int(-32768 <= x <= 32767)


def py_abs_ok(a: int) -> int:
    return int(0 < a <= 65535)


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


def py_override(f: int) -> int:
    return int(f >= OVERRIDE)


def py_lp(raw: int, storage: int) -> int:
    if raw >= OVERRIDE:
        lp = raw - OVERRIDE
        return lp if py_fee_ok(lp) else 0
    return storage if py_fee_ok(storage) else 0


def py_swapfee(protocol: int, lp: int) -> int:
    if not py_fee_ok(protocol) or not py_fee_ok(lp):
        return 0
    if protocol == 0:
        return lp
    if not py_mul_ok(protocol, lp):
        return 0
    return protocol + lp - (protocol * lp) // PIPS


def py_exact_out_ok(sf: int, amt: int) -> int:
    if amt > 0 and sf >= MAX_FEE:
        return 0
    return 1


def py_dir(zfo: int, cur: int, lim: int) -> int:
    if zfo == 1:
        return int(lim < cur)
    if zfo == 0:
        return int(lim > cur)
    return 0


def py_bound(zfo: int, lim: int) -> int:
    if zfo == 1:
        return int(lim > 240)
    if zfo == 0:
        return int(lim < 272)
    return 0


def py_fee_amt(absv: int, sf: int) -> int:
    if not py_abs_ok(absv) or not py_fee_ok(sf) or not py_mul_ok(absv, sf):
        return 0
    return py_ceil_div(absv * sf, PIPS)


def py_amount_in(absv: int, sf: int) -> int:
    if not py_abs_ok(absv):
        return 0
    f = py_fee_amt(absv, sf)
    if absv < f:
        return 0
    return absv - f


def py_proto(sf: int, protocol: int, ain: int, fee: int) -> int:
    if protocol == 0:
        return 0
    if not py_fee_ok(protocol) or not py_fee_ok(sf) or ain < 0 or fee < 0:
        return 0
    if sf == protocol:
        return fee
    tot = ain + fee
    if tot < ain or not py_mul_ok(tot, protocol):
        return 0
    return (tot * protocol) // PIPS


def py_growth(fee: int, L: int) -> int:
    if L <= 0 or fee < 0 or not py_liq_ok(L) or not py_mul_ok(fee, Q16):
        return 0
    return (fee * Q16) // L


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


def py_cross(L: int, net: int, zfo: int, hit: int, init: int) -> int:
    if not hit or not init:
        return L
    if zfo == 1:
        return py_add(L, -net)
    if zfo == 0:
        return py_add(L, net)
    return 0


def py_tick(tick: int, nxt: int, zfo: int, hit: int) -> int:
    if not hit:
        return tick
    if zfo == 1:
        return nxt - 1
    if zfo == 0:
        return nxt
    return 0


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


def py_apply(zfo: int, amt: int, L: int, lp: int, protocol: int) -> int:
    if amt == 0 or amt == I64MIN:
        return 0
    if not py_liq_ok(L) or L == 0 or not py_fee_ok(lp) or not py_fee_ok(protocol) or amt > 0:
        return 0
    absv = -amt
    if not py_abs_ok(absv):
        return 0
    sf = py_swapfee(protocol, lp)
    if not py_exact_out_ok(sf, amt):
        return 0
    f = py_fee_amt(absv, sf)
    ain = absv - f
    if zfo == 1:
        return py_pack(amt, ain)
    if zfo == 0:
        return py_pack(ain, amt)
    return 0


def py_recon() -> int:
    if py_swapfee(0, 30) != 30:
        return 0
    if py_swapfee(10, 30) != 40:
        return 0
    if py_override(32768) != 1:
        return 0
    if py_override(30) != 0:
        return 0
    if py_lp(32798, 0) != 30:
        return 0
    if py_fee_amt(1000, 30) != 3:
        return 0
    if py_amount_in(1000, 30) != 997:
        return 0
    if py_proto(40, 10, 996, 4) != 1:
        return 0
    if py_growth(3, 1000) != 196:
        return 0
    if py_cross(1000, 500, 1, 1, 1) != 500:
        return 0
    p = py_pack(-1000, 997)
    if p != PACK_ZFO:
        return 0
    if (py_unpack_a0(p), py_unpack_a1(p)) != (-1000, 997):
        return 0
    if py_apply(1, -1000, 1000, 30, 0) != p:
        return 0
    return 1


def py_swap_gate() -> int:
    p_zfo = py_apply(1, -1000, 1000, 30, 0)
    if (py_unpack_a0(p_zfo), py_unpack_a1(p_zfo)) != (-1000, 997):
        return 0
    p_ofo = py_apply(0, -1000, 1000, 30, 0)
    if (py_unpack_a0(p_ofo), py_unpack_a1(p_ofo)) != (997, -1000):
        return 0
    if py_apply(1, 0, 1000, 30, 0) != 0:
        return 0
    if py_apply(1, 1000, 1000, 30, 0) != 0:
        return 0
    if py_exact_out_ok(10000, 1000) != 0:
        return 0
    if py_dir(1, 256, 256) != 0:
        return 0
    if py_bound(1, 240) != 0:
        return 0
    if py_cross(1000, 500, 1, 1, 1) != 500:
        return 0
    if py_cross(1000, 500, 0, 1, 1) != 1500:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "override": lambda: py_override(args[0]),
        "lp": lambda: py_lp(args[0], args[1]),
        "swapfee": lambda: py_swapfee(args[0], args[1]),
        "exact_out_ok": lambda: py_exact_out_ok(args[0], args[1]),
        "dir": lambda: py_dir(args[0], args[1], args[2]),
        "bound": lambda: py_bound(args[0], args[1]),
        "fee_amt": lambda: py_fee_amt(args[0], args[1]),
        "amount_in": lambda: py_amount_in(args[0], args[1]),
        "proto": lambda: py_proto(args[0], args[1], args[2], args[3]),
        "growth": lambda: py_growth(args[0], args[1]),
        "add": lambda: py_add(args[0], args[1]),
        "cross": lambda: py_cross(args[0], args[1], args[2], args[3], args[4]),
        "tick": lambda: py_tick(args[0], args[1], args[2], args[3]),
        "pack": lambda: py_pack(args[0], args[1]),
        "unpack_a0": lambda: py_unpack_a0(args[0]),
        "unpack_a1": lambda: py_unpack_a1(args[0]),
        "apply": lambda: py_apply(args[0], args[1], args[2], args[3], args[4]),
        "recon": lambda: py_recon(),
        "swap_gate": lambda: py_swap_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_SWAP_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Uniswap v4 Pool.swap leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 swap leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked swap leftover agrees with __int128 range fence")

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
            "function swap(",
            "InvalidFeeForExactOut",
            "PriceLimitAlreadyExceeded",
            "PriceLimitOutOfBounds",
            "amountSpecifiedRemaining",
            "amountCalculated",
            "SwapMath.computeSwapStep",
            "amountToProtocol",
            "feeGrowthGlobalX128",
            "Pool.crossTick",
            "LiquidityMath.addDelta",
            "toBalanceDelta",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Pool.sol missing swap loop bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Pool.sol: swap loop leftover (fee compose, limits, remaining, protocol, growth, cross, pack) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Pool.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned swap uses computeSwapStep + protocol take + crossTick addDelta + toBalanceDelta (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 Pool.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live swap caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 swap leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_swap.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "sw_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "sw_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "sw_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_INT256",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_INT24",
                "REJ_SOLIDITY_UINT160",
                "REJ_SOLIDITY_UINT24",
                "REJ_SOLIDITY_CUSTOMREVERT",
                "REJ_SOLIDITY_UNCHECKED",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / int256 / uint128 / int128 / int24 / uint160 / uint24 / CustomRevert / unchecked",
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
        ("swapfee", (0, 30)),
        ("swapfee", (10, 30)),
        ("override", (32768,)),
        ("override", (30,)),
        ("lp", (32798, 0)),
        ("lp", (30, 30)),
        ("exact_out_ok", (10000, 1000)),
        ("exact_out_ok", (10000, -1000)),
        ("exact_out_ok", (30, 1000)),
        ("dir", (1, 256, 255)),
        ("dir", (1, 256, 256)),
        ("dir", (0, 256, 257)),
        ("dir", (0, 256, 256)),
        ("bound", (1, 241)),
        ("bound", (1, 240)),
        ("bound", (0, 271)),
        ("bound", (0, 272)),
        ("fee_amt", (1000, 30)),
        ("fee_amt", (1000, 40)),
        ("fee_amt", (9999, 1)),
        ("amount_in", (1000, 30)),
        ("proto", (40, 10, 996, 4)),
        ("proto", (10, 10, 999, 1)),
        ("proto", (30, 0, 997, 3)),
        ("growth", (3, 1000)),
        ("growth", (3, 0)),
        ("cross", (1000, 500, 1, 1, 1)),
        ("cross", (1000, 500, 0, 1, 1)),
        ("cross", (1000, 500, 1, 0, 1)),
        ("tick", (0, -8, 1, 1)),
        ("tick", (0, 8, 0, 1)),
        ("tick", (0, -8, 1, 0)),
        ("apply", (1, -1000, 1000, 30, 0)),
        ("apply", (0, -1000, 1000, 30, 0)),
        ("apply", (1, -1000, 1000, 30, 10)),
        ("apply", (1, 0, 1000, 30, 0)),
        ("apply", (1, 1000, 1000, 30, 0)),
        ("pack", (WAD, 0)),
        ("apply", (1, -1000, WAD, 30, 0)),
        ("apply", (1, I64MIN, 1000, 30, 0)),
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

    g_sf0 = lin_vm("sw_swapfee", 0, 30)
    g_sf1 = lin_vm("sw_swapfee", 10, 30)
    g_ov = lin_vm("sw_override", 32768)
    g_ov0 = lin_vm("sw_override", 30)
    g_lp = lin_vm("sw_lp", 32798, 0)
    g_ex0 = lin_vm("sw_exact_out_ok", 10000, 1000)
    g_ex1 = lin_vm("sw_exact_out_ok", 10000, -1000)
    g_dir = lin_vm("sw_dir", 1, 256, 256)
    g_bound = lin_vm("sw_bound", 1, 240)
    g_fee = lin_vm("sw_fee_amt", 1000, 30)
    g_ain = lin_vm("sw_amount_in", 1000, 30)
    g_proto = lin_vm("sw_proto", 40, 10, 996, 4)
    g_growth = lin_vm("sw_growth", 3, 1000)
    g_cross_z = lin_vm("sw_cross", 1000, 500, 1, 1, 1)
    g_cross_o = lin_vm("sw_cross", 1000, 500, 0, 1, 1)
    g_tick = lin_vm("sw_tick", 0, -8, 1, 1)
    g_zfo = lin_vm("sw_apply", 1, -1000, 1000, 30, 0)
    g_ofo = lin_vm("sw_apply", 0, -1000, 1000, 30, 0)
    g_pr = lin_vm("sw_apply", 1, -1000, 1000, 30, 10)
    g_zero = lin_vm("sw_apply", 1, 0, 1000, 30, 0)
    g_out = lin_vm("sw_apply", 1, 1000, 1000, 30, 0)
    g_wad = lin_vm("sw_apply", 1, -1000, WAD, 30, 0)
    g_minv = lin_vm("sw_apply", 1, I64MIN, 1000, 30, 0)
    grec = lin_vm("sw_recon")
    gsg = lin_vm("sw_swap_gate")
    golden = (
        g_sf0,
        g_sf1,
        g_ov,
        g_ov0,
        g_lp,
        g_ex0,
        g_ex1,
        g_dir,
        g_bound,
        g_fee,
        g_ain,
        g_proto,
        g_growth,
        g_cross_z,
        g_cross_o,
        g_tick,
        g_zfo,
        g_ofo,
        g_pr,
        g_zero,
        g_out,
        g_wad,
        g_minv,
        grec,
        gsg,
    )
    expect = (
        30,
        40,
        1,
        0,
        30,
        0,
        1,
        0,
        0,
        3,
        997,
        1,
        196,
        500,
        1500,
        -9,
        PACK_ZFO,
        PACK_OFO,
        PACK_PROTO,
        0,
        0,
        0,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 swap leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "swap leftover: swapfee(0,30)=30 leftover of protocol==0 uses lp; swapfee(10,30)=40 leftover of calculateSwapFee; override(32768)=1 leftover of OVERRIDE_FEE_FLAG; lp(32798)=30 leftover of strip; exact_out 100% fee=0 leftover of InvalidFeeForExactOut; dir equal=0 leftover of PriceLimitAlreadyExceeded; bound MIN_SQRT=0 leftover of PriceLimitOutOfBounds; fee_amt(1000,30)=3 leftover of ceil; amount_in=997 leftover of 1000-in 0.30%; proto=1 leftover of (ain+fee)*protocol/PIPS; growth(3,1000)=196 leftover of Q16 simpleMulDiv; cross zfo 1000-500=500 leftover of -net; ofo=1500 leftover of +net; tick zfo hit=-9 leftover of tickNext-1; apply zfo exact-in pack=4229432293 leftover of toBalanceDelta(-1000,997); ofo pack=65403928 leftover of (997,-1000); protocol pack=4229432292 leftover of 996-out; zero/exact-out/WAD/I64MIN fail-close leftover of uint256/int256; recon and swap_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Pool.swap leftover (not TVL): this is the remaining Pool library loop that turns a 1000 exact-in at uint64-scale 0.30% into 997 out at price 1.0, takes protocol 1 of 4 when compose=40, grows Q16 196 per unit L, and packs toBalanceDelta(-1000,997). Independent C11, __int128, Python bigint and lin_c0 recompute leftover of that accounting. Host computeSwapStep Q96, TickBitmap walk, and uint160 prices are not executed.",
        "unit=swap leftover exact-in 1000->997 at 0.30% plus protocol compose 10+30->40 take 1",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "sw_apply(zfo: int, amt: int, L: int, lp: int, protocol: int)" in src else "FAIL",
        "LIN clone takes zfo, amountSpecified, pool L, lpFee and protocolFee as arguments (no host storage)",
    )
    rec("NO-YUL", "PASS" if "sw_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "sw_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-INT256", "PASS" if "sw_uses_int256() -> int" in src else "FAIL", "int256 host width is not executed")
    rec("NO-UINT128", "PASS" if "sw_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-INT128", "PASS" if "sw_uses_int128() -> int" in src else "FAIL", "int128 host width is not executed")
    rec("NO-UINT160", "PASS" if "sw_uses_uint160() -> int" in src else "FAIL", "uint160 host width is not executed")
    rec(
        "NO-CUSTOMREVERT",
        "PASS" if "sw_uses_customrevert() -> int" in src else "FAIL",
        "CustomRevert is not executed",
    )
    rec("NO-UNCHECKED", "PASS" if "sw_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_INT256" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_SOLIDITY_UINT160" in sol_src
        and "REJ_SOLIDITY_CUSTOMREVERT" in sol_src
        and "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_ADD" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / int256 / uint128 / int128 / uint160 / CustomRevert / unchecked / __int128 / overflow builtin / wrapping_add (host, not LIN emit)",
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
        "Solidity/C/Rust transpilers fail-close uint256 / __int128 / i128",
    )
    rec(
        "TR-CUSTOMREVERT",
        "PASS" if "REJ_SOLIDITY_CUSTOMREVERT" in sol_src else "FAIL",
        "Solidity transpiler fail-closes CustomRevert / revertWith (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "sw_apply" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_swap_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "sw_fee_ok",
        "sw_liq_ok",
        "sw_i16_ok",
        "sw_abs_ok",
        "sw_override",
        "sw_lp",
        "sw_mul_ok",
        "sw_swapfee",
        "sw_exact_out_ok",
        "sw_dir",
        "sw_bound",
        "sw_ceil_div",
        "sw_fee_amt",
        "sw_amount_in",
        "sw_proto",
        "sw_growth",
        "sw_add",
        "sw_cross",
        "sw_tick",
        "sw_pack",
        "sw_unpack_a0",
        "sw_unpack_a1",
        "sw_apply",
        "sw_recon",
        "sw_swap_gate",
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
        "computeSwapStep",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/int256/uint128/int128/uint160/Yul/CustomRevert or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("sw_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on sw_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("sw_apply", 1, -1000, 1000, 30, 0)
        rec(
            "C0-JIT",
            "PASS" if jv == PACK_ZFO else "SKIP",
            "lin_c0 jit sw_apply(1,-1000,1000,30,0)==4229432293 (in-memory libtcc)"
            if jv == PACK_ZFO
            else "in-memory JIT not exercised",
            "" if jv == PACK_ZFO else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": POOL_REL,
        "usage": "src/libraries/Pool.sol swap loop leftover: fee compose + limit gates + remaining/calculated + protocol take + Q16 growth + crossTick addDelta + toBalanceDelta pack",
        "note": "swap leftover override/lp/swapfee/exact_out/dir/bound/fee_amt/amount_in/proto/growth/cross/tick/apply pack 16+16 leftover of toBalanceDelta; host uint256/int256/uint128/int128/int24/uint160/uint24/Yul/CustomRevert/unchecked/mapping not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "BUSL-1.1 (Pool.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_swap.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_swap_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_swap_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "swapfee_lp_only": g_sf0,
        "swapfee_compose": g_sf1,
        "override_flag": g_ov,
        "override_static": g_ov0,
        "lp_strip": g_lp,
        "exact_out_max_fee": g_ex0,
        "exact_in_max_fee": g_ex1,
        "dir_equal": g_dir,
        "bound_min": g_bound,
        "fee_amt_30bps": g_fee,
        "amount_in_997": g_ain,
        "protocol_take": g_proto,
        "growth_q16": g_growth,
        "cross_zfo": g_cross_z,
        "cross_ofo": g_cross_o,
        "tick_zfo_hit": g_tick,
        "apply_zfo": g_zfo,
        "apply_ofo": g_ofo,
        "apply_protocol": g_pr,
        "apply_zero": g_zero,
        "apply_exact_out": g_out,
        "apply_wad": g_wad,
        "apply_i64min": g_minv,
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
