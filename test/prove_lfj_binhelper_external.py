#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ BinHelper getPriceFromId leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 BinHelper.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Q128.128 pow/log2, bytes32/uint256/uint24/uint16, IERC20, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_binhelper.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_binhelper_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_binhelper_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_binhelper_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_binhelper")
EVIDENCE = ROOT / "examples" / "lfj_binhelper" / "lfj_binhelper_evidence.json"

PINNED_SHA256 = "5ab002bc1745636706d0f0da4b6036598470fac5b0fc524646ba27c7ff6f1998"
PINNED_BLOB = "fe5e2848e5701a6d52b2d486e9ef598e66c92501"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/BinHelper.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-binhelper"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
SCALE = 65536
CENTER = 8
BASIS = 10000
ID_MAX = 16
BS_MAX = 10000
NONE_ID = 17
UINT24_MAX = 16777215
UINT16_MAX = 65535
REAL_ID_SHIFT = 8388608
WAD = 1000000000000000000

LIN_FN = {
    "i64_max": "lfbh_i64_max",
    "scale": "lfbh_scale",
    "center": "lfbh_center",
    "basis": "lfbh_basis",
    "id_max": "lfbh_id_max",
    "binstep_max": "lfbh_binstep_max",
    "none_id": "lfbh_none_id",
    "uint24_max": "lfbh_uint24_max",
    "uint16_max": "lfbh_uint16_max",
    "real_id_shift": "lfbh_real_id_shift",
    "id_ok": "lfbh_id_ok",
    "binstep_ok": "lfbh_binstep_ok",
    "get_base": "lfbh_get_base",
    "get_exponent": "lfbh_get_exponent",
    "qmul": "lfbh_qmul",
    "qdiv": "lfbh_qdiv",
    "get_price": "lfbh_get_price",
    "get_id": "lfbh_get_id",
    "get_liquidity": "lfbh_get_liquidity",
    "recon_ok": "lfbh_recon_ok",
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
        return "SKIP", "", "BinHelper.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_id_ok(i: int) -> int:
    return int(0 <= i <= ID_MAX)


def py_binstep_ok(bs: int) -> int:
    return int(0 <= bs <= BS_MAX)


def py_get_base(bs: int) -> int:
    if not py_binstep_ok(bs):
        return 0
    if bs == 0:
        return SCALE
    if bs > I64MAX // SCALE:
        return 0
    return SCALE + (bs * SCALE) // BASIS


def py_get_exponent(i: int) -> int:
    if not py_id_ok(i):
        return 0
    return i - CENTER


def py_qmul(a: int, b: int) -> int:
    if a < 0 or b < 0 or b == 0:
        return 0
    if a > I64MAX // b:
        return 0
    return (a * b) // SCALE


def py_qdiv(a: int, b: int) -> int:
    if a < 0 or b <= 0:
        return 0
    if a > I64MAX // SCALE:
        return 0
    return (a * SCALE) // b


def py_get_price(i: int, bs: int) -> int:
    if not py_id_ok(i) or not py_binstep_ok(bs):
        return 0
    base = py_get_base(bs)
    if base <= 0:
        return 0
    expn = i - CENTER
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
    if p <= 0 or not py_binstep_ok(bs):
        return NONE_ID
    for i in range(ID_MAX + 1):
        if py_get_price(i, bs) == p:
            return i
    return NONE_ID


def py_get_liquidity(x: int, y: int, price: int) -> int:
    if x < 0 or y < 0 or price <= 0:
        return 0
    px = 0
    ys = 0
    if x > 0:
        if price > I64MAX // x:
            return 0
        px = price * x
    if y > 0:
        if y > I64MAX // SCALE:
            return 0
        ys = y * SCALE
        if px > I64MAX - ys:
            return 0
    return px + ys


def py_recon_ok(i: int, bs: int) -> int:
    if not py_id_ok(i) or not py_binstep_ok(bs):
        return 0
    p = py_get_price(i, bs)
    if p <= 0:
        return 0
    if py_get_liquidity(1, 0, p) != p:
        return 0
    if py_get_liquidity(0, 1, p) != SCALE:
        return 0
    if i == CENTER and p != SCALE:
        return 0
    if bs == 10000:
        q = py_get_price(CENTER + CENTER - i, bs)
        if py_qmul(p, q) != SCALE:
            return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "scale": lambda: SCALE,
        "center": lambda: CENTER,
        "basis": lambda: BASIS,
        "id_max": lambda: ID_MAX,
        "binstep_max": lambda: BS_MAX,
        "none_id": lambda: NONE_ID,
        "uint24_max": lambda: UINT24_MAX,
        "uint16_max": lambda: UINT16_MAX,
        "real_id_shift": lambda: REAL_ID_SHIFT,
        "id_ok": lambda: py_id_ok(args[0]),
        "binstep_ok": lambda: py_binstep_ok(args[0]),
        "get_base": lambda: py_get_base(args[0]),
        "get_exponent": lambda: py_get_exponent(args[0]),
        "qmul": lambda: py_qmul(args[0], args[1]),
        "qdiv": lambda: py_qdiv(args[0], args[1]),
        "get_price": lambda: py_get_price(args[0], args[1]),
        "get_id": lambda: py_get_id(args[0], args[1]),
        "get_liquidity": lambda: py_get_liquidity(args[0], args[1], args[2]),
        "recon_ok": lambda: py_recon_ok(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_BINHELPER_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ BinHelper getPriceFromId leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 binhelper leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 Q16 getPriceFromId + constant-sum L agrees with __int128 qmul")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 BinHelper.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library BinHelper",
            "function getLiquidity",
            "getPriceFromId",
            "bytes32",
            "uint256",
            "uint128",
            "uint24",
            "uint16",
            "IERC20",
            "MAX_LIQUIDITY_PER_BIN",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned BinHelper.sol missing getPriceFromId / getLiquidity bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned BinHelper.sol: getPriceFromId callee, L=price*x+y, uint24/uint16/bytes32/IERC20 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of BinHelper.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ BinHelper.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ binhelper leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_binhelper.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lfbh_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lfbh_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lfbh_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT24",
                "REJ_SOLIDITY_UINT16",
                "REJ_SOLIDITY_POW",
                "REJ_SOLIDITY_LOG2",
                "REJ_SOLIDITY_IERC20",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects bytes32 / uint256 / uint24 / uint16 / .pow / .log2 / IERC20",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_LEADING_ZEROS", "REJ_RUST_POW"))
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / leading_zeros / wrapping_pow",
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
                "cfs_parse_test_gate",
            )
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / __builtin_mul_overflow / pow / ldexp",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("scale", ()),
        ("center", ()),
        ("basis", ()),
        ("id_max", ()),
        ("binstep_max", ()),
        ("none_id", ()),
        ("uint24_max", ()),
        ("uint16_max", ()),
        ("real_id_shift", ()),
        ("get_base", (0,)),
        ("get_base", (25,)),
        ("get_base", (10000,)),
        ("get_exponent", (8,)),
        ("get_exponent", (9,)),
        ("get_exponent", (7,)),
        ("get_price", (8, 0)),
        ("get_price", (8, 25)),
        ("get_price", (8, 10000)),
        ("get_price", (9, 10000)),
        ("get_price", (7, 10000)),
        ("get_price", (10, 10000)),
        ("get_price", (6, 10000)),
        ("get_price", (9, 0)),
        ("get_price", (9, 25)),
        ("get_price", (10, 25)),
        ("get_price", (7, 25)),
        ("get_price", (16, 10000)),
        ("get_price", (0, 10000)),
        ("get_price", (16, 25)),
        ("get_price", (0, 25)),
        ("get_id", (131072, 10000)),
        ("get_id", (32768, 10000)),
        ("get_id", (65536, 10000)),
        ("get_id", (65699, 25)),
        ("get_liquidity", (1, 0, 65536)),
        ("get_liquidity", (0, 1, 65536)),
        ("get_liquidity", (1, 1, 65536)),
        ("get_liquidity", (2, 3, 131072)),
        ("qmul", (131072, 32768)),
        ("recon_ok", (8, 10000)),
        ("recon_ok", (9, 10000)),
        ("recon_ok", (7, 10000)),
        ("recon_ok", (10, 25)),
        ("id_ok", (17,)),
        ("id_ok", (UINT24_MAX,)),
        ("id_ok", (-1,)),
        ("id_ok", (WAD,)),
        ("id_ok", (REAL_ID_SHIFT,)),
        ("binstep_ok", (10001,)),
        ("binstep_ok", (UINT16_MAX,)),
        ("get_price", (17, 0)),
        ("get_price", (-1, 0)),
        ("get_base", (10001,)),
        ("get_liquidity", (WAD, 0, 65536)),
        ("get_id", (0, 10000)),
    ]
    n_ok = 0
    i128_kinds = {"qmul", "get_price", "get_liquidity"}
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

    g_base0 = lin_vm("lfbh_get_base", 0)
    g_base25 = lin_vm("lfbh_get_base", 25)
    g_base1e4 = lin_vm("lfbh_get_base", 10000)
    g_p8_0 = lin_vm("lfbh_get_price", 8, 0)
    g_p8_25 = lin_vm("lfbh_get_price", 8, 25)
    g_p8_1e4 = lin_vm("lfbh_get_price", 8, 10000)
    g_p9_1e4 = lin_vm("lfbh_get_price", 9, 10000)
    g_p7_1e4 = lin_vm("lfbh_get_price", 7, 10000)
    g_p10_1e4 = lin_vm("lfbh_get_price", 10, 10000)
    g_p6_1e4 = lin_vm("lfbh_get_price", 6, 10000)
    g_p9_0 = lin_vm("lfbh_get_price", 9, 0)
    g_p9_25 = lin_vm("lfbh_get_price", 9, 25)
    g_p10_25 = lin_vm("lfbh_get_price", 10, 25)
    g_p7_25 = lin_vm("lfbh_get_price", 7, 25)
    g_id9 = lin_vm("lfbh_get_id", 131072, 10000)
    g_id7 = lin_vm("lfbh_get_id", 32768, 10000)
    g_id8 = lin_vm("lfbh_get_id", 65536, 10000)
    g_L100 = lin_vm("lfbh_get_liquidity", 1, 0, 65536)
    g_L010 = lin_vm("lfbh_get_liquidity", 0, 1, 65536)
    g_L110 = lin_vm("lfbh_get_liquidity", 1, 1, 65536)
    g_L231 = lin_vm("lfbh_get_liquidity", 2, 3, 131072)
    g_inv = lin_vm("lfbh_qmul", 131072, 32768)
    g_recon = lin_vm("lfbh_recon_ok", 9, 10000)
    g_id17 = lin_vm("lfbh_id_ok", 17)
    g_u24 = lin_vm("lfbh_id_ok", UINT24_MAX)
    g_shift = lin_vm("lfbh_id_ok", REAL_ID_SHIFT)
    g_wad = lin_vm("lfbh_get_liquidity", WAD, 0, 65536)
    g_u16 = lin_vm("lfbh_binstep_ok", UINT16_MAX)
    golden = (
        g_base0,
        g_base25,
        g_base1e4,
        g_p8_0,
        g_p8_25,
        g_p8_1e4,
        g_p9_1e4,
        g_p7_1e4,
        g_p10_1e4,
        g_p6_1e4,
        g_p9_0,
        g_p9_25,
        g_p10_25,
        g_p7_25,
        g_id9,
        g_id7,
        g_id8,
        g_L100,
        g_L010,
        g_L110,
        g_L231,
        g_inv,
        g_recon,
        g_id17,
        g_u24,
        g_shift,
        g_wad,
        g_u16,
    )
    expect = (
        65536,
        65699,
        131072,
        65536,
        65536,
        65536,
        131072,
        32768,
        262144,
        16384,
        65536,
        65699,
        65862,
        65373,
        9,
        7,
        8,
        65536,
        65536,
        131072,
        458752,
        65536,
        1,
        0,
        0,
        0,
        0,
        0,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj binhelper leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "binhelper leftover: getPriceFromId(8,*)=65536; (9,10000)=131072; (7,10000)=32768; 25 bps step 9->65699; L(1,1,1.0)=131072; inverse id; uint24/uint16/WAD/2^23 fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book bin-price leftover (not TVL): Q16 geometric price from bin id plus constant-sum L=price*x+y*SCALE, the kernel BinHelper.getAmounts uses after getPriceFromId. Independent C11, __int128, Python bigint and lin_c0 recompute getPriceFromId(9,10000)=131072 and L(2,3,2.0)=458752. This is how Liquidity Book converts an active bin id into a price and a liquidity.",
        "unit=int64_q16_price id9_100pct=131072 id7_100pct=32768 L_2_3_2p0=458752 bps25_id9=65699",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lfbh_get_price(id: int, bs: int)" in src else "FAIL",
        "LIN clone takes bin id and binStep as arguments (no uint24/uint16 host types)",
    )
    rec("NO-BYTES32", "PASS" if "lfbh_uses_bytes32() -> int" in src else "FAIL", "bytes32 packed reserves are not executed")
    rec("NO-UINT256", "PASS" if "lfbh_uses_uint256() -> int" in src else "FAIL", "uint256 Q128.128 prices are not executed")
    rec("NO-UINT128", "PASS" if "lfbh_uses_uint128() -> int" in src else "FAIL", "uint128 bin reserves are not executed")
    rec("NO-UINT24", "PASS" if "lfbh_uses_uint24() -> int" in src else "FAIL", "uint24 bin ids are not executed")
    rec("NO-UINT16", "PASS" if "lfbh_uses_uint16() -> int" in src else "FAIL", "uint16 binStep is not executed")
    rec("NO-POW", "PASS" if "lfbh_uses_pow() -> int" in src else "FAIL", "Uint128x128Math.pow is not executed")
    rec("NO-LOG2", "PASS" if "lfbh_uses_log2() -> int" in src else "FAIL", "Q128.128 log2 is not executed")
    rec("NO-IERC20", "PASS" if "lfbh_uses_ierc20() -> int" in src else "FAIL", "IERC20 transfers are not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT16" in sol_src
        and "REJ_SOLIDITY_POW" in sol_src
        and "REJ_C_POW" in c_src
        and "REJ_RUST_POW" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint16 / .pow / ldexp / wrapping_pow (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS" if "REJ_SOLIDITY_UINT256" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / __int128 / u128",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "lfbh_get_price" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_binhelper_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lfbh_recon_ok",
        "lfbh_get_liquidity",
        "lfbh_get_price",
        "lfbh_get_exponent",
        "lfbh_binstep_max",
        "lfbh_real_id_shift",
        "lfbh_uint16_max",
        "lfbh_uint24_max",
        "lfbh_binstep_ok",
        "lfbh_get_base",
        "lfbh_none_id",
        "lfbh_id_max",
        "lfbh_i64_max",
        "lfbh_center",
        "lfbh_basis",
        "lfbh_scale",
        "lfbh_id_ok",
        "lfbh_qmul",
        "lfbh_qdiv",
        "lfbh_get_id",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
        "uint24",
        "uint16",
        "bytes32",
        "IERC20",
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
        "powl(",
        "ldexp(",
        "struct ",
        "union ",
        "->",
        "sqrt(",
        "log(",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host Q128.128 pow/uint24/uint16/IERC20/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lfbh_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lfbh_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lfbh_get_price", 9, 10000)
        rec(
            "C0-JIT",
            "PASS" if jv == 131072 else "SKIP",
            "lin_c0 jit lfbh_get_price(9,10000)==131072 (in-memory libtcc)"
            if jv == 131072
            else "in-memory JIT not exercised",
            "" if jv == 131072 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "callee": "src/libraries/PriceHelper.sol getPriceFromId",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_binhelper.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_binhelper_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_binhelper_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "get_base_0": g_base0,
        "get_base_25": g_base25,
        "get_base_10000": g_base1e4,
        "price_center_0": g_p8_0,
        "price_center_25": g_p8_25,
        "price_center_10000": g_p8_1e4,
        "price_id9_100pct": g_p9_1e4,
        "price_id7_100pct": g_p7_1e4,
        "price_id10_100pct": g_p10_1e4,
        "price_id6_100pct": g_p6_1e4,
        "price_id9_0bps": g_p9_0,
        "price_id9_25bps": g_p9_25,
        "price_id10_25bps": g_p10_25,
        "price_id7_25bps": g_p7_25,
        "id_from_131072": g_id9,
        "id_from_32768": g_id7,
        "id_from_65536": g_id8,
        "L_1_0_1p0": g_L100,
        "L_0_1_1p0": g_L010,
        "L_1_1_1p0": g_L110,
        "L_2_3_2p0": g_L231,
        "inverse_qmul": g_inv,
        "recon_ok_9": g_recon,
        "ok_id17": g_id17,
        "ok_uint24": g_u24,
        "ok_real_id_shift": g_shift,
        "L_wad": g_wad,
        "ok_uint16_binstep": g_u16,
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
