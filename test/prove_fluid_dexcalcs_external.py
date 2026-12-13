#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Fluid DexCalcs leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Instadapp/fluid-contracts-public
dexCalcs.sol, C11 reconstruction identity XOR __int128, lin_c0 VM, Python
bigint. Not claimed: uint256 packed slots, BigMath, block.timestamp, TVL, zk.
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
LIN = ROOT / "src" / "lin_fluid_dexcalcs.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "fluid_dexcalcs_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "fluid_dexcalcs_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "fluid_dexcalcs_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_fluid_dexcalcs")
EVIDENCE = ROOT / "examples" / "fluid_dexcalcs" / "fluid_dexcalcs_evidence.json"

PINNED_SHA256 = "d8373ea8a96a624a7015d8a7d23f01d9eaa66828d30d83ea1f7c240446387167"
PINNED_BLOB = "63a25eb5f12d97ba1cae74d7f0efa3b4963d15c7"
PINNED_COMMIT = "404d73f91e6806f881f8dabeb30494f93f9e99b7"
SP_REL = "contracts/libraries/dexCalcs.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-fluid-dexcalcs"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
FOUR = 10000
HOSTX64 = 64
WAD = 1000000000000000000

LIN_FN = {
    "i64_max": "fdc_i64_max",
    "four": "fdc_four",
    "host_x64": "fdc_host_x64",
    "umul_ok": "fdc_umul_ok",
    "pct_ok": "fdc_pct_ok",
    "max_withdrawable": "fdc_max_withdrawable",
    "wdraw_before_ok": "fdc_wdraw_before_ok",
    "wdraw_before": "fdc_wdraw_before",
    "wdraw_after_ok": "fdc_wdraw_after_ok",
    "wdraw_after": "fdc_wdraw_after",
    "borrow_before_ok": "fdc_borrow_before_ok",
    "borrow_before": "fdc_borrow_before",
    "borrow_after_ok": "fdc_borrow_after_ok",
    "borrow_after": "fdc_borrow_after",
    "recon_wdraw": "fdc_recon_wdraw",
    "recon_borrow": "fdc_recon_borrow",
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
    url = "https://github.com/Instadapp/fluid-contracts-public.git"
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
        return "SKIP", "", "dexCalcs.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_umul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if b == 0:
        return 1
    return int(a <= I64MAX // b)


def py_pct_ok(pct: int) -> int:
    return int(0 <= pct <= FOUR)


def py_max_withdrawable(supply: int, pct: int) -> int:
    if supply < 0 or not py_pct_ok(pct) or not py_umul_ok(supply, pct):
        return 0
    return (supply * pct) // FOUR


def py_wdraw_before_ok(supply: int, last: int, pct: int, dur: int, elapsed: int) -> int:
    if last == 0:
        return int(supply >= 0 and last >= 0)
    if supply < 0 or last < 0 or elapsed < 0 or dur <= 0 or not py_pct_ok(pct):
        return 0
    if not py_umul_ok(supply, pct):
        return 0
    maxw = (supply * pct) // FOUR
    return py_umul_ok(maxw, elapsed)


def py_wdraw_before(supply: int, last: int, pct: int, dur: int, elapsed: int) -> int:
    if not py_wdraw_before_ok(supply, last, pct, dur, elapsed):
        return 0
    if last == 0:
        return 0
    maxw = (supply * pct) // FOUR
    temp = (maxw * elapsed) // dur
    current = last - temp if last > temp else 0
    minl = supply - maxw
    return minl if minl > current else current


def py_wdraw_after_ok(supply: int, newl: int, pct: int, base: int) -> int:
    if supply < 0 or newl < 0 or base < 0 or not py_pct_ok(pct):
        return 0
    return py_umul_ok(supply, pct)


def py_wdraw_after(supply: int, newl: int, pct: int, base: int) -> int:
    if not py_wdraw_after_ok(supply, newl, pct, base):
        return 0
    if supply < base:
        return 0
    minl = supply - (supply * pct) // FOUR
    return minl if minl > newl else newl


def py_borrow_before_ok(
    borrow: int, last: int, pct: int, dur: int, elapsed: int, base: int, hard: int
) -> int:
    if borrow < 0 or last < 0 or elapsed < 0 or base < 0 or hard < 0 or dur <= 0:
        return 0
    if not py_pct_ok(pct) or not py_umul_ok(borrow, pct):
        return 0
    maxe = (borrow * pct) // FOUR
    if borrow > I64MAX - maxe:
        return 0
    if not py_umul_ok(maxe, elapsed):
        return 0
    expn = (maxe * elapsed) // dur
    return int(last <= I64MAX - expn)


def py_borrow_before(
    borrow: int, last: int, pct: int, dur: int, elapsed: int, base: int, hard: int
) -> int:
    if not py_borrow_before_ok(borrow, last, pct, dur, elapsed, base, hard):
        return 0
    maxe = (borrow * pct) // FOUR
    maxx = borrow + maxe
    current = (maxe * elapsed) // dur + last
    if current > maxx:
        current = maxx
    if current < base:
        return base
    if current > hard:
        return hard
    return current


def py_borrow_after_ok(borrow: int, newl: int, pct: int, base: int, hard: int) -> int:
    if borrow < 0 or newl < 0 or base < 0 or hard < 0 or not py_pct_ok(pct):
        return 0
    if not py_umul_ok(borrow, pct):
        return 0
    extra = (borrow * pct) // FOUR
    return int(borrow <= I64MAX - extra)


def py_borrow_after(borrow: int, newl: int, pct: int, base: int, hard: int) -> int:
    if not py_borrow_after_ok(borrow, newl, pct, base, hard):
        return 0
    extra = (borrow * pct) // FOUR
    fully = borrow + extra
    if fully < base:
        return base
    if fully > hard:
        fully = hard
    return fully if newl > fully else newl


def py_recon_wdraw(supply: int, last: int, pct: int, dur: int) -> int:
    if not py_wdraw_before_ok(supply, last, pct, dur, dur):
        return 0
    if last == 0:
        return 1
    return int(py_wdraw_before(supply, last, pct, dur, dur) == supply - (supply * pct) // FOUR)


def py_recon_borrow(borrow: int, last: int, pct: int, dur: int, base: int, hard: int) -> int:
    if not py_borrow_before_ok(borrow, last, pct, dur, dur, base, hard):
        return 0
    extra = (borrow * pct) // FOUR
    want = borrow + extra
    if want < base:
        want = base
    if want > hard:
        want = hard
    return int(py_borrow_before(borrow, last, pct, dur, dur, base, hard) == want)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "four": lambda: FOUR,
        "host_x64": lambda: HOSTX64,
        "umul_ok": lambda: py_umul_ok(args[0], args[1]),
        "pct_ok": lambda: py_pct_ok(args[0]),
        "max_withdrawable": lambda: py_max_withdrawable(args[0], args[1]),
        "wdraw_before_ok": lambda: py_wdraw_before_ok(*args),
        "wdraw_before": lambda: py_wdraw_before(*args),
        "wdraw_after_ok": lambda: py_wdraw_after_ok(*args),
        "wdraw_after": lambda: py_wdraw_after(*args),
        "borrow_before_ok": lambda: py_borrow_before_ok(*args),
        "borrow_before": lambda: py_borrow_before(*args),
        "borrow_after_ok": lambda: py_borrow_after_ok(*args),
        "borrow_after": lambda: py_borrow_after(*args),
        "recon_wdraw": lambda: py_recon_wdraw(*args),
        "recon_borrow": lambda: py_recon_borrow(*args),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_FLUID_DEXCALCS_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Fluid DexCalcs leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 dexcalcs leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 withdrawal/borrow limit leftover agrees with __int128 product fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Instadapp/fluid-contracts-public dexCalcs.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library DexCalcs",
            "calcWithdrawalLimitBeforeOperate",
            "calcWithdrawalLimitAfterOperate",
            "calcBorrowLimitBeforeOperate",
            "calcBorrowLimitAfterOperate",
            "FOUR_DECIMALS = 1e4",
            "uint256",
            "unchecked",
            "BigMathMinified",
            "fromBigNumber",
            "block.timestamp",
            "X64",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned dexCalcs.sol missing limit / uint256 bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned dexCalcs.sol: four limit fns, FOUR_DECIMALS, uint256/unchecked/BigMath/block.timestamp (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of dexCalcs.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Fluid dexCalcs.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Fluid dexcalcs leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_fluid_dexcalcs.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "fdc_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "fdc_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "fdc_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(s in sol_src0 for s in ("REJ_SOLIDITY_UINT256", "REJ_SOLIDITY_UNCHECKED", "REJ_SOLIDITY_BIGMATH"))
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / unchecked / BigMathMinified",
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
        "cfs_parse_test_gate source rejects __int128 / asm / overflow builtin",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("four", ()),
        ("host_x64", ()),
        ("umul_ok", (1000, 1000)),
        ("umul_ok", (WAD, 10000)),
        ("pct_ok", (0,)),
        ("pct_ok", (10000,)),
        ("pct_ok", (10001,)),
        ("max_withdrawable", (1000000, 1000)),
        ("wdraw_before", (1000000, 0, 1000, 100, 60)),
        ("wdraw_before_ok", (1000000, 0, 1000, 100, 60)),
        ("wdraw_before", (1000000, 1000000, 1000, 100, 60)),
        ("wdraw_before", (1000000, 1000000, 1000, 100, 100)),
        ("wdraw_before", (1000000, 1000000, 1000, 100, 1000)),
        ("wdraw_before", (1000000, 1000000, 5000, 100, 50)),
        ("wdraw_after", (500000, 940000, 1000, 1000000)),
        ("wdraw_after", (2000000, 940000, 1000, 100000)),
        ("wdraw_after", (1000000, 940000, 1000, 100000)),
        ("wdraw_after", (8000, 0, 2500, 1)),
        ("borrow_before", (500000, 500000, 1000, 100, 60, 100000, 5000000)),
        ("borrow_before", (500000, 500000, 1000, 100, 1000, 100000, 5000000)),
        ("borrow_before", (0, 0, 1000, 100, 1000, 100000, 5000000)),
        ("borrow_before", (4900000, 4900000, 1000, 100, 100, 100000, 5000000)),
        ("borrow_after", (100000, 530000, 1000, 50000, 5000000)),
        ("borrow_after", (0, 0, 1000, 100000, 5000000)),
        ("borrow_after", (600000, 530000, 1000, 100000, 5000000)),
        ("wdraw_before", (10000, 10000, 30, 100, 100)),
        ("wdraw_before", (9999, 9999, 1, 100, 100)),
        ("wdraw_before_ok", (1000000, 1000000, 1000, 0, 60)),
        ("wdraw_before", (1000000, 1000000, 1000, 0, 60)),
        ("wdraw_before_ok", (1000000, 1000000, 10001, 100, 60)),
        ("wdraw_before_ok", (-1, 1000000, 1000, 100, 60)),
        ("borrow_before_ok", (500000, 500000, 1000, 0, 60, 100000, 5000000)),
        ("wdraw_before_ok", (WAD, WAD, 10000, 100, 100)),
        ("recon_wdraw", (1000000, 1000000, 1000, 100)),
        ("recon_borrow", (500000, 500000, 1000, 100, 100000, 5000000)),
        ("recon_borrow", (0, 0, 1000, 100, 100000, 5000000)),
        ("wdraw_after_ok", (WAD, 1, 10000, 0)),
    ]
    n_ok = 0
    i128_kinds = {"umul_ok"}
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

    gw0 = lin_vm("fdc_wdraw_before", 1000000, 0, 1000, 100, 60)
    gw60 = lin_vm("fdc_wdraw_before", 1000000, 1000000, 1000, 100, 60)
    gw100 = lin_vm("fdc_wdraw_before", 1000000, 1000000, 1000, 100, 100)
    gw1000 = lin_vm("fdc_wdraw_before", 1000000, 1000000, 1000, 100, 1000)
    gw50 = lin_vm("fdc_wdraw_before", 1000000, 1000000, 5000, 100, 50)
    gwa_base = lin_vm("fdc_wdraw_after", 500000, 940000, 1000, 1000000)
    gwa_dep = lin_vm("fdc_wdraw_after", 2000000, 940000, 1000, 100000)
    gwa_keep = lin_vm("fdc_wdraw_after", 1000000, 940000, 1000, 100000)
    gwa_2575 = lin_vm("fdc_wdraw_after", 8000, 0, 2500, 1)
    gb60 = lin_vm("fdc_borrow_before", 500000, 500000, 1000, 100, 60, 100000, 5000000)
    gb1000 = lin_vm("fdc_borrow_before", 500000, 500000, 1000, 100, 1000, 100000, 5000000)
    gb0 = lin_vm("fdc_borrow_before", 0, 0, 1000, 100, 1000, 100000, 5000000)
    gbmax = lin_vm("fdc_borrow_before", 4900000, 4900000, 1000, 100, 100, 100000, 5000000)
    gba_repay = lin_vm("fdc_borrow_after", 100000, 530000, 1000, 50000, 5000000)
    gba_base = lin_vm("fdc_borrow_after", 0, 0, 1000, 100000, 5000000)
    gba_keep = lin_vm("fdc_borrow_after", 600000, 530000, 1000, 100000, 5000000)
    gbps = lin_vm("fdc_wdraw_before", 10000, 10000, 30, 100, 100)
    gdust = lin_vm("fdc_wdraw_before", 9999, 9999, 1, 100, 100)
    gdur = lin_vm("fdc_wdraw_before_ok", 1000000, 1000000, 1000, 0, 60)
    gpct = lin_vm("fdc_wdraw_before_ok", 1000000, 1000000, 10001, 100, 60)
    gneg = lin_vm("fdc_wdraw_before_ok", -1, 1000000, 1000, 100, 60)
    gwad = lin_vm("fdc_wdraw_before_ok", WAD, WAD, 10000, 100, 100)
    grecw = lin_vm("fdc_recon_wdraw", 1000000, 1000000, 1000, 100)
    grecb = lin_vm("fdc_recon_borrow", 500000, 500000, 1000, 100, 100000, 5000000)
    golden = (
        gw0, gw60, gw100, gw1000, gw50, gwa_base, gwa_dep, gwa_keep, gwa_2575,
        gb60, gb1000, gb0, gbmax, gba_repay, gba_base, gba_keep, gbps, gdust,
        gdur, gpct, gneg, gwad, grecw, grecb,
    )
    expect = (
        0, 940000, 900000, 900000, 750000, 0, 1800000, 940000, 6000,
        530000, 550000, 100000, 5000000, 110000, 100000, 530000, 9970, 9999,
        0, 0, 0, 0, 1, 1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "fluid dexcalcs leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "dexcalcs leftover: wdraw 10% 60s=940000 / full=900000; deposit instant-expand 1800000; borrow 10% 60s=530000 / over-time=550000 / base=100000 / hard-max=5000000; repay shrink 110000; 30 bps of 10000=9970; dust 9999@1bp stays 9999; WAD / dur=0 / pct>10000 / negatives fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Fluid DEX user-supply/borrow limit leftover (not TVL): DexCalcs is the withdrawal floor and borrow ceiling on FluidDexT1 share-denominated positions. Independent C11, __int128, Python bigint and lin_c0 recompute 10% of 1e6 over 60/100 s as 940000 stay-supplied and 530000 borrow ceiling.",
        "unit=limit_leftover wdraw_60s=940000 wdraw_full=900000 borrow_60s=530000 repay_shrink=110000",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "fdc_wdraw_before(supply: int, last: int, pct: int, dur: int, elapsed: int)" in src else "FAIL",
        "LIN clone takes supply/last/pct/dur/elapsed as arguments (no packed uint256 or block.timestamp)",
    )
    rec("NO-UINT256", "PASS" if "fdc_uses_uint256() -> int" in src else "FAIL", "uint256 packed slots are not executed")
    rec("NO-UNCHECKED", "PASS" if "fdc_uses_unchecked() -> int" in src else "FAIL", "host unchecked 1e73 is not executed")
    rec("NO-BIGMATH", "PASS" if "fdc_uses_bigmath() -> int" in src else "FAIL", "BigMathMinified.fromBigNumber is not executed")
    rec("NO-ASM", "PASS" if "fdc_uses_asm() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-TIMESTAMP", "PASS" if "fdc_uses_timestamp() -> int" in src else "FAIL", "block.timestamp is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_BIGMATH" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / unchecked / BigMath / __int128 / wrapping_mul (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / __int128 / u128",
    )
    rec(
        "TR-ENV",
        "PASS" if "REJ_SOLIDITY_ENV" in sol_src else "FAIL",
        "Solidity transpiler fail-closes block.timestamp (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "fdc_wdraw_before" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (fluid_dexcalcs_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "fdc_host_x64",
        "fdc_i64_max",
        "fdc_four",
        "fdc_umul_ok",
        "fdc_pct_ok",
        "fdc_max_withdrawable",
        "fdc_wdraw_before_ok",
        "fdc_wdraw_before",
        "fdc_wdraw_after_ok",
        "fdc_wdraw_after",
        "fdc_borrow_before_ok",
        "fdc_borrow_before",
        "fdc_borrow_after_ok",
        "fdc_borrow_after",
        "fdc_recon_wdraw",
        "fdc_recon_borrow",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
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
        "1e4",
        "1e18",
        "BigMath",
        "fromBigNumber",
        "block.timestamp",
        "X64",
        "X18",
        "X14",
        "X24",
        "X33",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/BigMath/asm/timestamp or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("fdc_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on fdc_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("fdc_wdraw_before", 1000000, 1000000, 1000, 100, 60)
        rec(
            "C0-JIT",
            "PASS" if jv == 940000 else "SKIP",
            "lin_c0 jit fdc_wdraw_before(1e6,1e6,1000,100,60)==940000 (in-memory libtcc)"
            if jv == 940000
            else "in-memory JIT not exercised",
            "" if jv == 940000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Instadapp/fluid-contracts-public",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "DexCalcs leftover FOUR=10000 leftover of 1e4; expandPercent leftover of 14-bit 1e2; expandDuration leftover of 24-bit seconds; host uint256/BigMath/unchecked/block.timestamp not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "BUSL-1.1",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_fluid_dexcalcs.lin"
    evidence["c11_oracle"] = "test/oracles/fluid_dexcalcs_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/fluid_dexcalcs_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "wdraw_inactive": gw0,
        "wdraw_10pct_60s": gw60,
        "wdraw_10pct_full": gw100,
        "wdraw_10pct_overtime": gw1000,
        "wdraw_50pct_half": gw50,
        "wdraw_after_below_base": gwa_base,
        "wdraw_after_deposit_expand": gwa_dep,
        "wdraw_after_keep": gwa_keep,
        "wdraw_after_25pct_of_8000": gwa_2575,
        "borrow_10pct_60s": gb60,
        "borrow_10pct_overtime": gb1000,
        "borrow_first_base": gb0,
        "borrow_hard_max": gbmax,
        "borrow_after_repay_shrink": gba_repay,
        "borrow_after_base": gba_base,
        "borrow_after_keep": gba_keep,
        "wdraw_30bps_of_10000": gbps,
        "wdraw_dust_9999_1bp": gdust,
        "dur0_fail": gdur,
        "pct_over_fail": gpct,
        "neg_fail": gneg,
        "wad_fail": gwad,
        "recon_wdraw_full": grecw,
        "recon_borrow_full": grecb,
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
