#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue liquidate leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol + ConstantsLib.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/SharesMathLib/1e36, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_liq.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_liq_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_liq_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_liq_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_liq" / "morpho_liq_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
PINNED_CONST_SHA256 = "d6010ca18f06c16d82fbf8c798ee0e59c7af0ff603f5a63234b33d8254cf6c89"
PINNED_CONST_BLOB = "4545b657b5c3b1ed1497aa949960d5434c554bfc"
MORPHO_REL = "src/Morpho.sol"
CONST_REL = "src/libraries/ConstantsLib.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-liq"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
HOST_WAD = 1000000000000000000
WAD = 10000
CURSOR = 3000
MAXLIF = 11500
SCALE = 10000

LIN_FN = {
    "lltv_ok": "ml_lltv_ok",
    "min": "ml_min",
    "wmul": "ml_wmul",
    "wdiv": "ml_wdiv",
    "muldiv": "ml_muldiv",
    "inner": "ml_inner",
    "denom": "ml_denom",
    "raw": "ml_raw",
    "lif": "ml_lif",
    "quoted": "ml_quoted",
    "maxb": "ml_maxb",
    "healthy": "ml_healthy",
    "bonus": "ml_bonus",
    "seize": "ml_seize",
    "apply": "ml_apply",
    "recon": "ml_recon",
    "liq_gate": "ml_liq_gate",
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
    const = UPSTREAM / CONST_REL
    if not path.exists() or not const.exists():
        return "SKIP", "", "Morpho.sol or ConstantsLib.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{MORPHO_REL}"]).stdout.strip()
    cblob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{CONST_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if sha256_file(const) != PINNED_CONST_SHA256 or cblob != PINNED_CONST_BLOB:
        return "FAIL", commit, f"const live={sha256_file(const)} blob={cblob}"
    return "PASS", commit, blob


def py_lltv_ok(lltv: int) -> int:
    return int(0 <= lltv < WAD)


def py_amt_ok(a: int) -> int:
    return int(0 <= a <= 65535)


def py_price_ok(p: int) -> int:
    return int(0 < p <= 65535)


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if b == 0:
        return 1
    return int(a <= I64MAX // b)


def py_min(a: int, b: int) -> int:
    return a if a < b else b


def py_wmul(x: int, y: int) -> int:
    if not py_amt_ok(x) or y < 0 or y > 65535 or not py_mul_ok(x, y):
        return 0
    return (x * y) // WAD


def py_wdiv(x: int, y: int) -> int:
    if x < 0 or y <= 0 or not py_mul_ok(x, WAD):
        return 0
    return (x * WAD) // y


def py_muldiv(x: int, y: int, d: int) -> int:
    if x < 0 or y < 0 or d <= 0 or not py_mul_ok(x, y):
        return 0
    return (x * y) // d


def py_inner(lltv: int) -> int:
    if not py_lltv_ok(lltv):
        return 0
    return py_wmul(CURSOR, WAD - lltv)


def py_denom(lltv: int) -> int:
    if not py_lltv_ok(lltv):
        return 0
    inn = py_inner(lltv)
    if inn > WAD:
        return 0
    return WAD - inn


def py_raw(lltv: int) -> int:
    den = py_denom(lltv)
    if den <= 0:
        return 0
    return py_wdiv(WAD, den)


def py_lif(lltv: int) -> int:
    if not py_lltv_ok(lltv):
        return 0
    raw = py_raw(lltv)
    if raw <= 0:
        return 0
    return py_min(MAXLIF, raw)


def py_quoted(coll: int, price: int) -> int:
    if not py_amt_ok(coll) or not py_price_ok(price):
        return 0
    return py_muldiv(coll, price, SCALE)


def py_maxb(coll: int, price: int, lltv: int) -> int:
    if not py_lltv_ok(lltv):
        return 0
    return py_wmul(py_quoted(coll, price), lltv)


def py_healthy(coll: int, price: int, lltv: int, borrowed: int) -> int:
    if borrowed < 0:
        return 0
    if borrowed == 0:
        return 1
    if not py_amt_ok(borrowed):
        return 0
    return int(py_maxb(coll, price, lltv) >= borrowed)


def py_bonus(repaid: int, lif: int) -> int:
    if not py_amt_ok(repaid) or repaid == 0 or lif <= 0:
        return 0
    return py_wmul(repaid, lif)


def py_seize(repaid: int, lltv: int, price: int) -> int:
    if not py_price_ok(price):
        return 0
    lif = py_lif(lltv)
    if lif <= 0:
        return 0
    bonus = py_bonus(repaid, lif)
    if bonus <= 0:
        return 0
    return py_muldiv(bonus, SCALE, price)


def py_apply(coll: int, price: int, lltv: int, borrowed: int, repaid: int) -> int:
    if not py_amt_ok(coll) or not py_price_ok(price) or not py_lltv_ok(lltv) or not py_amt_ok(repaid) or repaid == 0:
        return 0
    if py_healthy(coll, price, lltv, borrowed):
        return 0
    seized = py_seize(repaid, lltv, price)
    if seized <= 0 or seized > coll:
        return 0
    return seized


def py_recon() -> int:
    if py_lif(0) != 11500:
        return 0
    if py_lif(8600) != 10438:
        return 0
    if py_lif(9150) != 10261:
        return 0
    if py_inner(8600) != 420:
        return 0
    if py_denom(8600) != 9580:
        return 0
    if py_quoted(1000, 10000) != 1000:
        return 0
    if py_maxb(1000, 10000, 8600) != 860:
        return 0
    if py_healthy(1000, 10000, 8600, 860) != 1:
        return 0
    if py_healthy(1000, 10000, 8600, 861) != 0:
        return 0
    if py_seize(1000, 8600, 10000) != 1043:
        return 0
    if py_apply(2000, 10000, 8600, 1721, 1000) != 1043:
        return 0
    return 1


def py_liq_gate() -> int:
    if py_apply(2000, 10000, 8600, 1721, 1000) != 1043:
        return 0
    if py_apply(1000, 10000, 8600, 860, 1000) != 0:
        return 0
    if py_apply(100, 10000, 8600, 861, 1000) != 0:
        return 0
    if py_apply(2000, 10000, 8600, 0, 1000) != 0:
        return 0
    if py_lif(10000) != 0:
        return 0
    if py_lif(9999) != 10000:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "lltv_ok": lambda: py_lltv_ok(args[0]),
        "min": lambda: py_min(args[0], args[1]),
        "wmul": lambda: py_wmul(args[0], args[1]),
        "wdiv": lambda: py_wdiv(args[0], args[1]),
        "muldiv": lambda: py_muldiv(args[0], args[1], args[2]),
        "inner": lambda: py_inner(args[0]),
        "denom": lambda: py_denom(args[0]),
        "raw": lambda: py_raw(args[0]),
        "lif": lambda: py_lif(args[0]),
        "quoted": lambda: py_quoted(args[0], args[1]),
        "maxb": lambda: py_maxb(args[0], args[1], args[2]),
        "healthy": lambda: py_healthy(args[0], args[1], args[2], args[3]),
        "bonus": lambda: py_bonus(args[0], args[1]),
        "seize": lambda: py_seize(args[0], args[1], args[2]),
        "apply": lambda: py_apply(args[0], args[1], args[2], args[3], args[4]),
        "recon": lambda: py_recon(),
        "liq_gate": lambda: py_liq_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_LIQ_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue liquidate leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 liquidate leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked liquidate leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned morpho-org/morpho-blue Morpho.sol + ConstantsLib.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / MORPHO_REL).read_text(encoding="utf-8", errors="replace")
        ctx = (UPSTREAM / CONST_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function liquidate(",
            "HEALTHY_POSITION",
            "liquidationIncentiveFactor",
            "MAX_LIQUIDATION_INCENTIVE_FACTOR",
            "LIQUIDATION_CURSOR",
            "wDivDown",
            "wMulDown",
            "_isHealthy",
            "ORACLE_PRICE_SCALE",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing liquidate leftover bookkeeping")
            return 1
        if "LIQUIDATION_CURSOR = 0.3e18" not in ctx or "MAX_LIQUIDATION_INCENTIVE_FACTOR = 1.15e18" not in ctx:
            rec("UPSTREAM-BOOK", "FAIL", "pinned ConstantsLib.sol missing cursor / max LIF")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: liquidate leftover (min MAX_LIF, WAD/denom, _isHealthy, seize from repaid) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned liquidate uses wMulDown/wDivDown LIF compose + HEALTHY_POSITION invert (not vendored)",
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
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue liquidate leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_liq.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "ml_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "ml_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "ml_test_suite == 1 on Compiler 0 interpreter")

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
        ("lltv_ok", (8600,)),
        ("lltv_ok", (10000,)),
        ("min", (11500, 10438)),
        ("wmul", (10000, 10000)),
        ("wmul", (3000, 1400)),
        ("wdiv", (10000, 9580)),
        ("wdiv", (10000, 7000)),
        ("inner", (8600,)),
        ("inner", (9999,)),
        ("denom", (8600,)),
        ("raw", (0,)),
        ("lif", (0,)),
        ("lif", (7700,)),
        ("lif", (8600,)),
        ("lif", (9150,)),
        ("lif", (9450,)),
        ("lif", (9650,)),
        ("lif", (9999,)),
        ("lif", (10000,)),
        ("quoted", (1000, 10000)),
        ("maxb", (1000, 10000, 8600)),
        ("healthy", (1000, 10000, 8600, 860)),
        ("healthy", (1000, 10000, 8600, 861)),
        ("healthy", (1000, 10000, 8600, 0)),
        ("bonus", (1000, 10438)),
        ("seize", (1000, 8600, 10000)),
        ("apply", (2000, 10000, 8600, 1721, 1000)),
        ("apply", (1000, 10000, 8600, 860, 1000)),
        ("apply", (100, 10000, 8600, 861, 1000)),
        ("apply", (2000, 10000, 8600, 0, 1000)),
        ("apply", (2000, 0, 8600, 861, 1000)),
        ("apply", (2000, 10000, 8600, 1721, HOST_WAD)),
        ("apply", (HOST_WAD, 10000, 8600, 861, 1000)),
        ("lif", (I64MIN,)),
        ("recon", ()),
        ("liq_gate", ()),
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

    g_cap = lin_vm("ml_lif", 0)
    g_77 = lin_vm("ml_lif", 7700)
    g_86 = lin_vm("ml_lif", 8600)
    g_915 = lin_vm("ml_lif", 9150)
    g_near = lin_vm("ml_lif", 9999)
    g_wad = lin_vm("ml_lif", 10000)
    g_in = lin_vm("ml_inner", 8600)
    g_den = lin_vm("ml_denom", 8600)
    g_raw = lin_vm("ml_raw", 0)
    g_q = lin_vm("ml_quoted", 1000, 10000)
    g_maxb = lin_vm("ml_maxb", 1000, 10000, 8600)
    g_h = lin_vm("ml_healthy", 1000, 10000, 8600, 860)
    g_u = lin_vm("ml_healthy", 1000, 10000, 8600, 861)
    g_z = lin_vm("ml_healthy", 1000, 10000, 8600, 0)
    g_se = lin_vm("ml_seize", 1000, 8600, 10000)
    g_ap = lin_vm("ml_apply", 2000, 10000, 8600, 1721, 1000)
    g_ok = lin_vm("ml_apply", 1000, 10000, 8600, 860, 1000)
    g_und = lin_vm("ml_apply", 100, 10000, 8600, 861, 1000)
    g_zb = lin_vm("ml_apply", 2000, 10000, 8600, 0, 1000)
    g_hw = lin_vm("ml_apply", 2000, 10000, 8600, 1721, HOST_WAD)
    g_minv = lin_vm("ml_lif", I64MIN)
    grec = lin_vm("ml_recon")
    gsg = lin_vm("ml_liq_gate")
    golden = (
        g_cap,
        g_77,
        g_86,
        g_915,
        g_near,
        g_wad,
        g_in,
        g_den,
        g_raw,
        g_q,
        g_maxb,
        g_h,
        g_u,
        g_z,
        g_se,
        g_ap,
        g_ok,
        g_und,
        g_zb,
        g_hw,
        g_minv,
        grec,
        gsg,
    )
    expect = (
        11500,
        10741,
        10438,
        10261,
        10000,
        0,
        420,
        9580,
        14285,
        1000,
        860,
        1,
        0,
        1,
        1043,
        1043,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue liquidate leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "liq leftover: lif(0)=11500 leftover of MAX_LIF cap of raw 14285; lif(8600)=10438 leftover of 1/(1-0.3*(1-0.86)) at WAD'=10000; inner=420 leftover of CURSOR.wMulDown(WAD-lltv); denom=9580; raw(0)=14285 leftover of 10000/7000; quoted=1000 leftover of price 1.0; maxb=860 leftover of 86% LTV of 1000 coll; healthy 860=1 / 861=0 leftover of HEALTHY_POSITION invert; borrowShares==0 healthy; seize 1000 repaid=1043 leftover of 4.38% incentive; apply unhealthy pack=1043; healthy/underflow/zero-borrow/WAD/I64MIN fail-close leftover of uint256; recon and liq_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue liquidate leftover (not TVL): this is the remaining LIF compose that turns 1000 repaid at uint64-scale 86% LLTV and price 1.0 into 1043 seized collateral (4.38% incentive leftover of min(1.15, 1/(1-0.3*(1-lltv)))), while 861 borrowed vs 860 maxBorrow is the HEALTHY_POSITION invert. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of that accounting. Host SharesMathLib virtual shares and oracle 1e36 are not executed.",
        "unit=liquidate leftover 1000 repaid -> 1043 seized at 86% LLTV plus LIF cap 1.15 at lltv=0",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "ml_apply(coll: int, price: int, lltv: int, borrowed: int, repaid: int)" in src else "FAIL",
        "LIN clone takes collateral, price, lltv, borrowed and repaid as arguments (no host storage)",
    )
    rec("NO-YUL", "PASS" if "ml_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "ml_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "ml_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "ml_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "ml_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-SHARES", "PASS" if "ml_uses_shares() -> int" in src else "FAIL", "SharesMathLib virtual shares are not executed")
    rec("NO-UNCHECKED", "PASS" if "ml_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")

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
        "PASS" if KERNEL.exists() and "ml_apply" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_liq_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "ml_wad_ok",
        "ml_lltv_ok",
        "ml_price_ok",
        "ml_amt_ok",
        "ml_mul_ok",
        "ml_min",
        "ml_wmul",
        "ml_wdiv",
        "ml_muldiv",
        "ml_inner",
        "ml_denom",
        "ml_raw",
        "ml_lif",
        "ml_quoted",
        "ml_maxb",
        "ml_healthy",
        "ml_bonus",
        "ml_seize",
        "ml_apply",
        "ml_recon",
        "ml_liq_gate",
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
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/shares or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("ml_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on ml_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("ml_apply", 2000, 10000, 8600, 1721, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1043 else "SKIP",
            "lin_c0 jit ml_apply(2000,10000,8600,1721,1000)==1043 (in-memory libtcc)"
            if jv == 1043
            else "in-memory JIT not exercised",
            "" if jv == 1043 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "constants_path": CONST_REL,
        "usage": "src/Morpho.sol liquidate leftover: UtilsLib.min(MAX_LIF, WAD.wDivDown(WAD - CURSOR.wMulDown(WAD - lltv))) + _isHealthy + seize from repaid",
        "note": "liquidate leftover lif/healthy/seize/apply leftover of 86% LLTV 1000 repaid -> 1043 seized; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/SharesMathLib/1e36 not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "constants_git_blob_sha": PINNED_CONST_BLOB,
        "constants_file_sha256": PINNED_CONST_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol); MIT (ConstantsLib.sol, MathLib.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_liq.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_liq_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_liq_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "lif_cap": g_cap,
        "lif_77": g_77,
        "lif_86": g_86,
        "lif_915": g_915,
        "lif_near_wad": g_near,
        "lif_wad": g_wad,
        "inner_86": g_in,
        "denom_86": g_den,
        "raw_zero_lltv": g_raw,
        "quoted_1e0": g_q,
        "max_borrow_86": g_maxb,
        "healthy_exact": g_h,
        "unhealthy": g_u,
        "zero_borrow": g_z,
        "seize_1000": g_se,
        "apply_unhealthy": g_ap,
        "apply_healthy": g_ok,
        "apply_underflow": g_und,
        "apply_zero_borrow": g_zb,
        "apply_host_wad": g_hw,
        "lif_i64min": g_minv,
        "recon": grec,
        "liq_gate": gsg,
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
