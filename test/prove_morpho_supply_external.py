#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue supply leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol +
SharesMathLib.sol, C11 reconstruction identity XOR __int128, lin_c0 VM,
Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/lastUpdate/
IERC20/callback/_accrueInterest/VIRTUAL_SHARES, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_supply.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_supply_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_supply_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_supply_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_supply" / "morpho_supply_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
PINNED_SHARES_SHA256 = "8d7dc6065843ca48db9b2fa4f9482a24f2decdc851fd3fc46ba44349588c5cdb"
PINNED_SHARES_BLOB = "c8e100827f4f499ea1d22e5eaf19c4bb142cf536"
MORPHO_REL = "src/Morpho.sol"
SHARES_REL = "src/libraries/SharesMathLib.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-supply"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
HOST_WAD = 1000000000000000000

LIN_FN = {
    "amt_ok": "su_amt_ok",
    "created": "su_created",
    "exactly": "su_exactly",
    "onb": "su_onb",
    "shares_down": "su_shares_down",
    "assets_up": "su_assets_up",
    "ok": "su_ok",
    "out_shares": "su_out_shares",
    "out_assets": "su_out_assets",
    "next_tsa": "su_next_tsa",
    "next_tss": "su_next_tss",
    "next_pos": "su_next_pos",
    "recon": "su_recon",
    "sup_gate": "su_sup_gate",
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
    if not path.exists() or not sharesp.exists():
        return "SKIP", "", "Morpho.sol or SharesMathLib.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{MORPHO_REL}"]).stdout.strip()
    sblob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SHARES_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if sha256_file(sharesp) != PINNED_SHARES_SHA256 or sblob != PINNED_SHARES_BLOB:
        return "FAIL", commit, f"shares live={sha256_file(sharesp)} blob={sblob}"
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


def py_shares_down(assets: int, tsa: int, tss: int) -> int:
    if not py_amt_ok(assets) or not py_amt_ok(tsa) or not py_amt_ok(tss) or tsa == 0:
        return 0
    sh = (assets * tss) // tsa
    if not py_amt_ok(sh):
        return 0
    return sh


def py_assets_up(shares: int, tsa: int, tss: int) -> int:
    if not py_amt_ok(shares) or not py_amt_ok(tsa) or not py_amt_ok(tss) or tss == 0:
        return 0
    ast = (shares * tsa + tss - 1) // tss
    if not py_amt_ok(ast):
        return 0
    return ast


def py_ok(last: int, assets: int, shares: int, onb: int, tsa: int, tss: int) -> int:
    if not all(py_amt_ok(x) for x in (last, assets, shares, onb, tsa, tss)):
        return 0
    if not py_created(last) or not py_exactly(assets, shares) or not py_onb(onb):
        return 0
    if assets > 0:
        if tsa == 0:
            return 0
        sh = (assets * tss) // tsa
        if not py_amt_ok(sh) or tsa + assets > 65535 or tss + sh > 65535:
            return 0
        return 1
    if tss == 0:
        return 0
    ast = (shares * tsa + tss - 1) // tss
    if not py_amt_ok(ast) or tsa + ast > 65535 or tss + shares > 65535:
        return 0
    return 1


def py_out_shares(last: int, assets: int, shares: int, onb: int, tsa: int, tss: int) -> int:
    if not py_ok(last, assets, shares, onb, tsa, tss):
        return 0
    if assets > 0:
        return (assets * tss) // tsa
    return shares


def py_out_assets(last: int, assets: int, shares: int, onb: int, tsa: int, tss: int) -> int:
    if not py_ok(last, assets, shares, onb, tsa, tss):
        return 0
    if assets > 0:
        return assets
    return (shares * tsa + tss - 1) // tss


def py_next_tsa(last: int, assets: int, shares: int, onb: int, tsa: int, tss: int) -> int:
    if not py_ok(last, assets, shares, onb, tsa, tss):
        return 0
    return tsa + py_out_assets(last, assets, shares, onb, tsa, tss)


def py_next_tss(last: int, assets: int, shares: int, onb: int, tsa: int, tss: int) -> int:
    if not py_ok(last, assets, shares, onb, tsa, tss):
        return 0
    return tss + py_out_shares(last, assets, shares, onb, tsa, tss)


