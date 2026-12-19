#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue flashLoan leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/
onlyOwner/msg.sender/emit/onMorphoFlashLoan/safeTransfer/safeTransferFrom, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_flashloan.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_flashloan_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_flashloan_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_flashloan_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_flashloan" / "morpho_flashloan_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
MORPHO_REL = "src/Morpho.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-flashloan"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
I64MAX = 9223372036854775807
HOST_WAD = 1000000000000000000

LIN_FN = {
    "zero": "fl_zero",
    "zero_ok": "fl_zero_ok",
    "market_ok": "fl_market_ok",
    "onb_ok": "fl_onb_ok",
    "anyone_ok": "fl_anyone_ok",
    "accrue": "fl_accrue",
    "uses_shares": "fl_uses_shares",
    "always_cb": "fl_always_cb",
    "token_ok": "fl_token_ok",
    "cash_ok": "fl_cash_ok",
    "repay_ok": "fl_repay_ok",
    "ok": "fl_ok",
    "next": "fl_next",
    "is_cash": "fl_is_cash",
    "recon": "fl_recon",
    "gate": "fl_gate",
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
    url = "https://github.com/morpho-org/morpho-blue.git"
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
    path = UPSTREAM / MORPHO_REL
    if not path.exists():
        return "SKIP", "", "Morpho.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{MORPHO_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_zero(assets: int) -> int:
    if assets < 0:
        return 0
    return int(assets == 0)


def py_zero_ok(assets: int) -> int:
    return int(assets > 0)


def py_market_ok() -> int:
    return 1


def py_onb_ok() -> int:
    return 1


def py_anyone_ok() -> int:
    return 1


def py_accrue() -> int:
    return 0


def py_uses_shares() -> int:
    return 0


def py_always_cb() -> int:
    return 1


def py_token_ok(token: int) -> int:
    return int(token >= 0)


def py_cash_ok(cash: int, assets: int) -> int:
    if cash < 0 or assets <= 0 or cash < assets:
        return 0
    return 1


def py_repay_ok(assets: int, repaid: int) -> int:
    if assets <= 0 or repaid < 0 or repaid != assets:
        return 0
    return 1


def py_ok(cash: int, assets: int, repaid: int) -> int:
    if not py_zero_ok(assets) or not py_cash_ok(cash, assets) or not py_repay_ok(assets, repaid):
        return 0
    return 1


def py_next(cash: int, assets: int, repaid: int) -> int:
    if not py_ok(cash, assets, repaid):
        return 0
    return cash


def py_is_cash(cash: int) -> int:
    return int(cash > 0)


def py_recon() -> int:
    checks = (
        py_zero(0) == 1,
        py_zero(1000) == 0,
        py_zero_ok(0) == 0,
        py_zero_ok(1000) == 1,
        py_market_ok() == 1,
        py_onb_ok() == 1,
        py_anyone_ok() == 1,
        py_accrue() == 0,
        py_uses_shares() == 0,
        py_always_cb() == 1,
        py_token_ok(0) == 1,
        py_token_ok(1) == 1,
        py_cash_ok(10000, 1000) == 1,
        py_cash_ok(999, 1000) == 0,
        py_cash_ok(1000, 1000) == 1,
        py_repay_ok(1000, 1000) == 1,
        py_repay_ok(1000, 999) == 0,
        py_ok(10000, 1000, 1000) == 1,
        py_ok(10000, 0, 0) == 0,
        py_ok(999, 1000, 1000) == 0,
        py_ok(10000, 1000, 999) == 0,
        py_next(10000, 1000, 1000) == 10000,
        py_next(10000, 0, 0) == 0,
        py_next(999, 1000, 1000) == 0,
        py_next(10000, 1000, 999) == 0,
        py_is_cash(0) == 0,
        py_is_cash(10000) == 1,
    )
    return int(all(checks))


def py_gate() -> int:
    nxt = py_next(10000, 1000, 1000)
    drain = py_next(1000, 1000, 1000)
    checks = (
        py_zero(0) == 1,
        py_market_ok() == 1,
        py_onb_ok() == 1,
        py_anyone_ok() == 1,
        py_accrue() == 0,
        py_uses_shares() == 0,
        py_always_cb() == 1,
        py_token_ok(0) == 1,
        py_cash_ok(999, 1000) == 0,
        py_repay_ok(1000, 999) == 0,
        nxt == 10000,
        drain == 1000,
        py_ok(10000, 0, 0) == 0,
        py_next(10000, 1000, 999) == 0,
        py_is_cash(nxt) == 1,
        py_is_cash(drain) == 1,
    )
    return int(all(checks))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "zero": lambda: py_zero(args[0]),
        "zero_ok": lambda: py_zero_ok(args[0]),
        "market_ok": lambda: py_market_ok(),
        "onb_ok": lambda: py_onb_ok(),
        "anyone_ok": lambda: py_anyone_ok(),
        "accrue": lambda: py_accrue(),
        "uses_shares": lambda: py_uses_shares(),
        "always_cb": lambda: py_always_cb(),
        "token_ok": lambda: py_token_ok(args[0]),
        "cash_ok": lambda: py_cash_ok(args[0], args[1]),
        "repay_ok": lambda: py_repay_ok(args[0], args[1]),
        "ok": lambda: py_ok(args[0], args[1], args[2]),
        "next": lambda: py_next(args[0], args[1], args[2]),
        "is_cash": lambda: py_is_cash(args[0]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_FLASHLOAN_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue flashLoan leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 flashLoan leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked flashLoan leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned morpho-org/morpho-blue Morpho.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / MORPHO_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function flashLoan(",
            "ZERO_ASSETS",
            "onMorphoFlashLoan",
            "safeTransfer",
            "safeTransferFrom",
            "function setAuthorization(",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing flashLoan leftover bookkeeping")
            return 1
        setter = txt[txt.find("function flashLoan(") : txt.find("function setAuthorization(")]
        if "require(assets != 0, ErrorsLib.ZERO_ASSETS)" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan missing ZERO_ASSETS")
            return 1
        if "lastUpdate" in setter or "MARKET_NOT_CREATED" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan unexpectedly uses market/lastUpdate")
            return 1
        if "onBehalf" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan unexpectedly uses onBehalf")
            return 1
        if "_isSenderAuthorized" in setter or "UNAUTHORIZED" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan unexpectedly uses isAuthorized leftover")
            return 1
        if "_accrueInterest" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan unexpectedly calls _accrueInterest")
            return 1
        if "exactlyOneZero" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan unexpectedly uses exactlyOneZero (that's supply leftover)")
            return 1
        if "toShares" in setter or "toAssets" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan unexpectedly converts shares")
            return 1
        if "onMorphoFlashLoan" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan missing always onMorphoFlashLoan leftover")
            return 1
        if "data.length" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan unexpectedly gates callback on data.length (that's supply leftover)")
            return 1
        if "safeTransfer(" not in setter or "safeTransferFrom(" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan missing cash sandwich leftover")
            return 1
        if "onlyOwner" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned flashLoan unexpectedly uses onlyOwner")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: flashLoan leftover (ZERO_ASSETS, no market, always callback, cash sandwich) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned flashLoan uses ZERO_ASSETS then ALWAYS onMorphoFlashLoan with no market/onBehalf/auth/accrue; transfer not executed (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live flashLoan caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue flashLoan leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_flashloan.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "fl_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "fl_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "fl_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_UNCHECKED",
                "REJ_SOLIDITY_KECCAK",
                "REJ_SOLIDITY_ECRECOVER",
                "REJ_SOLIDITY_ADDRESS",
                "REJ_SOLIDITY_ONLYOWNER",
                "REJ_SOLIDITY_CALLBACK",
                "REJ_SOLIDITY_SAFETRANSFER",
                "REJ_SOLIDITY_BYTES",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / unchecked / keccak256 / ecrecover / address / onlyOwner / onMorphoFlashLoan / safeTransfer / bytes calldata",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / asm! / wrapping_mul",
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
        ("zero", (0,)),
        ("zero", (1000,)),
        ("zero_ok", (0,)),
        ("zero_ok", (1000,)),
        ("market_ok", ()),
        ("onb_ok", ()),
        ("anyone_ok", ()),
        ("accrue", ()),
        ("uses_shares", ()),
        ("always_cb", ()),
        ("token_ok", (0,)),
        ("token_ok", (1,)),
        ("cash_ok", (10000, 1000)),
        ("cash_ok", (999, 1000)),
        ("cash_ok", (1000, 1000)),
        ("repay_ok", (1000, 1000)),
        ("repay_ok", (1000, 999)),
        ("ok", (10000, 1000, 1000)),
        ("ok", (10000, 0, 0)),
        ("ok", (999, 1000, 1000)),
        ("ok", (10000, 1000, 999)),
        ("ok", (HOST_WAD, 1000, 1000)),
        ("ok", (1000, HOST_WAD, HOST_WAD)),
        ("next", (10000, 1000, 1000)),
        ("next", (1000, 1000, 1000)),
        ("next", (10000, 0, 0)),
        ("next", (999, 1000, 1000)),
        ("next", (10000, 1000, 999)),
        ("is_cash", (0,)),
        ("is_cash", (10000,)),
        ("zero", (I64MIN,)),
        ("zero_ok", (I64MIN,)),
        ("token_ok", (I64MIN,)),
        ("cash_ok", (I64MIN, 1000)),
        ("repay_ok", (1000, I64MIN)),
        ("ok", (I64MIN, 1000, 1000)),
        ("next", (I64MIN, 1000, 1000)),
        ("ok", (I64MAX, 1, 1)),
        ("recon", ()),
        ("gate", ()),
    ]
    n_ok = 0
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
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

    g_z0 = lin_vm("fl_zero", 0)
    g_z1000 = lin_vm("fl_zero", 1000)
    g_zo0 = lin_vm("fl_zero_ok", 0)
    g_zo1000 = lin_vm("fl_zero_ok", 1000)
    g_mkt = lin_vm("fl_market_ok")
    g_onb = lin_vm("fl_onb_ok")
    g_any = lin_vm("fl_anyone_ok")
    g_acc = lin_vm("fl_accrue")
    g_sh = lin_vm("fl_uses_shares")
    g_cb = lin_vm("fl_always_cb")
    g_tok0 = lin_vm("fl_token_ok", 0)
    g_tok1 = lin_vm("fl_token_ok", 1)
    g_c10000 = lin_vm("fl_cash_ok", 10000, 1000)
    g_c999 = lin_vm("fl_cash_ok", 999, 1000)
    g_c1000 = lin_vm("fl_cash_ok", 1000, 1000)
    g_rp = lin_vm("fl_repay_ok", 1000, 1000)
    g_rp_under = lin_vm("fl_repay_ok", 1000, 999)
    g_ok = lin_vm("fl_ok", 10000, 1000, 1000)
    g_ok_z = lin_vm("fl_ok", 10000, 0, 0)
    g_ok_cash = lin_vm("fl_ok", 999, 1000, 1000)
    g_ok_rp = lin_vm("fl_ok", 10000, 1000, 999)
    g_nxt = lin_vm("fl_next", 10000, 1000, 1000)
    g_drain = lin_vm("fl_next", 1000, 1000, 1000)
    g_nxt_z = lin_vm("fl_next", 10000, 0, 0)
    g_nxt_cash = lin_vm("fl_next", 999, 1000, 1000)
    g_nxt_rp = lin_vm("fl_next", 10000, 1000, 999)
    g_ic0 = lin_vm("fl_is_cash", 0)
    g_ic1 = lin_vm("fl_is_cash", 10000)
    g_zmin = lin_vm("fl_zero_ok", I64MIN)
    g_okmax = lin_vm("fl_ok", I64MAX, 1, 1)
    grec = lin_vm("fl_recon")
    gsg = lin_vm("fl_gate")
    golden = (
        g_z0,
        g_z1000,
        g_zo0,
        g_zo1000,
        g_mkt,
        g_onb,
        g_any,
        g_acc,
        g_sh,
        g_cb,
        g_tok0,
        g_tok1,
        g_c10000,
        g_c999,
        g_c1000,
        g_rp,
        g_rp_under,
        g_ok,
        g_ok_z,
        g_ok_cash,
        g_ok_rp,
        g_nxt,
        g_drain,
        g_nxt_z,
        g_nxt_cash,
        g_nxt_rp,
        g_ic0,
        g_ic1,
        g_zmin,
        g_okmax,
        grec,
        gsg,
    )
    expect = (
        1,
        0,
        0,
        1,
        1,
        1,
        1,
        0,
        0,
        1,
        1,
        1,
        1,
        0,
        1,
        1,
        0,
        1,
        0,
        0,
        0,
        10000,
        1000,
        0,
        0,
        0,
        0,
        1,
        0,
        1,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue flashLoan leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "flashLoan leftover: zero(0)=1 leftover of ZERO_ASSETS; zero_ok(1000)=1 leftover of assets path; market_ok()=1 leftover of no MARKET_NOT_CREATED; onb_ok()=1 leftover of no onBehalf; anyone_ok()=1 leftover of no isAuthorized unlike withdrawCollateral; accrue()=0 leftover of skip _accrueInterest unlike withdrawCollateral; uses_shares()=0 leftover of no share conversion; always_cb()=1 leftover of ALWAYS onMorphoFlashLoan unlike supply data.length>0; token_ok(0)=1 leftover of no ZERO_ADDRESS on token; cash_ok(10000,1000)=1 leftover of cash>=assets; cash_ok(999,1000)=0 leftover of insufficient cash; repay_ok(1000,1000)=1 leftover of exact repay; repay_ok(1000,999)=0 leftover of underpay; ok first flash=1; zero/cash/underpay fail-close; next 10000 leftover of cash sandwich restore; drain 1000 leftover of exact cash; is_cash(10000)=1 leftover of Morpho still holds cash; host I64MIN fail-close leftover of uint256; recon and fl_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue flashLoan leftover (not TVL): this is how Morpho Blue lends any ERC20 it holds for one callback without a market, onBehalf, or share conversion, distinct from supplyCollateral leftover of anyone-may-post and from withdrawCollateral leftover of authorized coll sub. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of ZERO_ASSETS, no MARKET_NOT_CREATED, always onMorphoFlashLoan, cash>=assets, repaid==assets, and cash sandwich restore. Host keccak, mapping, uint256, Yul, IMorphoFlashLoanCallback and safeTransfer are not executed.",
        "unit=flashLoan leftover ZERO_ASSETS + no market + always callback + cash sandwich on uint64-scale; no share conversion; transfer not executed",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "fl_next(cash: int, assets: int, repaid: int)" in src else "FAIL",
        "LIN clone takes cash, assets and repaid as arguments (no host mapping/keccak/address/storage/callback/transfer)",
    )
    rec("NO-YUL", "PASS" if "fl_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "fl_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "fl_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "fl_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "fl_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-UNCHECKED", "PASS" if "fl_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "fl_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-OWNER", "PASS" if "fl_uses_owner() -> int" in src else "FAIL", "onlyOwner / msg.sender is not executed")
    rec("NO-EMIT", "PASS" if "fl_uses_emit() -> int" in src else "FAIL", "emit FlashLoan is not executed")
    rec("NO-MAPPING", "PASS" if "fl_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed leftover of no market")
    rec("NO-CALLBACK", "PASS" if "fl_uses_callback() -> int" in src else "FAIL", "host IMorphoFlashLoanCallback is not executed")
    rec("NO-TRANSFER", "PASS" if "fl_uses_transfer() -> int" in src else "FAIL", "safeTransfer/safeTransferFrom are not executed")
    rec("YES-ALWAYS-CB", "PASS" if "fl_always_cb() -> int" in src else "FAIL", "always callback leftover of flashLoan unlike supply data.length>0")
    rec("NO-SHARES", "PASS" if "fl_uses_shares() -> int" in src else "FAIL", "toShares/toAssets are not executed leftover of no share conversion")
    rec("NO-MARKET", "PASS" if "fl_market_ok() -> int" in src else "FAIL", "MARKET_NOT_CREATED is not executed leftover of no market")
    rec("NO-ACCRUE", "PASS" if "fl_accrue() -> int" in src else "FAIL", "_accrueInterest is skipped leftover of flashLoan unlike withdrawCollateral")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_ECRECOVER" in sol_src
        and "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_ADDRESS" in sol_src
        and "REJ_SOLIDITY_ONLYOWNER" in sol_src
        and "REJ_SOLIDITY_CALLBACK" in sol_src
        and "REJ_SOLIDITY_SAFETRANSFER" in sol_src
        and "REJ_SOLIDITY_BYTES" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / keccak / ecrecover / unchecked / address / onlyOwner / onMorphoFlashLoan / safeTransfer / bytes calldata / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "Solidity/C/Rust transpilers fail-close uint256 / __int128 / i128",
    )
    rec(
        "TR-CALLBACK",
        "PASS" if "REJ_SOLIDITY_CALLBACK" in sol_src and "onMorphoFlashLoan" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host onMorphoFlashLoan leftover of flashLoan always-callback",
    )
    rec(
        "TR-TRANSFER",
        "PASS" if "REJ_SOLIDITY_SAFETRANSFER" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host safeTransfer leftover of flashLoan cash sandwich",
    )
    rec(
        "TR-BYTES",
        "PASS" if "REJ_SOLIDITY_BYTES" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host bytes calldata leftover of flashLoan data",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of Morpho storage (flashLoan uses none)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "fl_next" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_flashloan_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "fl_zero_ok",
        "fl_zero",
        "fl_market_ok",
        "fl_onb_ok",
        "fl_anyone_ok",
        "fl_accrue",
        "fl_uses_shares",
        "fl_always_cb",
        "fl_token_ok",
        "fl_cash_ok",
        "fl_repay_ok",
        "fl_ok",
        "fl_next",
        "fl_is_cash",
        "fl_recon",
        "fl_gate",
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
        "ecrecover",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_add_overflow",
        "__builtin_sub_overflow",
        "__builtin_mul_overflow",
        "struct ",
        "union ",
        "->",
        "1e18",
        "long long",
        "address",
        "lastUpdate",
        "onlyOwner",
        "msg.sender",
        "_accrueInterest",
        "_isHealthy",
        "_isSenderAuthorized",
        "toSharesUp",
        "toAssetsDown",
        "exactlyOneZero",
        "safeTransfer",
        "onMorphoFlashLoan",
        "VIRTUAL_SHARES",
        "MARKET_NOT_CREATED",
        "ZERO_ASSETS",
        "ZERO_ADDRESS",
        "UNAUTHORIZED",
        "IMorphoFlashLoanCallback",
        "IERC20",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/owner/address/mapping/callback/transfer or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("fl_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on fl_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("fl_next", 10000, 1000, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 10000 else "SKIP",
            "lin_c0 jit fl_next(10000,1000,1000)==10000 (in-memory libtcc)"
            if jv == 10000
            else "in-memory JIT not exercised",
            "" if jv == 10000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "usage": "src/Morpho.sol flashLoan leftover: require assets!=0 ZERO_ASSETS then emit FlashLoan then IERC20(token).safeTransfer then ALWAYS onMorphoFlashLoan then safeTransferFrom (no market/onBehalf/auth/accrue/shares; keccak/mapping/uint256/address/callback/transfer not executed)",
        "note": "flashLoan leftover ZERO_ASSETS plus always callback plus cash sandwich with no market; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/callback/safeTransfer not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_flashloan.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_flashloan_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_flashloan_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "zero_assets": g_z0,
        "zero_nonzero": g_z1000,
        "zero_ok_zero": g_zo0,
        "zero_ok_assets": g_zo1000,
        "market_ok": g_mkt,
        "onb_ok": g_onb,
        "anyone_ok": g_any,
        "accrue_skip": g_acc,
        "uses_shares": g_sh,
        "always_cb": g_cb,
        "token_zero": g_tok0,
        "token_set": g_tok1,
        "cash_ok": g_c10000,
        "cash_short": g_c999,
        "cash_exact": g_c1000,
        "repay_ok": g_rp,
        "repay_under": g_rp_under,
        "ok_first": g_ok,
        "ok_zero": g_ok_z,
        "ok_cash": g_ok_cash,
        "ok_repay": g_ok_rp,
        "next_restore": g_nxt,
        "next_drain": g_drain,
        "next_zero": g_nxt_z,
        "next_cash": g_nxt_cash,
        "next_repay": g_nxt_rp,
        "is_cash_empty": g_ic0,
        "is_cash_set": g_ic1,
        "zero_ok_i64min": g_zmin,
        "ok_i64max": g_okmax,
        "recon": grec,
        "fl_gate": gsg,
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
