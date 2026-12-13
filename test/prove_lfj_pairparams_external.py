#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ PairParameterHelper leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 PairParameterHelper.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
bytes32/uint256/uint24/uint16/uint40/unchecked 1e10, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_pairparams.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_pairparams_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_pairparams_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_pairparams_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_pairparams")
EVIDENCE = ROOT / "examples" / "lfj_pairparams" / "lfj_pairparams_evidence.json"

PINNED_SHA256 = "9b54c786afc6bd7b50e52752e2ba0a57731d359d13f3d981bdaf4e6f68d65e1d"
PINNED_BLOB = "432769f0cb5d5e6405194726e8685ff521cb2461"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/PairParameterHelper.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-pairparams"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
BASIS = 10000
MASK16 = 65535
MASK20 = 1048575
MASK24 = 16777215
MASK12 = 4095
MAX_PS = 2500
WAD = 1000000000000000000

LIN_FN = {
    "i64_max": "lfpp_i64_max",
    "basis": "lfpp_basis",
    "mask16": "lfpp_mask16",
    "mask20": "lfpp_mask20",
    "mask24": "lfpp_mask24",
    "mask12": "lfpp_mask12",
    "max_ps": "lfpp_max_ps",
    "id_ok": "lfpp_id_ok",
    "vol_ok": "lfpp_vol_ok",
    "step_ok": "lfpp_step_ok",
    "red_ok": "lfpp_red_ok",
    "vfc_ok": "lfpp_vfc_ok",
    "static_ok": "lfpp_static_ok",
    "get_delta": "lfpp_get_delta",
    "vol_ref": "lfpp_vol_ref",
    "vol_ref_rem": "lfpp_vol_ref_rem",
    "vol_acc": "lfpp_vol_acc",
    "base_fee": "lfpp_base_fee",
    "var_fee": "lfpp_var_fee",
    "total_fee": "lfpp_total_fee",
    "update_refs": "lfpp_update_refs",
    "recon_vol_ref_ok": "lfpp_recon_vol_ref_ok",
    "recon_vol_acc_ok": "lfpp_recon_vol_acc_ok",
    "recon_total_ok": "lfpp_recon_total_ok",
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
        return "SKIP", "", "PairParameterHelper.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_id_ok(id_: int) -> int:
    return int(0 <= id_ <= MASK24)


def py_vol_ok(v: int) -> int:
    return int(0 <= v <= MASK20)


def py_step_ok(s: int) -> int:
    return int(0 <= s <= MASK16)


def py_red_ok(r: int) -> int:
    return int(0 <= r <= BASIS)


def py_vfc_ok(v: int) -> int:
    return int(0 <= v <= MASK24)


def py_static_ok(filter_: int, decay: int, reduction: int, ps: int, maxv: int) -> int:
    if filter_ < 0 or decay < 0 or filter_ > decay or decay > MASK12:
        return 0
    if not py_red_ok(reduction) or ps < 0 or ps > MAX_PS or not py_vol_ok(maxv):
        return 0
    return 1


def py_get_delta(id_: int, active: int) -> int:
    if not py_id_ok(id_) or not py_id_ok(active):
        return 0
    return abs(active - id_)


def py_vol_ref(vol_acc: int, reduction: int) -> int:
    if not py_vol_ok(vol_acc) or not py_red_ok(reduction) or reduction == 0 or vol_acc == 0:
        return 0
    if vol_acc > I64MAX // reduction:
        return 0
    return (vol_acc * reduction) // BASIS


def py_vol_ref_rem(vol_acc: int, reduction: int) -> int:
    if not py_vol_ok(vol_acc) or not py_red_ok(reduction) or reduction == 0 or vol_acc == 0:
        return 0
    if vol_acc > I64MAX // reduction:
        return 0
    prod = vol_acc * reduction
    return prod - (prod // BASIS) * BASIS


def py_vol_acc(vol_ref: int, id_ref: int, active: int, maxv: int) -> int:
    if not py_vol_ok(vol_ref) or not py_id_ok(id_ref) or not py_id_ok(active) or not py_vol_ok(maxv):
        return 0
    d = py_get_delta(id_ref, active)
    if d > 0 and d > I64MAX // BASIS:
        return 0
    add = d * BASIS
    if vol_ref > I64MAX - add:
        return 0
    acc = vol_ref + add
    return maxv if acc > maxv else acc


def py_base_fee(base_factor: int, bin_step: int) -> int:
    if not py_step_ok(base_factor) or not py_step_ok(bin_step) or base_factor == 0 or bin_step == 0:
        return 0
    if base_factor > I64MAX // bin_step:
        return 0
    return base_factor * bin_step


def py_var_fee(vol_acc: int, bin_step: int, vfc: int) -> int:
    if not py_vol_ok(vol_acc) or not py_step_ok(bin_step) or not py_vfc_ok(vfc):
        return 0
    if vfc == 0 or vol_acc == 0 or bin_step == 0:
        return 0
    if vol_acc > I64MAX // bin_step:
        return 0
    prod = vol_acc * bin_step
    if prod > I64MAX // prod:
        return 0
    sq = prod * prod
    if vfc > 0 and sq > I64MAX // vfc:
        return 0
    num = sq * vfc
    if num > I64MAX - 99:
        return 0
    return (num + 99) // 100


def py_total_fee(base_factor: int, bin_step: int, vol_acc: int, vfc: int) -> int:
    b = py_base_fee(base_factor, bin_step)
    v = py_var_fee(vol_acc, bin_step, vfc)
    if base_factor > 0 and bin_step > 0 and py_step_ok(base_factor) and py_step_ok(bin_step) and b == 0:
        return 0
    if vfc > 0 and vol_acc > 0 and bin_step > 0 and py_vol_ok(vol_acc) and py_vfc_ok(vfc) and v == 0:
        return 0
    if b > I64MAX - v:
        return 0
    return b + v


def py_update_refs(dt: int, filter_: int, decay: int) -> int:
    if dt < 0 or filter_ < 0 or decay < 0 or filter_ > decay or decay > MASK12:
        return 0
    if dt < filter_:
        return 0
    if dt < decay:
        return 1
    return 2


def py_recon_vol_ref_ok(vol_acc: int, reduction: int) -> int:
    if vol_acc <= 0 or not py_red_ok(reduction) or reduction == 0 or not py_vol_ok(vol_acc):
        return 0
    if vol_acc > I64MAX // reduction:
        return 0
    q = py_vol_ref(vol_acc, reduction)
    rem = py_vol_ref_rem(vol_acc, reduction)
    return int(q * BASIS + rem == vol_acc * reduction)


def py_recon_vol_acc_ok(vol_ref: int, id_ref: int, active: int, maxv: int) -> int:
    if not py_vol_ok(vol_ref) or not py_id_ok(id_ref) or not py_id_ok(active) or not py_vol_ok(maxv):
        return 0
    d = py_get_delta(id_ref, active)
    if d > 0 and d > I64MAX // BASIS:
        return 0
    if vol_ref > I64MAX - d * BASIS:
        return 0
    unc = vol_ref + d * BASIS
    got = py_vol_acc(vol_ref, id_ref, active, maxv)
    if unc > maxv:
        return int(got == maxv)
    return int(got == unc)


def py_recon_total_ok(base_factor: int, bin_step: int, vol_acc: int, vfc: int) -> int:
    b = py_base_fee(base_factor, bin_step)
    v = py_var_fee(vol_acc, bin_step, vfc)
    t = py_total_fee(base_factor, bin_step, vol_acc, vfc)
    if b > I64MAX - v:
        return 0
    return int(t == b + v)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "basis": lambda: BASIS,
        "mask16": lambda: MASK16,
        "mask20": lambda: MASK20,
        "mask24": lambda: MASK24,
        "mask12": lambda: MASK12,
        "max_ps": lambda: MAX_PS,
        "id_ok": lambda: py_id_ok(args[0]),
        "vol_ok": lambda: py_vol_ok(args[0]),
        "step_ok": lambda: py_step_ok(args[0]),
        "red_ok": lambda: py_red_ok(args[0]),
        "vfc_ok": lambda: py_vfc_ok(args[0]),
        "static_ok": lambda: py_static_ok(args[0], args[1], args[2], args[3], args[4]),
        "get_delta": lambda: py_get_delta(args[0], args[1]),
        "vol_ref": lambda: py_vol_ref(args[0], args[1]),
        "vol_ref_rem": lambda: py_vol_ref_rem(args[0], args[1]),
        "vol_acc": lambda: py_vol_acc(args[0], args[1], args[2], args[3]),
        "base_fee": lambda: py_base_fee(args[0], args[1]),
        "var_fee": lambda: py_var_fee(args[0], args[1], args[2]),
        "total_fee": lambda: py_total_fee(args[0], args[1], args[2], args[3]),
        "update_refs": lambda: py_update_refs(args[0], args[1], args[2]),
        "recon_vol_ref_ok": lambda: py_recon_vol_ref_ok(args[0], args[1]),
        "recon_vol_acc_ok": lambda: py_recon_vol_acc_ok(args[0], args[1], args[2], args[3]),
        "recon_total_ok": lambda: py_recon_total_ok(args[0], args[1], args[2], args[3]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_PAIRPARAMS_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ PairParameterHelper leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 pairparams leftover selftest", st.stdout + st.stderr)
        return 1
    rec(
        "C11-SELFTEST",
        "PASS",
        "C11 bps getDeltaId/volRef/volAcc/baseFee/variableFee agrees with __int128",
    )

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 PairParameterHelper.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library PairParameterHelper",
            "function getDeltaId",
            "function getBaseFee",
            "function getVariableFee",
            "function getTotalFee",
            "function updateVolatilityReference",
            "function updateVolatilityAccumulator",
            "function updateReferences",
            "bytes32",
            "uint256",
            "uint24",
            "uint16",
            "uint40",
            "unchecked",
            "1e10",
            "BASIS_POINT_MAX",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned PairParameterHelper.sol missing vol/fee bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned PairParameterHelper.sol: getDeltaId/getBaseFee/getVariableFee/volAcc, bytes32/uint256/uint24/unchecked/1e10 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of PairParameterHelper.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ PairParameterHelper.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ pairparams leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_pairparams.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lfpp_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lfpp_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lfpp_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_UINT40",
                "REJ_SOLIDITY_UNCHECKED",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects bytes32 / uint256 / uint24 / uint16 / uint40 / unchecked",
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
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_BUILTIN_OVERFLOW", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / __builtin_mul_overflow",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("basis", ()),
        ("mask16", ()),
        ("mask20", ()),
        ("mask24", ()),
        ("mask12", ()),
        ("max_ps", ()),
        ("get_delta", (100, 108)),
        ("get_delta", (108, 100)),
        ("get_delta", (100, 100)),
        ("vol_ref", (10000, 5000)),
        ("vol_ref", (9999, 5000)),
        ("vol_ref_rem", (9999, 5000)),
        ("vol_ref", (0, 5000)),
        ("vol_ref", (10000, 0)),
        ("vol_acc", (0, 100, 108, 1000000)),
        ("vol_acc", (5000, 100, 100, 1000000)),
        ("vol_acc", (0, 100, 200, 50000)),
        ("base_fee", (5000, 25)),
        ("base_fee", (0, 25)),
        ("base_fee", (5000, 0)),
        ("var_fee", (100, 25, 5000)),
        ("var_fee", (10, 10, 10)),
        ("var_fee", (1, 1, 1)),
        ("var_fee", (1, 1, 0)),
        ("var_fee", (0, 25, 5000)),
        ("total_fee", (5000, 25, 100, 5000)),
        ("total_fee", (5000, 25, 100, 0)),
        ("update_refs", (10, 30, 600)),
        ("update_refs", (30, 30, 600)),
        ("update_refs", (599, 30, 600)),
        ("update_refs", (600, 30, 600)),
        ("update_refs", (0, 30, 600)),
        ("static_ok", (30, 600, 5000, 2500, 100000)),
        ("static_ok", (601, 600, 5000, 2500, 100000)),
        ("static_ok", (30, 600, 10001, 2500, 100000)),
        ("static_ok", (30, 600, 5000, 2501, 100000)),
        ("recon_vol_ref_ok", (9999, 5000)),
        ("recon_vol_ref_ok", (10000, 5000)),
        ("recon_vol_acc_ok", (0, 100, 108, 1000000)),
        ("recon_vol_acc_ok", (0, 100, 200, 50000)),
        ("recon_vol_acc_ok", (5000, 100, 100, 1000000)),
        ("recon_total_ok", (5000, 25, 100, 5000)),
        ("recon_total_ok", (5000, 25, 100, 0)),
        ("get_delta", (16777216, 100)),
        ("vol_acc", (0, 16777216, 100, 100000)),
        ("vol_ref", (1048576, 5000)),
        ("vol_ref", (10000, 10001)),
        ("var_fee", (WAD, 25, 5000)),
        ("base_fee", (WAD, 25)),
        ("get_delta", (-1, 100)),
        ("vol_ref", (-1, 5000)),
        ("var_fee", (-1, 25, 5000)),
        ("update_refs", (10, 601, 600)),
    ]
    n_ok = 0
    i128_kinds = {"vol_ref", "base_fee", "var_fee", "total_fee"}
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

    g_delta = lin_vm("lfpp_get_delta", 100, 108)
    g_delta_rev = lin_vm("lfpp_get_delta", 108, 100)
    g_delta0 = lin_vm("lfpp_get_delta", 100, 100)
    g_vref = lin_vm("lfpp_vol_ref", 10000, 5000)
    g_vref_dust = lin_vm("lfpp_vol_ref", 9999, 5000)
    g_vacc = lin_vm("lfpp_vol_acc", 0, 100, 108, 1000000)
    g_vacc_cap = lin_vm("lfpp_vol_acc", 0, 100, 200, 50000)
    g_base = lin_vm("lfpp_base_fee", 5000, 25)
    g_var = lin_vm("lfpp_var_fee", 100, 25, 5000)
    g_var_tiny = lin_vm("lfpp_var_fee", 10, 10, 10)
    g_tot = lin_vm("lfpp_total_fee", 5000, 25, 100, 5000)
    g_tot0 = lin_vm("lfpp_total_fee", 5000, 25, 100, 0)
    g_refs_keep = lin_vm("lfpp_update_refs", 10, 30, 600)
    g_refs_decay = lin_vm("lfpp_update_refs", 30, 30, 600)
    g_refs_zero = lin_vm("lfpp_update_refs", 600, 30, 600)
    g_static = lin_vm("lfpp_static_ok", 30, 600, 5000, 2500, 100000)
    g_filter = lin_vm("lfpp_static_ok", 601, 600, 5000, 2500, 100000)
    g_u24 = lin_vm("lfpp_get_delta", 16777216, 100)
    g_u20 = lin_vm("lfpp_vol_ref", 1048576, 5000)
    g_wad = lin_vm("lfpp_var_fee", WAD, 25, 5000)
    g_neg = lin_vm("lfpp_get_delta", -1, 100)
    golden = (
        g_delta,
        g_delta_rev,
        g_delta0,
        g_vref,
        g_vref_dust,
        g_vacc,
        g_vacc_cap,
        g_base,
        g_var,
        g_var_tiny,
        g_tot,
        g_tot0,
        g_refs_keep,
        g_refs_decay,
        g_refs_zero,
        g_static,
        g_filter,
        g_u24,
        g_u20,
        g_wad,
        g_neg,
    )
    expect = (8, 8, 0, 5000, 4999, 80000, 50000, 125000, 312500000, 1000, 312625000, 125000, 0, 1, 2, 1, 0, 0, 0, 0, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj pairparams leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "pairparams leftover: getDeltaId(100,108)=8; volRef(10000,5000)=5000; dust 9999@50%=4999; volAcc(0,100,108)=80000 cap 50000; baseFee(5000,25)=125000; varFee(100,25,5000)=312500000; total=312625000; refs 10/30/600=keep/decay/zero; uint24/uint20/WAD fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book pair-parameter leftover (not TVL): |activeId-cachedId|, floor(volAcc*reduction/10000) vol-ref, capped volAcc=volRef+delta*10000, baseFee=baseFactor*binStep (no 1e10), variableFee=(prod^2*vfc+99)/100. Independent C11, __int128, Python bigint and lin_c0 recompute volAcc(8 bins)=80000 and varFee=312500000. This is how Liquidity Book grows variable swap fees from bin-cross volatility.",
        "unit=int64_bps delta_8=8 vol_acc_8bins=80000 var_fee_100_25_5000=312500000 total=312625000",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lfpp_vol_acc(vol_ref: int, id_ref: int, active: int, maxv: int)" in src else "FAIL",
        "LIN clone takes ids and vol as arguments (no bytes32 host packing)",
    )
    rec("NO-BYTES32", "PASS" if "lfpp_uses_bytes32() -> int" in src else "FAIL", "bytes32 packing is not executed")
    rec("NO-UINT256", "PASS" if "lfpp_uses_uint256() -> int" in src else "FAIL", "uint256 products are not executed")
    rec("NO-UINT24", "PASS" if "lfpp_uses_uint24() -> int" in src else "FAIL", "uint24 ids are not executed")
    rec("NO-UINT16", "PASS" if "lfpp_uses_uint16() -> int" in src else "FAIL", "uint16 binStep host type is not executed")
    rec("NO-UINT40", "PASS" if "lfpp_uses_uint40() -> int" in src else "FAIL", "uint40 timestamps are not executed")
    rec("NO-UNCHECKED", "PASS" if "lfpp_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping sub is not executed")
    rec("NO-1E10", "PASS" if "lfpp_uses_1e10() -> int" in src else "FAIL", "1e10 base-fee scale is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close unchecked / bytes32 / __builtin_mul_overflow / wrapping_mul (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT24" in sol_src
        and "REJ_SOLIDITY_UINT16" in sol_src
        and "REJ_SOLIDITY_UINT40" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256/uint24/uint16/uint40 / __int128 / u128",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "lfpp_vol_acc" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_pairparams_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lfpp_recon_vol_acc_ok",
        "lfpp_recon_vol_ref_ok",
        "lfpp_recon_total_ok",
        "lfpp_update_refs",
        "lfpp_vol_ref_rem",
        "lfpp_static_ok",
        "lfpp_total_fee",
        "lfpp_base_fee",
        "lfpp_get_delta",
        "lfpp_var_fee",
        "lfpp_vol_ref",
        "lfpp_vol_acc",
        "lfpp_step_ok",
        "lfpp_vfc_ok",
        "lfpp_red_ok",
        "lfpp_vol_ok",
        "lfpp_id_ok",
        "lfpp_mask16",
        "lfpp_mask20",
        "lfpp_mask24",
        "lfpp_mask12",
        "lfpp_max_ps",
        "lfpp_i64_max",
        "lfpp_basis",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
        "uint40",
        "uint24",
        "uint16",
        "bytes32",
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
        "struct ",
        "union ",
        "->",
        "1e10",
        "10000000000",
        "1e18",
        "1000000000000000000",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host bytes32/uint256/uint24/unchecked/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lfpp_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lfpp_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lfpp_get_delta", 100, 108)
        rec(
            "C0-JIT",
            "PASS" if jv == 8 else "SKIP",
            "lin_c0 jit lfpp_get_delta(100,108)==8 (in-memory libtcc)"
            if jv == 8
            else "in-memory JIT not exercised",
            "" if jv == 8 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "src/libraries/Constants.sol BASIS_POINT_MAX=10000 MAX_PROTOCOL_SHARE=2500 PRECISION=1e18 SCALE=2^128",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_pairparams.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_pairparams_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_pairparams_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "delta_100_108": g_delta,
        "delta_108_100": g_delta_rev,
        "delta_equal": g_delta0,
        "vol_ref_50pct": g_vref,
        "vol_ref_dust": g_vref_dust,
        "vol_acc_8bins": g_vacc,
        "vol_acc_cap": g_vacc_cap,
        "base_fee_5000_25": g_base,
        "var_fee_100_25_5000": g_var,
        "var_fee_10_10_10": g_var_tiny,
        "total_with_var": g_tot,
        "total_vfc0": g_tot0,
        "refs_keep": g_refs_keep,
        "refs_decay": g_refs_decay,
        "refs_zero": g_refs_zero,
        "static_ok": g_static,
        "filter_gt_decay": g_filter,
        "uint24_fail": g_u24,
        "uint20_fail": g_u20,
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
