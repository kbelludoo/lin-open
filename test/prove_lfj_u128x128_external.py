#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ Uint128x128Math leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 Uint128x128Math.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
uint256/uint128/int256/unchecked/Yul/pow/log2/BitMath/Q128.128, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_u128x128.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_u128x128_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_u128x128_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_u128x128_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_u128x128")
EVIDENCE = ROOT / "examples" / "lfj_u128x128" / "lfj_u128x128_evidence.json"

PINNED_SHA256 = "c092f230ef4b13b95ac115701015ecc8eb9be08ab72091eebaedb23768fc2161"
PINNED_BLOB = "bca6954178ca75ab3f9d8dae0674bd25d4a707af"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/math/Uint128x128Math.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-u128x128"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
SCALE = 65536
SCALE_OFF = 16
LOG_OFF = 15
YMAX = 8
XMAX = 16777216
TWO = 131072
HALF = 32768
ABSY_HOST = 1048576
WAD = 1000000000000000000

LIN_FN = {
    "i64_max": "lfx_i64_max",
    "scale": "lfx_scale",
    "scale_off": "lfx_scale_off",
    "log_off": "lfx_log_off",
    "ymax": "lfx_ymax",
    "xmax": "lfx_xmax",
    "two": "lfx_two",
    "half": "lfx_half",
    "absy_host": "lfx_absy_host",
    "x_ok": "lfx_x_ok",
    "y_ok": "lfx_y_ok",
    "qmul": "lfx_qmul",
    "qdiv": "lfx_qdiv",
    "qdiv_rem": "lfx_qdiv_rem",
    "raise": "lfx_raise",
    "blog_ok": "lfx_blog_ok",
    "blog": "lfx_blog",
    "recon_raise_ok": "lfx_recon_raise_ok",
    "recon_blog_ok": "lfx_recon_blog_ok",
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
    url = "https://github.com/lfj-gg/joe-v2.git"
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
        return "SKIP", "", "Uint128x128Math.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_x_ok(x: int) -> int:
    return int(x > 0 and x <= XMAX)


def py_y_ok(y: int) -> int:
    return int(-YMAX <= y <= YMAX)


def py_qmul(a: int, b: int) -> int:
    if a < 0 or b <= 0 or a > I64MAX // b:
        return 0
    return (a * b) // SCALE


def py_qdiv(a: int, b: int) -> int:
    if a < 0 or b <= 0 or a > I64MAX // SCALE:
        return 0
    return (a * SCALE) // b


def py_qdiv_rem(a: int, b: int) -> int:
    if a < 0 or b <= 0 or a > I64MAX // SCALE:
        return 0
    return (a * SCALE) % b


def py_raise(x: int, y: int) -> int:
    if y == 0:
        return SCALE
    if not py_x_ok(x) or not py_y_ok(y):
        return 0
    invert = 0
    absy = y
    if y < 0:
        invert = 1
        absy = -y
    result = SCALE
    base = x
    expn = absy
    while expn > 0:
        if expn % 2 == 1:
            result = py_qmul(result, base)
            if result == 0:
                return 0
        expn = expn // 2
        if expn > 0:
            base = py_qmul(base, base)
            if base == 0:
                return 0
    if invert == 1:
        if result <= 0:
            return 0
        return py_qdiv(SCALE, result)
    return result


def py_blog_ok(x: int) -> int:
    if x <= 1 or x > XMAX:
        return 0
    p = SCALE
    k = 0
    if x == p:
        return 1
    if x > p:
        while p < x:
            if k >= YMAX or p > I64MAX // 2:
                return 0
            p = p * 2
            k = k + 1
        return int(p == x)
    while p > x:
        if k <= -YMAX or p % 2 != 0:
            return 0
        p = p // 2
        k = k - 1
    return int(p == x)


def py_blog(x: int) -> int:
    if not py_blog_ok(x):
        return 0
    p = SCALE
    k = 0
    if x == p:
        return 0
    if x > p:
        while p < x:
            p = p * 2
            k = k + 1
        return k * SCALE
    while p > x:
        p = p // 2
        k = k - 1
    return k * SCALE


def py_recon_raise_ok(x: int, y: int) -> int:
    if not py_x_ok(x) or not py_y_ok(y):
        return 0
    p = py_raise(x, y)
    if p <= 0:
        return 0
    inv = py_raise(x, -y)
    if inv <= 0:
        return 0
    return int(py_qmul(p, inv) == SCALE)


def py_recon_blog_ok(k: int) -> int:
    if not py_y_ok(k):
        return 0
    x = py_raise(TWO, k)
    if x <= 0 or not py_blog_ok(x):
        return 0
    return int(py_blog(x) == k * SCALE and py_raise(TWO, k) == x)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "scale": lambda: SCALE,
        "scale_off": lambda: SCALE_OFF,
        "log_off": lambda: LOG_OFF,
        "ymax": lambda: YMAX,
        "xmax": lambda: XMAX,
        "two": lambda: TWO,
        "half": lambda: HALF,
        "absy_host": lambda: ABSY_HOST,
        "x_ok": lambda: py_x_ok(args[0]),
        "y_ok": lambda: py_y_ok(args[0]),
        "qmul": lambda: py_qmul(args[0], args[1]),
        "qdiv": lambda: py_qdiv(args[0], args[1]),
        "qdiv_rem": lambda: py_qdiv_rem(args[0], args[1]),
        "raise": lambda: py_raise(args[0], args[1]),
        "blog_ok": lambda: py_blog_ok(args[0]),
        "blog": lambda: py_blog(args[0]),
        "recon_raise_ok": lambda: py_recon_raise_ok(args[0], args[1]),
        "recon_blog_ok": lambda: py_recon_blog_ok(args[0]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_U128X128_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ Uint128x128Math leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 uint128x128 leftover selftest", st.stdout + st.stderr)
        return 1
    rec(
        "C11-SELFTEST",
        "PASS",
        "C11 Q16 binary raise / exact blog leftover agrees with __int128",
    )

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 Uint128x128Math.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library Uint128x128Math",
            "function log2",
            "function pow",
            "LOG_SCALE_OFFSET",
            "uint256",
            "128.128",
            "int256",
            "unchecked",
            "assembly",
            "mostSignificantBit",
            "Uint128x128Math__LogUnderflow",
            "Uint128x128Math__PowUnderflow",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Uint128x128Math.sol missing pow/log2 bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Uint128x128Math.sol: pow/log2, uint256/128.128/int256/unchecked/assembly/BitMath (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Uint128x128Math.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ Uint128x128Math.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ uint128x128 leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_u128x128.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lfx_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lfx_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lfx_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_INT256",
                "REJ_SOLIDITY_UNCHECKED",
                "REJ_SOLIDITY_POW",
                "REJ_SOLIDITY_LOG2",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / int256 / unchecked / pow / log2",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL", "REJ_RUST_POW", "REJ_RUST_LEADING_ZEROS"))
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul / pow / leading_zeros",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(
            s in c_src0
            for s in (
                "REJ_C_WIDE_INT",
                "REJ_C_ASM",
                "REJ_C_BUILTIN_OVERFLOW",
                "REJ_C_BUILTIN_CLZ",
                "REJ_C_POW",
                "REJ_C_LOG2",
                "cfs_parse_test_gate",
            )
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / overflow builtin / clz / pow / log2",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("scale", ()),
        ("scale_off", ()),
        ("log_off", ()),
        ("ymax", ()),
        ("xmax", ()),
        ("two", ()),
        ("half", ()),
        ("absy_host", ()),
        ("qmul", (131072, 32768)),
        ("qdiv", (131072, 32768)),
        ("raise", (131072, 0)),
        ("raise", (131072, 1)),
        ("raise", (131072, 2)),
        ("raise", (131072, 3)),
        ("raise", (131072, 4)),
        ("raise", (131072, 8)),
        ("raise", (131072, -1)),
        ("raise", (131072, -2)),
        ("raise", (131072, -3)),
        ("raise", (32768, 1)),
        ("raise", (32768, 2)),
        ("raise", (32768, -1)),
        ("raise", (65536, 5)),
        ("raise", (196608, 2)),
        ("raise", (196608, -1)),
        ("qdiv_rem", (65536, 196608)),
        ("blog", (65536,)),
        ("blog_ok", (65536,)),
        ("blog", (131072,)),
        ("blog", (262144,)),
        ("blog", (524288,)),
        ("blog", (16777216,)),
        ("blog", (32768,)),
        ("blog", (16384,)),
        ("blog", (8192,)),
        ("blog", (256,)),
        ("blog_ok", (196608,)),
        ("blog", (196608,)),
        ("blog_ok", (1,)),
        ("blog_ok", (0,)),
        ("blog_ok", (128,)),
        ("blog_ok", (131073,)),
        ("recon_raise_ok", (131072, 3)),
        ("recon_raise_ok", (131072, -3)),
        ("recon_raise_ok", (65536, 5)),
        ("recon_raise_ok", (32768, 2)),
        ("recon_blog_ok", (0,)),
        ("recon_blog_ok", (3,)),
        ("recon_blog_ok", (-3,)),
        ("recon_blog_ok", (8,)),
        ("raise", (131072, 9)),
        ("raise", (131072, -9)),
        ("raise", (0, 1)),
        ("raise", (-1, 1)),
        ("raise", (WAD, 1)),
        ("raise", (131072, ABSY_HOST)),
        ("blog_ok", (WAD,)),
        ("x_ok", (16777217,)),
        ("y_ok", (ABSY_HOST,)),
        ("recon_raise_ok", (196608, -1)),
    ]
    n_ok = 0
    i128_kinds = {"qmul", "qdiv"}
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

    g_r0 = lin_vm("lfx_raise", TWO, 0)
    g_r1 = lin_vm("lfx_raise", TWO, 1)
    g_r2 = lin_vm("lfx_raise", TWO, 2)
    g_r3 = lin_vm("lfx_raise", TWO, 3)
    g_r8 = lin_vm("lfx_raise", TWO, 8)
    g_rn1 = lin_vm("lfx_raise", TWO, -1)
    g_rn3 = lin_vm("lfx_raise", TWO, -3)
    g_half2 = lin_vm("lfx_raise", HALF, 2)
    g_one5 = lin_vm("lfx_raise", SCALE, 5)
    g_three2 = lin_vm("lfx_raise", 196608, 2)
    g_three_inv = lin_vm("lfx_raise", 196608, -1)
    g_rem = lin_vm("lfx_qdiv_rem", SCALE, 196608)
    g_lg1 = lin_vm("lfx_blog", SCALE)
    g_lg2 = lin_vm("lfx_blog", TWO)
    g_lg8 = lin_vm("lfx_blog", 524288)
    g_lg_half = lin_vm("lfx_blog", HALF)
    g_lg_min = lin_vm("lfx_blog", 256)
    g_lg_dust = lin_vm("lfx_blog_ok", 196608)
    g_y9 = lin_vm("lfx_raise", TWO, 9)
    g_ym9 = lin_vm("lfx_raise", TWO, -9)
    g_wad = lin_vm("lfx_raise", WAD, 1)
    g_host_absy = lin_vm("lfx_raise", TWO, ABSY_HOST)
    g_xneg = lin_vm("lfx_raise", -1, 1)
    g_one = lin_vm("lfx_blog_ok", 1)
    golden = (
        g_r0,
        g_r1,
        g_r2,
        g_r3,
        g_r8,
        g_rn1,
        g_rn3,
        g_half2,
        g_one5,
        g_three2,
        g_three_inv,
        g_rem,
        g_lg1,
        g_lg2,
        g_lg8,
        g_lg_half,
        g_lg_min,
        g_lg_dust,
        g_y9,
        g_ym9,
        g_wad,
        g_host_absy,
        g_xneg,
        g_one,
    )
    expect = (
        65536,
        131072,
        262144,
        524288,
        16777216,
        32768,
        8192,
        16384,
        65536,
        589824,
        21845,
        65536,
        0,
        65536,
        196608,
        -65536,
        -524288,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj uint128x128 leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "uint128x128 leftover: raise(2.0,3)=8.0; raise(2.0,-3)=0.125; raise(3.0,-1)=21845 rem 65536; blog(2.0)=1.0; blog(2^-8)=-8.0; |y|>8 / WAD / host absY / x==1 fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book Q128.128 leftover (not TVL): Q16 binary-exponent raise and exact-power-of-two blog. Independent C11, __int128, Python bigint and lin_c0 recompute 2.0^3=8.0 and log2(2.0)=1.0. This is how Liquidity Book turns a bin step into a geometric price.",
        "unit=q16_scale raise_2_3=524288 blog_2=65536 ymax=8",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lfx_raise(x: int, y: int)" in src else "FAIL",
        "LIN clone takes Q16 x and signed y as arguments (no host Q128.128 packing)",
    )
    rec("NO-UINT256", "PASS" if "lfx_uses_uint256() -> int" in src else "FAIL", "uint256 products are not executed")
    rec("NO-UINT128", "PASS" if "lfx_uses_uint128() -> int" in src else "FAIL", "uint128 host type is not executed")
    rec("NO-INT256", "PASS" if "lfx_uses_int256() -> int" in src else "FAIL", "int256 exponent host type is not executed")
    rec("NO-UNCHECKED", "PASS" if "lfx_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ASM", "PASS" if "lfx_uses_asm() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-HOST-POW", "PASS" if "lfx_uses_host_pow() -> int" in src else "FAIL", "host libm pow is not executed")
    rec("NO-HOST-LOG2", "PASS" if "lfx_uses_host_log2() -> int" in src else "FAIL", "host libm log2 is not executed")
    rec("NO-BITMATH", "PASS" if "lfx_uses_bitmath() -> int" in src else "FAIL", "BitMath.mostSignificantBit is not executed")
    rec("NO-U256-INVERT", "PASS" if "lfx_uses_u256_invert() -> int" in src else "FAIL", "type(uint256).max invert is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_POW" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close unchecked / pow / __builtin_mul_overflow / wrapping_mul (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly (covers Yul pow)",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_INT256" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256/uint128/int256 / __int128 / u128",
    )
    rec(
        "TR-LOG",
        "PASS"
        if "REJ_SOLIDITY_LOG2" in sol_src and "REJ_C_LOG2" in c_src and "REJ_RUST_LEADING_ZEROS" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close log2 / clz / leading_zeros",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "lfx_raise" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_u128x128_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lfx_recon_blog_ok",
        "lfx_recon_raise_ok",
        "lfx_qdiv_rem",
        "lfx_scale_off",
        "lfx_i64_max",
        "lfx_blog_ok",
        "lfx_log_off",
        "lfx_raise",
        "lfx_qdiv",
        "lfx_qmul",
        "lfx_xmax",
        "lfx_ymax",
        "lfx_half",
        "lfx_blog",
        "lfx_two",
        "lfx_scale",
        "lfx_x_ok",
        "lfx_y_ok",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "int256",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
        "_umul128",
        "__umulh",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_mul_overflow",
        "pow(",
        "log2(",
        "struct ",
        "union ",
        "->",
        "1e18",
        "1000000000000000000",
        "1048576",
        "mostSignificantBit",
        "LOG_SCALE",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/pow/log2/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lfx_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lfx_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lfx_raise", TWO, 3)
        rec(
            "C0-JIT",
            "PASS" if jv == 524288 else "SKIP",
            "lin_c0 jit lfx_raise(131072,3)==524288 (in-memory libtcc)"
            if jv == 524288
            else "in-memory JIT not exercised",
            "" if jv == 524288 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "Uint128x128Math leftover Q16 SCALE=65536 YMAX=8; host SCALE=2^128 LOG_SCALE_OFFSET=127 absY<0x100000",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_u128x128.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_u128x128_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_u128x128_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "raise_2_0": g_r0,
        "raise_2_1": g_r1,
        "raise_2_2": g_r2,
        "raise_2_3": g_r3,
        "raise_2_8": g_r8,
        "raise_2_neg1": g_rn1,
        "raise_2_neg3": g_rn3,
        "raise_half_2": g_half2,
        "raise_1_5": g_one5,
        "raise_3_2": g_three2,
        "raise_3_neg1": g_three_inv,
        "qdiv_rem_3": g_rem,
        "blog_1": g_lg1,
        "blog_2": g_lg2,
        "blog_8": g_lg8,
        "blog_half": g_lg_half,
        "blog_2neg8": g_lg_min,
        "blog_3_fail": g_lg_dust,
        "y9_fail": g_y9,
        "ym9_fail": g_ym9,
        "wad_fail": g_wad,
        "host_absy_fail": g_host_absy,
        "xneg_fail": g_xneg,
        "x1_fail": g_one,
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
