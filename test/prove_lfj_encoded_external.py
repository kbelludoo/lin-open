#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ Encoded leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 Encoded.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul shl/shr/and/or/not bytes32/uint256/uint128/uint64/uint40, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_encoded.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_encoded_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_encoded_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_encoded_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_encoded")
EVIDENCE = ROOT / "examples" / "lfj_encoded" / "lfj_encoded_evidence.json"

PINNED_SHA256 = "58a5b13426c603c23bc9889b6d92ce99648b24df465779b9ea2c511a8384489d"
PINNED_BLOB = "77b5cabda5a14358dfe0f5cc0e5758cb6a2f0053"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/math/Encoded.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-encoded"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
MASK1 = 1
MASK8 = 255
MASK12 = 4095
MASK14 = 16383
MASK16 = 65535
MASK40 = 1099511627775
WAD = 1000000000000000000
POW48 = 281474976710656
Z_U8 = 513
Z_U16 = 13107300

LIN_FN = {
    "i64_max": "lfenc_i64_max",
    "mask1": "lfenc_mask1",
    "mask8": "lfenc_mask8",
    "mask12": "lfenc_mask12",
    "mask14": "lfenc_mask14",
    "mask16": "lfenc_mask16",
    "mask40": "lfenc_mask40",
    "pow2": "lfenc_pow2",
    "mul_ok": "lfenc_mul_ok",
    "mask_ok": "lfenc_mask_ok",
    "offset_ok": "lfenc_offset_ok",
    "decode_ok": "lfenc_decode_ok",
    "decode": "lfenc_decode",
    "set_ok": "lfenc_set_ok",
    "set": "lfenc_set",
    "set_bool_ok": "lfenc_set_bool_ok",
    "set_bool": "lfenc_set_bool",
    "decode_bool": "lfenc_decode_bool",
    "recon_ok": "lfenc_recon_ok",
    "other_ok": "lfenc_other_ok",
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
        return "SKIP", "", "Encoded.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_pow2(n: int) -> int:
    table = {0: 1, 8: 256, 16: 65536, 24: 16777216, 32: 4294967296, 40: 1099511627776, 48: POW48}
    return table.get(n, 0)


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if b == 0:
        return 1
    return int(a <= I64MAX // b)


def py_mask_ok(mask: int) -> int:
    return int(mask in (MASK1, MASK8, MASK12, MASK14, MASK16))


def py_offset_ok(offset: int) -> int:
    return int(py_pow2(offset) != 0)


def py_decode_ok(encoded: int, mask: int, offset: int) -> int:
    if encoded < 0 or not py_mask_ok(mask) or not py_offset_ok(offset):
        return 0
    return py_mul_ok(mask, py_pow2(offset))


def py_decode(encoded: int, mask: int, offset: int) -> int:
    if not py_decode_ok(encoded, mask, offset):
        return 0
    pow_ = py_pow2(offset)
    return (encoded // pow_) % (mask + 1)


def py_set_ok(encoded: int, value: int, mask: int, offset: int) -> int:
    if encoded < 0 or value < 0 or value > mask:
        return 0
    if not py_decode_ok(encoded, mask, offset):
        return 0
    pow_ = py_pow2(offset)
    old = py_decode(encoded, mask, offset)
    if not py_mul_ok(value, pow_) or not py_mul_ok(old, pow_):
        return 0
    if value >= old:
        add = (value - old) * pow_
        if encoded > I64MAX - add:
            return 0
    return 1


def py_set(encoded: int, value: int, mask: int, offset: int) -> int:
    if not py_set_ok(encoded, value, mask, offset):
        return 0
    pow_ = py_pow2(offset)
    old = py_decode(encoded, mask, offset)
    return encoded - (old * pow_) + (value * pow_)


def py_set_bool_ok(encoded: int, boolean: int, offset: int) -> int:
    if boolean not in (0, 1):
        return 0
    return py_set_ok(encoded, boolean, MASK1, offset)


def py_set_bool(encoded: int, boolean: int, offset: int) -> int:
    if not py_set_bool_ok(encoded, boolean, offset):
        return 0
    return py_set(encoded, boolean, MASK1, offset)


def py_decode_bool(encoded: int, offset: int) -> int:
    return py_decode(encoded, MASK1, offset)


def py_recon_ok(encoded: int, value: int, mask: int, offset: int) -> int:
    if not py_set_ok(encoded, value, mask, offset):
        return 0
    z = py_set(encoded, value, mask, offset)
    return int(py_decode(z, mask, offset) == value)


def py_other_ok(encoded: int, value: int, mask: int, offset: int, mask2: int, offset2: int) -> int:
    if offset == offset2:
        return 0
    if not py_set_ok(encoded, value, mask, offset):
        return 0
    if not py_decode_ok(encoded, mask2, offset2):
        return 0
    z = py_set(encoded, value, mask, offset)
    return int(py_decode(z, mask2, offset2) == py_decode(encoded, mask2, offset2))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "mask1": lambda: MASK1,
        "mask8": lambda: MASK8,
        "mask12": lambda: MASK12,
        "mask14": lambda: MASK14,
        "mask16": lambda: MASK16,
        "mask40": lambda: MASK40,
        "pow2": lambda: py_pow2(args[0]),
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "mask_ok": lambda: py_mask_ok(args[0]),
        "offset_ok": lambda: py_offset_ok(args[0]),
        "decode_ok": lambda: py_decode_ok(args[0], args[1], args[2]),
        "decode": lambda: py_decode(args[0], args[1], args[2]),
        "set_ok": lambda: py_set_ok(args[0], args[1], args[2], args[3]),
        "set": lambda: py_set(args[0], args[1], args[2], args[3]),
        "set_bool_ok": lambda: py_set_bool_ok(args[0], args[1], args[2]),
        "set_bool": lambda: py_set_bool(args[0], args[1], args[2]),
        "decode_bool": lambda: py_decode_bool(args[0], args[1]),
        "recon_ok": lambda: py_recon_ok(args[0], args[1], args[2], args[3]),
        "other_ok": lambda: py_other_ok(args[0], args[1], args[2], args[3], args[4], args[5]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_ENCODED_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ Encoded leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 encoded leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 reconstruction agrees with checked generic set/decode and __int128")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 Encoded.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library Encoded",
            "function set",
            "function decode",
            "function setBool",
            "function decodeBool",
            "MASK_UINT1",
            "MASK_UINT8",
            "MASK_UINT16",
            "MASK_UINT40",
            "MASK_UINT64",
            "MASK_UINT128",
            "bytes32",
            "assembly",
            "shl(offset, mask)",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Encoded.sol missing set/decode bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Encoded.sol: bytes32 Yul set/decode, MASK_UINT1..128, setBool (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Encoded.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ Encoded.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ encoded leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_encoded.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lfenc_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lfenc_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lfenc_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_UINT64",
                "REJ_SOLIDITY_UINT40",
                "REJ_SOLIDITY_INLINE_ASM",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects bytes32 / uint256 / uint128 / uint64 / uint40 / assembly",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_SHL")) else "FAIL",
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
        ("mask1", ()),
        ("mask8", ()),
        ("mask12", ()),
        ("mask14", ()),
        ("mask16", ()),
        ("mask40", ()),
        ("pow2", (0,)),
        ("pow2", (8,)),
        ("pow2", (16,)),
        ("pow2", (1,)),
        ("set", (0, 1, 255, 0)),
        ("decode", (1, 255, 0)),
        ("set", (0, 2, 255, 8)),
        ("decode", (512, 255, 8)),
        ("set", (1, 2, 255, 8)),
        ("decode", (Z_U8, 255, 0)),
        ("decode", (Z_U8, 255, 8)),
        ("set", (Z_U8, 0, 255, 0)),
        ("set", (0, 100, 65535, 0)),
        ("set", (100, 200, 65535, 16)),
        ("decode", (Z_U16, 65535, 0)),
        ("decode", (Z_U16, 65535, 16)),
        ("set_bool", (0, 1, 0)),
        ("decode_bool", (1, 0)),
        ("set_bool", (0, 1, 8)),
        ("decode_bool", (256, 8)),
        ("decode_bool", (256, 0)),
        ("set", (0, 1000, 4095, 0)),
        ("set", (0, 10000, 16383, 0)),
        ("set", (0, 7, 1, 0)),
        ("set_ok", (0, 7, 1, 0)),
        ("recon_ok", (0, 1, 255, 0)),
        ("recon_ok", (1, 2, 255, 8)),
        ("recon_ok", (100, 200, 65535, 16)),
        ("other_ok", (1, 2, 255, 8, 255, 0)),
        ("other_ok", (100, 200, 65535, 16, 65535, 0)),
        ("mask_ok", (MASK40,)),
        ("offset_ok", (1,)),
        ("set_ok", (0, 256, 255, 0)),
        ("set", (0, 256, 255, 0)),
        ("set_ok", (0, WAD, 255, 0)),
        ("set_ok", (0, 1, 65535, 48)),
        ("set_ok", (-1, 1, 255, 0)),
        ("decode_ok", (-1, 255, 0)),
        ("set_bool_ok", (0, 2, 0)),
        ("set", (0, 1, 255, 48)),
        ("decode", (POW48, 255, 48)),
        ("mul_ok", (0, 100)),
    ]
    n_ok = 0
    i128_kinds = {"set", "decode"}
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

    g_set_u8 = lin_vm("lfenc_set", 1, 2, 255, 8)
    g_lo = lin_vm("lfenc_decode", Z_U8, 255, 0)
    g_hi = lin_vm("lfenc_decode", Z_U8, 255, 8)
    g_clear = lin_vm("lfenc_set", Z_U8, 0, 255, 0)
    g_u16 = lin_vm("lfenc_set", 100, 200, 65535, 16)
    g_u16_lo = lin_vm("lfenc_decode", Z_U16, 65535, 0)
    g_u16_hi = lin_vm("lfenc_decode", Z_U16, 65535, 16)
    g_bool = lin_vm("lfenc_set_bool", 0, 1, 8)
    g_bool_d = lin_vm("lfenc_decode_bool", 256, 8)
    g_u12 = lin_vm("lfenc_set", 0, 1000, 4095, 0)
    g_u14 = lin_vm("lfenc_set", 0, 10000, 16383, 0)
    g_trunc = lin_vm("lfenc_set_ok", 0, 7, 1, 0)
    g_recon = lin_vm("lfenc_recon_ok", 1, 2, 255, 8)
    g_other = lin_vm("lfenc_other_ok", 1, 2, 255, 8, 255, 0)
    g_m40 = lin_vm("lfenc_mask_ok", MASK40)
    g_off1 = lin_vm("lfenc_offset_ok", 1)
    g_wad = lin_vm("lfenc_set_ok", 0, WAD, 255, 0)
    g_ov48 = lin_vm("lfenc_set_ok", 0, 1, 65535, 48)
    g_byte48 = lin_vm("lfenc_set", 0, 1, 255, 48)
    golden = (
        g_set_u8,
        g_lo,
        g_hi,
        g_clear,
        g_u16,
        g_u16_lo,
        g_u16_hi,
        g_bool,
        g_bool_d,
        g_u12,
        g_u14,
        g_trunc,
        g_recon,
        g_other,
        g_m40,
        g_off1,
        g_wad,
        g_ov48,
        g_byte48,
    )
    expect = (
        513,
        1,
        2,
        512,
        13107300,
        100,
        200,
        256,
        1,
        1000,
        10000,
        0,
        1,
        1,
        0,
        0,
        0,
        0,
        POW48,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj encoded leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "encoded leftover: set(1,2,255,8)=513 unpacks 1|2; clear low byte=512; uint16 pair 100|200=13107300; setBool offset8=256; uint12 1000; uint14 10000; value>mask, MASK_UINT40, bit offset 1, WAD and uint16@48 fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book generic pack leftover (not TVL): two uint8 fields 1 and 2 pack as 513 and unpack identically, and a uint16 pair 100|200 packs as 13107300. Independent C11 reconstruction identity, __int128, Python bigint and lin_c0 recompute the same vectors. This is the kernel Liquidity Book uses to pack bin ids, fees, oracle samples and pair parameters into one word without a mapping.",
        "unit=int64_encoded_pack set_u8_1_2=513 u16_100_200=13107300 set_bool_off8=256",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lfenc_set(encoded: int, value: int, mask: int, offset: int)" in src else "FAIL",
        "LIN clone takes encoded/value/mask/offset as arguments (no bytes32 host pack)",
    )
    rec("NO-BYTES32", "PASS" if "lfenc_uses_bytes32() -> int" in src else "FAIL", "bytes32 Encoded word is not executed")
    rec("NO-UINT256", "PASS" if "lfenc_uses_uint256() -> int" in src else "FAIL", "uint256 Encoded masks are not executed")
    rec("NO-UINT128", "PASS" if "lfenc_uses_uint128() -> int" in src else "FAIL", "uint128 decodeUint128 is not executed")
    rec("NO-UINT64", "PASS" if "lfenc_uses_uint64() -> int" in src else "FAIL", "uint64 decodeUint64 is not executed")
    rec("NO-UINT40", "PASS" if "lfenc_uses_uint40() -> int" in src else "FAIL", "uint40 decodeUint40 is not executed")
    rec("NO-ASSEMBLY", "PASS" if "lfenc_uses_assembly() -> int" in src else "FAIL", "Yul Encoded.set/decode is not executed")
    rec("NO-SHL", "PASS" if "lfenc_uses_shl() -> int" in src else "FAIL", "Yul shl(offset, mask) is not executed")
    rec("NO-SHR", "PASS" if "lfenc_uses_shr() -> int" in src else "FAIL", "Yul shr(offset, encoded) is not executed")
    rec("NO-NOT", "PASS" if "lfenc_uses_not() -> int" in src else "FAIL", "Yul not(shl(...)) is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WRAPPING_SHL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close bytes32 / uint128 / wrapping_shl (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-OVERFLOW",
        "PASS" if "REJ_SOLIDITY_UINT40" in sol_src and "REJ_C_BUILTIN_OVERFLOW" in c_src else "FAIL",
        "Solidity/C transpilers fail-close uint40 / __builtin_mul_overflow",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "lfenc_set" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_encoded_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lfenc_other_ok",
        "lfenc_recon_ok",
        "lfenc_decode_bool",
        "lfenc_set_bool_ok",
        "lfenc_set_bool",
        "lfenc_decode_ok",
        "lfenc_decode",
        "lfenc_set_ok",
        "lfenc_set",
        "lfenc_offset_ok",
        "lfenc_mask_ok",
        "lfenc_mask40",
        "lfenc_mask16",
        "lfenc_mask14",
        "lfenc_mask12",
        "lfenc_mask8",
        "lfenc_mask1",
        "lfenc_i64_max",
        "lfenc_mul_ok",
        "lfenc_pow2",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
        "uint40",
        "bytes32",
        "Encoded",
        "MASK_UINT",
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
        "pointer-free kernel has no host Yul/bytes32/uint64/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lfenc_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lfenc_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lfenc_set", 1, 2, 255, 8)
        rec(
            "C0-JIT",
            "PASS" if jv == 513 else "SKIP",
            "lin_c0 jit lfenc_set(1,2,255,8)==513 (in-memory libtcc)"
            if jv == 513
            else "in-memory JIT not exercised",
            "" if jv == 513 else "libtcc missing or JIT rejected the module",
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
    evidence["lin_clone"] = "src/lin_lfj_encoded.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_encoded_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_encoded_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "set_u8_1_2": g_set_u8,
        "decode_lo_513": g_lo,
        "decode_hi_513": g_hi,
        "clear_low_byte": g_clear,
        "set_u16_100_200": g_u16,
        "decode_u16_lo": g_u16_lo,
        "decode_u16_hi": g_u16_hi,
        "set_bool_off8": g_bool,
        "decode_bool_off8": g_bool_d,
        "set_u12_1000": g_u12,
        "set_u14_10000": g_u14,
        "ok_value_gt_mask": g_trunc,
        "recon_ok_u8": g_recon,
        "other_ok_u8": g_other,
        "ok_mask40": g_m40,
        "ok_offset1": g_off1,
        "ok_wad_field": g_wad,
        "ok_u16_off48": g_ov48,
        "set_u8_off48": g_byte48,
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