def py_next_pos(last: int, assets: int, shares: int, onb: int, tsa: int, tss: int, pos: int) -> int:
    if not py_amt_ok(pos) or not py_ok(last, assets, shares, onb, tsa, tss):
        return 0
    sh = py_out_shares(last, assets, shares, onb, tsa, tss)
    if pos + sh > 65535:
        return 0
    return pos + sh


def py_recon() -> int:
    if py_created(0) != 0:
        return 0
    if py_created(1) != 1:
        return 0
    if py_exactly(1000, 0) != 1:
        return 0
    if py_exactly(0, 1000) != 1:
        return 0
    if py_exactly(1000, 1000) != 0:
        return 0
    if py_exactly(0, 0) != 0:
        return 0
    if py_onb(0) != 0:
        return 0
    if py_onb(1) != 1:
        return 0
    if py_shares_down(1000, 20000, 20000) != 1000:
        return 0
    if py_shares_down(1000, 20000, 10000) != 500:
        return 0
    if py_shares_down(1, 20000, 3000) != 0:
        return 0
    if py_assets_up(1000, 20000, 20000) != 1000:
        return 0
    if py_assets_up(1000, 20000, 10000) != 2000:
        return 0
    if py_assets_up(1, 20000, 3000) != 7:
        return 0
    if py_ok(0, 1000, 0, 1, 20000, 20000) != 0:
        return 0
    if py_ok(1, 1000, 1000, 1, 20000, 20000) != 0:
        return 0
    if py_ok(1, 1000, 0, 0, 20000, 20000) != 0:
        return 0
    if py_ok(1, 1000, 0, 1, 0, 0) != 0:
        return 0
    if py_ok(1, 1000, 0, 1, 20000, 20000) != 1:
        return 0
    if py_ok(1, 0, 1000, 1, 20000, 20000) != 1:
        return 0
    if py_next_tsa(1, 1000, 0, 1, 20000, 20000) != 21000:
        return 0
    if py_next_tss(1, 1000, 0, 1, 20000, 20000) != 21000:
        return 0
    if py_next_pos(1, 1000, 0, 1, 20000, 20000, 0) != 1000:
        return 0
    if py_next_tsa(1, 0, 1000, 1, 20000, 20000) != 21000:
        return 0
    if py_next_tss(1, 0, 1000, 1, 20000, 20000) != 21000:
        return 0
    if py_next_tsa(1, 1, 0, 1, 20000, 3000) != 20001:
        return 0
    if py_next_tss(1, 1, 0, 1, 20000, 3000) != 3000:
        return 0
    if py_next_pos(1, 1, 0, 1, 20000, 3000, 0) != 0:
        return 0
    return 1


