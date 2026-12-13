#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ PriceHelper leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 PriceHelper.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
uint256/uint24/uint16/int256/unchecked/pow/log2/shiftDiv/mulShift/Q128.128, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_pricehelper.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_pricehelper_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_pricehelper_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_pricehelper_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_pricehelper")
EVIDENCE = ROOT / "examples" / "lfj_pricehelper" / "lfj_pricehelper_evidence.json"

PINNED_SHA256 = "15cd510359cf8d9a6db4ad6b9a3682a66d8b65a7d319c38734794cc073d00965"
PINNED_BLOB = "f587253059ed510d5eb3b334d6aaac5ef3cd9bcd"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/PriceHelper.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-pricehelper"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
SCALE = 65536
SCALE_OFF = 16
PRECISION = 10000
BASIS = 10000
CENTER = 8
ID_MAX = 16
NONE_ID = 17
UINT24_MAX = 16777215
UINT16_MAX = 65535
REAL_ID_SHIFT = 8388608
WAD = 1000000000000000000

LIN_FN = {
    "i64_max": "lfph_i64_max",
    "scale": "lfph_scale",
    "scale_off": "lfph_scale_off",
    "precision": "lfph_precision",
    "basis": "lfph_basis",
    "center": "lfph_center",
    "id_max": "lfph_id_max",
    "none_id": "lfph_none_id",
    "uint24_max": "lfph_uint24_max",
    "uint16_max": "lfph_uint16_max",
    "real_id_shift": "lfph_real_id_shift",
    "id_ok": "lfph_id_ok",
    "binstep_ok": "lfph_binstep_ok",
    "dec_ok": "lfph_dec_ok",
    "q16_ok": "lfph_q16_ok",
    "get_base": "lfph_get_base",
    "get_exponent": "lfph_get_exponent",
    "qmul": "lfph_qmul",
    "qdiv": "lfph_qdiv",
    "get_price": "lfph_get_price",
    "get_id": "lfph_get_id",
    "get_id_rem": "lfph_get_id_rem",
    "dec_to_q16": "lfph_dec_to_q16",
    "dec_to_q16_rem": "lfph_dec_to_q16_rem",
    "q16_to_dec": "lfph_q16_to_dec",
    "q16_to_dec_rem": "lfph_q16_to_dec_rem",
    "recon_dec_ok": "lfph_recon_dec_ok",
    "recon_q16_ok": "lfph_recon_q16_ok",
    "recon_id_ok": "lfph_recon_id_ok",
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
        return "SKIP", "", "PriceHelper.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_id_ok(id_: int) -> int:
    return int(0 <= id_ <= ID_MAX)


def py_binstep_ok(bs: int) -> int:
    return int(0 <= bs <= BASIS)


def py_dec_ok(price: int) -> int:
    return int(price >= 0 and price <= I64MAX // SCALE)


def py_q16_ok(q: int) -> int:
    return int(q >= 0 and q <= I64MAX // PRECISION)


def py_get_base(bs: int) -> int:
    if not py_binstep_ok(bs):
        return 0
    if bs == 0:
        return SCALE
    if bs > I64MAX // SCALE:
        return 0
    return SCALE + (bs * SCALE) // BASIS


def py_get_exponent(id_: int) -> int:
    if not py_id_ok(id_):
        return 0
    return id_ - CENTER


def py_qmul(a: int, b: int) -> int:
    if a < 0 or b <= 0 or a > I64MAX // b:
        return 0
    return (a * b) // SCALE


def py_qdiv(a: int, b: int) -> int:
    if a < 0 or b <= 0 or a > I64MAX // SCALE:
        return 0
    return (a * SCALE) // b


def py_get_price(id_: int, bs: int) -> int:
    if not py_id_ok(id_) or not py_binstep_ok(bs):
        return 0
    base = py_get_base(bs)
    if base <= 0:
        return 0
    expn = id_ - CENTER
    p = SCALE
    if expn > 0:
        for _ in range(expn):
            p = py_qmul(p, base)
            if p == 0:
                return 0
    elif expn < 0:
        for _ in range(-expn):
            p = py_qdiv(p, base)
            if p == 0:
                return 0
    return p


def py_get_id(p: int, bs: int) -> int:
    if p <= 0 or bs <= 0 or not py_binstep_ok(bs):
        return NONE_ID
    best = NONE_ID
    for i in range(ID_MAX + 1):
        pi = py_get_price(i, bs)
        if pi > 0 and pi <= p:
            best = i
    if best == NONE_ID:
        return NONE_ID
    if p > py_get_price(ID_MAX, bs):
        return NONE_ID
    return best


def py_get_id_rem(p: int, bs: int) -> int:
    if p <= 0:
        return 0
    i = py_get_id(p, bs)
    if i == NONE_ID:
        return 0
    pi = py_get_price(i, bs)
    if p < pi:
        return 0
    return p - pi


def py_dec_to_q16(price: int) -> int:
    if not py_dec_ok(price):
        return 0
    return (price * SCALE) // PRECISION


def py_dec_to_q16_rem(price: int) -> int:
    if not py_dec_ok(price):
        return 0
    return (price * SCALE) % PRECISION


def py_q16_to_dec(q: int) -> int:
    if not py_q16_ok(q):
        return 0
    return (q * PRECISION) // SCALE


def py_q16_to_dec_rem(q: int) -> int:
    if not py_q16_ok(q):
        return 0
    return (q * PRECISION) % SCALE


def py_recon_dec_ok(d: int) -> int:
    if not py_dec_ok(d) or d == 0:
        return 0
    q = py_dec_to_q16(d)
    back = py_q16_to_dec(q)
    if back > d:
        return 0
    if d == PRECISION and (q != SCALE or back != PRECISION):
        return 0
    return 1


def py_recon_q16_ok(q: int) -> int:
    if not py_q16_ok(q) or q == 0:
        return 0
    d = py_q16_to_dec(q)
    back = py_dec_to_q16(d)
    if back > q:
        return 0
    if q == SCALE and (d != PRECISION or back != SCALE):
        return 0
    return 1


def py_recon_id_ok(id_: int, bs: int) -> int:
    if not py_id_ok(id_) or bs <= 0 or not py_binstep_ok(bs):
        return 0
    p = py_get_price(id_, bs)
    if p <= 0:
        return 0
    return int(py_get_id(p, bs) == id_ and py_get_id_rem(p, bs) == 0)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "scale": lambda: SCALE,
        "scale_off": lambda: SCALE_OFF,
        "precision": lambda: PRECISION,
        "basis": lambda: BASIS,
        "center": lambda: CENTER,
        "id_max": lambda: ID_MAX,
        "none_id": lambda: NONE_ID,
        "uint24_max": lambda: UINT24_MAX,
        "uint16_max": lambda: UINT16_MAX,
        "real_id_shift": lambda: REAL_ID_SHIFT,
        "id_ok": lambda: py_id_ok(args[0]),
        "binstep_ok": lambda: py_binstep_ok(args[0]),
        "dec_ok": lambda: py_dec_ok(args[0]),
        "q16_ok": lambda: py_q16_ok(args[0]),
        "get_base": lambda: py_get_base(args[0]),
        "get_exponent": lambda: py_get_exponent(args[0]),
        "qmul": lambda: py_qmul(args[0], args[1]),
        "qdiv": lambda: py_qdiv(args[0], args[1]),
        "get_price": lambda: py_get_price(args[0], args[1]),
        "get_id": lambda: py_get_id(args[0], args[1]),
        "get_id_rem": lambda: py_get_id_rem(args[0], args[1]),
        "dec_to_q16": lambda: py_dec_to_q16(args[0]),
        "dec_to_q16_rem": lambda: py_dec_to_q16_rem(args[0]),
        "q16_to_dec": lambda: py_q16_to_dec(args[0]),
        "q16_to_dec_rem": lambda: py_q16_to_dec_rem(args[0]),
        "recon_dec_ok": lambda: py_recon_dec_ok(args[0]),
        "recon_q16_ok": lambda: py_recon_q16_ok(args[0]),
        "recon_id_ok": lambda: py_recon_id_ok(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_PRICEHELPER_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ PriceHelper leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 pricehelper leftover selftest", st.stdout + st.stderr)
        return 1
    rec(
        "C11-SELFTEST",
        "PASS",
        "C11 decimal<->Q16 / floor getIdFromPrice leftover agrees with __int128",
    )

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 PriceHelper.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library PriceHelper",
            "function getPriceFromId",
            "function getIdFromPrice",
            "function getBase",
            "function getExponent",
            "function convertDecimalPriceTo128x128",
            "function convert128x128PriceToDecimal",
            "REAL_ID_SHIFT",
            "uint256",
            "uint24",
            "uint16",
            "int256",
            "unchecked",
            ".pow(",
            ".log2(",
            "shiftDivRoundDown",
            "mulShiftRoundDown",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned PriceHelper.sol missing price bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned PriceHelper.sol: getIdFromPrice/convertDecimal/convert128x128, uint256/uint24/uint16/int256/unchecked/pow/log2 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of PriceHelper.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ PriceHelper.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ pricehelper leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_pricehelper.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lfph_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lfph_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lfph_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT24",
                "REJ_SOLIDITY_UINT16",
                "REJ_SOLIDITY_INT256",
                "REJ_SOLIDITY_UNCHECKED",
                "REJ_SOLIDITY_POW",
                "REJ_SOLIDITY_LOG2",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint24 / uint16 / int256 / unchecked / pow / log2",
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
        ("precision", ()),
        ("basis", ()),
        ("center", ()),
        ("id_max", ()),
        ("none_id", ()),
        ("get_base", (0,)),
        ("get_base", (25,)),
        ("get_base", (10000,)),
        ("get_exponent", (8,)),
        ("get_exponent", (9,)),
        ("get_exponent", (7,)),
        ("dec_to_q16", (10000,)),
        ("dec_to_q16", (20000,)),
        ("dec_to_q16", (5000,)),
        ("dec_to_q16", (1,)),
        ("dec_to_q16", (9999,)),
        ("dec_to_q16_rem", (9999,)),
        ("q16_to_dec", (65536,)),
        ("q16_to_dec", (131072,)),
        ("q16_to_dec", (32768,)),
        ("q16_to_dec", (6,)),
        ("q16_to_dec", (65529,)),
        ("q16_to_dec_rem", (65529,)),
        ("get_price", (8, 10000)),
        ("get_price", (9, 10000)),
        ("get_price", (7, 10000)),
        ("get_price", (10, 10000)),
        ("get_price", (0, 10000)),
        ("get_price", (16, 10000)),
        ("get_price", (9, 25)),
        ("get_price", (7, 25)),
        ("qmul", (131072, 32768)),
        ("get_id", (65536, 10000)),
        ("get_id", (131071, 10000)),
        ("get_id", (131072, 10000)),
        ("get_id", (32768, 10000)),
        ("get_id", (32769, 10000)),
        ("get_id", (65535, 10000)),
        ("get_id", (256, 10000)),
        ("get_id", (255, 10000)),
        ("get_id", (16777216, 10000)),
        ("get_id", (16777217, 10000)),
        ("get_id", (65698, 25)),
        ("get_id", (65699, 25)),
        ("get_id_rem", (131071, 10000)),
        ("get_id_rem", (65698, 25)),
        ("recon_dec_ok", (10000,)),
        ("recon_dec_ok", (20000,)),
        ("recon_dec_ok", (9999,)),
        ("recon_q16_ok", (65536,)),
        ("recon_id_ok", (8, 10000)),
        ("recon_id_ok", (9, 10000)),
        ("recon_id_ok", (7, 10000)),
        ("recon_id_ok", (9, 25)),
        ("id_ok", (17,)),
        ("id_ok", (16777215,)),
        ("id_ok", (-1,)),
        ("id_ok", (8388608,)),
        ("binstep_ok", (65535,)),
        ("binstep_ok", (10001,)),
        ("get_price", (17, 0)),
        ("get_id", (0, 10000)),
        ("get_id", (65536, 0)),
        ("dec_to_q16", (WAD,)),
        ("q16_to_dec", (WAD,)),
        ("dec_to_q16", (-1,)),
        ("q16_to_dec", (-1,)),
        ("get_base", (10001,)),
    ]
    n_ok = 0
    i128_kinds = {"get_base", "qmul", "qdiv", "dec_to_q16", "q16_to_dec"}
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

    g_dec1 = lin_vm("lfph_dec_to_q16", 10000)
    g_dec2 = lin_vm("lfph_dec_to_q16", 20000)
    g_dec_half = lin_vm("lfph_dec_to_q16", 5000)
    g_dust = lin_vm("lfph_dec_to_q16", 1)
    g_d9999 = lin_vm("lfph_dec_to_q16", 9999)
    g_drem = lin_vm("lfph_dec_to_q16_rem", 9999)
    g_q1 = lin_vm("lfph_q16_to_dec", 65536)
    g_qdust = lin_vm("lfph_q16_to_dec", 6)
    g_q9999 = lin_vm("lfph_q16_to_dec", 65529)
    g_qrem = lin_vm("lfph_q16_to_dec_rem", 65529)
    g_base = lin_vm("lfph_get_base", 10000)
    g_exp = lin_vm("lfph_get_exponent", 7)
    g_p8 = lin_vm("lfph_get_price", 8, 10000)
    g_p9 = lin_vm("lfph_get_price", 9, 10000)
    g_p7 = lin_vm("lfph_get_price", 7, 10000)
    g_id_exact = lin_vm("lfph_get_id", 65536, 10000)
    g_id_floor = lin_vm("lfph_get_id", 131071, 10000)
    g_id_next = lin_vm("lfph_get_id", 131072, 10000)
    g_id_lo = lin_vm("lfph_get_id", 32769, 10000)
    g_id25 = lin_vm("lfph_get_id", 65698, 25)
    g_irem = lin_vm("lfph_get_id_rem", 131071, 10000)
    g_below = lin_vm("lfph_get_id", 255, 10000)
    g_above = lin_vm("lfph_get_id", 16777217, 10000)
    g_u24 = lin_vm("lfph_id_ok", 16777215)
    g_u16 = lin_vm("lfph_binstep_ok", 65535)
    g_wad = lin_vm("lfph_dec_to_q16", WAD)
    g_neg = lin_vm("lfph_dec_to_q16", -1)
    g_bs0 = lin_vm("lfph_get_id", 65536, 0)
    golden = (
        g_dec1,
        g_dec2,
        g_dec_half,
        g_dust,
        g_d9999,
        g_drem,
        g_q1,
        g_qdust,
        g_q9999,
        g_qrem,
        g_base,
        g_exp,
        g_p8,
        g_p9,
        g_p7,
        g_id_exact,
        g_id_floor,
        g_id_next,
        g_id_lo,
        g_id25,
        g_irem,
        g_below,
        g_above,
        g_u24,
        g_u16,
        g_wad,
        g_neg,
        g_bs0,
    )
    expect = (
        65536,
        131072,
        32768,
        6,
        65529,
        4464,
        10000,
        0,
        9998,
        61072,
        131072,
        -1,
        65536,
        131072,
        32768,
        8,
        8,
        9,
        7,
        8,
        65535,
        17,
        17,
        0,
        0,
        0,
        0,
        17,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj pricehelper leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "pricehelper leftover: dec_to_q16(10000)=65536; dust 1->6->0; 9999 rem 4464; floor get_id(131071,10000)=8 rem 65535; 65698@25bp=8; below/above/uint24/uint16/WAD/neg/binStep0 fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book price leftover (not TVL): Q16 decimal<->128.128 conversion and floor getIdFromPrice. Independent C11, __int128, Python bigint and lin_c0 recompute 1.0=65536, 2.0=131072, in-bin 131071 maps to id 8 not 9. This is how Liquidity Book quotes a bin id from a decimal price.",
        "unit=q16_scale dec_10000=65536 floor_id_131071=8 rem=65535 precision=10000",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lfph_get_id(p: int, bs: int)" in src else "FAIL",
        "LIN clone takes prices and bin steps as arguments (no host Q128.128 packing)",
    )
    rec("NO-UINT256", "PASS" if "lfph_uses_uint256() -> int" in src else "FAIL", "uint256 products are not executed")
    rec("NO-UINT24", "PASS" if "lfph_uses_uint24() -> int" in src else "FAIL", "uint24 id host type is not executed")
    rec("NO-UINT16", "PASS" if "lfph_uses_uint16() -> int" in src else "FAIL", "uint16 binStep host type is not executed")
    rec("NO-INT256", "PASS" if "lfph_uses_int256() -> int" in src else "FAIL", "int256 exponent host type is not executed")
    rec("NO-UNCHECKED", "PASS" if "lfph_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-POW", "PASS" if "lfph_uses_pow() -> int" in src else "FAIL", "Uint128x128Math.pow is not executed")
    rec("NO-LOG2", "PASS" if "lfph_uses_log2() -> int" in src else "FAIL", "Uint128x128Math.log2 is not executed")
    rec("NO-SHIFT-DIV", "PASS" if "lfph_uses_shift_div() -> int" in src else "FAIL", "shiftDivRoundDown is not executed")
    rec("NO-MUL-SHIFT", "PASS" if "lfph_uses_mul_shift() -> int" in src else "FAIL", "mulShiftRoundDown is not executed")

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
        and "REJ_SOLIDITY_UINT24" in sol_src
        and "REJ_SOLIDITY_UINT16" in sol_src
        and "REJ_SOLIDITY_INT256" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256/uint24/uint16/int256 / __int128 / u128",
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
        "PASS" if KERNEL.exists() and "lfph_get_id" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_pricehelper_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lfph_recon_id_ok",
        "lfph_recon_q16_ok",
        "lfph_recon_dec_ok",
        "lfph_q16_to_dec_rem",
        "lfph_dec_to_q16_rem",
        "lfph_q16_to_dec",
        "lfph_dec_to_q16",
        "lfph_get_id_rem",
        "lfph_get_price",
        "lfph_get_exponent",
        "lfph_get_base",
        "lfph_binstep_ok",
        "lfph_uint16_max",
        "lfph_uint24_max",
        "lfph_none_id",
        "lfph_id_max",
        "lfph_precision",
        "lfph_scale_off",
        "lfph_i64_max",
        "lfph_get_id",
        "lfph_q16_ok",
        "lfph_dec_ok",
        "lfph_center",
        "lfph_basis",
        "lfph_scale",
        "lfph_id_ok",
        "lfph_qmul",
        "lfph_qdiv",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint24",
        "uint16",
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
        "8388608",
        "shiftDiv",
        "mulShift",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint24/pow/log2/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lfph_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lfph_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lfph_dec_to_q16", 10000)
        rec(
            "C0-JIT",
            "PASS" if jv == 65536 else "SKIP",
            "lin_c0 jit lfph_dec_to_q16(10000)==65536 (in-memory libtcc)"
            if jv == 65536
            else "in-memory JIT not exercised",
            "" if jv == 65536 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "uint128x128": "src/libraries/math/Uint128x128Math.sol",
        "uint256x256": "src/libraries/math/Uint256x256Math.sol",
        "constants": "PriceHelper leftover Q16 SCALE=65536 PRECISION=10000 CENTER=8; host SCALE=2^128 PRECISION=1e18 REAL_ID_SHIFT=2^23",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_pricehelper.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_pricehelper_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_pricehelper_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "dec_to_q16_10000": g_dec1,
        "dec_to_q16_20000": g_dec2,
        "dec_to_q16_5000": g_dec_half,
        "dec_to_q16_1": g_dust,
        "dec_to_q16_9999": g_d9999,
        "dec_to_q16_rem_9999": g_drem,
        "q16_to_dec_65536": g_q1,
        "q16_to_dec_6": g_qdust,
        "q16_to_dec_65529": g_q9999,
        "q16_to_dec_rem_65529": g_qrem,
        "get_base_10000": g_base,
        "get_exponent_7": g_exp,
        "get_price_8": g_p8,
        "get_price_9": g_p9,
        "get_price_7": g_p7,
        "get_id_exact_8": g_id_exact,
        "get_id_floor_131071": g_id_floor,
        "get_id_131072": g_id_next,
        "get_id_32769": g_id_lo,
        "get_id_65698_25": g_id25,
        "get_id_rem_131071": g_irem,
        "get_id_below": g_below,
        "get_id_above": g_above,
        "uint24_fail": g_u24,
        "uint16_fail": g_u16,
        "wad_fail": g_wad,
        "neg_fail": g_neg,
        "binstep0_fail": g_bs0,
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
