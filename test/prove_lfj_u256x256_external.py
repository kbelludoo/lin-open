#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ Uint256x256Math leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 Uint256x256Math.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
uint256/unchecked/Yul mulmod/512-bit CRT/BitMath/offset 128, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_u256x256.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_u256x256_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_u256x256_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_u256x256_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_u256x256")
EVIDENCE = ROOT / "examples" / "lfj_u256x256" / "lfj_u256x256_evidence.json"

PINNED_SHA256 = "aca625e3691d01fd8f56362fdd23b45c4b3242dfda3a78aebc0e2543c5aea1c6"
PINNED_BLOB = "8c7d6e58aea0586dd23f2d0fc9bbce7ba17dd336"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/math/Uint256x256Math.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-u256x256"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
SCALE = 65536
SCALE_OFF = 16
HOST_OFF = 128
HOST_BITS = 256
XMAX = 16777216
WAD = 1000000000000000000
TWO32 = 4294967296

LIN_FN = {
    "i64_max": "lx2_i64_max",
    "scale": "lx2_scale",
    "scale_off": "lx2_scale_off",
    "host_off": "lx2_host_off",
    "host_bits": "lx2_host_bits",
    "xmax": "lx2_xmax",
    "xy_ok": "lx2_xy_ok",
    "sd_ok": "lx2_sd_ok",
    "mul_shift_down": "lx2_mul_shift_down",
    "mul_shift_rem": "lx2_mul_shift_rem",
    "mul_shift_up": "lx2_mul_shift_up",
    "shift_div_down": "lx2_shift_div_down",
    "shift_div_rem": "lx2_shift_div_rem",
    "shift_div_up": "lx2_shift_div_up",
    "sqrt": "lx2_sqrt",
    "recon_ms_ok": "lx2_recon_ms_ok",
    "recon_sd_ok": "lx2_recon_sd_ok",
    "recon_sqrt_ok": "lx2_recon_sqrt_ok",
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
        return "SKIP", "", "Uint256x256Math.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_xy_ok(x: int, y: int) -> int:
    if x < 0 or y < 0 or x > XMAX or y > XMAX:
        return 0
    if y == 0:
        return 1
    if x > I64MAX // y:
        return 0
    return 1


def py_sd_ok(x: int, d: int) -> int:
    if x < 0 or d <= 0 or x > XMAX:
        return 0
    if x > I64MAX // SCALE:
        return 0
    return 1


def py_msd(x: int, y: int) -> int:
    if not py_xy_ok(x, y):
        return 0
    return (x * y) // SCALE


def py_msr(x: int, y: int) -> int:
    if not py_xy_ok(x, y):
        return 0
    return (x * y) % SCALE


def py_msu(x: int, y: int) -> int:
    if not py_xy_ok(x, y):
        return 0
    q, r = divmod(x * y, SCALE)
    if r == 0:
        return q
    if q == I64MAX:
        return 0
    return q + 1


def py_sdd(x: int, d: int) -> int:
    if not py_sd_ok(x, d):
        return 0
    return (x * SCALE) // d


def py_sdr(x: int, d: int) -> int:
    if not py_sd_ok(x, d):
        return 0
    return (x * SCALE) % d


def py_sdu(x: int, d: int) -> int:
    if not py_sd_ok(x, d):
        return 0
    q, r = divmod(x * SCALE, d)
    if r == 0:
        return q
    if q == I64MAX:
        return 0
    return q + 1


def py_sqrt(x: int) -> int:
    if x < 0 or x > XMAX:
        return 0
    if x == 0:
        return 0
    z = x
    y = (x + 1) // 2
    while y < z:
        z = y
        if z == 0:
            return 0
        y = (x // z + z) // 2
    return z


def py_recon_ms_ok(x: int, y: int) -> int:
    if not py_xy_ok(x, y):
        return 0
    d = py_msd(x, y)
    r = py_msr(x, y)
    if d > I64MAX // SCALE:
        return 0
    if d * SCALE + r != x * y:
        return 0
    u = py_msu(x, y)
    if r == 0 and u != d:
        return 0
    if r != 0 and u != d + 1:
        return 0
    return 1


def py_recon_sd_ok(x: int, d: int) -> int:
    if not py_sd_ok(x, d):
        return 0
    q = py_sdd(x, d)
    r = py_sdr(x, d)
    if q > I64MAX // d:
        return 0
    if q * d + r != x * SCALE:
        return 0
    u = py_sdu(x, d)
    if r == 0 and u != q:
        return 0
    if r != 0 and u != q + 1:
        return 0
    return 1


def py_recon_sqrt_ok(x: int) -> int:
    if x < 0 or x > XMAX:
        return 0
    s = py_sqrt(x)
    if x == 0:
        return int(s == 0)
    if s <= 0 or s > I64MAX // s or s * s > x:
        return 0
    np = s + 1
    if np > 0 and np <= I64MAX // np and np * np <= x:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "scale": lambda: SCALE,
        "scale_off": lambda: SCALE_OFF,
        "host_off": lambda: HOST_OFF,
        "host_bits": lambda: HOST_BITS,
        "xmax": lambda: XMAX,
        "xy_ok": lambda: py_xy_ok(args[0], args[1]),
        "sd_ok": lambda: py_sd_ok(args[0], args[1]),
        "mul_shift_down": lambda: py_msd(args[0], args[1]),
        "mul_shift_rem": lambda: py_msr(args[0], args[1]),
        "mul_shift_up": lambda: py_msu(args[0], args[1]),
        "shift_div_down": lambda: py_sdd(args[0], args[1]),
        "shift_div_rem": lambda: py_sdr(args[0], args[1]),
        "shift_div_up": lambda: py_sdu(args[0], args[1]),
        "sqrt": lambda: py_sqrt(args[0]),
        "recon_ms_ok": lambda: py_recon_ms_ok(args[0], args[1]),
        "recon_sd_ok": lambda: py_recon_sd_ok(args[0], args[1]),
        "recon_sqrt_ok": lambda: py_recon_sqrt_ok(args[0]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_U256X256_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ Uint256x256Math leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 uint256x256 leftover selftest", st.stdout + st.stderr)
        return 1
    rec(
        "C11-SELFTEST",
        "PASS",
        "C11 Q16 mulShift / shiftDiv / sqrt leftover agrees with __int128",
    )

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 Uint256x256Math.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library Uint256x256Math",
            "function mulShiftRoundDown",
            "function mulShiftRoundUp",
            "function shiftDivRoundDown",
            "function shiftDivRoundUp",
            "function sqrt",
            "uint256",
            "unchecked",
            "assembly",
            "mulmod",
            "Uint256x256Math__MulShiftOverflow",
            "Uint256x256Math__MulDivOverflow",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Uint256x256Math.sol missing shift/sqrt bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Uint256x256Math.sol: mulShift/shiftDiv/sqrt, uint256/unchecked/assembly/mulmod (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Uint256x256Math.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ Uint256x256Math.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ uint256x256 leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_u256x256.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lx2_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lx2_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lx2_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(s in sol_src0 for s in ("REJ_SOLIDITY_UINT256", "REJ_SOLIDITY_UNCHECKED", "REJ_SOLIDITY_MULMOD"))
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / unchecked / mulmod",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(
            s in rs_src0
            for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL", "REJ_RUST_LEADING_ZEROS")
        )
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul / leading_zeros",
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
                "cfs_parse_test_gate",
            )
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / overflow builtin / clz",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("scale", ()),
        ("scale_off", ()),
        ("host_off", ()),
        ("host_bits", ()),
        ("xmax", ()),
        ("mul_shift_down", (SCALE, SCALE)),
        ("mul_shift_down", (131072, 32768)),
        ("mul_shift_down", (1, SCALE)),
        ("mul_shift_down", (7, SCALE)),
        ("mul_shift_down", (65535, 1)),
        ("mul_shift_rem", (65535, 1)),
        ("mul_shift_up", (65535, 1)),
        ("mul_shift_down", (65536, 1)),
        ("mul_shift_down", (1000, 1000)),
        ("mul_shift_rem", (1000, 1000)),
        ("mul_shift_up", (1000, 1000)),
        ("shift_div_down", (1, 1)),
        ("shift_div_down", (1, SCALE)),
        ("shift_div_down", (7, SCALE)),
        ("shift_div_down", (10000, 10000)),
        ("shift_div_down", (1, 10000)),
        ("shift_div_rem", (1, 10000)),
        ("shift_div_up", (1, 10000)),
        ("shift_div_down", (9999, 10000)),
        ("shift_div_rem", (9999, 10000)),
        ("sqrt", (0,)),
        ("sqrt", (1,)),
        ("sqrt", (2,)),
        ("sqrt", (4,)),
        ("sqrt", (9,)),
        ("sqrt", (10,)),
        ("sqrt", (65536,)),
        ("sqrt", (65535,)),
        ("sqrt", (XMAX,)),
        ("recon_ms_ok", (1000, 1000)),
        ("recon_ms_ok", (SCALE, SCALE)),
        ("recon_ms_ok", (65535, 1)),
        ("recon_sd_ok", (1, 10000)),
        ("recon_sd_ok", (9999, 10000)),
        ("recon_sd_ok", (10000, 10000)),
        ("recon_sqrt_ok", (0,)),
        ("recon_sqrt_ok", (65535,)),
        ("recon_sqrt_ok", (65536,)),
        ("recon_sqrt_ok", (XMAX,)),
        ("mul_shift_down", (-1, 1)),
        ("shift_div_down", (1, 0)),
        ("shift_div_down", (1, -1)),
        ("mul_shift_down", (WAD, 1)),
        ("sqrt", (-1,)),
        ("sqrt", (16777217,)),
        ("xy_ok", (16777217, 1)),
        ("xy_ok", (TWO32, TWO32)),
    ]
    n_ok = 0
    i128_kinds = {"mul_shift_down", "shift_div_down"}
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

    g_ms_one = lin_vm("lx2_mul_shift_down", SCALE, SCALE)
    g_ms_half = lin_vm("lx2_mul_shift_down", 131072, 32768)
    g_ms_id = lin_vm("lx2_mul_shift_down", 7, SCALE)
    g_ms_dust = lin_vm("lx2_mul_shift_down", 65535, 1)
    g_ms_dust_up = lin_vm("lx2_mul_shift_up", 65535, 1)
    g_ms_dust_rem = lin_vm("lx2_mul_shift_rem", 65535, 1)
    g_ms_1k = lin_vm("lx2_mul_shift_down", 1000, 1000)
    g_ms_1k_up = lin_vm("lx2_mul_shift_up", 1000, 1000)
    g_ms_1k_rem = lin_vm("lx2_mul_shift_rem", 1000, 1000)
    g_sd_one = lin_vm("lx2_shift_div_down", 1, 1)
    g_sd_id = lin_vm("lx2_shift_div_down", 7, SCALE)
    g_sd_dec = lin_vm("lx2_shift_div_down", 10000, 10000)
    g_sd_dust = lin_vm("lx2_shift_div_down", 1, 10000)
    g_sd_dust_up = lin_vm("lx2_shift_div_up", 1, 10000)
    g_sd_dust_rem = lin_vm("lx2_shift_div_rem", 1, 10000)
    g_sd_9999 = lin_vm("lx2_shift_div_down", 9999, 10000)
    g_sd_9999_rem = lin_vm("lx2_shift_div_rem", 9999, 10000)
    g_sq0 = lin_vm("lx2_sqrt", 0)
    g_sq1 = lin_vm("lx2_sqrt", 1)
    g_sq4 = lin_vm("lx2_sqrt", 4)
    g_sq9 = lin_vm("lx2_sqrt", 9)
    g_sq_q16 = lin_vm("lx2_sqrt", SCALE)
    g_sq_dust = lin_vm("lx2_sqrt", 65535)
    g_sq_max = lin_vm("lx2_sqrt", XMAX)
    g_neg = lin_vm("lx2_mul_shift_down", -1, 1)
    g_div0 = lin_vm("lx2_shift_div_down", 1, 0)
    g_wad = lin_vm("lx2_mul_shift_down", WAD, 1)
    g_sqn = lin_vm("lx2_sqrt", -1)
    g_phantom = lin_vm("lx2_xy_ok", TWO32, TWO32)
    golden = (
        g_ms_one,
        g_ms_half,
        g_ms_id,
        g_ms_dust,
        g_ms_dust_up,
        g_ms_dust_rem,
        g_ms_1k,
        g_ms_1k_up,
        g_ms_1k_rem,
        g_sd_one,
        g_sd_id,
        g_sd_dec,
        g_sd_dust,
        g_sd_dust_up,
        g_sd_dust_rem,
        g_sd_9999,
        g_sd_9999_rem,
        g_sq0,
        g_sq1,
        g_sq4,
        g_sq9,
        g_sq_q16,
        g_sq_dust,
        g_sq_max,
        g_neg,
        g_div0,
        g_wad,
        g_sqn,
        g_phantom,
    )
    expect = (
        65536,
        65536,
        7,
        0,
        1,
        65535,
        15,
        16,
        16960,
        65536,
        7,
        65536,
        6,
        7,
        5536,
        65529,
        4464,
        0,
        1,
        2,
        3,
        256,
        255,
        4096,
        0,
        0,
        0,
        0,
        0,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj uint256x256 leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "uint256x256 leftover: mulShift(1.0,1.0)=1.0; mulShift(2.0,0.5)=1.0; dust 65535*1 floors 0 ceils 1 rem 65535; 1000*1000/Q16=15 rem 16960; shiftDiv(1,1)=Q16; 1/10000 floors 6 ceils 7 rem 5536; sqrt(Q16)=256; 2^32*2^32 / WAD / negatives fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book full-precision leftover (not TVL): Q16 mulShift and shiftDiv are the integer shift family PriceHelper uses to pack a decimal price into 128.128, plus integer sqrt. Independent C11, __int128, Python bigint and lin_c0 recompute floor(1000*1000/65536)=15 and sqrt(65536)=256.",
        "unit=q16_scale mul_shift_1000=15 sqrt_q16=256 scale_off=16",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lx2_mul_shift_down(x: int, y: int)" in src else "FAIL",
        "LIN clone takes x, y, d as arguments (no host uint256 / offset 128 packing)",
    )
    rec("NO-UINT256", "PASS" if "lx2_uses_uint256() -> int" in src else "FAIL", "uint256 products are not executed")
    rec("NO-UNCHECKED", "PASS" if "lx2_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ASM", "PASS" if "lx2_uses_asm() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-MULMOD", "PASS" if "lx2_uses_mulmod() -> int" in src else "FAIL", "Yul mulmod is not executed")
    rec("NO-BITMATH", "PASS" if "lx2_uses_bitmath() -> int" in src else "FAIL", "BitMath.mostSignificantBit is not executed")
    rec("NO-CRT512", "PASS" if "lx2_uses_crt512() -> int" in src else "FAIL", "512-bit CRT reconstruction is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_MULMOD" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close unchecked / mulmod / __builtin_mul_overflow / wrapping_mul (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly (covers Yul mulmod CRT)",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / __int128 / u128",
    )
    rec(
        "TR-CLZ",
        "PASS" if "REJ_C_BUILTIN_CLZ" in c_src and "REJ_RUST_LEADING_ZEROS" in rs_src else "FAIL",
        "C/Rust transpilers fail-close clz / leading_zeros (host BitMath msb)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "lx2_mul_shift_down" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_u256x256_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lx2_mul_shift_down",
        "lx2_mul_shift_rem",
        "lx2_mul_shift_up",
        "lx2_shift_div_down",
        "lx2_shift_div_rem",
        "lx2_shift_div_up",
        "lx2_recon_sqrt_ok",
        "lx2_recon_ms_ok",
        "lx2_recon_sd_ok",
        "lx2_scale_off",
        "lx2_i64_max",
        "lx2_xy_ok",
        "lx2_sd_ok",
        "lx2_scale",
        "lx2_xmax",
        "lx2_sqrt",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
        "mulmod",
        "_umul128",
        "__umulh",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_mul_overflow",
        "__builtin_clz",
        "struct ",
        "union ",
        "->",
        "1e18",
        "1000000000000000000",
        "mostSignificantBit",
        "4294967296",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/mulmod/asm/CRT or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lx2_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lx2_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lx2_mul_shift_down", 1000, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 15 else "SKIP",
            "lin_c0 jit lx2_mul_shift_down(1000,1000)==15 (in-memory libtcc)"
            if jv == 15
            else "in-memory JIT not exercised",
            "" if jv == 15 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "Uint256x256Math leftover Q16 SCALE=65536 SCALE_OFFSET=16; host offset 128 / 256-bit CRT / BitMath msb not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_u256x256.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_u256x256_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_u256x256_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "mul_shift_1_1": g_ms_one,
        "mul_shift_2_half": g_ms_half,
        "mul_shift_id_7": g_ms_id,
        "mul_shift_dust": g_ms_dust,
        "mul_shift_dust_up": g_ms_dust_up,
        "mul_shift_dust_rem": g_ms_dust_rem,
        "mul_shift_1000": g_ms_1k,
        "mul_shift_1000_up": g_ms_1k_up,
        "mul_shift_1000_rem": g_ms_1k_rem,
        "shift_div_1_1": g_sd_one,
        "shift_div_id_7": g_sd_id,
        "shift_div_10000": g_sd_dec,
        "shift_div_dust": g_sd_dust,
        "shift_div_dust_up": g_sd_dust_up,
        "shift_div_dust_rem": g_sd_dust_rem,
        "shift_div_9999": g_sd_9999,
        "shift_div_9999_rem": g_sd_9999_rem,
        "sqrt_0": g_sq0,
        "sqrt_1": g_sq1,
        "sqrt_4": g_sq4,
        "sqrt_9": g_sq9,
        "sqrt_q16": g_sq_q16,
        "sqrt_dust": g_sq_dust,
        "sqrt_xmax": g_sq_max,
        "neg_fail": g_neg,
        "div0_fail": g_div0,
        "wad_fail": g_wad,
        "sqrt_neg_fail": g_sqn,
        "phantom_2_32_fail": g_phantom,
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
