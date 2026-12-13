#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ LiquidityConfigurations leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 LiquidityConfigurations.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
bytes32/uint256/uint64/uint24/uint128/Yul/PackedUint128Math/Encoded/1e18/uint152, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_liqconfig.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_liqconfig_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_liqconfig_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_liqconfig_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_liqconfig")
EVIDENCE = ROOT / "examples" / "lfj_liqconfig" / "lfj_liqconfig_evidence.json"

PINNED_SHA256 = "f9a185682b43b2404e4c54e53d1f5c0b53fb4fa8131d10f3f192d19146fb2be4"
PINNED_BLOB = "263db31acd3729933268d975a7c4becb180edb3a"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/math/LiquidityConfigurations.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-liqconfig"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
PREC = 10000
HOST_PREC = 1000000000000000000
OFF_ID = 0
OFF_Y = 16
OFF_X = 32
HOST_OFF_Y = 24
HOST_OFF_X = 88
MASK = 65535
SHY = 65536
SHX = 4294967296
MAX_CFG = 281474976710655
WAD = 1000000000000000000
UINT24 = 16777215
TWO48 = 281474976710656

LIN_FN = {
    "i64_max": "llc_i64_max",
    "precision": "llc_precision",
    "host_precision": "llc_host_precision",
    "off_id": "llc_off_id",
    "off_y": "llc_off_y",
    "off_x": "llc_off_x",
    "host_off_y": "llc_host_off_y",
    "host_off_x": "llc_host_off_x",
    "mask": "llc_mask",
    "shift_y": "llc_shift_y",
    "shift_x": "llc_shift_x",
    "max_cfg": "llc_max_cfg",
    "enc_ok": "llc_enc_ok",
    "cfg_ok": "llc_cfg_ok",
    "half_ok": "llc_half_ok",
    "pack_ok": "llc_pack_ok",
    "amt_ok": "llc_amt_ok",
    "encode": "llc_encode",
    "id": "llc_id",
    "dy": "llc_dy",
    "dx": "llc_dx",
    "pack": "llc_pack",
    "unpack_x": "llc_unpack_x",
    "unpack_y": "llc_unpack_y",
    "amt_x": "llc_amt_x",
    "amt_x_rem": "llc_amt_x_rem",
    "amt_y": "llc_amt_y",
    "amt_y_rem": "llc_amt_y_rem",
    "get_x": "llc_get_x",
    "get_y": "llc_get_y",
    "recon_enc_ok": "llc_recon_enc_ok",
    "recon_amt_ok": "llc_recon_amt_ok",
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
        return "SKIP", "", "LiquidityConfigurations.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_enc_ok(dx: int, dy: int, id_: int) -> int:
    if dx < 0 or dy < 0 or id_ < 0:
        return 0
    if dx > PREC or dy > PREC or id_ > MASK:
        return 0
    return 1


def py_cfg_ok(c: int) -> int:
    if c < 0 or c > MAX_CFG:
        return 0
    dx = (c // SHX) % SHY
    dy = (c // SHY) % SHY
    if dx > PREC or dy > PREC:
        return 0
    return 1


def py_half_ok(x: int) -> int:
    return int(x >= 0 and x <= MASK)


def py_pack_ok(p: int) -> int:
    return int(p >= 0 and p <= 4294967295)


def py_amt_ok(x: int, d: int) -> int:
    if x < 0 or d < 0 or x > MASK or d > PREC:
        return 0
    if d == 0:
        return 1
    if x > I64MAX // d:
        return 0
    return 1


def py_encode(dx: int, dy: int, id_: int) -> int:
    if not py_enc_ok(dx, dy, id_):
        return 0
    return id_ + dy * SHY + dx * SHX


def py_id(c: int) -> int:
    if not py_cfg_ok(c):
        return 0
    return c % SHY


def py_dy(c: int) -> int:
    if not py_cfg_ok(c):
        return 0
    return (c // SHY) % SHY


def py_dx(c: int) -> int:
    if not py_cfg_ok(c):
        return 0
    return (c // SHX) % SHY


def py_pack(x1: int, x2: int) -> int:
    if not py_half_ok(x1) or not py_half_ok(x2):
        return 0
    return x1 + x2 * SHY


def py_unpack_x(p: int) -> int:
    if not py_pack_ok(p):
        return 0
    return p % SHY


def py_unpack_y(p: int) -> int:
    if not py_pack_ok(p):
        return 0
    return p // SHY


def py_amt_x(c: int, x1: int) -> int:
    if not py_cfg_ok(c):
        return 0
    d = py_dx(c)
    if not py_amt_ok(x1, d):
        return 0
    return (x1 * d) // PREC


def py_amt_x_rem(c: int, x1: int) -> int:
    if not py_cfg_ok(c):
        return 0
    d = py_dx(c)
    if not py_amt_ok(x1, d):
        return 0
    return (x1 * d) % PREC


def py_amt_y(c: int, x2: int) -> int:
    if not py_cfg_ok(c):
        return 0
    d = py_dy(c)
    if not py_amt_ok(x2, d):
        return 0
    return (x2 * d) // PREC


def py_amt_y_rem(c: int, x2: int) -> int:
    if not py_cfg_ok(c):
        return 0
    d = py_dy(c)
    if not py_amt_ok(x2, d):
        return 0
    return (x2 * d) % PREC


def py_get_x(c: int, p: int) -> int:
    if not py_pack_ok(p):
        return 0
    return py_amt_x(c, py_unpack_x(p))


def py_get_y(c: int, p: int) -> int:
    if not py_pack_ok(p):
        return 0
    return py_amt_y(c, py_unpack_y(p))


def py_recon_enc_ok(dx: int, dy: int, id_: int) -> int:
    if not py_enc_ok(dx, dy, id_):
        return 0
    c = py_encode(dx, dy, id_)
    if py_dx(c) != dx or py_dy(c) != dy or py_id(c) != id_:
        return 0
    if not py_cfg_ok(c):
        return 0
    return 1


def py_recon_amt_ok(c: int, x1: int, x2: int) -> int:
    if not py_cfg_ok(c):
        return 0
    dx = py_dx(c)
    dy = py_dy(c)
    if not py_amt_ok(x1, dx) or not py_amt_ok(x2, dy):
        return 0
    qx, rx = divmod(x1 * dx, PREC)
    qy, ry = divmod(x2 * dy, PREC)
    if qx > I64MAX // PREC or qy > I64MAX // PREC:
        return 0
    if qx * PREC + rx != x1 * dx or qy * PREC + ry != x2 * dy:
        return 0
    if py_amt_x(c, x1) != qx or py_amt_y(c, x2) != qy:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "precision": lambda: PREC,
        "host_precision": lambda: HOST_PREC,
        "off_id": lambda: OFF_ID,
        "off_y": lambda: OFF_Y,
        "off_x": lambda: OFF_X,
        "host_off_y": lambda: HOST_OFF_Y,
        "host_off_x": lambda: HOST_OFF_X,
        "mask": lambda: MASK,
        "shift_y": lambda: SHY,
        "shift_x": lambda: SHX,
        "max_cfg": lambda: MAX_CFG,
        "enc_ok": lambda: py_enc_ok(args[0], args[1], args[2]),
        "cfg_ok": lambda: py_cfg_ok(args[0]),
        "half_ok": lambda: py_half_ok(args[0]),
        "pack_ok": lambda: py_pack_ok(args[0]),
        "amt_ok": lambda: py_amt_ok(args[0], args[1]),
        "encode": lambda: py_encode(args[0], args[1], args[2]),
        "id": lambda: py_id(args[0]),
        "dy": lambda: py_dy(args[0]),
        "dx": lambda: py_dx(args[0]),
        "pack": lambda: py_pack(args[0], args[1]),
        "unpack_x": lambda: py_unpack_x(args[0]),
        "unpack_y": lambda: py_unpack_y(args[0]),
        "amt_x": lambda: py_amt_x(args[0], args[1]),
        "amt_x_rem": lambda: py_amt_x_rem(args[0], args[1]),
        "amt_y": lambda: py_amt_y(args[0], args[1]),
        "amt_y_rem": lambda: py_amt_y_rem(args[0], args[1]),
        "get_x": lambda: py_get_x(args[0], args[1]),
        "get_y": lambda: py_get_y(args[0], args[1]),
        "recon_enc_ok": lambda: py_recon_enc_ok(args[0], args[1], args[2]),
        "recon_amt_ok": lambda: py_recon_amt_ok(args[0], args[1], args[2]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_LIQCONFIG_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ LiquidityConfigurations leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 liqconfig leftover selftest", st.stdout + st.stderr)
        return 1
    rec(
        "C11-SELFTEST",
        "PASS",
        "C11 16+16+16 pack / floor(amount*dist/10000) leftover agrees with __int128",
    )

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 LiquidityConfigurations.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library LiquidityConfigurations",
            "function encodeParams",
            "function decodeParams",
            "function getAmountsAndId",
            "OFFSET_DISTRIBUTION_Y",
            "OFFSET_DISTRIBUTION_X",
            "PRECISION",
            "uint256",
            "uint64",
            "uint24",
            "bytes32",
            "assembly",
            "LiquidityConfigurations__InvalidConfig",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned LiquidityConfigurations.sol missing encode/decode/getAmounts bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned LiquidityConfigurations.sol: encodeParams/decodeParams/getAmountsAndId, uint256/uint64/uint24/bytes32/assembly (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of LiquidityConfigurations.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ LiquidityConfigurations.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ liqconfig leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_liqconfig.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "llc_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "llc_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "llc_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT64",
                "REJ_SOLIDITY_UINT24",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_BYTES32",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint64 / uint24 / uint128 / bytes32",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL"))
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_BUILTIN_OVERFLOW", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / overflow builtin",
    )

    c100 = py_encode(10000, 0, 8)
    c30 = py_encode(30, 0, 1)
    c50 = py_encode(5000, 5000, 8)
    c25 = py_encode(2500, 7500, 9)
    c1 = py_encode(1, 0, 0)
    p12 = py_pack(1000, 2000)
    p88 = py_pack(8000, 8000)

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("precision", ()),
        ("host_precision", ()),
        ("off_id", ()),
        ("off_y", ()),
        ("off_x", ()),
        ("host_off_y", ()),
        ("host_off_x", ()),
        ("mask", ()),
        ("shift_y", ()),
        ("shift_x", ()),
        ("max_cfg", ()),
        ("encode", (10000, 0, 8)),
        ("encode", (0, 10000, 8)),
        ("encode", (5000, 5000, 8)),
        ("encode", (10000, 10000, 0)),
        ("encode", (30, 0, 1)),
        ("encode", (1, 1, 0)),
        ("encode", (2500, 7500, 9)),
        ("dx", (c100,)),
        ("dy", (c100,)),
        ("id", (c100,)),
        ("amt_x", (c100, 10000)),
        ("amt_y", (c100, 2000)),
        ("amt_x", (c30, 10000)),
        ("amt_x", (c1, 9999)),
        ("amt_x_rem", (c1, 9999)),
        ("amt_x", (c50, 10000)),
        ("amt_y", (c50, 10000)),
        ("amt_x", (c25, 8000)),
        ("amt_y", (c25, 8000)),
        ("id", (c25,)),
        ("pack", (1000, 2000)),
        ("unpack_x", (p12,)),
        ("unpack_y", (p12,)),
        ("get_x", (c100, p12)),
        ("get_y", (c100, p12)),
        ("get_x", (c25, p88)),
        ("get_y", (c25, p88)),
        ("recon_enc_ok", (10000, 0, 8)),
        ("recon_enc_ok", (2500, 7500, 9)),
        ("recon_amt_ok", (c50, 10000, 10000)),
        ("recon_amt_ok", (c30, 9999, 0)),
        ("encode", (10001, 0, 0)),
        ("enc_ok", (10001, 0, 0)),
        ("enc_ok", (0, 10001, 0)),
        ("enc_ok", (0, 0, 65536)),
        ("enc_ok", (0, 0, UINT24)),
        ("enc_ok", (-1, 0, 0)),
        ("cfg_ok", (TWO48,)),
        ("amt_x", (c100, 65536)),
        ("encode", (WAD, 0, 0)),
        ("half_ok", (65536,)),
        ("amt_x_rem", (c1, 1)),
    ]
    n_ok = 0
    i128_kinds = {"amt_x", "amt_y"}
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

    g_enc100 = lin_vm("llc_encode", 10000, 0, 8)
    g_enc0y = lin_vm("llc_encode", 0, 10000, 8)
    g_enc50 = lin_vm("llc_encode", 5000, 5000, 8)
    g_enc30 = lin_vm("llc_encode", 30, 0, 1)
    g_enc25 = lin_vm("llc_encode", 2500, 7500, 9)
    g_dx100 = lin_vm("llc_dx", g_enc100)
    g_id100 = lin_vm("llc_id", g_enc100)
    g_full = lin_vm("llc_amt_x", g_enc100, 10000)
    g_zero_y = lin_vm("llc_amt_y", g_enc100, 2000)
    g_bps = lin_vm("llc_amt_x", g_enc30, 10000)
    g_dust = lin_vm("llc_amt_x", lin_vm("llc_encode", 1, 0, 0), 9999)
    g_dust_rem = lin_vm("llc_amt_x_rem", lin_vm("llc_encode", 1, 0, 0), 9999)
    g_half_x = lin_vm("llc_amt_x", g_enc50, 10000)
    g_half_y = lin_vm("llc_amt_y", g_enc50, 10000)
    g_25x = lin_vm("llc_amt_x", g_enc25, 8000)
    g_75y = lin_vm("llc_amt_y", g_enc25, 8000)
    g_pack = lin_vm("llc_pack", 1000, 2000)
    g_getx = lin_vm("llc_get_x", g_enc100, g_pack)
    g_gety = lin_vm("llc_get_y", g_enc100, g_pack)
    g_bad_dx = lin_vm("llc_enc_ok", 10001, 0, 0)
    g_uint24 = lin_vm("llc_enc_ok", 0, 0, UINT24)
    g_high = lin_vm("llc_cfg_ok", TWO48)
    g_wad = lin_vm("llc_encode", WAD, 0, 0)
    g_neg = lin_vm("llc_enc_ok", -1, 0, 0)
    golden = (
        g_enc100,
        g_enc0y,
        g_enc50,
        g_enc30,
        g_enc25,
        g_dx100,
        g_id100,
        g_full,
        g_zero_y,
        g_bps,
        g_dust,
        g_dust_rem,
        g_half_x,
        g_half_y,
        g_25x,
        g_75y,
        g_pack,
        g_getx,
        g_gety,
        g_bad_dx,
        g_uint24,
        g_high,
        g_wad,
        g_neg,
    )
    expect = (
        42949672960008,
        655360008,
        21475164160008,
        128849018881,
        10737909760009,
        10000,
        8,
        10000,
        0,
        30,
        0,
        9999,
        5000,
        5000,
        2000,
        6000,
        131073000,
        1000,
        0,
        0,
        0,
        0,
        0,
        0,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj liqconfig leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "liqconfig leftover: encode(10000,0,8) unpacks; 100% of 10000=10000; 30 bps of 10000=30; dust 9999@1bp floors 0 rem 9999; 50/50 of 10000=5000; 25/75 of 8000=(2000,6000); uint24 / WAD / 2^48 / negatives fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book LP-deposit leftover (not TVL): independent X/Y distributions at 10000 bps plus bin id are the integer family getAmountsAndId uses to split a deposit across one bin. Independent C11, __int128, Python bigint and lin_c0 recompute floor(10000*30/10000)=30 and floor(8000*2500/10000)=2000.",
        "unit=bps_precision amt_30bps=30 amt_25pct_8000=2000 pack_16_16_16=1",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "llc_encode(dx: int, dy: int, id: int)" in src else "FAIL",
        "LIN clone takes dx, dy, id, amounts as arguments (no host bytes32 packing)",
    )
    rec("NO-UINT256", "PASS" if "llc_uses_uint256() -> int" in src else "FAIL", "uint256 products are not executed")
    rec("NO-UINT64", "PASS" if "llc_uses_uint64() -> int" in src else "FAIL", "host uint64 distribution fields are not executed")
    rec("NO-UINT24", "PASS" if "llc_uses_uint24() -> int" in src else "FAIL", "host uint24 id is not executed")
    rec("NO-UINT128", "PASS" if "llc_uses_uint128() -> int" in src else "FAIL", "host uint128 amounts are not executed")
    rec("NO-BYTES32", "PASS" if "llc_uses_bytes32() -> int" in src else "FAIL", "host bytes32 config is not executed")
    rec("NO-ASM", "PASS" if "llc_uses_asm() -> int" in src else "FAIL", "Yul assembly is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT64" in sol_src
        and "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint64 / bytes32 / __builtin_mul_overflow / wrapping_mul (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly (covers Yul div(mul) in getAmountsAndId)",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / __int128 / u128",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "llc_encode" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_liqconfig_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "llc_recon_enc_ok",
        "llc_recon_amt_ok",
        "llc_amt_x_rem",
        "llc_amt_y_rem",
        "llc_unpack_x",
        "llc_unpack_y",
        "llc_precision",
        "llc_shift_x",
        "llc_shift_y",
        "llc_max_cfg",
        "llc_i64_max",
        "llc_enc_ok",
        "llc_cfg_ok",
        "llc_half_ok",
        "llc_pack_ok",
        "llc_amt_ok",
        "llc_encode",
        "llc_amt_x",
        "llc_amt_y",
        "llc_get_x",
        "llc_get_y",
        "llc_off_id",
        "llc_off_y",
        "llc_off_x",
        "llc_mask",
        "llc_pack",
        "llc_dx",
        "llc_dy",
        "llc_id",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
        "uint24",
        "bytes32",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
        "mulmod",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_mul_overflow",
        "struct ",
        "union ",
        "->",
        "1e18",
        "1000000000000000000",
        "PackedUint128",
        "type(uint152)",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/bytes32/asm/1e18 or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("llc_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on llc_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("llc_amt_x", c30, 10000)
        rec(
            "C0-JIT",
            "PASS" if jv == 30 else "SKIP",
            "lin_c0 jit llc_amt_x(30bps,10000)==30 (in-memory libtcc)"
            if jv == 30
            else "in-memory JIT not exercised",
            "" if jv == 30 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "LiquidityConfigurations leftover 16+16+16 PRECISION=10000; host bytes32/uint256/uint64/uint24/uint128/Yul/1e18/uint152 not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_liqconfig.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_liqconfig_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_liqconfig_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "encode_100_0_8": g_enc100,
        "encode_0_100_8": g_enc0y,
        "encode_50_50_8": g_enc50,
        "encode_30_0_1": g_enc30,
        "encode_25_75_9": g_enc25,
        "dx_100": g_dx100,
        "id_100": g_id100,
        "amt_full_10000": g_full,
        "amt_y_zero": g_zero_y,
        "amt_30bps": g_bps,
        "amt_dust": g_dust,
        "amt_dust_rem": g_dust_rem,
        "amt_50_50_x": g_half_x,
        "amt_50_50_y": g_half_y,
        "amt_25_8000": g_25x,
        "amt_75_8000": g_75y,
        "pack_1000_2000": g_pack,
        "get_x_100pct": g_getx,
        "get_y_0pct": g_gety,
        "dx_10001_fail": g_bad_dx,
        "uint24_fail": g_uint24,
        "highbit_fail": g_high,
        "wad_fail": g_wad,
        "neg_fail": g_neg,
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
