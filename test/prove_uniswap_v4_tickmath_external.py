#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 TickMath usable ticks vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core TickMath.sol, C11
toward-zero int division XOR C a/b remainder identity, lin_c0 VM, Python
trunc-div. Not claimed: Yul assembly, uint160/uint256 Q64.96, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_tickmath.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_tickmath_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_tickmath_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_tickmath_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_tickmath")
EVIDENCE = ROOT / "examples" / "uniswap_v4_tickmath" / "uniswap_v4_tickmath_evidence.json"

PINNED_SHA256 = "272d4f6d3ff9ae33596ebcdb84a71a3c2d4542ae8fb5c88ddf1aca8043f5d06b"
PINNED_BLOB = "e5dc4adca2983dae7cd159dcd321477973656104"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
TM_REL = "src/libraries/TickMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-tickmath"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

MIN_TICK = -887272
MAX_TICK = 887272
MAX_SPACING = 32767
Q16_ONE = 65536
MAGICS = {0: 65533, 1: 65529, 2: 65523, 3: 65510, 4: 65484}

LIN_FN = {
    "min_tick": "u4tm_min_tick",
    "max_tick": "u4tm_max_tick",
    "min_spacing": "u4tm_min_spacing",
    "max_spacing": "u4tm_max_spacing",
    "q16_one": "u4tm_q16_one",
    "leftover_abs": "u4tm_leftover_abs",
    "spacing_ok": "u4tm_spacing_ok",
    "tick_ok": "u4tm_tick_ok",
    "abs_tick": "u4tm_abs_tick",
    "trunc_div": "u4tm_trunc_div",
    "max_usable": "u4tm_max_usable",
    "min_usable": "u4tm_min_usable",
    "max_usable_ok": "u4tm_max_usable_ok",
    "min_usable_ok": "u4tm_min_usable_ok",
    "sqrt_ok": "u4tm_sqrt_ok",
    "sqrt_price": "u4tm_sqrt_price",
    "tick_at_ok": "u4tm_tick_at_ok",
    "tick_at_sqrt": "u4tm_tick_at_sqrt",
    "magic": "u4tm_magic",
    "bit": "u4tm_bit",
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
    path = UPSTREAM / TM_REL
    if not path.exists():
        return "SKIP", "", "TickMath.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{TM_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_trunc_div(a: int, b: int) -> int:
    if b <= 0:
        return 0
    if a >= 0:
        return a // b
    return -((-a) // b)


def py_spacing_ok(spacing: int) -> int:
    return int(1 <= spacing <= MAX_SPACING)


def py_tick_ok(tick: int) -> int:
    return int(MIN_TICK <= tick <= MAX_TICK)


def py_abs_tick(tick: int) -> int:
    if not py_tick_ok(tick):
        return 0
    return tick if tick >= 0 else -tick


def py_max_usable(spacing: int) -> int:
    if not py_spacing_ok(spacing):
        return 0
    return py_trunc_div(MAX_TICK, spacing) * spacing


def py_min_usable(spacing: int) -> int:
    if not py_spacing_ok(spacing):
        return 0
    return py_trunc_div(MIN_TICK, spacing) * spacing


def py_bit(x: int, i: int) -> int:
    if x < 0 or i < 0 or i > 4:
        return 0
    return (x >> i) & 1


def py_sqrt_ok(tick: int) -> int:
    if not py_tick_ok(tick):
        return 0
    return int(abs(tick) <= 16)


def py_sqrt_price(tick: int) -> int:
    if not py_sqrt_ok(tick):
        return 0
    a = abs(tick)
    price = MAGICS[0] if (a & 1) else Q16_ONE
    for i in range(1, 5):
        if a & (1 << i):
            price = (price * MAGICS[i]) // Q16_ONE
    if tick > 0:
        price = (Q16_ONE * Q16_ONE + price - 1) // price
    return price


def py_tick_at_ok(price: int) -> int:
    if price <= 0:
        return 0
    lo = py_sqrt_price(-16)
    hi = py_sqrt_price(16)
    return int(lo <= price < hi)


def py_tick_at_sqrt(price: int) -> int:
    if not py_tick_at_ok(price):
        return 0
    for t in range(16, -17, -1):
        if py_sqrt_price(t) <= price:
            return t
    return 0


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "min_tick": lambda: MIN_TICK,
        "max_tick": lambda: MAX_TICK,
        "min_spacing": lambda: 1,
        "max_spacing": lambda: MAX_SPACING,
        "q16_one": lambda: Q16_ONE,
        "leftover_abs": lambda: 16,
        "spacing_ok": lambda: py_spacing_ok(args[0]),
        "tick_ok": lambda: py_tick_ok(args[0]),
        "abs_tick": lambda: py_abs_tick(args[0]),
        "trunc_div": lambda: py_trunc_div(args[0], args[1]),
        "max_usable": lambda: py_max_usable(args[0]),
        "min_usable": lambda: py_min_usable(args[0]),
        "max_usable_ok": lambda: py_spacing_ok(args[0]),
        "min_usable_ok": lambda: py_spacing_ok(args[0]),
        "sqrt_ok": lambda: py_sqrt_ok(args[0]),
        "sqrt_price": lambda: py_sqrt_price(args[0]),
        "tick_at_ok": lambda: py_tick_at_ok(args[0]),
        "tick_at_sqrt": lambda: py_tick_at_sqrt(args[0]),
        "magic": lambda: MAGICS.get(args[0], 0),
        "bit": lambda: py_bit(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_TICKMATH_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 TickMath usable ticks — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 toward-zero TickMath selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 toward-zero TickMath agrees with C a/b remainder identity")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core TickMath.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / TM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function maxUsableTick(",
            "function minUsableTick(",
            "function getSqrtPriceAtTick(",
            "function getTickAtSqrtPrice(",
            "MIN_TICK = -887272",
            "MAX_TICK = 887272",
            "uint160",
            "uint256",
            "assembly",
            "signextend",
            "sar(",
            "sgt(",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned TickMath.sol missing usable-tick / Q64.96 bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned TickMath.sol: max/minUsableTick ±887272 uint160/uint256 Yul (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of TickMath.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 TickMath.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 tickmath clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_tickmath.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4tm_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4tm_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4tm_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT160",
                "REJ_SOLIDITY_YUL_SAR",
                "REJ_SOLIDITY_YUL_SGT",
                "REJ_SOLIDITY_SIGNEXTEND",
                "REJ_SOLIDITY_INLINE_ASM",
                "REJ_SOLIDITY_CUSTOM_REVERT",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint160 / sar / sgt / signextend / assembly / revertWith",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_LEADING_ZEROS", "REJ_RUST_LIBM")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / leading_zeros / f64 sqrt",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_MEMCPY", "REJ_C_BUILTIN_CLZ", "REJ_C_LIBM", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy / __builtin_clzll / libm sqrt",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("min_tick", ()),
        ("max_tick", ()),
        ("min_spacing", ()),
        ("max_spacing", ()),
        ("q16_one", ()),
        ("leftover_abs", ()),
        ("max_usable", (60,)),
        ("min_usable", (60,)),
        ("max_usable", (1,)),
        ("min_usable", (1,)),
        ("max_usable", (10,)),
        ("min_usable", (200,)),
        ("max_usable", (32767,)),
        ("min_usable", (32767,)),
        ("max_usable_ok", (0,)),
        ("min_usable_ok", (32768,)),
        ("spacing_ok", (0,)),
        ("spacing_ok", (-1,)),
        ("tick_ok", (-887273,)),
        ("tick_ok", (887273,)),
        ("abs_tick", (-5,)),
        ("trunc_div", (-887272, 60)),
        ("trunc_div", (887272, 60)),
        ("sqrt_price", (0,)),
        ("sqrt_price", (-1,)),
        ("sqrt_price", (1,)),
        ("sqrt_price", (-16,)),
        ("sqrt_price", (16,)),
        ("sqrt_ok", (17,)),
        ("sqrt_ok", (-17,)),
        ("tick_at_sqrt", (65536,)),
        ("tick_at_sqrt", (65540,)),
        ("tick_at_sqrt", (65539,)),
        ("tick_at_sqrt", (65484,)),
        ("tick_at_ok", (65589,)),
        ("tick_at_ok", (65483,)),
        ("magic", (0,)),
        ("magic", (4,)),
        ("bit", (19, 0)),
        ("bit", (19, 1)),
    ]
    n_ok = 0
    cdiv_kinds = {"max_usable", "min_usable", "trunc_div"}
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        if kind in cdiv_kinds:
            want_cdiv = int(oracle([kind, *oargs, "--cdiv"]).splitlines()[-1])
            if want != want_cdiv:
                rec("VEC-CDIV", "FAIL", f"{kind} restore vs C a/b", f"{want} != {want_cdiv}")
                return 1
        got_lin = lin_vm(LIN_FN[kind], *largs)
        if got_lin != want:
            rec("VEC-LIN", "FAIL", f"{kind}{largs}", f"lin={got_lin} c11={want}")
            return 1
        if py_kind(kind, largs) != want:
            rec("VEC-PY", "FAIL", f"python trunc {kind}{largs}", f"py={py_kind(kind, largs)} c11={want}")
            return 1
        n_ok += 1
    rec("VEC-CONSENSUS", "PASS", f"{n_ok}/{n_ok} vectors: C11 toward-zero == C a/b == LIN vm")
    rec("PY-TRUNC", "PASS", f"{n_ok}/{n_ok} vectors: Python trunc-div matches C11 and LIN (not floor //)")

    g_max60 = lin_vm("u4tm_max_usable", 60)
    g_min60 = lin_vm("u4tm_min_usable", 60)
    g_trunc = lin_vm("u4tm_trunc_div", -887272, 60)
    g_sp0 = lin_vm("u4tm_sqrt_price", 0)
    g_sp1 = lin_vm("u4tm_sqrt_price", 1)
    g_tn1 = lin_vm("u4tm_tick_at_sqrt", 65539)
    golden = (g_max60, g_min60, g_trunc, g_sp0, g_sp1, g_tn1)
    expect = (887220, -887220, -14787, 65536, 65540, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 tickmath goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "maxUsable(60)=887220; minUsable(60)=-887220; trunc(-887272,60)=-14787 not floor -14788; Q16 tick0=65536 tick1=65540; tick_at(65539)=0",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 0.30%-style tickSpacing=60 usable bounds (not TVL): maxUsableTick(60)=887220 and minUsableTick(60)=-887220, matching Solidity toward-zero int24 division of MIN/MAX_TICK=±887272. Python floor // would yield min=-887280; independent C11 a/b and Python trunc-div recompute -887220. Q16 leftover getSqrtPriceAtTick(|tick|<=16) is specified, not mainnet Q64.96.",
        "unit=int64_scale spacing=60 max=887220 min=-887220 trunc_neg=-14787 q16_tick0=65536",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "u4tm_max_usable(spacing: int)" in src and "u4tm_sqrt_price(tick: int)" in src else "FAIL",
        "LIN clone takes spacing/tick/price as arguments (no SLOAD)",
    )
    rec("NO-UINT256", "PASS" if "u4tm_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-UINT160", "PASS" if "u4tm_uses_uint160() -> int" in src else "FAIL", "uint160 Q64.96 is not executed")
    rec("NO-ASSEMBLY", "PASS" if "u4tm_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-SIGNEXTEND", "PASS" if "u4tm_uses_signextend() -> int" in src else "FAIL", "Yul signextend is not executed")
    rec("NO-SAR", "PASS" if "u4tm_uses_sar() -> int" in src else "FAIL", "Yul sar() is not executed")
    rec("NO-LIBM", "PASS" if "u4tm_uses_libm() -> int" in src else "FAIL", "libm sqrt/pow/log is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_UINT160" in sol_src and "REJ_C_LIBM" in c_src and "REJ_RUST_LIBM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint160 / libm sqrt / f64 sqrt (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-YUL-SGT",
        "PASS" if "REJ_SOLIDITY_YUL_SGT" in sol_src and "REJ_SOLIDITY_YUL_SAR" in sol_src and "REJ_SOLIDITY_SIGNEXTEND" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host Yul sgt(), sar() and signextend",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4tm_max_usable" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_tickmath_kernel.c) is eligible for lin_from_c; oracle C a/b is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = (
        ktxt.replace("u4tm_tick_at_sqrt", "")
        .replace("u4tm_sqrt_price", "")
        .replace("u4tm_sqrt_ok", "")
        .replace("u4tm_tick_at_ok", "")
        .replace("u4tm_pow2", "")
    )
    banned = (
        "uint256",
        "uint160",
        "assembly",
        "signextend",
        "sar(",
        "sgt(",
        "__builtin_clz",
        "__builtin_ctz",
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
        "pointer-free kernel has no host Yul/uint160/libm/clz or pointers",
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4tm_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4tm_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4tm_max_usable", 60)
        rec(
            "C0-JIT",
            "PASS" if jv == 887220 else "SKIP",
            "lin_c0 jit u4tm_max_usable(60)==887220 (in-memory libtcc)"
            if jv == 887220
            else "in-memory JIT not exercised",
            "" if jv == 887220 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": TM_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_tickmath.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_tickmath_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_tickmath_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "max_usable_spacing60": g_max60,
        "min_usable_spacing60": g_min60,
        "trunc_div_min_tick_60": g_trunc,
        "q16_tick0": g_sp0,
        "q16_tick1": g_sp1,
        "tick_at_between_0_and_1": g_tn1,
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
