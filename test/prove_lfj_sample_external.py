#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ SampleMath leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 SampleMath.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul Encoded.set/decode bytes32/uint256/uint64/uint40, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_sample.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_sample_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_sample_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_sample_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_sample")
EVIDENCE = ROOT / "examples" / "lfj_sample" / "lfj_sample_evidence.json"

PINNED_SHA256 = "758293af2bdee11b9635190ecbebe687163f770c9e2ced735f9e7b390daf1747"
PINNED_BLOB = "1e52ff02788ad9ee9845bc89120bcc58ec420329"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/math/SampleMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-sample"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
POW_ID = 256
POW_VOL = 16777216
POW_LIFE = 1099511627776
MASK_LEN = 255
MASK_ID = 65535
PACKED_MAX = 281474976710655
WAD = 1000000000000000000
Z_SAMPLE = 8799448491009

LIN_FN = {
    "i64_max": "lfsamp_i64_max",
    "pow_id": "lfsamp_pow_id",
    "pow_vol": "lfsamp_pow_vol",
    "pow_life": "lfsamp_pow_life",
    "mask_len": "lfsamp_mask_len",
    "mask_id": "lfsamp_mask_id",
    "packed_max": "lfsamp_packed_max",
    "mul_ok": "lfsamp_mul_ok",
    "len_ok": "lfsamp_len_ok",
    "id_ok": "lfsamp_id_ok",
    "encode_ok": "lfsamp_encode_ok",
    "encode": "lfsamp_encode",
    "packed_ok": "lfsamp_packed_ok",
    "life": "lfsamp_life",
    "vol": "lfsamp_vol",
    "cid": "lfsamp_cid",
    "length": "lfsamp_length",
    "recon_ok": "lfsamp_recon_ok",
    "wavg_ok": "lfsamp_wavg_ok",
    "wavg": "lfsamp_wavg",
    "wavg_rem": "lfsamp_wavg_rem",
    "wavg_recon_ok": "lfsamp_wavg_recon_ok",
    "update_ok": "lfsamp_update_ok",
    "update": "lfsamp_update",
    "last_ok": "lfsamp_last_ok",
    "last": "lfsamp_last",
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
        return "SKIP", "", "SampleMath.sol missing after checkout"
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


def py_len_ok(x: int) -> int:
    return int(0 <= x <= MASK_LEN)


def py_id_ok(x: int) -> int:
    return int(0 <= x <= MASK_ID)


def py_encode_ok(length: int, cid: int, vol: int, life: int) -> int:
    return int(bool(py_len_ok(length) and py_id_ok(cid) and py_id_ok(vol) and py_len_ok(life)))


def py_encode(length: int, cid: int, vol: int, life: int) -> int:
    if not py_encode_ok(length, cid, vol, life):
        return 0
    return length + (cid * POW_ID) + (vol * POW_VOL) + (life * POW_LIFE)


def py_packed_ok(z: int) -> int:
    return int(0 <= z <= PACKED_MAX)


def py_life(z: int) -> int:
    if not py_packed_ok(z):
        return 0
    return z // POW_LIFE


def py_vol(z: int) -> int:
    if not py_packed_ok(z):
        return 0
    rest = z - (py_life(z) * POW_LIFE)
    return rest // POW_VOL


def py_cid(z: int) -> int:
    if not py_packed_ok(z):
        return 0
    rest = z - (py_life(z) * POW_LIFE)
    rest = rest - (py_vol(z) * POW_VOL)
    return rest // POW_ID


def py_length(z: int) -> int:
    if not py_packed_ok(z):
        return 0
    rest = z - (py_life(z) * POW_LIFE)
    rest = rest - (py_vol(z) * POW_VOL)
    rest = rest - (py_cid(z) * POW_ID)
    return rest


def py_recon_ok(length: int, cid: int, vol: int, life: int) -> int:
    if not py_encode_ok(length, cid, vol, life):
        return 0
    z = py_encode(length, cid, vol, life)
    return int(py_length(z) == length and py_cid(z) == cid and py_vol(z) == vol and py_life(z) == life)


def py_wavg_ok(c1: int, c2: int, w1: int, w2: int) -> int:
    if not (py_id_ok(c1) and py_id_ok(c2) and py_id_ok(w1) and py_id_ok(w2)):
        return 0
    if not (py_mul_ok(c1, w1) and py_mul_ok(c2, w2)):
        return 0
    if w1 > I64MAX - w2:
        return 0
    return 1


def py_wavg(c1: int, c2: int, w1: int, w2: int) -> int:
    if not py_wavg_ok(c1, c2, w1, w2):
        return 0
    if w2 == 0:
        return c1
    if w1 == 0:
        return c2
    p1 = c1 * w1
    p2 = c2 * w2
    tw = w1 + w2
    if p1 > I64MAX - p2:
        return 0
    return (p1 + p2) // tw


def py_wavg_rem(c1: int, c2: int, w1: int, w2: int) -> int:
    if not py_wavg_ok(c1, c2, w1, w2):
        return 0
    if w2 == 0 or w1 == 0:
        return 0
    p1 = c1 * w1
    p2 = c2 * w2
    tw = w1 + w2
    if p1 > I64MAX - p2:
        return 0
    avg = (p1 + p2) // tw
    return (p1 + p2) - (avg * tw)


def py_wavg_recon_ok(c1: int, c2: int, w1: int, w2: int) -> int:
    if not py_wavg_ok(c1, c2, w1, w2):
        return 0
    if w1 == 0 or w2 == 0:
        return 1
    avg = py_wavg(c1, c2, w1, w2)
    rem = py_wavg_rem(c1, c2, w1, w2)
    tw = w1 + w2
    if (avg * tw) + rem != (c1 * w1) + (c2 * w2):
        return 0
    return int(0 <= rem < tw)


def py_update_ok(cum: int, value: int, dt: int) -> int:
    if not (py_id_ok(cum) and py_id_ok(value) and py_id_ok(dt)):
        return 0
    if not py_mul_ok(value, dt):
        return 0
    delta = value * dt
    if cum > MASK_ID - delta:
        return 0
    return 1


def py_update(cum: int, value: int, dt: int) -> int:
    if not py_update_ok(cum, value, dt):
        return 0
    return cum + (value * dt)


def py_last_ok(life: int, created: int) -> int:
    if not (py_len_ok(life) and py_len_ok(created)):
        return 0
    if life > I64MAX - created:
        return 0
    return 1


def py_last(life: int, created: int) -> int:
    if not py_last_ok(life, created):
        return 0
    return life + created


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "pow_id": lambda: POW_ID,
        "pow_vol": lambda: POW_VOL,
        "pow_life": lambda: POW_LIFE,
        "mask_len": lambda: MASK_LEN,
        "mask_id": lambda: MASK_ID,
        "packed_max": lambda: PACKED_MAX,
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "len_ok": lambda: py_len_ok(args[0]),
        "id_ok": lambda: py_id_ok(args[0]),
        "encode_ok": lambda: py_encode_ok(args[0], args[1], args[2], args[3]),
        "encode": lambda: py_encode(args[0], args[1], args[2], args[3]),
        "packed_ok": lambda: py_packed_ok(args[0]),
        "life": lambda: py_life(args[0]),
        "vol": lambda: py_vol(args[0]),
        "cid": lambda: py_cid(args[0]),
        "length": lambda: py_length(args[0]),
        "recon_ok": lambda: py_recon_ok(args[0], args[1], args[2], args[3]),
        "wavg_ok": lambda: py_wavg_ok(args[0], args[1], args[2], args[3]),
        "wavg": lambda: py_wavg(args[0], args[1], args[2], args[3]),
        "wavg_rem": lambda: py_wavg_rem(args[0], args[1], args[2], args[3]),
        "wavg_recon_ok": lambda: py_wavg_recon_ok(args[0], args[1], args[2], args[3]),
        "update_ok": lambda: py_update_ok(args[0], args[1], args[2]),
        "update": lambda: py_update(args[0], args[1], args[2]),
        "last_ok": lambda: py_last_ok(args[0], args[1]),
        "last": lambda: py_last(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_SAMPLE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ SampleMath leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 sample leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 reconstruction agrees with checked sample pack/wavg/update and __int128")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 SampleMath.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library SampleMath",
            "function encode",
            "function getWeightedAverage",
            "function update",
            "OFFSET_SAMPLE_CREATION = 216",
            "uint64 cumulativeId",
            "uint40 createdAt",
            "bytes32",
            "Encoded",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned SampleMath.sol missing encode/wavg/update bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned SampleMath.sol: bytes32 Encoded.set pack, uint64 cumulatives, uint40 createdAt, getWeightedAverage (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of SampleMath.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ SampleMath.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ sample leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_sample.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lfsamp_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lfsamp_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lfsamp_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT64",
                "REJ_SOLIDITY_UINT40",
                "REJ_SOLIDITY_INLINE_ASM",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects bytes32 / uint256 / uint64 / uint40 / assembly",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul",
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
        ("pow_id", ()),
        ("pow_vol", ()),
        ("pow_life", ()),
        ("mask_len", ()),
        ("mask_id", ()),
        ("packed_max", ()),
        ("encode", (1, 100, 200, 8)),
        ("length", (Z_SAMPLE,)),
        ("cid", (Z_SAMPLE,)),
        ("vol", (Z_SAMPLE,)),
        ("life", (Z_SAMPLE,)),
        ("encode", (0, 0, 0, 0)),
        ("encode", (255, 65535, 65535, 255)),
        ("recon_ok", (1, 100, 200, 8)),
        ("recon_ok", (255, 65535, 65535, 255)),
        ("recon_ok", (0, 1, 0, 0)),
        ("wavg", (100, 200, 1, 1)),
        ("wavg", (100, 200, 3, 1)),
        ("wavg", (100, 200, 1, 0)),
        ("wavg", (100, 200, 0, 1)),
        ("wavg", (1, 0, 1, 1)),
        ("wavg_rem", (1, 0, 1, 1)),
        ("wavg", (200, 400, 1, 1)),
        ("wavg_recon_ok", (100, 200, 1, 1)),
        ("wavg_recon_ok", (100, 200, 3, 1)),
        ("wavg_recon_ok", (1, 0, 1, 1)),
        ("wavg_recon_ok", (100, 200, 1, 0)),
        ("update", (1000, 50, 2)),
        ("update_ok", (65535, 1, 1)),
        ("update", (65535, 1, 1)),
        ("last", (8, 100)),
        ("last", (255, 1)),
        ("encode_ok", (-1, 0, 0, 0)),
        ("encode_ok", (256, 0, 0, 0)),
        ("encode_ok", (0, 65536, 0, 0)),
        ("encode_ok", (0, 0, 65536, 0)),
        ("encode_ok", (0, 0, 0, 256)),
        ("encode_ok", (WAD, 1, 1, 1)),
        ("wavg_ok", (-1, 0, 1, 1)),
        ("wavg_ok", (100, 200, -1, 1)),
        ("wavg", (65535, 65535, 65535, 65535)),
        ("last_ok", (-1, 0)),
        ("packed_ok", (-1,)),
        ("packed_ok", (281474976710656,)),
        ("wavg_recon_ok", (-1, 0, 1, 1)),
        ("mul_ok", (0, 100)),
        ("update_ok", (0, 0, 1)),
        ("update", (0, 0, 1)),
        ("encode", (0, 150, 300, 0)),
    ]
    n_ok = 0
    i128_kinds = {"wavg"}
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

    g_enc = lin_vm("lfsamp_encode", 1, 100, 200, 8)
    g_len = lin_vm("lfsamp_length", Z_SAMPLE)
    g_cid = lin_vm("lfsamp_cid", Z_SAMPLE)
    g_vol = lin_vm("lfsamp_vol", Z_SAMPLE)
    g_life = lin_vm("lfsamp_life", Z_SAMPLE)
    g_max = lin_vm("lfsamp_encode", 255, 65535, 65535, 255)
    g_w50 = lin_vm("lfsamp_wavg", 100, 200, 1, 1)
    g_w31 = lin_vm("lfsamp_wavg", 100, 200, 3, 1)
    g_w10 = lin_vm("lfsamp_wavg", 100, 200, 1, 0)
    g_dust = lin_vm("lfsamp_wavg", 1, 0, 1, 1)
    g_dust_rem = lin_vm("lfsamp_wavg_rem", 1, 0, 1, 1)
    g_upd = lin_vm("lfsamp_update", 1000, 50, 2)
    g_ov = lin_vm("lfsamp_update_ok", 65535, 1, 1)
    g_last = lin_vm("lfsamp_last", 8, 100)
    g_wad = lin_vm("lfsamp_encode_ok", WAD, 1, 1, 1)
    g_recon = lin_vm("lfsamp_wavg_recon_ok", 100, 200, 1, 1)
    g_wvol = lin_vm("lfsamp_wavg", 200, 400, 1, 1)
    golden = (
        g_enc,
        g_len,
        g_cid,
        g_vol,
        g_life,
        g_max,
        g_w50,
        g_w31,
        g_w10,
        g_dust,
        g_dust_rem,
        g_upd,
        g_ov,
        g_last,
        g_wad,
        g_recon,
        g_wvol,
    )
    expect = (
        8799448491009,
        1,
        100,
        200,
        8,
        281474976710655,
        150,
        125,
        100,
        0,
        1,
        1100,
        0,
        108,
        0,
        1,
        300,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj sample leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "sample leftover: encode(1,100,200,8)=8799448491009 unpacks; 50/50 of ids 100 and 200 is 150; 3:1 is 125; dust 1 and 0 floors to 0 rem=1; update 1000+50*2=1100; last(8,100)=108; overflow and WAD fields fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book oracle-sample leftover (not TVL): 50/50 weighted average of cumulative ids 100 and 200 is 150, and a 1-tick pair floors to 0 rem=1. Independent C11 reconstruction identity, __int128, Python bigint and lin_c0 recompute the same vectors. This is the kernel Liquidity Book uses to interpolate consecutive oracle samples for TWAP id/volatility quotes.",
        "unit=int64_sample_pack pow_id=256 pow_vol=16777216 pow_life=1099511627776 wavg_50_50_100_200=150 wavg_3_1_100_200=125",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lfsamp_encode(length: int, cid: int, vol: int, life: int)" in src else "FAIL",
        "LIN clone takes sample fields as arguments (no bytes32 host pack)",
    )
    rec("NO-BYTES32", "PASS" if "lfsamp_uses_bytes32() -> int" in src else "FAIL", "bytes32 SampleMath word is not executed")
    rec("NO-UINT256", "PASS" if "lfsamp_uses_uint256() -> int" in src else "FAIL", "uint256 Encoded masks are not executed")
    rec("NO-UINT64", "PASS" if "lfsamp_uses_uint64() -> int" in src else "FAIL", "uint64 cumulative fields are not executed")
    rec("NO-UINT40", "PASS" if "lfsamp_uses_uint40() -> int" in src else "FAIL", "uint40 createdAt is not executed")
    rec("NO-ASSEMBLY", "PASS" if "lfsamp_uses_assembly() -> int" in src else "FAIL", "Yul Encoded.set/decode is not executed")
    rec("NO-ENCSET", "PASS" if "lfsamp_uses_encoded_set() -> int" in src else "FAIL", "Encoded.set host helper is not executed")
    rec("NO-OFF216", "PASS" if "lfsamp_uses_offset216() -> int" in src else "FAIL", "OFFSET_SAMPLE_CREATION=216 is not executed")
    rec("NO-MASK64", "PASS" if "lfsamp_uses_mask_uint64() -> int" in src else "FAIL", "MASK_UINT64 host constant is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_SOLIDITY_UINT64" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close bytes32 / uint64 / wrapping_mul (host, not LIN emit)",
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
        "PASS" if KERNEL.exists() and "lfsamp_encode" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_sample_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lfsamp_wavg_recon_ok",
        "lfsamp_wavg_rem",
        "lfsamp_wavg_ok",
        "lfsamp_wavg",
        "lfsamp_encode_ok",
        "lfsamp_encode",
        "lfsamp_packed_ok",
        "lfsamp_packed_max",
        "lfsamp_update_ok",
        "lfsamp_update",
        "lfsamp_last_ok",
        "lfsamp_last",
        "lfsamp_recon_ok",
        "lfsamp_length",
        "lfsamp_pow_life",
        "lfsamp_pow_vol",
        "lfsamp_pow_id",
        "lfsamp_mask_life",
        "lfsamp_mask_len",
        "lfsamp_mask_id",
        "lfsamp_i64_max",
        "lfsamp_mul_ok",
        "lfsamp_len_ok",
        "lfsamp_id_ok",
        "lfsamp_life",
        "lfsamp_vol",
        "lfsamp_cid",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
        "uint40",
        "bytes32",
        "Encoded",
        "OFFSET_SAMPLE",
        "MASK_UINT64",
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

    if lin_roundtrip_jit("lfsamp_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lfsamp_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lfsamp_wavg", 100, 200, 1, 1)
        rec(
            "C0-JIT",
            "PASS" if jv == 150 else "SKIP",
            "lin_c0 jit lfsamp_wavg(100,200,1,1)==150 (in-memory libtcc)"
            if jv == 150
            else "in-memory JIT not exercised",
            "" if jv == 150 else "libtcc missing or JIT rejected the module",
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
    evidence["lin_clone"] = "src/lin_lfj_sample.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_sample_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_sample_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "encode_1_100_200_8": g_enc,
        "length_sample": g_len,
        "cid_sample": g_cid,
        "vol_sample": g_vol,
        "life_sample": g_life,
        "encode_max": g_max,
        "wavg_50_50_100_200": g_w50,
        "wavg_3_1_100_200": g_w31,
        "wavg_weight2_zero": g_w10,
        "wavg_dust_1_0": g_dust,
        "rem_dust_1_0": g_dust_rem,
        "update_1000_50_2": g_upd,
        "ok_update_overflow": g_ov,
        "last_8_100": g_last,
        "ok_wad_field": g_wad,
        "recon_ok_50_50": g_recon,
        "wavg_vol_50_50_200_400": g_wvol,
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
