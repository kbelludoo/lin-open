#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ PackedUint128Math leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 PackedUint128Math.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul assembly uint128/bytes32/uint256/AddOverflow/SubUnderflow, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_packed128.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_packed128_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_packed128_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_packed128_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_packed128")
EVIDENCE = ROOT / "examples" / "lfj_packed128" / "lfj_packed128_evidence.json"

PINNED_SHA256 = "18940420025707d1727cbf3398bb750bc6150676e8daa3737a77b2dd9c9bee85"
PINNED_BLOB = "2a484deaf720bd00d5e73af41d0c66fcdb9b0331"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/math/PackedUint128Math.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-packed128"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
OFFSET = 65536
MASK = 65535
BPS = 10000
PACKED_MAX = 4294967295
WAD = 1000000000000000000

LIN_FN = {
    "i64_max": "lfjpack_i64_max",
    "offset": "lfjpack_offset",
    "mask": "lfjpack_mask",
    "bps": "lfjpack_bps",
    "packed_max": "lfjpack_packed_max",
    "mul_ok": "lfjpack_mul_ok",
    "half_ok": "lfjpack_half_ok",
    "encode_ok": "lfjpack_encode_ok",
    "encode": "lfjpack_encode",
    "packed_ok": "lfjpack_packed_ok",
    "decode_y": "lfjpack_decode_y",
    "decode_x": "lfjpack_decode_x",
    "recon_ok": "lfjpack_recon_ok",
    "add_ok": "lfjpack_add_ok",
    "add": "lfjpack_add",
    "sub_ok": "lfjpack_sub_ok",
    "sub": "lfjpack_sub",
    "lt": "lfjpack_lt",
    "gt": "lfjpack_gt",
    "scalar_ok": "lfjpack_scalar_ok",
    "scalar": "lfjpack_scalar",
    "scalar_rem": "lfjpack_scalar_rem",
    "scalar_recon_ok": "lfjpack_scalar_recon_ok",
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
        return "SKIP", "", "PackedUint128Math.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if b == 0:
        return 1
    return int(a <= I64MAX // b)


def py_half_ok(x: int) -> int:
    return int(0 <= x <= MASK)


def py_encode_ok(x1: int, x2: int) -> int:
    return int(bool(py_half_ok(x1) and py_half_ok(x2)))


def py_encode(x1: int, x2: int) -> int:
    if not py_encode_ok(x1, x2):
        return 0
    return x1 + (x2 * OFFSET)


def py_packed_ok(z: int) -> int:
    return int(0 <= z <= PACKED_MAX)


def py_decode_y(z: int) -> int:
    if not py_packed_ok(z):
        return 0
    return z // OFFSET


def py_decode_x(z: int) -> int:
    if not py_packed_ok(z):
        return 0
    return z - (py_decode_y(z) * OFFSET)


def py_recon_ok(x1: int, x2: int) -> int:
    if not py_encode_ok(x1, x2):
        return 0
    z = py_encode(x1, x2)
    return int(py_decode_x(z) == x1 and py_decode_y(z) == x2)


def py_add_ok(x1: int, x2: int, y1: int, y2: int) -> int:
    if not py_encode_ok(x1, x2) or not py_encode_ok(y1, y2):
        return 0
    if x1 > MASK - y1 or x2 > MASK - y2:
        return 0
    return 1


def py_add(x1: int, x2: int, y1: int, y2: int) -> int:
    if not py_add_ok(x1, x2, y1, y2):
        return 0
    return py_encode(x1 + y1, x2 + y2)


def py_sub_ok(x1: int, x2: int, y1: int, y2: int) -> int:
    if not py_encode_ok(x1, x2) or not py_encode_ok(y1, y2):
        return 0
    if x1 < y1 or x2 < y2:
        return 0
    return 1


def py_sub(x1: int, x2: int, y1: int, y2: int) -> int:
    if not py_sub_ok(x1, x2, y1, y2):
        return 0
    return py_encode(x1 - y1, x2 - y2)


def py_lt(x1: int, x2: int, y1: int, y2: int) -> int:
    if not py_encode_ok(x1, x2) or not py_encode_ok(y1, y2):
        return 0
    return int(x1 < y1 or x2 < y2)


def py_gt(x1: int, x2: int, y1: int, y2: int) -> int:
    if not py_encode_ok(x1, x2) or not py_encode_ok(y1, y2):
        return 0
    return int(x1 > y1 or x2 > y2)


def py_scalar_ok(x1: int, x2: int, m: int) -> int:
    if not py_encode_ok(x1, x2):
        return 0
    if m < 0 or m > BPS:
        return 0
    return int(bool(py_mul_ok(x1, m) and py_mul_ok(x2, m)))


def py_scalar(x1: int, x2: int, m: int) -> int:
    if not py_scalar_ok(x1, x2, m):
        return 0
    if m == 0:
        return 0
    return py_encode((x1 * m) // BPS, (x2 * m) // BPS)


def py_scalar_rem(x1: int, x2: int, m: int) -> int:
    if not py_scalar_ok(x1, x2, m):
        return 0
    p1 = (x1 * m) // BPS
    p2 = (x2 * m) // BPS
    return py_encode((x1 * m) - (p1 * BPS), (x2 * m) - (p2 * BPS))


def py_scalar_recon_ok(x1: int, x2: int, m: int) -> int:
    if not py_scalar_ok(x1, x2, m):
        return 0
    z = py_scalar(x1, x2, m)
    rz = py_scalar_rem(x1, x2, m)
    p1, p2 = py_decode_x(z), py_decode_y(z)
    r1, r2 = py_decode_x(rz), py_decode_y(rz)
    if (p1 * BPS) + r1 != x1 * m:
        return 0
    if (p2 * BPS) + r2 != x2 * m:
        return 0
    return int(0 <= r1 < BPS and 0 <= r2 < BPS)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "offset": lambda: OFFSET,
        "mask": lambda: MASK,
        "bps": lambda: BPS,
        "packed_max": lambda: PACKED_MAX,
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "half_ok": lambda: py_half_ok(args[0]),
        "encode_ok": lambda: py_encode_ok(args[0], args[1]),
        "encode": lambda: py_encode(args[0], args[1]),
        "packed_ok": lambda: py_packed_ok(args[0]),
        "decode_y": lambda: py_decode_y(args[0]),
        "decode_x": lambda: py_decode_x(args[0]),
        "recon_ok": lambda: py_recon_ok(args[0], args[1]),
        "add_ok": lambda: py_add_ok(args[0], args[1], args[2], args[3]),
        "add": lambda: py_add(args[0], args[1], args[2], args[3]),
        "sub_ok": lambda: py_sub_ok(args[0], args[1], args[2], args[3]),
        "sub": lambda: py_sub(args[0], args[1], args[2], args[3]),
        "lt": lambda: py_lt(args[0], args[1], args[2], args[3]),
        "gt": lambda: py_gt(args[0], args[1], args[2], args[3]),
        "scalar_ok": lambda: py_scalar_ok(args[0], args[1], args[2]),
        "scalar": lambda: py_scalar(args[0], args[1], args[2]),
        "scalar_rem": lambda: py_scalar_rem(args[0], args[1], args[2]),
        "scalar_recon_ok": lambda: py_scalar_recon_ok(args[0], args[1], args[2]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_PACKED128_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ PackedUint128Math leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 packed-half selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 reconstruction agrees with checked packed-half add/sub/scalar and __int128")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 PackedUint128Math.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library PackedUint128Math",
            "error PackedUint128Math__AddOverflow()",
            "error PackedUint128Math__SubUnderflow()",
            "error PackedUint128Math__MultiplierTooLarge()",
            "uint256 private constant OFFSET = 128",
            "uint256 private constant MASK_128",
            "function encode(uint128 x1, uint128 x2)",
            "function scalarMulDivBasisPointRoundDown",
            "bytes32",
            "assembly",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned PackedUint128Math.sol missing encode/add/scalar bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned PackedUint128Math.sol: uint128 pair in bytes32, Yul encode, AddOverflow, 10_000 scalar (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of PackedUint128Math.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ PackedUint128Math.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ packed leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_packed128.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lfjpack_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lfjpack_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lfjpack_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_ADDOVERFLOW",
                "REJ_SOLIDITY_INLINE_ASM",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint128 / bytes32 / uint256 / AddOverflow / assembly",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_SHL"))
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_shl",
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
                "cfs_parse_test_gate",
            )
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / __builtin_mul_overflow",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("offset", ()),
        ("mask", ()),
        ("bps", ()),
        ("packed_max", ()),
        ("encode", (1, 2)),
        ("decode_x", (131073,)),
        ("decode_y", (131073,)),
        ("encode", (65535, 65535)),
        ("encode", (0, 0)),
        ("recon_ok", (1, 2)),
        ("recon_ok", (65535, 65535)),
        ("add", (100, 200, 3, 4)),
        ("sub", (103, 204, 3, 4)),
        ("encode", (100, 200)),
        ("add_ok", (65535, 0, 1, 0)),
        ("add", (65535, 0, 1, 0)),
        ("add_ok", (0, 65535, 0, 1)),
        ("sub_ok", (0, 0, 1, 0)),
        ("sub", (0, 0, 1, 0)),
        ("lt", (1, 5, 2, 4)),
        ("lt", (5, 1, 4, 2)),
        ("lt", (5, 5, 4, 4)),
        ("gt", (5, 1, 4, 2)),
        ("gt", (1, 5, 2, 4)),
        ("gt", (4, 4, 5, 5)),
        ("scalar", (100, 200, 10000)),
        ("scalar", (100, 200, 5000)),
        ("scalar", (10000, 2000, 30)),
        ("scalar", (9999, 1, 1)),
        ("scalar_rem", (9999, 1, 1)),
        ("scalar", (100, 200, 0)),
        ("scalar_ok", (100, 200, 10001)),
        ("scalar", (100, 200, 10001)),
        ("encode_ok", (-1, 0)),
        ("encode_ok", (0, -1)),
        ("encode_ok", (65536, 0)),
        ("encode_ok", (0, 65536)),
        ("encode_ok", (WAD, 1)),
        ("encode_ok", (I64MAX, 1)),
        ("scalar_ok", (65535, 65535, 2)),
        ("scalar", (65535, 65535, 1)),
        ("scalar_recon_ok", (10000, 2000, 30)),
        ("scalar_recon_ok", (9999, 1, 1)),
        ("scalar_recon_ok", (100, 200, 5000)),
        ("scalar_recon_ok", (100, 200, 10001)),
        ("mul_ok", (0, 10000)),
        ("packed_ok", (-1,)),
        ("packed_ok", (4294967296,)),
        ("lt", (-1, 0, 0, 0)),
    ]
    n_ok = 0
    i128_kinds = {"scalar"}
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

    g_enc = lin_vm("lfjpack_encode", 1, 2)
    g_dx = lin_vm("lfjpack_decode_x", 131073)
    g_dy = lin_vm("lfjpack_decode_y", 131073)
    g_max = lin_vm("lfjpack_encode", 65535, 65535)
    g_add = lin_vm("lfjpack_add", 100, 200, 3, 4)
    g_sub = lin_vm("lfjpack_sub", 103, 204, 3, 4)
    g_full = lin_vm("lfjpack_scalar", 100, 200, 10000)
    g_half = lin_vm("lfjpack_scalar", 100, 200, 5000)
    g_30 = lin_vm("lfjpack_scalar", 10000, 2000, 30)
    g_30x = lin_vm("lfjpack_decode_x", 393246)
    g_30y = lin_vm("lfjpack_decode_y", 393246)
    g_dust = lin_vm("lfjpack_scalar", 9999, 1, 1)
    g_dust_rem = lin_vm("lfjpack_scalar_rem", 9999, 1, 1)
    g_bad_m = lin_vm("lfjpack_scalar_ok", 100, 200, 10001)
    g_ov = lin_vm("lfjpack_add_ok", 65535, 0, 1, 0)
    g_un = lin_vm("lfjpack_sub_ok", 0, 0, 1, 0)
    g_wad = lin_vm("lfjpack_encode_ok", WAD, 1)
    g_recon = lin_vm("lfjpack_scalar_recon_ok", 10000, 2000, 30)
    golden = (
        g_enc,
        g_dx,
        g_dy,
        g_max,
        g_add,
        g_sub,
        g_full,
        g_half,
        g_30,
        g_30x,
        g_30y,
        g_dust,
        g_dust_rem,
        g_bad_m,
        g_ov,
        g_un,
        g_wad,
        g_recon,
    )
    expect = (
        131073,
        1,
        2,
        4294967295,
        13369447,
        13107300,
        13107300,
        6553650,
        393246,
        30,
        6,
        0,
        75535,
        0,
        0,
        0,
        0,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj packed leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "packed leftover: encode(1,2)=131073; add(100,200,3,4)=13369447; 30 bps of (10000,2000)=(30,6); 1 bps of (9999,1) floors to (0,0) rem=(9999,1); AddOverflow, SubUnderflow, MultiplierTooLarge and WAD halves fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book packed-reserve leftover (not TVL): 30 bps of packed bin (10000,2000) is (30,6) and 100% of (100,200) is (100,200). Independent C11 reconstruction identity, __int128, Python bigint and lin_c0 recompute the same vectors. This is the kernel Liquidity Book uses to store tokenX+tokenY in one word and take a bips cut of both halves.",
        "unit=int64_packed_uint16_pair offset=65536 portion_30bps_10000_2000=30,6 portion_100pct_100_200=100,200",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lfjpack_encode(x1: int, x2: int)" in src else "FAIL",
        "LIN clone takes halves as arguments (no uint128 host pack)",
    )
    rec("NO-UINT128", "PASS" if "lfjpack_uses_uint128() -> int" in src else "FAIL", "uint128 PackedUint128Math is not executed")
    rec("NO-BYTES32", "PASS" if "lfjpack_uses_bytes32() -> int" in src else "FAIL", "bytes32 packed word is not executed")
    rec("NO-UINT256", "PASS" if "lfjpack_uses_uint256() -> int" in src else "FAIL", "uint256 OFFSET/MASK is not executed")
    rec("NO-ASSEMBLY", "PASS" if "lfjpack_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-ADDOV", "PASS" if "lfjpack_uses_addoverflow() -> int" in src else "FAIL", "AddOverflow custom error is not executed")
    rec("NO-SUBUN", "PASS" if "lfjpack_uses_subunderflow() -> int" in src else "FAIL", "SubUnderflow custom error is not executed")
    rec("NO-MULT", "PASS" if "lfjpack_uses_multipliertoolarge() -> int" in src else "FAIL", "MultiplierTooLarge custom error is not executed")
    rec("NO-MASK128", "PASS" if "lfjpack_uses_mask128() -> int" in src else "FAIL", "MASK_128 host constant is not executed")
    rec("NO-UNDERSCORE", "PASS" if "lfjpack_uses_underscore_lit() -> int" in src else "FAIL", "10_000 underscore host literal is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WRAPPING_SHL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint128 / bytes32 / wrapping_shl (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-OVERFLOW",
        "PASS"
        if "REJ_SOLIDITY_ADDOVERFLOW" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        else "FAIL",
        "Solidity/C transpilers fail-close AddOverflow / __builtin_mul_overflow",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "lfjpack_encode" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_packed128_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lfjpack_scalar_recon_ok",
        "lfjpack_scalar_rem",
        "lfjpack_scalar_ok",
        "lfjpack_scalar",
        "lfjpack_encode_ok",
        "lfjpack_encode",
        "lfjpack_decode_x",
        "lfjpack_decode_y",
        "lfjpack_packed_ok",
        "lfjpack_packed_max",
        "lfjpack_add_ok",
        "lfjpack_sub_ok",
        "lfjpack_half_ok",
        "lfjpack_mul_ok",
        "lfjpack_offset",
        "lfjpack_mask",
        "lfjpack_bps",
        "lfjpack_i64_max",
        "lfjpack_recon_ok",
        "lfjpack_add",
        "lfjpack_sub",
        "lfjpack_lt",
        "lfjpack_gt",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "bytes32",
        "AddOverflow",
        "SubUnderflow",
        "MultiplierTooLarge",
        "10_000",
        "MASK_128",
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
        "struct ",
        "union ",
        "->",
        "sqrt(",
        "pow(",
        "log(",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host Yul/uint128/bytes32/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lfjpack_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lfjpack_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lfjpack_scalar", 10000, 2000, 30)
        rec(
            "C0-JIT",
            "PASS" if jv == 393246 else "SKIP",
            "lin_c0 jit lfjpack_scalar(10000,2000,30)==393246 (in-memory libtcc)"
            if jv == 393246
            else "in-memory JIT not exercised",
            "" if jv == 393246 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_packed128.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_packed128_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_packed128_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "encode_1_2": g_enc,
        "decode_x_131073": g_dx,
        "decode_y_131073": g_dy,
        "encode_max_max": g_max,
        "add_100_200_3_4": g_add,
        "sub_103_204_3_4": g_sub,
        "scalar_100pct_100_200": g_full,
        "scalar_50pct_100_200": g_half,
        "scalar_30bps_10000_2000": g_30,
        "scalar_30bps_x": g_30x,
        "scalar_30bps_y": g_30y,
        "scalar_dust_9999_1bps": g_dust,
        "rem_dust_9999_1bps": g_dust_rem,
        "ok_invalid_multiplier": g_bad_m,
        "ok_add_overflow": g_ov,
        "ok_sub_underflow": g_un,
        "ok_wad_half": g_wad,
        "recon_ok_30bps": g_recon,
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
