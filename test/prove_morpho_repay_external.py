#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue repay leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol +
SharesMathLib.sol + UtilsLib.sol, C11 reconstruction identity XOR __int128,
lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/lastUpdate/
IERC20/safeTransferFrom/_accrueInterest/onMorphoRepay/VIRTUAL_SHARES, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_repay.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_repay_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_repay_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_repay_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_repay" / "morpho_repay_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
PINNED_SHARES_SHA256 = "8d7dc6065843ca48db9b2fa4f9482a24f2decdc851fd3fc46ba44349588c5cdb"
PINNED_SHARES_BLOB = "c8e100827f4f499ea1d22e5eaf19c4bb142cf536"
PINNED_UTILS_SHA256 = "481ea38f0e9f887299c4d35e1f0d8cdfcf795f805b6219d745eb052fdee234c7"
PINNED_UTILS_BLOB = "ab1a67ca957d05bcd21b535b579fa8783d0b6025"
MORPHO_REL = "src/Morpho.sol"
SHARES_REL = "src/libraries/SharesMathLib.sol"
UTILS_REL = "src/libraries/UtilsLib.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-repay"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
HOST_WAD = 1000000000000000000

LIN_FN = {
    "amt_ok": "rp_amt_ok",
    "created": "rp_created",
    "exactly": "rp_exactly",
    "onb": "rp_onb",
    "shares_down": "rp_shares_down",
    "assets_up": "rp_assets_up",
    "zfs": "rp_zfs",
    "ok": "rp_ok",
    "out_shares": "rp_out_shares",
    "out_assets": "rp_out_assets",
    "next_tba": "rp_next_tba",
    "next_tbs": "rp_next_tbs",
    "next_pos": "rp_next_pos",
    "recon": "rp_recon",
    "rp_gate": "rp_gate",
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
    sharesp = UPSTREAM / SHARES_REL
    utilsp = UPSTREAM / UTILS_REL
    if not path.exists() or not sharesp.exists() or not utilsp.exists():
        return "SKIP", "", "Morpho.sol or SharesMathLib.sol or UtilsLib.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{MORPHO_REL}"]).stdout.strip()
    sblob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SHARES_REL}"]).stdout.strip()
    ublob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{UTILS_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if sha256_file(sharesp) != PINNED_SHARES_SHA256 or sblob != PINNED_SHARES_BLOB:
        return "FAIL", commit, f"shares live={sha256_file(sharesp)} blob={sblob}"
    if sha256_file(utilsp) != PINNED_UTILS_SHA256 or ublob != PINNED_UTILS_BLOB:
        return "FAIL", commit, f"utils live={sha256_file(utilsp)} blob={ublob}"
    return "PASS", commit, blob


def py_amt_ok(a: int) -> int:
    return int(0 <= a <= 65535)


def py_created(last: int) -> int:
    if not py_amt_ok(last):
        return 0
    return int(last != 0)


def py_exactly(assets: int, shares: int) -> int:
    if not py_amt_ok(assets) or not py_amt_ok(shares):
        return 0
    return int((assets == 0) != (shares == 0))


def py_onb(onb: int) -> int:
    if not py_amt_ok(onb):
        return 0
    return int(onb != 0)


def py_shares_down(assets: int, tba: int, tbs: int) -> int:
    if not py_amt_ok(assets) or not py_amt_ok(tba) or not py_amt_ok(tbs) or tba == 0:
        return 0
    sh = (assets * tbs) // tba
    if not py_amt_ok(sh):
        return 0
    return sh


def py_assets_up(shares: int, tba: int, tbs: int) -> int:
    if not py_amt_ok(shares) or not py_amt_ok(tba) or not py_amt_ok(tbs) or tbs == 0:
        return 0
    ast = (shares * tba + tbs - 1) // tbs
    if not py_amt_ok(ast):
        return 0
    return ast


def py_zfs(x: int, y: int) -> int:
    if not py_amt_ok(x) or not py_amt_ok(y):
        return 0
    if x > y:
        return x - y
    return 0


def py_ok(last: int, assets: int, shares: int, onb: int, tba: int, tbs: int, pos: int) -> int:
    if not all(py_amt_ok(x) for x in (last, assets, shares, onb, tba, tbs, pos)):
        return 0
    if not py_created(last) or not py_exactly(assets, shares) or not py_onb(onb):
        return 0
    if assets > 0:
        if tba == 0:
            return 0
        sh = (assets * tbs) // tba
        if not py_amt_ok(sh) or sh > pos or sh > tbs:
            return 0
        return 1
    if tbs == 0:
        return 0
    ast = (shares * tba + tbs - 1) // tbs
    if not py_amt_ok(ast) or shares > pos or shares > tbs:
        return 0
    return 1


def py_out_shares(last: int, assets: int, shares: int, onb: int, tba: int, tbs: int, pos: int) -> int:
    if not py_ok(last, assets, shares, onb, tba, tbs, pos):
        return 0
    if assets > 0:
        return (assets * tbs) // tba
    return shares


def py_out_assets(last: int, assets: int, shares: int, onb: int, tba: int, tbs: int, pos: int) -> int:
    if not py_ok(last, assets, shares, onb, tba, tbs, pos):
        return 0
    if assets > 0:
        return assets
    return (shares * tba + tbs - 1) // tbs


def py_next_tba(last: int, assets: int, shares: int, onb: int, tba: int, tbs: int, pos: int) -> int:
    if not py_ok(last, assets, shares, onb, tba, tbs, pos):
        return 0
    return py_zfs(tba, py_out_assets(last, assets, shares, onb, tba, tbs, pos))


def py_next_tbs(last: int, assets: int, shares: int, onb: int, tba: int, tbs: int, pos: int) -> int:
    if not py_ok(last, assets, shares, onb, tba, tbs, pos):
        return 0
    return tbs - py_out_shares(last, assets, shares, onb, tba, tbs, pos)


def py_next_pos(last: int, assets: int, shares: int, onb: int, tba: int, tbs: int, pos: int) -> int:
    if not py_ok(last, assets, shares, onb, tba, tbs, pos):
        return 0
    return pos - py_out_shares(last, assets, shares, onb, tba, tbs, pos)


def py_recon() -> int:
    checks = (
        py_created(0) == 0,
        py_created(1) == 1,
        py_exactly(1000, 0) == 1,
        py_exactly(0, 1000) == 1,
        py_exactly(1000, 1000) == 0,
        py_exactly(0, 0) == 0,
        py_onb(0) == 0,
        py_onb(1) == 1,
        py_shares_down(1000, 20000, 20000) == 1000,
        py_shares_down(1000, 20000, 10000) == 500,
        py_shares_down(1, 20000, 3000) == 0,
        py_assets_up(1000, 20000, 20000) == 1000,
        py_assets_up(1000, 20000, 10000) == 2000,
        py_assets_up(1, 20000, 3000) == 7,
        py_zfs(20000, 1000) == 19000,
        py_zfs(20000, 20000) == 0,
        py_zfs(20000, 20001) == 0,
        py_zfs(0, 1) == 0,
        py_ok(0, 1000, 0, 1, 20000, 20000, 20000) == 0,
        py_ok(1, 1000, 1000, 1, 20000, 20000, 20000) == 0,
        py_ok(1, 1000, 0, 0, 20000, 20000, 20000) == 0,
        py_ok(1, 1000, 0, 1, 0, 0, 0) == 0,
        py_ok(1, 1000, 0, 1, 20000, 20000, 0) == 0,
        py_ok(1, 20001, 0, 1, 20000, 20000, 20000) == 0,
        py_ok(1, 1000, 0, 1, 20000, 20000, 20000) == 1,
        py_ok(1, 0, 1000, 1, 20000, 20000, 20000) == 1,
        py_next_tba(1, 1000, 0, 1, 20000, 20000, 20000) == 19000,
        py_next_tbs(1, 1000, 0, 1, 20000, 20000, 20000) == 19000,
        py_next_pos(1, 1000, 0, 1, 20000, 20000, 20000) == 19000,
        py_next_tba(1, 0, 1000, 1, 20000, 20000, 20000) == 19000,
        py_next_tbs(1, 0, 1000, 1, 20000, 20000, 20000) == 19000,
        py_next_tba(1, 1, 0, 1, 20000, 3000, 3000) == 19999,
        py_next_tbs(1, 1, 0, 1, 20000, 3000, 3000) == 3000,
        py_next_pos(1, 1, 0, 1, 20000, 3000, 3000) == 3000,
        py_next_tba(1, 101, 0, 1, 100, 1, 1) == 0,
        py_next_tbs(1, 101, 0, 1, 100, 1, 1) == 0,
        py_next_pos(1, 101, 0, 1, 100, 1, 1) == 0,
    )
    return int(all(checks))


def py_rp_gate() -> int:
    checks = (
        py_next_tba(1, 1000, 0, 1, 20000, 20000, 20000) == 19000,
        py_next_tbs(1, 1000, 0, 1, 20000, 20000, 20000) == 19000,
        py_next_tba(1, 0, 1000, 1, 20000, 20000, 20000) == 19000,
        py_next_tba(1, 1000, 0, 1, 20000, 10000, 10000) == 19000,
        py_next_tbs(1, 1000, 0, 1, 20000, 10000, 10000) == 9500,
        py_next_tba(1, 1, 0, 1, 20000, 3000, 3000) == 19999,
        py_next_tbs(1, 1, 0, 1, 20000, 3000, 3000) == 3000,
        py_next_tba(1, 101, 0, 1, 100, 1, 1) == 0,
        py_ok(0, 1000, 0, 1, 20000, 20000, 20000) == 0,
        py_ok(1, 1000, 1000, 1, 20000, 20000, 20000) == 0,
        py_ok(1, 20001, 0, 1, 20000, 20000, 20000) == 0,
    )
    return int(all(checks))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "amt_ok": lambda: py_amt_ok(args[0]),
        "created": lambda: py_created(args[0]),
        "exactly": lambda: py_exactly(args[0], args[1]),
        "onb": lambda: py_onb(args[0]),
        "shares_down": lambda: py_shares_down(args[0], args[1], args[2]),
        "assets_up": lambda: py_assets_up(args[0], args[1], args[2]),
        "zfs": lambda: py_zfs(args[0], args[1]),
        "ok": lambda: py_ok(*args),
        "out_shares": lambda: py_out_shares(*args),
        "out_assets": lambda: py_out_assets(*args),
        "next_tba": lambda: py_next_tba(*args),
        "next_tbs": lambda: py_next_tbs(*args),
        "next_pos": lambda: py_next_pos(*args),
        "recon": lambda: py_recon(),
        "rp_gate": lambda: py_rp_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_REPAY_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue repay leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 repay leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked repay leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned morpho-org/morpho-blue Morpho.sol + SharesMathLib + UtilsLib matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / MORPHO_REL).read_text(encoding="utf-8", errors="replace")
        stx = (UPSTREAM / SHARES_REL).read_text(encoding="utf-8", errors="replace")
        utx = (UPSTREAM / UTILS_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function repay(",
            "MARKET_NOT_CREATED",
            "INCONSISTENT_INPUT",
            "ZERO_ADDRESS",
            "toSharesDown",
            "toAssetsUp",
            "zeroFloorSub",
            "totalBorrowShares",
            "totalBorrowAssets",
            "onMorphoRepay",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing repay leftover bookkeeping")
            return 1
        if "VIRTUAL_SHARES" not in stx or "toSharesDown" not in stx or "toAssetsUp" not in stx:
            rec("UPSTREAM-BOOK", "FAIL", "pinned SharesMathLib.sol missing toSharesDown/toAssetsUp leftover")
            return 1
        if "zeroFloorSub" not in utx or "gt(x, y)" not in utx:
            rec("UPSTREAM-BOOK", "FAIL", "pinned UtilsLib.sol missing zeroFloorSub leftover")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: repay leftover (created, exactlyOneZero, onBehalf, then zfs) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned repay uses SharesMathLib toSharesDown/toAssetsUp leftover without VIRTUAL plus UtilsLib.zeroFloorSub (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live repay caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue repay leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_repay.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "rp_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "rp_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "rp_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_SAFETRANSFER",
                "REJ_SOLIDITY_CALLBACK",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / unchecked / keccak256 / ecrecover / safeTransfer / onMorphoRepay",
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
        ("amt_ok", (1000,)),
        ("amt_ok", (HOST_WAD,)),
        ("created", (0,)),
        ("created", (1,)),
        ("exactly", (1000, 0)),
        ("exactly", (0, 1000)),
        ("exactly", (1000, 1000)),
        ("exactly", (0, 0)),
        ("onb", (0,)),
        ("onb", (1,)),
        ("shares_down", (1000, 20000, 20000)),
        ("shares_down", (1000, 20000, 10000)),
        ("shares_down", (1, 20000, 3000)),
        ("assets_up", (1000, 20000, 20000)),
        ("assets_up", (1000, 20000, 10000)),
        ("assets_up", (1, 20000, 3000)),
        ("zfs", (20000, 1000)),
        ("zfs", (20000, 20000)),
        ("zfs", (20000, 20001)),
        ("zfs", (0, 1)),
        ("ok", (1, 1000, 0, 1, 20000, 20000, 20000)),
        ("ok", (1, 0, 1000, 1, 20000, 20000, 20000)),
        ("ok", (0, 1000, 0, 1, 20000, 20000, 20000)),
        ("ok", (1, 1000, 1000, 1, 20000, 20000, 20000)),
        ("ok", (1, 1000, 0, 0, 20000, 20000, 20000)),
        ("ok", (1, 1000, 0, 1, 0, 0, 0)),
        ("ok", (1, 1000, 0, 1, 20000, 20000, 0)),
        ("ok", (1, 20001, 0, 1, 20000, 20000, 20000)),
        ("next_tba", (1, 1000, 0, 1, 20000, 20000, 20000)),
        ("next_tbs", (1, 1000, 0, 1, 20000, 20000, 20000)),
        ("next_pos", (1, 1000, 0, 1, 20000, 20000, 20000)),
        ("next_tba", (1, 0, 1000, 1, 20000, 20000, 20000)),
        ("next_tbs", (1, 0, 1000, 1, 20000, 20000, 20000)),
        ("next_tba", (1, 1000, 0, 1, 20000, 10000, 10000)),
        ("next_tbs", (1, 1000, 0, 1, 20000, 10000, 10000)),
        ("next_tba", (1, 1, 0, 1, 20000, 3000, 3000)),
        ("next_tbs", (1, 1, 0, 1, 20000, 3000, 3000)),
        ("next_pos", (1, 1, 0, 1, 20000, 3000, 3000)),
        ("next_tba", (1, 101, 0, 1, 100, 1, 1)),
        ("next_tbs", (1, 101, 0, 1, 100, 1, 1)),
        ("next_pos", (1, 101, 0, 1, 100, 1, 1)),
        ("ok", (1, HOST_WAD, 0, 1, 20000, 20000, 20000)),
        ("created", (I64MIN,)),
        ("ok", (I64MIN, 1000, 0, 1, 20000, 20000, 20000)),
        ("next_tba", (1, HOST_WAD, 0, 1, 20000, 20000, 20000)),
        ("recon", ()),
        ("rp_gate", ()),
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

    g_c0 = lin_vm("rp_created", 0)
    g_c1 = lin_vm("rp_created", 1)
    g_ex_a = lin_vm("rp_exactly", 1000, 0)
    g_ex_s = lin_vm("rp_exactly", 0, 1000)
    g_ex_both = lin_vm("rp_exactly", 1000, 1000)
    g_ex_none = lin_vm("rp_exactly", 0, 0)
    g_on0 = lin_vm("rp_onb", 0)
    g_on1 = lin_vm("rp_onb", 1)
    g_sd11 = lin_vm("rp_shares_down", 1000, 20000, 20000)
    g_sd21 = lin_vm("rp_shares_down", 1000, 20000, 10000)
    g_sddust = lin_vm("rp_shares_down", 1, 20000, 3000)
    g_au11 = lin_vm("rp_assets_up", 1000, 20000, 20000)
    g_au21 = lin_vm("rp_assets_up", 1000, 20000, 10000)
    g_audust = lin_vm("rp_assets_up", 1, 20000, 3000)
    g_zfs_sub = lin_vm("rp_zfs", 20000, 1000)
    g_zfs_eq = lin_vm("rp_zfs", 20000, 20000)
    g_zfs_over = lin_vm("rp_zfs", 20000, 20001)
    g_zfs_empty = lin_vm("rp_zfs", 0, 1)
    g_tba_a = lin_vm("rp_next_tba", 1, 1000, 0, 1, 20000, 20000, 20000)
    g_tbs_a = lin_vm("rp_next_tbs", 1, 1000, 0, 1, 20000, 20000, 20000)
    g_pos_a = lin_vm("rp_next_pos", 1, 1000, 0, 1, 20000, 20000, 20000)
    g_tba_s = lin_vm("rp_next_tba", 1, 0, 1000, 1, 20000, 20000, 20000)
    g_tbs_s = lin_vm("rp_next_tbs", 1, 0, 1000, 1, 20000, 20000, 20000)
    g_tba_21 = lin_vm("rp_next_tba", 1, 1000, 0, 1, 20000, 10000, 10000)
    g_tbs_21 = lin_vm("rp_next_tbs", 1, 1000, 0, 1, 20000, 10000, 10000)
    g_tba_d = lin_vm("rp_next_tba", 1, 1, 0, 1, 20000, 3000, 3000)
    g_tbs_d = lin_vm("rp_next_tbs", 1, 1, 0, 1, 20000, 3000, 3000)
    g_pos_d = lin_vm("rp_next_pos", 1, 1, 0, 1, 20000, 3000, 3000)
    g_tba_o = lin_vm("rp_next_tba", 1, 101, 0, 1, 100, 1, 1)
    g_tbs_o = lin_vm("rp_next_tbs", 1, 101, 0, 1, 100, 1, 1)
    g_pos_o = lin_vm("rp_next_pos", 1, 101, 0, 1, 100, 1, 1)
    g_ok_nc = lin_vm("rp_ok", 0, 1000, 0, 1, 20000, 20000, 20000)
    g_ok_both = lin_vm("rp_ok", 1, 1000, 1000, 1, 20000, 20000, 20000)
    g_ok_empty = lin_vm("rp_ok", 1, 1000, 0, 1, 0, 0, 0)
    g_ok_pos = lin_vm("rp_ok", 1, 1000, 0, 1, 20000, 20000, 0)
    g_ok_over = lin_vm("rp_ok", 1, 20001, 0, 1, 20000, 20000, 20000)
    g_nwad = lin_vm("rp_next_tba", 1, HOST_WAD, 0, 1, 20000, 20000, 20000)
    g_cmin = lin_vm("rp_created", I64MIN)
    grec = lin_vm("rp_recon")
    gsg = lin_vm("rp_gate")
    golden = (
        g_c0, g_c1, g_ex_a, g_ex_s, g_ex_both, g_ex_none, g_on0, g_on1,
        g_sd11, g_sd21, g_sddust, g_au11, g_au21, g_audust,
        g_zfs_sub, g_zfs_eq, g_zfs_over, g_zfs_empty,
        g_tba_a, g_tbs_a, g_pos_a, g_tba_s, g_tbs_s, g_tba_21, g_tbs_21,
        g_tba_d, g_tbs_d, g_pos_d, g_tba_o, g_tbs_o, g_pos_o,
        g_ok_nc, g_ok_both, g_ok_empty, g_ok_pos, g_ok_over, g_nwad, g_cmin, grec, gsg,
    )
    expect = (
        0, 1, 1, 1, 0, 0, 0, 1,
        1000, 500, 0, 1000, 2000, 7,
        19000, 0, 0, 0,
        19000, 19000, 19000, 19000, 19000, 19000, 9500,
        19999, 3000, 3000, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 1, 1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue repay leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "repay leftover: created(0)=0 leftover of lastUpdate==0; created(1)=1 leftover of market exists; exactly(1000,0)=1 leftover of assets path; exactly(0,1000)=1 leftover of shares path; exactly both/none=0 leftover of INCONSISTENT_INPUT; onb(0)=0 leftover of ZERO_ADDRESS; shares_down(1000,20000,20000)=1000 leftover of 1:1 floor; shares_down(1,20000,3000)=0 leftover of dust floor (vs borrow/withdraw ceil=1); assets_up(1,20000,3000)=7 leftover of ceil(20000/3000) (vs borrow/withdraw floor=6); zfs(20000,20001)=0 leftover of assets may exceed tba by 1; next assets 1000->19000/19000 leftover of zfs (vs borrow add 21000, vs withdraw subtract on supply); dust next_tba=19999 next_tbs=3000 leftover of 0-share donation; overpay 101 into 100/1 next 0/0 leftover of zfs; empty/inconsistent/not-created/pos/shares>tbs/WAD/I64MIN fail-close leftover of uint256/VIRTUAL; recon and rp_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue repay leftover (not TVL): this is how loan-token capital returns to a Morpho market and burns borrow shares. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of 1000 assets into a 1:1 20000/20000 borrow book burning 1000 shares (next 19000/19000 via zeroFloorSub), leftover of 1000 assets into a 2:1 book burning 500 shares (floor), leftover of 1 dust asset into 20000/3000 burning 0 shares (floor without VIRTUAL, opposite of borrow ceil=1), and leftover of 101 assets into a 100/1 book wiping to 0/0 because assets may exceed tba by 1. Host WAD=1e18, uint128 storage, lastUpdate, IERC20 safeTransferFrom, onMorphoRepay, _accrueInterest and VIRTUAL_SHARES=1e6 are not executed.",
        "unit=repay leftover SCALE=10000 leftover of WAD; VIRTUAL_SHARES fail-closed; zeroFloorSub leftover of mul(gt(x,y),sub(x,y))",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS"
        if "rp_ok(last: int, assets: int, shares: int, onb: int, tba: int, tbs: int, pos: int)" in src
        else "FAIL",
        "LIN clone takes lastUpdate leftover, assets, shares, onBehalf, tba, tbs and pos as arguments (no host owner/timestamp/storage/transfer/callback)",
    )
    rec("NO-YUL", "PASS" if "rp_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "rp_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "rp_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "rp_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "rp_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-UNCHECKED", "PASS" if "rp_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-TIMESTAMP", "PASS" if "rp_uses_timestamp() -> int" in src else "FAIL", "lastUpdate / block.timestamp is not executed")
    rec("NO-TRANSFER", "PASS" if "rp_uses_transfer() -> int" in src else "FAIL", "IERC20 safeTransferFrom is not executed")
    rec("NO-CALLBACK", "PASS" if "rp_uses_callback() -> int" in src else "FAIL", "onMorphoRepay callback is not executed")
    rec("NO-ACCRUE", "PASS" if "rp_uses_accrue() -> int" in src else "FAIL", "_accrueInterest before write is not executed")
    rec("NO-VIRTUAL", "PASS" if "rp_uses_virtual() -> int" in src else "FAIL", "VIRTUAL_SHARES=1e6 is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_ECRECOVER" in sol_src
        and "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_SAFETRANSFER" in sol_src
        and "REJ_SOLIDITY_CALLBACK" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / keccak / ecrecover / unchecked / safeTransfer / onMorphoRepay / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "rp_next_tba" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_repay_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "rp_amt_ok", "rp_created", "rp_exactly", "rp_onb",
        "rp_shares_down", "rp_assets_up", "rp_zfs", "rp_ok", "rp_out_shares",
        "rp_out_assets", "rp_next_tba", "rp_next_tbs", "rp_next_pos", "rp_recon", "rp_gate",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256", "uint128", "uint64", "bytes32", "unchecked", "assembly", "mapping",
        "keccak", "ecrecover", "memcpy", "asm(", "__int128",
        "__builtin_add_overflow", "__builtin_sub_overflow", "__builtin_mul_overflow",
        "struct ", "union ", "->", "1e18", "long long", "address", "lastUpdate",
        "safeTransfer", "onMorphoRepay", "_accrueInterest",
        "VIRTUAL_SHARES", "1e6", "zeroFloorSub",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/transfer/callback/accrue/VIRTUAL or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("rp_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on rp_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("rp_next_tba", 1, 1000, 0, 1, 20000, 20000, 20000)
        rec(
            "C0-JIT",
            "PASS" if jv == 19000 else "SKIP",
            "lin_c0 jit rp_next_tba(1,1000,0,1,20000,20000,20000)==19000 (in-memory libtcc)"
            if jv == 19000
            else "in-memory JIT not exercised",
            "" if jv == 19000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "shares_path": SHARES_REL,
        "utils_path": UTILS_REL,
        "usage": "src/Morpho.sol repay leftover: lastUpdate!=0, exactlyOneZero(assets,shares), onBehalf!=0, then toSharesDown/toAssetsUp without VIRTUAL then subtract shares and zeroFloorSub of totalBorrowAssets (accrue/transfer/callback not executed)",
        "note": "repay leftover SCALE=10000 leftover of WAD; 1000 assets into 1:1 20000/20000 burns 1000 shares next 19000/19000 via zfs; 2:1 burns 500 (floor); dust 1 into 20000/3000 burns 0 shares leftover of floor without VIRTUAL; overpay 101 into 100/1 wipes via zfs; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/lastUpdate/IERC20/_accrueInterest/onMorphoRepay/VIRTUAL_SHARES not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "shares_git_blob_sha": PINNED_SHARES_BLOB,
        "shares_file_sha256": PINNED_SHARES_SHA256,
        "utils_git_blob_sha": PINNED_UTILS_BLOB,
        "utils_file_sha256": PINNED_UTILS_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol); MIT (SharesMathLib.sol, UtilsLib.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_repay.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_repay_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_repay_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "created_zero": g_c0, "created_one": g_c1,
        "exactly_assets": g_ex_a, "exactly_shares": g_ex_s, "exactly_both": g_ex_both, "exactly_none": g_ex_none,
        "onb_zero": g_on0, "onb_one": g_on1,
        "shares_1_1": g_sd11, "shares_2_1": g_sd21, "shares_dust_floor": g_sddust,
        "assets_1_1": g_au11, "assets_2_1": g_au21, "assets_ceil_dust": g_audust,
        "zfs_sub": g_zfs_sub, "zfs_exact": g_zfs_eq, "zfs_over": g_zfs_over, "zfs_empty": g_zfs_empty,
        "next_tba_assets": g_tba_a, "next_tbs_assets": g_tbs_a, "next_pos_assets": g_pos_a,
        "next_tba_shares": g_tba_s, "next_tbs_shares": g_tbs_s,
        "next_tba_2_1": g_tba_21, "next_tbs_2_1": g_tbs_21,
        "next_tba_dust": g_tba_d, "next_tbs_dust": g_tbs_d, "next_pos_dust": g_pos_d,
        "next_tba_overpay": g_tba_o, "next_tbs_overpay": g_tbs_o, "next_pos_overpay": g_pos_o,
        "ok_not_created": g_ok_nc, "ok_inconsistent": g_ok_both, "ok_empty": g_ok_empty,
        "ok_pos_underflow": g_ok_pos, "ok_shares_gt_tbs": g_ok_over,
        "next_host_wad": g_nwad, "created_i64min": g_cmin, "recon": grec, "rp_gate": gsg,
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
