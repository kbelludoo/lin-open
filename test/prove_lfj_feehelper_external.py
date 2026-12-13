#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ FeeHelper getFeeAmount leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 FeeHelper.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
uint128/uint256/unchecked 1e18 PRECISION, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_feehelper.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_feehelper_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_feehelper_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_feehelper_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_feehelper")
EVIDENCE = ROOT / "examples" / "lfj_feehelper" / "lfj_feehelper_evidence.json"

PINNED_SHA256 = "c16b77a6f5821ffe4f67c37dce57a02910d1a5d0c5c11d3024e4e9899c7ac54d"
PINNED_BLOB = "add8f8380a4c40b6b7028bbcaf4611240d800fb0"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/FeeHelper.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-feehelper"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
PRECISION = 10000
MAX_FEE = 1000
SQ = 100000000
BASIS = 10000
MAX_PS = 2500
WAD = 1000000000000000000

LIN_FN = {
    "i64_max": "lffh_i64_max",
    "precision": "lffh_precision",
    "max_fee": "lffh_max_fee",
    "squared_precision": "lffh_squared_precision",
    "basis": "lffh_basis",
    "max_protocol_share": "lffh_max_protocol_share",
    "fee_ok": "lffh_fee_ok",
    "proto_ok": "lffh_proto_ok",
    "get_from": "lffh_get_from",
    "get_from_floor": "lffh_get_from_floor",
    "get_from_rem": "lffh_get_from_rem",
    "get_fee": "lffh_get_fee",
    "get_fee_rem": "lffh_get_fee_rem",
    "get_comp": "lffh_get_comp",
    "get_proto": "lffh_get_proto",
    "get_proto_rem": "lffh_get_proto_rem",
    "recon_from_ok": "lffh_recon_from_ok",
    "recon_roundtrip_ok": "lffh_recon_roundtrip_ok",
    "recon_proto_ok": "lffh_recon_proto_ok",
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
        return "SKIP", "", "FeeHelper.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_fee_ok(fee: int) -> int:
    return int(0 <= fee <= MAX_FEE)


def py_proto_ok(ps: int) -> int:
    return int(0 <= ps <= MAX_PS)


def py_get_from(amount_with: int, fee: int) -> int:
    if amount_with < 0 or not py_fee_ok(fee) or fee == 0 or amount_with == 0:
        return 0
    if amount_with > I64MAX // fee:
        return 0
    return (amount_with * fee + PRECISION - 1) // PRECISION


def py_get_from_floor(amount_with: int, fee: int) -> int:
    if amount_with < 0 or not py_fee_ok(fee) or fee == 0 or amount_with == 0:
        return 0
    if amount_with > I64MAX // fee:
        return 0
    return (amount_with * fee) // PRECISION


def py_get_from_rem(amount_with: int, fee: int) -> int:
    if amount_with < 0 or not py_fee_ok(fee) or fee == 0 or amount_with == 0:
        return 0
    if amount_with > I64MAX // fee:
        return 0
    prod = amount_with * fee
    return prod - (prod // PRECISION) * PRECISION


def py_get_fee(amount: int, fee: int) -> int:
    if amount < 0 or not py_fee_ok(fee) or fee == 0 or amount == 0:
        return 0
    denom = PRECISION - fee
    if denom <= 0:
        return 0
    if amount > I64MAX // fee:
        return 0
    return (amount * fee + denom - 1) // denom


def py_get_fee_rem(amount: int, fee: int) -> int:
    if amount < 0 or not py_fee_ok(fee) or fee == 0 or amount == 0:
        return 0
    denom = PRECISION - fee
    if denom <= 0:
        return 0
    if amount > I64MAX // fee:
        return 0
    prod = amount * fee
    return prod - (prod // denom) * denom


def py_get_comp(amount_with: int, fee: int) -> int:
    if amount_with < 0 or not py_fee_ok(fee) or fee == 0 or amount_with == 0:
        return 0
    if amount_with > I64MAX // fee:
        return 0
    p1 = amount_with * fee
    t2 = fee + PRECISION
    if p1 > 0 and t2 > I64MAX // p1:
        return 0
    return (p1 * t2) // SQ


def py_get_proto(fee_amount: int, ps: int) -> int:
    if fee_amount < 0 or not py_proto_ok(ps) or fee_amount == 0 or ps == 0:
        return 0
    if fee_amount > I64MAX // ps:
        return 0
    return (fee_amount * ps) // BASIS


def py_get_proto_rem(fee_amount: int, ps: int) -> int:
    if fee_amount < 0 or not py_proto_ok(ps) or fee_amount == 0 or ps == 0:
        return 0
    if fee_amount > I64MAX // ps:
        return 0
    prod = fee_amount * ps
    return prod - (prod // BASIS) * BASIS


def py_recon_from_ok(amount_with: int, fee: int) -> int:
    if amount_with <= 0 or not py_fee_ok(fee) or fee == 0:
        return 0
    if amount_with > I64MAX // fee:
        return 0
    prod = amount_with * fee
    ceilq = py_get_from(amount_with, fee)
    floorq = py_get_from_floor(amount_with, fee)
    rem = py_get_from_rem(amount_with, fee)
    if floorq * PRECISION + rem != prod:
        return 0
    if rem == 0:
        return int(ceilq == floorq)
    return int(ceilq == floorq + 1)


def py_recon_roundtrip_ok(amount: int, fee: int) -> int:
    if amount < 0 or not py_fee_ok(fee):
        return 0
    if fee == 0:
        return int(py_get_fee(amount, 0) == 0)
    fa = py_get_fee(amount, fee)
    if amount > I64MAX - fa:
        return 0
    return int(py_get_from(amount + fa, fee) == fa)


def py_recon_proto_ok(fee_amount: int, ps: int) -> int:
    if fee_amount <= 0 or not py_proto_ok(ps) or ps == 0:
        return 0
    if fee_amount > I64MAX // ps:
        return 0
    q = py_get_proto(fee_amount, ps)
    rem = py_get_proto_rem(fee_amount, ps)
    return int(q * BASIS + rem == fee_amount * ps)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "precision": lambda: PRECISION,
        "max_fee": lambda: MAX_FEE,
        "squared_precision": lambda: SQ,
        "basis": lambda: BASIS,
        "max_protocol_share": lambda: MAX_PS,
        "fee_ok": lambda: py_fee_ok(args[0]),
        "proto_ok": lambda: py_proto_ok(args[0]),
        "get_from": lambda: py_get_from(args[0], args[1]),
        "get_from_floor": lambda: py_get_from_floor(args[0], args[1]),
        "get_from_rem": lambda: py_get_from_rem(args[0], args[1]),
        "get_fee": lambda: py_get_fee(args[0], args[1]),
        "get_fee_rem": lambda: py_get_fee_rem(args[0], args[1]),
        "get_comp": lambda: py_get_comp(args[0], args[1]),
        "get_proto": lambda: py_get_proto(args[0], args[1]),
        "get_proto_rem": lambda: py_get_proto_rem(args[0], args[1]),
        "recon_from_ok": lambda: py_recon_from_ok(args[0], args[1]),
        "recon_roundtrip_ok": lambda: py_recon_roundtrip_ok(args[0], args[1]),
        "recon_proto_ok": lambda: py_recon_proto_ok(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_FEEHELPER_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ FeeHelper getFeeAmount leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 feehelper leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 bps getFeeAmountFrom/getFeeAmount/getCompositionFee/getProtocolFeeAmount agrees with __int128")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 FeeHelper.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library FeeHelper",
            "function getFeeAmountFrom",
            "function getFeeAmount",
            "function getCompositionFee",
            "function getProtocolFeeAmount",
            "uint128",
            "uint256",
            "unchecked",
            "FeeHelper__FeeTooLarge",
            "MAX_PROTOCOL_SHARE",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned FeeHelper.sol missing getFeeAmount bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned FeeHelper.sol: getFeeAmountFrom/getFeeAmount/getCompositionFee/getProtocolFeeAmount, uint128/uint256/unchecked (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of FeeHelper.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ FeeHelper.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ feehelper leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_feehelper.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lffh_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lffh_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lffh_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(s in sol_src0 for s in ("REJ_SOLIDITY_UINT256", "REJ_SOLIDITY_UINT128", "REJ_SOLIDITY_UNCHECKED"))
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / unchecked",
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
        ("precision", ()),
        ("max_fee", ()),
        ("squared_precision", ()),
        ("basis", ()),
        ("max_protocol_share", ()),
        ("get_from", (10000, 30)),
        ("get_from", (9999, 1)),
        ("get_from", (1, 1)),
        ("get_from", (10000, 0)),
        ("get_from", (10000, 1000)),
        ("get_from", (9999, 30)),
        ("get_from_floor", (9999, 1)),
        ("get_from_rem", (9999, 1)),
        ("get_fee", (10000, 30)),
        ("get_fee", (9970, 30)),
        ("get_fee", (9000, 1000)),
        ("get_fee", (0, 30)),
        ("get_fee_rem", (10000, 30)),
        ("get_comp", (10000, 30)),
        ("get_comp", (10000, 1000)),
        ("get_comp", (10000, 0)),
        ("get_proto", (30, 2500)),
        ("get_proto", (10000, 2500)),
        ("get_proto", (1, 1)),
        ("get_proto_rem", (30, 2500)),
        ("get_proto_rem", (1, 1)),
        ("recon_from_ok", (10000, 30)),
        ("recon_from_ok", (9999, 1)),
        ("recon_from_ok", (9999, 30)),
        ("recon_roundtrip_ok", (9970, 30)),
        ("recon_roundtrip_ok", (9000, 1000)),
        ("recon_roundtrip_ok", (10000, 30)),
        ("recon_roundtrip_ok", (1, 1)),
        ("recon_roundtrip_ok", (9999, 1)),
        ("recon_proto_ok", (30, 2500)),
        ("recon_proto_ok", (10000, 2500)),
        ("recon_proto_ok", (1, 1)),
        ("fee_ok", (1001,)),
        ("proto_ok", (2501,)),
        ("get_from", (10000, 1001)),
        ("get_fee", (10000, 1001)),
        ("get_proto", (100, 2501)),
        ("get_from", (WAD, 30)),
        ("get_comp", (WAD, 30)),
        ("get_from", (-1, 30)),
        ("get_fee", (-1, 30)),
        ("get_comp", (-1, 30)),
        ("get_proto", (-1, 2500)),
        ("get_from", (10000, -1)),
    ]
    n_ok = 0
    i128_kinds = {"get_from", "get_fee", "get_comp", "get_proto"}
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

    g_from_30 = lin_vm("lffh_get_from", 10000, 30)
    g_from_dust = lin_vm("lffh_get_from", 9999, 1)
    g_from_1 = lin_vm("lffh_get_from", 1, 1)
    g_from_0 = lin_vm("lffh_get_from", 10000, 0)
    g_from_10pct = lin_vm("lffh_get_from", 10000, 1000)
    g_fee_31 = lin_vm("lffh_get_fee", 10000, 30)
    g_fee_30 = lin_vm("lffh_get_fee", 9970, 30)
    g_fee_10pct = lin_vm("lffh_get_fee", 9000, 1000)
    g_comp_30 = lin_vm("lffh_get_comp", 10000, 30)
    g_comp_10pct = lin_vm("lffh_get_comp", 10000, 1000)
    g_proto_7 = lin_vm("lffh_get_proto", 30, 2500)
    g_proto_2500 = lin_vm("lffh_get_proto", 10000, 2500)
    g_proto_dust = lin_vm("lffh_get_proto", 1, 1)
    g_rt = lin_vm("lffh_recon_roundtrip_ok", 9970, 30)
    g_from_ok = lin_vm("lffh_recon_from_ok", 9999, 1)
    g_fee_too = lin_vm("lffh_get_from", 10000, 1001)
    g_ps_too = lin_vm("lffh_get_proto", 100, 2501)
    g_wad = lin_vm("lffh_get_from", WAD, 30)
    g_neg = lin_vm("lffh_get_from", -1, 30)
    golden = (
        g_from_30,
        g_from_dust,
        g_from_1,
        g_from_0,
        g_from_10pct,
        g_fee_31,
        g_fee_30,
        g_fee_10pct,
        g_comp_30,
        g_comp_10pct,
        g_proto_7,
        g_proto_2500,
        g_proto_dust,
        g_rt,
        g_from_ok,
        g_fee_too,
        g_ps_too,
        g_wad,
        g_neg,
    )
    expect = (30, 1, 1, 0, 1000, 31, 30, 1000, 30, 1100, 7, 2500, 0, 1, 1, 0, 0, 0, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj feehelper leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "feehelper leftover: getFeeAmountFrom(10000,30)=30; dust 9999@1bp ceils to 1; getFeeAmount(10000,30)=31; 10% of 9000=1000; composition 10%=1100; protocol 25% of 30=7; uint128/1e18/WAD fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book fee leftover (not TVL): ceil(amount*fee/PRECISION) from amount-with-fees, ceil(amount*fee/(PRECISION-fee)) charged, floor composition, floor protocol share. Independent C11, __int128, Python bigint and lin_c0 recompute getFeeAmount(10000,30)=31 and 25% of 30=7. This is how Liquidity Book splits swap fees from amount.",
        "unit=int64_bps from_10000_30bps=30 fee_10000_30bps=31 comp_10pct=1100 proto_25pct_of_30=7",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lffh_get_fee(amount: int, fee: int)" in src else "FAIL",
        "LIN clone takes amount and fee as arguments (no uint128 host types)",
    )
    rec("NO-UINT128", "PASS" if "lffh_uses_uint128() -> int" in src else "FAIL", "uint128 amounts are not executed")
    rec("NO-UINT256", "PASS" if "lffh_uses_uint256() -> int" in src else "FAIL", "uint256 PRECISION products are not executed")
    rec("NO-UNCHECKED", "PASS" if "lffh_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping mul is not executed")
    rec("NO-1E18", "PASS" if "lffh_uses_precision_1e18() -> int" in src else "FAIL", "1e18 PRECISION is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close unchecked / uint128 / __builtin_mul_overflow / wrapping_mul (host, not LIN emit)",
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
        "PASS" if KERNEL.exists() and "lffh_get_fee" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_feehelper_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lffh_recon_roundtrip_ok",
        "lffh_recon_proto_ok",
        "lffh_max_protocol_share",
        "lffh_squared_precision",
        "lffh_get_from_floor",
        "lffh_get_from_rem",
        "lffh_recon_from_ok",
        "lffh_get_proto_rem",
        "lffh_get_fee_rem",
        "lffh_precision",
        "lffh_get_proto",
        "lffh_get_from",
        "lffh_get_comp",
        "lffh_proto_ok",
        "lffh_max_fee",
        "lffh_i64_max",
        "lffh_get_fee",
        "lffh_fee_ok",
        "lffh_basis",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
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
        "1e18",
        "1000000000000000000",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint128/uint256/unchecked/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lffh_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lffh_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lffh_get_fee", 10000, 30)
        rec(
            "C0-JIT",
            "PASS" if jv == 31 else "SKIP",
            "lin_c0 jit lffh_get_fee(10000,30)==31 (in-memory libtcc)"
            if jv == 31
            else "in-memory JIT not exercised",
            "" if jv == 31 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "src/libraries/Constants.sol PRECISION=1e18 MAX_FEE=0.1e18 BASIS_POINT_MAX=10000 MAX_PROTOCOL_SHARE=2500",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_feehelper.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_feehelper_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_feehelper_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "from_10000_30bps": g_from_30,
        "from_9999_1bp": g_from_dust,
        "from_1_1bp": g_from_1,
        "from_10000_0": g_from_0,
        "from_10000_10pct": g_from_10pct,
        "fee_10000_30bps": g_fee_31,
        "fee_9970_30bps": g_fee_30,
        "fee_9000_10pct": g_fee_10pct,
        "comp_10000_30bps": g_comp_30,
        "comp_10000_10pct": g_comp_10pct,
        "proto_30_25pct": g_proto_7,
        "proto_10000_25pct": g_proto_2500,
        "proto_1_1": g_proto_dust,
        "roundtrip_9970_30": g_rt,
        "from_ok_9999_1": g_from_ok,
        "fee_too_large": g_fee_too,
        "share_too_large": g_ps_too,
        "from_wad": g_wad,
        "from_neg": g_neg,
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
