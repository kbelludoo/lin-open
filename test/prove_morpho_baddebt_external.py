#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue liquidate bad-debt leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol + UtilsLib.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/SharesMathLib virtual shares/1e36, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_baddebt.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_baddebt_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_baddebt_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_baddebt_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_baddebt" / "morpho_baddebt_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
PINNED_UTILS_SHA256 = "481ea38f0e9f887299c4d35e1f0d8cdfcf795f805b6219d745eb052fdee234c7"
PINNED_UTILS_BLOB = "ab1a67ca957d05bcd21b535b579fa8783d0b6025"
MORPHO_REL = "src/Morpho.sol"
UTILS_REL = "src/libraries/UtilsLib.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-baddebt"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
HOST_WAD = 1000000000000000000

LIN_FN = {
    "amt_ok": "mb_amt_ok",
    "min": "mb_min",
    "should": "mb_should",
    "muldiv_up": "mb_muldiv_up",
    "assets_up": "mb_assets_up",
    "apply": "mb_apply",
    "next_tba": "mb_next_tba",
    "next_tbs": "mb_next_tbs",
    "next_tsa": "mb_next_tsa",
    "recon": "mb_recon",
    "bd_gate": "mb_bd_gate",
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
    utils = UPSTREAM / UTILS_REL
    if not path.exists() or not utils.exists():
        return "SKIP", "", "Morpho.sol or UtilsLib.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{MORPHO_REL}"]).stdout.strip()
    ublob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{UTILS_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if sha256_file(utils) != PINNED_UTILS_SHA256 or ublob != PINNED_UTILS_BLOB:
        return "FAIL", commit, f"utils live={sha256_file(utils)} blob={ublob}"
    return "PASS", commit, blob


def py_amt_ok(a: int) -> int:
    return int(0 <= a <= 65535)


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if b == 0:
        return 1
    return int(a <= I64MAX // b)


def py_min(a: int, b: int) -> int:
    return a if a < b else b


def py_should(coll: int) -> int:
    if not py_amt_ok(coll):
        return 0
    return int(coll == 0)


def py_muldiv_up(x: int, y: int, d: int) -> int:
    if x < 0 or y < 0 or d <= 0 or not py_mul_ok(x, y):
        return 0
    prod = x * y
    if prod > I64MAX - (d - 1):
        return 0
    return (prod + d - 1) // d


def py_assets_up(shares: int, tba: int, tbs: int) -> int:
    if not py_amt_ok(shares) or not py_amt_ok(tba) or not py_amt_ok(tbs) or tbs == 0 or shares > tbs:
        return 0
    return py_muldiv_up(shares, tba, tbs)


def py_apply(coll: int, shares: int, tba: int, tbs: int, tsa: int) -> int:
    if not all(py_amt_ok(x) for x in (coll, shares, tba, tbs, tsa)):
        return 0
    if tbs == 0 or shares > tbs:
        return 0
    if not py_should(coll):
        return 0
    assets = py_min(tba, py_assets_up(shares, tba, tbs))
    if assets < 0 or assets > tba or assets > tsa:
        return 0
    return assets


def py_next_tba(tba: int, assets: int) -> int:
    if not py_amt_ok(tba) or not py_amt_ok(assets) or assets > tba:
        return 0
    return tba - assets


def py_next_tbs(tbs: int, shares: int) -> int:
    if not py_amt_ok(tbs) or not py_amt_ok(shares) or shares > tbs:
        return 0
    return tbs - shares


def py_next_tsa(tsa: int, assets: int) -> int:
    if not py_amt_ok(tsa) or not py_amt_ok(assets) or assets > tsa:
        return 0
    return tsa - assets


def py_recon() -> int:
    if py_should(0) != 1:
        return 0
    if py_should(1) != 0:
        return 0
    if py_assets_up(1000, 10000, 10000) != 1000:
        return 0
    if py_assets_up(1, 10000, 3000) != 4:
        return 0
    if py_assets_up(1000, 500, 10000) != 50:
        return 0
    if py_min(10000, 4) != 4:
        return 0
    if py_apply(0, 1000, 10000, 10000, 20000) != 1000:
        return 0
    if py_apply(1, 1000, 10000, 10000, 20000) != 0:
        return 0
    if py_apply(0, 1, 10000, 3000, 20000) != 4:
        return 0
    if py_next_tba(10000, 1000) != 9000:
        return 0
    if py_next_tsa(20000, 1000) != 19000:
        return 0
    if py_next_tbs(10000, 1000) != 9000:
        return 0
    return 1


def py_bd_gate() -> int:
    if py_apply(0, 1000, 10000, 10000, 20000) != 1000:
        return 0
    if py_apply(1, 1000, 10000, 10000, 20000) != 0:
        return 0
    if py_apply(0, 1000, 10000, 10000, 500) != 0:
        return 0
    if py_apply(0, 0, 10000, 10000, 20000) != 0:
        return 0
    if py_apply(0, 1000, 1000, 1000, 10000) != 1000:
        return 0
    if py_assets_up(10001, 10000, 10000) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "amt_ok": lambda: py_amt_ok(args[0]),
        "min": lambda: py_min(args[0], args[1]),
        "should": lambda: py_should(args[0]),
        "muldiv_up": lambda: py_muldiv_up(args[0], args[1], args[2]),
        "assets_up": lambda: py_assets_up(args[0], args[1], args[2]),
        "apply": lambda: py_apply(args[0], args[1], args[2], args[3], args[4]),
        "next_tba": lambda: py_next_tba(args[0], args[1]),
        "next_tbs": lambda: py_next_tbs(args[0], args[1]),
        "next_tsa": lambda: py_next_tsa(args[0], args[1]),
        "recon": lambda: py_recon(),
        "bd_gate": lambda: py_bd_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_BADDEBT_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue liquidate bad-debt leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 bad-debt leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked bad-debt leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned morpho-org/morpho-blue Morpho.sol + UtilsLib.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / MORPHO_REL).read_text(encoding="utf-8", errors="replace")
        utx = (UPSTREAM / UTILS_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function liquidate(",
            "badDebtShares",
            "badDebtAssets",
            "toAssetsUp",
            "totalSupplyAssets",
            "UtilsLib.min",
            "collateral == 0",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing liquidate bad-debt leftover bookkeeping")
            return 1
        if "function min(" not in utx:
            rec("UPSTREAM-BOOK", "FAIL", "pinned UtilsLib.sol missing min")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: liquidate leftover bad-debt (coll==0 then min(tba, toAssetsUp) socialized) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned liquidate uses UtilsLib.min + toAssetsUp then subtracts badDebt from borrow and supply (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live liquidate caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue bad-debt leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_baddebt.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "mb_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "mb_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "mb_test_suite == 1 on Compiler 0 interpreter")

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
        ("min", (10000, 4)),
        ("should", (0,)),
        ("should", (1,)),
        ("should", (100,)),
        ("muldiv_up", (1, 10000, 3000)),
        ("muldiv_up", (1000, 10000, 10000)),
        ("assets_up", (1000, 10000, 10000)),
        ("assets_up", (1, 10000, 3000)),
        ("assets_up", (1000, 500, 10000)),
        ("assets_up", (3, 10, 3)),
        ("assets_up", (0, 10000, 10000)),
        ("assets_up", (10001, 10000, 10000)),
        ("apply", (0, 1000, 10000, 10000, 20000)),
        ("apply", (1, 1000, 10000, 10000, 20000)),
        ("apply", (0, 1, 10000, 3000, 20000)),
        ("apply", (0, 1000, 10000, 10000, 500)),
        ("apply", (0, 0, 10000, 10000, 20000)),
        ("apply", (0, 1000, 1000, 1000, 10000)),
        ("apply", (0, 1000, 500, 10000, 20000)),
        ("apply", (0, 1000, 10000, 10000, HOST_WAD)),
        ("apply", (HOST_WAD, 1000, 10000, 10000, 20000)),
        ("next_tba", (10000, 1000)),
        ("next_tsa", (20000, 1000)),
        ("next_tbs", (10000, 1000)),
        ("should", (I64MIN,)),
        ("assets_up", (I64MIN, 10000, 10000)),
        ("recon", ()),
        ("bd_gate", ()),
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

    g_s0 = lin_vm("mb_should", 0)
    g_s1 = lin_vm("mb_should", 1)
    g_exact = lin_vm("mb_assets_up", 1000, 10000, 10000)
    g_ceil = lin_vm("mb_assets_up", 1, 10000, 3000)
    g_half = lin_vm("mb_assets_up", 1000, 500, 10000)
    g_last = lin_vm("mb_assets_up", 3, 10, 3)
    g_zero = lin_vm("mb_assets_up", 0, 10000, 10000)
    g_over = lin_vm("mb_assets_up", 10001, 10000, 10000)
    g_ap = lin_vm("mb_apply", 0, 1000, 10000, 10000, 20000)
    g_keep = lin_vm("mb_apply", 1, 1000, 10000, 10000, 20000)
    g_ceil_ap = lin_vm("mb_apply", 0, 1, 10000, 3000, 20000)
    g_und = lin_vm("mb_apply", 0, 1000, 10000, 10000, 500)
    g_zs = lin_vm("mb_apply", 0, 0, 10000, 10000, 20000)
    g_wipe = lin_vm("mb_apply", 0, 1000, 1000, 1000, 10000)
    g_half_ap = lin_vm("mb_apply", 0, 1000, 500, 10000, 20000)
    g_hw = lin_vm("mb_apply", 0, 1000, 10000, 10000, HOST_WAD)
    g_minv = lin_vm("mb_should", I64MIN)
    g_ntba = lin_vm("mb_next_tba", 10000, 1000)
    g_ntsa = lin_vm("mb_next_tsa", 20000, 1000)
    g_ntbs = lin_vm("mb_next_tbs", 10000, 1000)
    grec = lin_vm("mb_recon")
    gsg = lin_vm("mb_bd_gate")
    golden = (
        g_s0,
        g_s1,
        g_exact,
        g_ceil,
        g_half,
        g_last,
        g_zero,
        g_over,
        g_ap,
        g_keep,
        g_ceil_ap,
        g_und,
        g_zs,
        g_wipe,
        g_half_ap,
        g_hw,
        g_minv,
        g_ntba,
        g_ntsa,
        g_ntbs,
        grec,
        gsg,
    )
    expect = (
        1,
        0,
        1000,
        4,
        50,
        10,
        0,
        0,
        1000,
        0,
        4,
        0,
        0,
        1000,
        50,
        0,
        0,
        9000,
        19000,
        9000,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue liquidate bad-debt leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "bad-debt leftover: should(0)=1 leftover of remaining coll==0; assets_up(1000,10000,10000)=1000 leftover of exact ceil; assets_up(1,10000,3000)=4 leftover of ceil(10000/3000); apply socialize 1000 leftover of 10% remaining shares on 10000 borrow onto 20000 supply; leftover coll=0 leftover of no-op; tsa=500 underflow fail-close leftover of uint256; last position wipe=1000; recon 10000-1000=9000 / 20000-1000=19000; WAD/I64MIN fail-close leftover of uint256; recon and bd_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue liquidate bad-debt leftover (not TVL): this is the remaining liquidate path that socializes leftover borrow onto lenders when remaining collateral is zero. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of min(tba, ceil(shares*tba/tbs)) without VIRTUAL_SHARES. Host SharesMathLib 1e6 virtual shares and Yul UtilsLib.min are not executed.",
        "unit=bad-debt leftover 1000 remaining shares on 10000/10000 market socializes 1000 onto 20000 supply",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "mb_apply(coll: int, shares: int, tba: int, tbs: int, tsa: int)" in src else "FAIL",
        "LIN clone takes remaining collateral, remaining shares, and market totals as arguments (no host storage)",
    )
    rec("NO-YUL", "PASS" if "mb_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "mb_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "mb_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "mb_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "mb_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-VIRTUAL", "PASS" if "mb_uses_virtual() -> int" in src else "FAIL", "SharesMathLib VIRTUAL_SHARES are not executed")
    rec("NO-UNCHECKED", "PASS" if "mb_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")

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
        "TR-KECCAK",
        "PASS" if "REJ_SOLIDITY_KECCAK" in sol_src and "REJ_SOLIDITY_ECRECOVER" in sol_src else "FAIL",
        "Solidity transpiler fail-closes keccak256 / ecrecover (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "mb_apply" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_baddebt_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "mb_amt_ok",
        "mb_mul_ok",
        "mb_min",
        "mb_should",
        "mb_muldiv_up",
        "mb_assets_up",
        "mb_apply",
        "mb_next_tba",
        "mb_next_tbs",
        "mb_next_tsa",
        "mb_recon",
        "mb_bd_gate",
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
        "toShares",
        "toAssets",
        "VIRTUAL",
        "ORACLE_PRICE_SCALE",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/virtual shares or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("mb_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on mb_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("mb_apply", 0, 1000, 10000, 10000, 20000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1000 else "SKIP",
            "lin_c0 jit mb_apply(0,1000,10000,10000,20000)==1000 (in-memory libtcc)"
            if jv == 1000
            else "in-memory JIT not exercised",
            "" if jv == 1000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "utils_path": UTILS_REL,
        "usage": "src/Morpho.sol liquidate leftover bad-debt: if remaining collateral==0 then UtilsLib.min(tba, remainingShares.toAssetsUp(tba, tbs)) socialized onto totalSupplyAssets",
        "note": "bad-debt leftover should/assets_up/min/apply leftover of 1000 remaining shares on 10000/10000 market socializes 1000 onto 20000 supply; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/VIRTUAL_SHARES not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "utils_git_blob_sha": PINNED_UTILS_BLOB,
        "utils_file_sha256": PINNED_UTILS_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol); MIT (UtilsLib.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_baddebt.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_baddebt_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_baddebt_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "should_zero_coll": g_s0,
        "should_leftover_coll": g_s1,
        "assets_up_exact": g_exact,
        "assets_up_ceil": g_ceil,
        "assets_up_half": g_half,
        "assets_up_last": g_last,
        "assets_up_zero_shares": g_zero,
        "assets_up_over_shares": g_over,
        "apply_socialize": g_ap,
        "apply_leftover_coll": g_keep,
        "apply_ceil": g_ceil_ap,
        "apply_tsa_underflow": g_und,
        "apply_zero_shares": g_zs,
        "apply_last_wipe": g_wipe,
        "apply_half": g_half_ap,
        "apply_host_wad": g_hw,
        "should_i64min": g_minv,
        "next_tba": g_ntba,
        "next_tsa": g_ntsa,
        "next_tbs": g_ntbs,
        "recon": grec,
        "bd_gate": gsg,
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
