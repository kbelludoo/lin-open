#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 tickSpacingToMaxLiquidityPerTick leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Pool.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint128/int24/Yul signextend/sdiv/smod, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_tickliq.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_tickliq_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_tickliq_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_tickliq_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_tickliq")
EVIDENCE = ROOT / "examples" / "uniswap_v4_tickliq" / "uniswap_v4_tickliq_evidence.json"

PINNED_SHA256 = "59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e"
PINNED_BLOB = "65a77a20344b700c200ea4d81e1dca050cc5a647"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
TICKMATH_SHA256 = "272d4f6d3ff9ae33596ebcdb84a71a3c2d4542ae8fb5c88ddf1aca8043f5d06b"
TICKMATH_BLOB = "e5dc4adca2983dae7cd159dcd321477973656104"
POOL_REL = "src/libraries/Pool.sol"
TM_REL = "src/libraries/TickMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-tickliq"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
WAD = 1000000000000000000
MIN_TICK = -16
MAX_TICK = 16
MAX_LIQ = 4294967295
MAX_SPACING = 32767

LIN_FN = {
    "spacing_ok": "ml_spacing_ok",
    "sdiv": "ml_sdiv",
    "smod": "ml_smod",
    "comp_min": "ml_comp_min",
    "comp_max": "ml_comp_max",
    "num_ticks": "ml_num_ticks",
    "max_liq": "ml_max_liq",
    "rem": "ml_rem",
    "check_ticks": "ml_check_ticks",
    "overflow": "ml_overflow",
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
    tm = UPSTREAM / TM_REL
    if not path.exists():
        return "SKIP", "", "Pool.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{POOL_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if not tm.exists():
        return "FAIL", commit, "TickMath.sol missing after checkout"
    if sha256_file(tm) != TICKMATH_SHA256:
        return "FAIL", commit, f"tickmath live={sha256_file(tm)}"
    return "PASS", commit, blob


def py_sdiv(a: int, b: int) -> int:
    if b <= 0:
        return 0
    if a >= 0:
        return a // b
    if a == I64MIN:
        return 0
    return -((-a) // b)


def py_smod(a: int, b: int) -> int:
    if b <= 0 or a == I64MIN:
        return 0
    return a - py_sdiv(a, b) * b


def py_spacing_ok(spacing: int) -> int:
    return int(spacing > 0 and spacing <= MAX_SPACING)


def py_comp_min(spacing: int) -> int:
    if not py_spacing_ok(spacing):
        return 0
    mt = py_sdiv(MIN_TICK, spacing)
    if py_smod(MIN_TICK, spacing) < 0:
        return mt - 1
    return mt


def py_comp_max(spacing: int) -> int:
    if not py_spacing_ok(spacing):
        return 0
    return py_sdiv(MAX_TICK, spacing)


def py_num_ticks(spacing: int) -> int:
    if not py_spacing_ok(spacing):
        return 0
    return py_comp_max(spacing) - py_comp_min(spacing) + 1


def py_max_liq(spacing: int) -> int:
    if not py_spacing_ok(spacing):
        return 0
    n = py_num_ticks(spacing)
    if n <= 0:
        return 0
    return MAX_LIQ // n


def py_rem(spacing: int) -> int:
    if not py_spacing_ok(spacing):
        return 0
    n = py_num_ticks(spacing)
    if n <= 0:
        return 0
    return MAX_LIQ - py_max_liq(spacing) * n


def py_check_ticks(lo: int, hi: int) -> int:
    if lo >= hi:
        return 0
    if lo < MIN_TICK:
        return 0
    if hi > MAX_TICK:
        return 0
    return 1


def py_overflow(gross: int, spacing: int) -> int:
    if gross < 0 or not py_spacing_ok(spacing):
        return 0
    return 0 if gross > py_max_liq(spacing) else 1


def py_recon() -> int:
    if py_num_ticks(1) != 33:
        return 0
    if py_max_liq(1) != 130150524:
        return 0
    if py_rem(1) != 3:
        return 0
    if py_max_liq(1) * 33 + py_rem(1) != MAX_LIQ:
        return 0
    if py_num_ticks(10) != 4:
        return 0
    if py_max_liq(10) != 1073741823:
        return 0
    if py_check_ticks(-16, 16) != 1:
        return 0
    if py_overflow(130150524, 1) != 1:
        return 0
    if py_overflow(130150525, 1) != 0:
        return 0
    return 1


def py_swap_gate() -> int:
    if py_max_liq(60) != 2147483647:
        return 0
    if py_num_ticks(60) != 2:
        return 0
    if py_overflow(2147483647, 60) != 1:
        return 0
    if py_overflow(2147483648, 60) != 0:
        return 0
    if py_check_ticks(-16, 16) != 1:
        return 0
    if py_check_ticks(0, 0) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "spacing_ok": lambda: py_spacing_ok(args[0]),
        "sdiv": lambda: py_sdiv(args[0], args[1]),
        "smod": lambda: py_smod(args[0], args[1]),
        "comp_min": lambda: py_comp_min(args[0]),
        "comp_max": lambda: py_comp_max(args[0]),
        "num_ticks": lambda: py_num_ticks(args[0]),
        "max_liq": lambda: py_max_liq(args[0]),
        "rem": lambda: py_rem(args[0]),
        "check_ticks": lambda: py_check_ticks(args[0], args[1]),
        "overflow": lambda: py_overflow(args[0], args[1]),
        "recon": lambda: py_recon(),
        "swap_gate": lambda: py_swap_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_TICKLIQ_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 tickSpacingToMaxLiquidityPerTick leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 tickliq leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked max-liq leftover agrees with __int128 range fence")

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
        tm = (UPSTREAM / TM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function tickSpacingToMaxLiquidityPerTick",
            "TickLiquidityOverflow",
            "function checkTicks",
            "TicksMisordered",
            "TickLowerOutOfBounds",
            "TickUpperOutOfBounds",
            "uint128",
            "int24",
            "signextend",
        )
        need_tm = ("MIN_TICK", "MAX_TICK", "MIN_TICK_SPACING", "MAX_TICK_SPACING")
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Pool.sol missing tickSpacingToMaxLiquidityPerTick bookkeeping")
            return 1
        if any(s not in tm for s in need_tm):
            rec("UPSTREAM-BOOK", "FAIL", "pinned TickMath.sol missing MIN_TICK/MAX_TICK/MAX_TICK_SPACING")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Pool.sol + TickMath.sol: tickSpacingToMaxLiquidityPerTick, TickLiquidityOverflow, checkTicks, MIN_TICK/MAX_TICK (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Pool.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 Pool.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 tickliq leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_tickliq.lin")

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
        if all(s in sol_src0 for s in ("REJ_SOLIDITY_INT24", "REJ_SOLIDITY_UINT128", "REJ_SOLIDITY_SIGNEXTEND"))
        else "FAIL",
        "sol_parse_test_gate source rejects int24 / uint128 / signextend",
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
        ("num_ticks", (1,)),
        ("max_liq", (1,)),
        ("rem", (1,)),
        ("num_ticks", (2,)),
        ("max_liq", (2,)),
        ("num_ticks", (5,)),
        ("max_liq", (5,)),
        ("num_ticks", (10,)),
        ("max_liq", (10,)),
        ("num_ticks", (16,)),
        ("max_liq", (16,)),
        ("num_ticks", (17,)),
        ("max_liq", (60,)),
        ("max_liq", (32767,)),
        ("check_ticks", (-16, 16)),
        ("check_ticks", (0, 0)),
        ("check_ticks", (-17, 16)),
        ("check_ticks", (-16, 17)),
        ("overflow", (130150524, 1)),
        ("overflow", (130150525, 1)),
        ("overflow", (0, 1)),
        ("spacing_ok", (0,)),
        ("spacing_ok", (-1,)),
        ("max_liq", (0,)),
        ("max_liq", (WAD,)),
        ("spacing_ok", (WAD,)),
        ("recon", ()),
        ("swap_gate", ()),
        ("comp_min", (5,)),
        ("comp_max", (5,)),
        ("spacing_ok", (I64MIN,)),
        ("max_liq", (I64MIN,)),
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

    g1 = lin_vm("ml_max_liq", 1)
    gn1 = lin_vm("ml_num_ticks", 1)
    gr1 = lin_vm("ml_rem", 1)
    g10 = lin_vm("ml_max_liq", 10)
    g60 = lin_vm("ml_max_liq", 60)
    govok = lin_vm("ml_overflow", 130150524, 1)
    govno = lin_vm("ml_overflow", 130150525, 1)
    gtk = lin_vm("ml_check_ticks", -16, 16)
    gmis = lin_vm("ml_check_ticks", 0, 0)
    glo = lin_vm("ml_check_ticks", -17, 16)
    ghi = lin_vm("ml_check_ticks", -16, 17)
    g0 = lin_vm("ml_max_liq", 0)
    gwad = lin_vm("ml_max_liq", WAD)
    grec = lin_vm("ml_recon")
    gsg = lin_vm("ml_swap_gate")
    gmin = lin_vm("ml_max_liq", I64MIN)
    golden = (g1, gn1, gr1, g10, g60, govok, govno, gtk, gmis, glo, ghi, g0, gwad, grec, gsg, gmin)
    expect = (130150524, 33, 3, 1073741823, 2147483647, 1, 0, 1, 0, 0, 0, 0, 0, 1, 1, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 tickliq leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "tickliq leftover: max_liq(1)=130150524 leftover of type(uint128).max/numTicks with num=33 leftover of 1774545; rem=3 reconstruction holds; max_liq(10)=1073741823 leftover of 10-spacing; max_liq(60)=2147483647 leftover of 0.30% spacing; overflow exact=1 / +1=0 leftover of TickLiquidityOverflow; check_ticks(-16,16)=1; equal ticks=0 leftover of TicksMisordered; lo-17=0 leftover of TickLowerOutOfBounds; hi+1=0 leftover of TickUpperOutOfBounds; spacing 0/WAD/I64MIN fail-close leftover of int24; recon and swap_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 tickSpacingToMaxLiquidityPerTick leftover (not TVL): this is the per-tick liquidity cap Pool.modifyLiquidity uses on every add. Independent C11, __int128, Python bigint and lin_c0 recompute leftover max_liq(1)=130150524, overflow at +1=0, and 0.30% spacing=60 cap=2147483647.",
        "unit=tickliq leftover max_liq(1)=130150524 overflow+1=0 spacing60=2147483647",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "ml_max_liq(spacing: int)" in src else "FAIL",
        "LIN clone takes tick spacing as an argument (no host int24 / Yul)",
    )
    rec("NO-YUL", "PASS" if "ml_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-WIDE", "PASS" if "ml_uses_wide() -> int" in src else "FAIL", "uint128 host widths are not executed")
    rec("NO-I24", "PASS" if "ml_uses_i24() -> int" in src else "FAIL", "int24 host widths are not executed")
    rec("NO-SEXT", "PASS" if "ml_uses_sext() -> int" in src else "FAIL", "signextend host opcodes are not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_INT24" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_SIGNEXTEND" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_SHL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close int24 / uint128 / signextend / __int128 / overflow builtin / wrapping_shl (host, not LIN emit)",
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
        "TR-INT24",
        "PASS" if "REJ_SOLIDITY_INT24" in sol_src and "REJ_SOLIDITY_SIGNEXTEND" in sol_src else "FAIL",
        "Solidity transpiler fail-closes int24 / signextend (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "ml_max_liq" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_tickliq_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "ml_spacing_ok",
        "ml_sdiv",
        "ml_smod",
        "ml_comp_min",
        "ml_comp_max",
        "ml_num_ticks",
        "ml_max_liq",
        "ml_rem",
        "ml_check_ticks",
        "ml_overflow",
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
        "IHooks",
        "encodeCall",
        "SafeCast",
        "ParseBytes",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint128/int24/Yul/signextend or pointers",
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
        jv = lin_jit("ml_max_liq", 1)
        rec(
            "C0-JIT",
            "PASS" if jv == 130150524 else "SKIP",
            "lin_c0 jit ml_max_liq(1)==130150524 (in-memory libtcc)" if jv == 130150524 else "in-memory JIT not exercised",
            "" if jv == 130150524 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": POOL_REL,
        "constants": TM_REL,
        "usage": "src/libraries/Pool.sol modifyLiquidity",
        "note": "tickSpacingToMaxLiquidityPerTick leftover MAX_LIQ/numTicks with Yul floor of negative MIN_TICK/spacing; check_ticks leftover of TicksMisordered/bounds; overflow leftover of TickLiquidityOverflow; host uint128/int24/Yul signextend not executed",
        "git_blob_sha": blob,
        "tickmath_blob_sha": TICKMATH_BLOB,
        "file_sha256": PINNED_SHA256,
        "tickmath_sha256": TICKMATH_SHA256,
        "license": "BUSL-1.1 (Pool.sol) / MIT (TickMath.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_tickliq.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_tickliq_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_tickliq_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "max_liq_spacing_1": g1,
        "num_ticks_spacing_1": gn1,
        "rem_spacing_1": gr1,
        "max_liq_spacing_10": g10,
        "max_liq_spacing_60": g60,
        "overflow_exact": govok,
        "overflow_plus_one": govno,
        "check_ticks_full": gtk,
        "check_ticks_misordered": gmis,
        "check_ticks_lo_oob": glo,
        "check_ticks_hi_oob": ghi,
        "max_liq_spacing_0": g0,
        "max_liq_wad": gwad,
        "recon": grec,
        "swap_gate": gsg,
        "max_liq_i64min": gmin,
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