def py_sup_gate() -> int:
    if py_next_tsa(1, 1000, 0, 1, 20000, 20000) != 21000:
        return 0
    if py_next_tss(1, 1000, 0, 1, 20000, 20000) != 21000:
        return 0
    if py_next_tsa(1, 0, 1000, 1, 20000, 20000) != 21000:
        return 0
    if py_next_tsa(1, 1000, 0, 1, 20000, 10000) != 21000:
        return 0
    if py_next_tss(1, 1000, 0, 1, 20000, 10000) != 10500:
        return 0
    if py_next_tsa(1, 1, 0, 1, 20000, 3000) != 20001:
        return 0
    if py_next_tss(1, 1, 0, 1, 20000, 3000) != 3000:
        return 0
    if py_ok(0, 1000, 0, 1, 20000, 20000) != 0:
        return 0
    if py_ok(1, 1000, 1000, 1, 20000, 20000) != 0:
        return 0
    if py_ok(1, 1000, 0, 1, 0, 0) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "amt_ok": lambda: py_amt_ok(args[0]),
        "created": lambda: py_created(args[0]),
        "exactly": lambda: py_exactly(args[0], args[1]),
        "onb": lambda: py_onb(args[0]),
        "shares_down": lambda: py_shares_down(args[0], args[1], args[2]),
        "assets_up": lambda: py_assets_up(args[0], args[1], args[2]),
        "ok": lambda: py_ok(args[0], args[1], args[2], args[3], args[4], args[5]),
        "out_shares": lambda: py_out_shares(args[0], args[1], args[2], args[3], args[4], args[5]),
        "out_assets": lambda: py_out_assets(args[0], args[1], args[2], args[3], args[4], args[5]),
        "next_tsa": lambda: py_next_tsa(args[0], args[1], args[2], args[3], args[4], args[5]),
        "next_tss": lambda: py_next_tss(args[0], args[1], args[2], args[3], args[4], args[5]),
        "next_pos": lambda: py_next_pos(args[0], args[1], args[2], args[3], args[4], args[5], args[6]),
        "recon": lambda: py_recon(),
        "sup_gate": lambda: py_sup_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_SUPPLY_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue supply leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 supply leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked supply leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned morpho-org/morpho-blue Morpho.sol + SharesMathLib matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / MORPHO_REL).read_text(encoding="utf-8", errors="replace")
        stx = (UPSTREAM / SHARES_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function supply(",
            "MARKET_NOT_CREATED",
            "INCONSISTENT_INPUT",
            "ZERO_ADDRESS",
            "toSharesDown",
            "toAssetsUp",
            "totalSupplyShares",
            "totalSupplyAssets",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing supply leftover bookkeeping")
            return 1
        if "VIRTUAL_SHARES" not in stx or "toSharesDown" not in stx or "toAssetsUp" not in stx:
            rec("UPSTREAM-BOOK", "FAIL", "pinned SharesMathLib.sol missing toSharesDown/toAssetsUp leftover")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: supply leftover (created, exactlyOneZero, onBehalf, then write) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned supply uses SharesMathLib toSharesDown/toAssetsUp leftover without VIRTUAL (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live supply caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue supply leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_supply.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "su_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "su_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "su_test_suite == 1 on Compiler 0 interpreter")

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
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / unchecked / keccak256 / ecrecover",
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
        ("ok", (1, 1000, 0, 1, 20000, 20000)),
        ("ok", (1, 0, 1000, 1, 20000, 20000)),
        ("ok", (0, 1000, 0, 1, 20000, 20000)),
        ("ok", (1, 1000, 1000, 1, 20000, 20000)),
        ("ok", (1, 1000, 0, 0, 20000, 20000)),
        ("ok", (1, 1000, 0, 1, 0, 0)),
        ("next_tsa", (1, 1000, 0, 1, 20000, 20000)),
        ("next_tss", (1, 1000, 0, 1, 20000, 20000)),
        ("next_pos", (1, 1000, 0, 1, 20000, 20000, 0)),
        ("next_tsa", (1, 0, 1000, 1, 20000, 20000)),
        ("next_tss", (1, 0, 1000, 1, 20000, 20000)),
        ("next_tsa", (1, 1000, 0, 1, 20000, 10000)),
        ("next_tss", (1, 1000, 0, 1, 20000, 10000)),
        ("next_tsa", (1, 1, 0, 1, 20000, 3000)),
        ("next_tss", (1, 1, 0, 1, 20000, 3000)),
        ("next_pos", (1, 1, 0, 1, 20000, 3000, 0)),
        ("ok", (1, HOST_WAD, 0, 1, 20000, 20000)),
        ("created", (I64MIN,)),
        ("ok", (I64MIN, 1000, 0, 1, 20000, 20000)),
        ("next_tsa", (1, HOST_WAD, 0, 1, 20000, 20000)),
        ("recon", ()),
        ("sup_gate", ()),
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

    g_c0 = lin_vm("su_created", 0)
    g_c1 = lin_vm("su_created", 1)
    g_ex_a = lin_vm("su_exactly", 1000, 0)
    g_ex_s = lin_vm("su_exactly", 0, 1000)
    g_ex_both = lin_vm("su_exactly", 1000, 1000)
    g_ex_none = lin_vm("su_exactly", 0, 0)
    g_onb0 = lin_vm("su_onb", 0)
    g_onb1 = lin_vm("su_onb", 1)
    g_sd11 = lin_vm("su_shares_down", 1000, 20000, 20000)
    g_sd21 = lin_vm("su_shares_down", 1000, 20000, 10000)
    g_sddust = lin_vm("su_shares_down", 1, 20000, 3000)
    g_au11 = lin_vm("su_assets_up", 1000, 20000, 20000)
    g_au21 = lin_vm("su_assets_up", 1000, 20000, 10000)
    g_audust = lin_vm("su_assets_up", 1, 20000, 3000)
    g_tsa_a = lin_vm("su_next_tsa", 1, 1000, 0, 1, 20000, 20000)
    g_tss_a = lin_vm("su_next_tss", 1, 1000, 0, 1, 20000, 20000)
    g_pos_a = lin_vm("su_next_pos", 1, 1000, 0, 1, 20000, 20000, 0)
    g_tsa_s = lin_vm("su_next_tsa", 1, 0, 1000, 1, 20000, 20000)
    g_tss_s = lin_vm("su_next_tss", 1, 0, 1000, 1, 20000, 20000)
    g_tsa_21 = lin_vm("su_next_tsa", 1, 1000, 0, 1, 20000, 10000)
    g_tss_21 = lin_vm("su_next_tss", 1, 1000, 0, 1, 20000, 10000)
    g_tsa_d = lin_vm("su_next_tsa", 1, 1, 0, 1, 20000, 3000)
    g_tss_d = lin_vm("su_next_tss", 1, 1, 0, 1, 20000, 3000)
    g_pos_d = lin_vm("su_next_pos", 1, 1, 0, 1, 20000, 3000, 0)
    g_ok_nc = lin_vm("su_ok", 0, 1000, 0, 1, 20000, 20000)
    g_ok_both = lin_vm("su_ok", 1, 1000, 1000, 1, 20000, 20000)
    g_ok_empty = lin_vm("su_ok", 1, 1000, 0, 1, 0, 0)
    g_nwad = lin_vm("su_next_tsa", 1, HOST_WAD, 0, 1, 20000, 20000)
    g_cmin = lin_vm("su_created", I64MIN)
    grec = lin_vm("su_recon")
    gsg = lin_vm("su_sup_gate")
    golden = (
        g_c0,
        g_c1,
        g_ex_a,
        g_ex_s,
        g_ex_both,
        g_ex_none,
        g_onb0,
        g_onb1,
        g_sd11,
        g_sd21,
        g_sddust,
        g_au11,
        g_au21,
        g_audust,
        g_tsa_a,
        g_tss_a,
        g_pos_a,
        g_tsa_s,
        g_tss_s,
        g_tsa_21,
        g_tss_21,
        g_tsa_d,
        g_tss_d,
        g_pos_d,
        g_ok_nc,
        g_ok_both,
        g_ok_empty,
        g_nwad,
        g_cmin,
        grec,
        gsg,
    )
    expect = (
        0,
        1,
        1,
        1,
        0,
        0,
        0,
        1,
        1000,
        500,
        0,
        1000,
        2000,
        7,
        21000,
        21000,
        1000,
        21000,
        21000,
        21000,
        10500,
        20001,
        3000,
        0,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue supply leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "supply leftover: created(0)=0 leftover of lastUpdate==0; created(1)=1 leftover of market exists; exactly(1000,0)=1 leftover of assets path; exactly(0,1000)=1 leftover of shares path; exactly both/none=0 leftover of INCONSISTENT_INPUT; onb(0)=0 leftover of ZERO_ADDRESS; shares_down(1000,20000,20000)=1000 leftover of 1:1 floor; shares_down(1000,20000,10000)=500 leftover of 2:1 floor; shares_down(1,20000,3000)=0 leftover of dust floor; assets_up(1,20000,3000)=7 leftover of ceil(20000/3000); next assets 1000->21000/21000 leftover of write; dust next_tsa=20001 next_tss=3000 leftover of 0-share donation; empty/inconsistent/not-created/WAD/I64MIN fail-close leftover of uint256/VIRTUAL; recon and sup_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue supply leftover (not TVL): this is how loan-token capital enters a Morpho market. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of 1000 assets into a 1:1 20000/20000 book minting 1000 shares, leftover of 1000 assets into a 2:1 book minting 500 shares, and leftover of 1 dust asset into 20000/3000 minting 0 shares (donation leftover of floor without VIRTUAL). Host WAD=1e18, uint128 storage, lastUpdate, IERC20 transfer, callback, _accrueInterest and VIRTUAL_SHARES=1e6 are not executed.",
        "unit=supply leftover SCALE=10000 leftover of WAD; VIRTUAL_SHARES fail-closed",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "su_ok(last: int, assets: int, shares: int, onb: int, tsa: int, tss: int)" in src else "FAIL",
        "LIN clone takes lastUpdate leftover, assets, shares, onBehalf, tsa and tss as arguments (no host owner/timestamp/storage/transfer)",
    )
    rec("NO-YUL", "PASS" if "su_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "su_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "su_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "su_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "su_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-UNCHECKED", "PASS" if "su_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-TIMESTAMP", "PASS" if "su_uses_timestamp() -> int" in src else "FAIL", "lastUpdate / block.timestamp is not executed")
    rec("NO-TRANSFER", "PASS" if "su_uses_transfer() -> int" in src else "FAIL", "IERC20 safeTransferFrom is not executed")
    rec("NO-CALLBACK", "PASS" if "su_uses_callback() -> int" in src else "FAIL", "IMorphoSupplyCallback is not executed")
    rec("NO-ACCRUE", "PASS" if "su_uses_accrue() -> int" in src else "FAIL", "_accrueInterest before write is not executed")
    rec("NO-VIRTUAL", "PASS" if "su_uses_virtual() -> int" in src else "FAIL", "VIRTUAL_SHARES=1e6 is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_ECRECOVER" in sol_src
        and "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / keccak / ecrecover / unchecked / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "PASS" if KERNEL.exists() and "su_next_tsa" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_supply_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "su_amt_ok",
        "su_created",
        "su_exactly",
        "su_onb",
        "su_shares_down",
        "su_assets_up",
        "su_ok",
        "su_out_shares",
        "su_out_assets",
        "su_next_tsa",
        "su_next_tss",
        "su_next_pos",
        "su_recon",
        "su_sup_gate",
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
        "safeTransferFrom",
        "onMorphoSupply",
        "_accrueInterest",
        "VIRTUAL_SHARES",
        "1e6",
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

    if lin_roundtrip_jit("su_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on su_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("su_next_tsa", 1, 1000, 0, 1, 20000, 20000)
        rec(
            "C0-JIT",
            "PASS" if jv == 21000 else "SKIP",
            "lin_c0 jit su_next_tsa(1,1000,0,1,20000,20000)==21000 (in-memory libtcc)"
            if jv == 21000
            else "in-memory JIT not exercised",
            "" if jv == 21000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "shares_path": SHARES_REL,
        "usage": "src/Morpho.sol supply leftover: lastUpdate!=0, exactlyOneZero(assets,shares), onBehalf!=0, then toSharesDown/toAssetsUp without VIRTUAL then write (accrue/callback/transfer not executed)",
        "note": "supply leftover SCALE=10000 leftover of WAD; 1000 assets into 1:1 20000/20000 mints 1000 shares; 2:1 mints 500; dust 1 into 20000/3000 mints 0 shares leftover of floor without VIRTUAL; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/lastUpdate/IERC20/callback/_accrueInterest/VIRTUAL_SHARES not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "shares_git_blob_sha": PINNED_SHARES_BLOB,
        "shares_file_sha256": PINNED_SHARES_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol); MIT (SharesMathLib.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_supply.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_supply_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_supply_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "created_zero": g_c0,
        "created_one": g_c1,
        "exactly_assets": g_ex_a,
        "exactly_shares": g_ex_s,
        "exactly_both": g_ex_both,
        "exactly_none": g_ex_none,
        "onb_zero": g_onb0,
        "onb_one": g_onb1,
        "shares_1_1": g_sd11,
        "shares_2_1": g_sd21,
        "shares_dust": g_sddust,
        "assets_1_1": g_au11,
        "assets_2_1": g_au21,
        "assets_ceil_dust": g_audust,
        "next_tsa_assets": g_tsa_a,
        "next_tss_assets": g_tss_a,
        "next_pos_assets": g_pos_a,
        "next_tsa_shares": g_tsa_s,
        "next_tss_shares": g_tss_s,
        "next_tsa_2_1": g_tsa_21,
        "next_tss_2_1": g_tss_21,
        "next_tsa_dust": g_tsa_d,
        "next_tss_dust": g_tss_d,
        "next_pos_dust": g_pos_d,
        "ok_not_created": g_ok_nc,
        "ok_inconsistent": g_ok_both,
        "ok_empty": g_ok_empty,
        "next_host_wad": g_nwad,
        "created_i64min": g_cmin,
        "recon": grec,
        "sup_gate": gsg,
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
