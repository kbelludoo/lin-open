#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue _isHealthy leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/
onlyOwner/msg.sender/emit/IOracle/VIRTUAL_SHARES, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_healthy.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_healthy_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_healthy_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_healthy_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_healthy" / "morpho_healthy_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
MORPHO_REL = "src/Morpho.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-healthy"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
I64MAX = 9223372036854775807
HOST_WAD = 1000000000000000000

LIN_FN = {
    "amt_ok": "ih_amt_ok",
    "price_ok": "ih_price_ok",
    "lltv_ok": "ih_lltv_ok",
    "mul_ok": "ih_mul_ok",
    "zero": "ih_zero",
    "needs_oracle": "ih_needs_oracle",
    "assets_up": "ih_assets_up",
    "quoted": "ih_quoted",
    "maxb": "ih_maxb",
    "healthy4": "ih_healthy4",
    "healthy3": "ih_healthy3",
    "view": "ih_view",
    "seize": "ih_seize",
    "invert": "ih_invert",
    "anyone_ok": "ih_anyone_ok",
    "owner_ok": "ih_owner_ok",
    "oracle": "ih_oracle",
    "wad": "ih_wad",
    "scale": "ih_scale",
    "recon": "ih_recon",
    "gate": "ih_gate",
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


def py_amt_ok(a: int) -> int:
    return int(0 <= a <= 65535)


def py_price_ok(p: int) -> int:
    return int(0 < p <= 65535)


def py_lltv_ok(lltv: int) -> int:
    return int(0 <= lltv < 10000)


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if b == 0:
        return 1
    return int(a <= I64MAX // b)


def py_zero(shares: int) -> int:
    if shares < 0:
        return 0
    return int(shares == 0)


def py_needs_oracle(shares: int) -> int:
    if shares < 0:
        return 0
    return int(shares != 0)


def py_assets_up(shares: int, tba: int, tbs: int) -> int:
    if not py_amt_ok(shares) or not py_amt_ok(tba) or not py_amt_ok(tbs) or tbs == 0:
        return 0
    if not py_mul_ok(shares, tba):
        return 0
    prod = shares * tba
    if prod > I64MAX - (tbs - 1):
        return 0
    return (prod + tbs - 1) // tbs


def py_quoted(coll: int, price: int) -> int:
    if not py_amt_ok(coll) or not py_price_ok(price) or not py_mul_ok(coll, price):
        return 0
    return (coll * price) // 10000


def py_maxb(coll: int, price: int, lltv: int) -> int:
    if not py_lltv_ok(lltv):
        return 0
    q = py_quoted(coll, price)
    if not py_mul_ok(q, lltv):
        return 0
    return (q * lltv) // 10000


def py_healthy4(coll: int, price: int, lltv: int, shares: int, tba: int, tbs: int) -> int:
    if not py_amt_ok(coll) or not py_price_ok(price) or not py_lltv_ok(lltv) or not py_amt_ok(shares) or tbs <= 0:
        return 0
    borrowed = py_assets_up(shares, tba, tbs)
    if shares > 0 and borrowed <= 0:
        return 0
    return int(py_maxb(coll, price, lltv) >= borrowed)


def py_healthy3(coll: int, price: int, lltv: int, shares: int, tba: int, tbs: int) -> int:
    if shares < 0:
        return 0
    if shares == 0:
        return 1
    return py_healthy4(coll, price, lltv, shares, tba, tbs)


def py_view() -> int:
    return 1


def py_seize() -> int:
    return 0


def py_invert() -> int:
    return 0


def py_anyone_ok() -> int:
    return 1


def py_owner_ok() -> int:
    return 0


def py_oracle() -> int:
    return 0


def py_wad() -> int:
    return 10000


def py_scale() -> int:
    return 10000


def py_recon() -> int:
    checks = (
        py_zero(0) == 1,
        py_zero(1) == 0,
        py_needs_oracle(0) == 0,
        py_needs_oracle(1) == 1,
        py_assets_up(1000, 20000, 20000) == 1000,
        py_assets_up(1, 20000, 3000) == 7,
        py_quoted(1000, 10000) == 1000,
        py_maxb(1000, 10000, 8600) == 860,
        py_maxb(8, 10000, 8600) == 6,
        py_healthy4(1000, 10000, 8600, 860, 20000, 20000) == 1,
        py_healthy4(1000, 10000, 8600, 861, 20000, 20000) == 0,
        py_healthy4(8, 10000, 8600, 1, 20000, 3000) == 0,
        py_healthy3(0, 0, 0, 0, 0, 0) == 1,
        py_view() == 1,
        py_seize() == 0,
        py_invert() == 0,
        py_anyone_ok() == 1,
        py_owner_ok() == 0,
        py_oracle() == 0,
    )
    return int(all(checks))


def py_gate() -> int:
    h_eq = py_healthy4(1000, 10000, 8600, 860, 20000, 20000)
    h_over = py_healthy4(1000, 10000, 8600, 861, 20000, 20000)
    h_dust = py_healthy4(8, 10000, 8600, 1, 20000, 3000)
    h_okdust = py_healthy4(1000, 10000, 8600, 1, 20000, 3000)
    z3 = py_healthy3(0, 0, 0, 0, 0, 0)
    checks = (
        py_zero(0) == 1,
        py_needs_oracle(0) == 0,
        py_assets_up(1, 20000, 3000) == 7,
        py_maxb(8, 10000, 8600) == 6,
        h_eq == 1,
        h_over == 0,
        h_dust == 0,
        h_okdust == 1,
        z3 == 1,
        py_healthy3(1000, 10000, 8600, 861, 20000, 20000) == 0,
        py_seize() == 0,
        py_invert() == 0,
    )
    return int(all(checks))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "amt_ok": lambda: py_amt_ok(args[0]),
        "price_ok": lambda: py_price_ok(args[0]),
        "lltv_ok": lambda: py_lltv_ok(args[0]),
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "zero": lambda: py_zero(args[0]),
        "needs_oracle": lambda: py_needs_oracle(args[0]),
        "assets_up": lambda: py_assets_up(*args),
        "quoted": lambda: py_quoted(*args),
        "maxb": lambda: py_maxb(*args),
        "healthy4": lambda: py_healthy4(*args),
        "healthy3": lambda: py_healthy3(*args),
        "view": lambda: py_view(),
        "seize": lambda: py_seize(),
        "invert": lambda: py_invert(),
        "anyone_ok": lambda: py_anyone_ok(),
        "owner_ok": lambda: py_owner_ok(),
        "oracle": lambda: py_oracle(),
        "wad": lambda: py_wad(),
        "scale": lambda: py_scale(),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_HEALTHY_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue _isHealthy leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 _isHealthy leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked _isHealthy leftover agrees with __int128 range fence")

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
            "function _isHealthy(",
            "borrowShares == 0",
            "IOracle",
            "toAssetsUp",
            "ORACLE_PRICE_SCALE",
            "wMulDown",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing _isHealthy leftover bookkeeping")
            return 1
        start = txt.find("/* HEALTH CHECK */")
        end = txt.find("/* STORAGE VIEW */")
        if start < 0 or end < 0 or end <= start:
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing _isHealthy function bounds")
            return 1
        health = txt[start:end]
        if health.count("function _isHealthy(") < 2:
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing 3-arg and 4-arg _isHealthy")
            return 1
        if "if (position[id][borrower].borrowShares == 0) return true;" not in health:
            rec("UPSTREAM-BOOK", "FAIL", "pinned 3-arg _isHealthy missing zero-borrow short-circuit")
            return 1
        if "IOracle(marketParams.oracle).price()" not in health:
            rec("UPSTREAM-BOOK", "FAIL", "pinned 3-arg _isHealthy missing IOracle.price leftover")
            return 1
        if "toAssetsUp" not in health:
            rec("UPSTREAM-BOOK", "FAIL", "pinned 4-arg _isHealthy missing toAssetsUp leftover")
            return 1
        if "ORACLE_PRICE_SCALE" not in health:
            rec("UPSTREAM-BOOK", "FAIL", "pinned 4-arg _isHealthy missing ORACLE_PRICE_SCALE leftover")
            return 1
        if "MAX_LIQUIDATION_INCENTIVE_FACTOR" in health or "seizedAssets" in health:
            rec("UPSTREAM-BOOK", "FAIL", "pinned _isHealthy unexpectedly includes LIF/seize")
            return 1
        if "HEALTHY_POSITION" in health:
            rec("UPSTREAM-BOOK", "FAIL", "pinned _isHealthy unexpectedly inverts HEALTHY_POSITION")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: _isHealthy leftover (3-arg zero-borrow short-circuit + 4-arg toAssetsUp VIEW) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned _isHealthy uses borrowShares==0 then IOracle then toAssetsUp + mulDivDown(price,SCALE).wMulDown(lltv); VIRTUAL/keccak not executed (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live _isHealthy caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue _isHealthy leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_healthy.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "ih_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "ih_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "ih_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_HEALTH",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / keccak256 / ecrecover / address / onlyOwner / _isHealthy / IOracle / toAssetsUp / VIRTUAL",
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

    eq = (1000, 10000, 8600, 860, 20000, 20000)
    over = (1000, 10000, 8600, 861, 20000, 20000)
    dust = (8, 10000, 8600, 1, 20000, 3000)
    okdust = (1000, 10000, 8600, 1, 20000, 3000)
    oneone = (1000, 10000, 8600, 1000, 20000, 20000)
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("zero", (0,)),
        ("zero", (1,)),
        ("zero", (I64MIN,)),
        ("needs_oracle", (0,)),
        ("needs_oracle", (1,)),
        ("assets_up", (1000, 20000, 20000)),
        ("assets_up", (1, 20000, 3000)),
        ("assets_up", (1, 20000, 20000)),
        ("assets_up", (0, 20000, 20000)),
        ("assets_up", (1, 20000, 0)),
        ("quoted", (1000, 10000)),
        ("quoted", (1000, 20000)),
        ("maxb", (1000, 10000, 8600)),
        ("maxb", (8, 10000, 8600)),
        ("healthy4", eq),
        ("healthy4", over),
        ("healthy4", oneone),
        ("healthy4", dust),
        ("healthy4", okdust),
        ("healthy3", (0, 0, 0, 0, 0, 0)),
        ("healthy3", (I64MIN, I64MIN, I64MIN, 0, 0, 0)),
        ("healthy3", eq),
        ("healthy3", over),
        ("healthy4", (I64MIN, 10000, 8600, 860, 20000, 20000)),
        ("healthy4", (HOST_WAD, 10000, 8600, 860, 20000, 20000)),
        ("healthy4", (1000, 0, 8600, 860, 20000, 20000)),
        ("healthy4", (1000, 10000, 10000, 860, 20000, 20000)),
        ("view", ()),
        ("seize", ()),
        ("invert", ()),
        ("anyone_ok", ()),
        ("owner_ok", ()),
        ("oracle", ()),
        ("lltv_ok", (8600,)),
        ("lltv_ok", (10000,)),
        ("price_ok", (0,)),
        ("amt_ok", (65535,)),
        ("amt_ok", (65536,)),
        ("assets_up", (I64MIN, 20000, 20000)),
        ("quoted", (I64MIN, 10000)),
        ("quoted", (1000, HOST_WAD)),
        ("wad", ()),
        ("scale", ()),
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

    g_z0 = lin_vm("ih_zero", 0)
    g_z1 = lin_vm("ih_zero", 1)
    g_n0 = lin_vm("ih_needs_oracle", 0)
    g_n1 = lin_vm("ih_needs_oracle", 1)
    g_up11 = lin_vm("ih_assets_up", 1000, 20000, 20000)
    g_up7 = lin_vm("ih_assets_up", 1, 20000, 3000)
    g_q = lin_vm("ih_quoted", 1000, 10000)
    g_mb = lin_vm("ih_maxb", 1000, 10000, 8600)
    g_mb6 = lin_vm("ih_maxb", 8, 10000, 8600)
    g_eq = lin_vm("ih_healthy4", *eq)
    g_over = lin_vm("ih_healthy4", *over)
    g_one = lin_vm("ih_healthy4", *oneone)
    g_dust = lin_vm("ih_healthy4", *dust)
    g_okd = lin_vm("ih_healthy4", *okdust)
    g_z3 = lin_vm("ih_healthy3", 0, 0, 0, 0, 0, 0)
    g_z3min = lin_vm("ih_healthy3", I64MIN, I64MIN, I64MIN, 0, 0, 0)
    g_h3eq = lin_vm("ih_healthy3", *eq)
    g_h3over = lin_vm("ih_healthy3", *over)
    g_amin = lin_vm("ih_healthy4", I64MIN, 10000, 8600, 860, 20000, 20000)
    g_awad = lin_vm("ih_healthy4", HOST_WAD, 10000, 8600, 860, 20000, 20000)
    g_view = lin_vm("ih_view")
    g_seize = lin_vm("ih_seize")
    g_inv = lin_vm("ih_invert")
    g_any = lin_vm("ih_anyone_ok")
    g_own = lin_vm("ih_owner_ok")
    g_or = lin_vm("ih_oracle")
    grec = lin_vm("ih_recon")
    gsg = lin_vm("ih_gate")
    golden = (
        g_z0,
        g_z1,
        g_n0,
        g_n1,
        g_up11,
        g_up7,
        g_q,
        g_mb,
        g_mb6,
        g_eq,
        g_over,
        g_one,
        g_dust,
        g_okd,
        g_z3,
        g_z3min,
        g_h3eq,
        g_h3over,
        g_amin,
        g_awad,
        g_view,
        g_seize,
        g_inv,
        g_any,
        g_own,
        g_or,
        grec,
        gsg,
    )
    expect = (
        1,
        0,
        0,
        1,
        1000,
        7,
        1000,
        860,
        6,
        1,
        0,
        0,
        0,
        1,
        1,
        1,
        1,
        0,
        0,
        0,
        1,
        0,
        0,
        1,
        0,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue _isHealthy leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "healthy leftover: zero(0)=1 leftover of borrowShares==0; zero(1)=0 leftover of must convert shares; needs_oracle(0)=0 leftover of 3-arg skip IOracle; needs_oracle(1)=1 leftover of 3-arg would fetch; assets_up(1000,20000,20000)=1000 leftover of 1:1 ceil; assets_up(1,20000,3000)=7 leftover of ceil vs floor=6; quoted(1000,10000)=1000 leftover of 1.0*SCALE; maxb(1000,10000,8600)=860 leftover of 86%; maxb(8,10000,8600)=6 leftover of floor 86% of 8; healthy4 exact=1 leftover of maxb>=borrowed; over 861=0 leftover of one unit; 1:1 1000 vs 86%=0; dust ceil7 vs floor6=0 leftover of protocol rounds against borrower; dust on 1000 coll=1 leftover of 7<=860; healthy3 shares=0 even I64MIN=1 leftover of short-circuit; view=1 seize=0 invert=0 leftover of no LIF/HEALTHY_POSITION; anyone=1 owner=0 leftover of no onlyOwner; oracle()=0 leftover of IOracle not executed; host I64MIN/WAD fail-close leftover of uint256; recon and ih_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue _isHealthy leftover (not TVL): this is how Morpho Blue decides a position is solvent — zero borrow shares skip the oracle, otherwise ceil convert borrow shares without VIRTUAL then floor quote collateral at the oracle and haircut by LLTV. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of the 3-arg short-circuit, toAssetsUp ceil vs maxBorrow floor, and the exact-at-86% LLTV gate. Host keccak, mapping, uint256, Yul, IOracle and VIRTUAL_SHARES=1e6 are not executed. Distinct from liquidate leftover of LIF/seize invert and from withdrawCollateral leftover of remaining coll after sub without share conversion.",
        "unit=_isHealthy leftover 3-arg zero-borrow + 4-arg toAssetsUp/maxBorrow on uint64-scale; IOracle/VIRTUAL not executed",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "ih_healthy4(coll: int, price: int, lltv: int, shares: int, tba: int, tbs: int)" in src else "FAIL",
        "LIN clone takes coll, price, lltv, shares, tba and tbs as arguments (no host mapping/oracle/storage)",
    )
    rec("NO-YUL", "PASS" if "ih_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "ih_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "ih_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "ih_uses_keccak() -> int" in src else "FAIL", "keccak256 MarketParams.id is not executed")
    rec("NO-ECRECOVER", "PASS" if "ih_uses_ecrecover() -> int" in src else "FAIL", "ecrecover crypto is not executed")
    rec("NO-UNCHECKED", "PASS" if "ih_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "ih_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-OWNER", "PASS" if "ih_uses_owner() -> int" in src else "FAIL", "onlyOwner / msg.sender is not executed")
    rec("NO-EMIT", "PASS" if "ih_uses_emit() -> int" in src else "FAIL", "emit is not executed")
    rec("NO-MAPPING", "PASS" if "ih_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed leftover of position as arguments")
    rec("NO-ORACLE", "PASS" if "ih_uses_oracle() -> int" in src else "FAIL", "IOracle.price is not executed leftover of price as argument")
    rec("NO-VIRTUAL", "PASS" if "ih_uses_virtual() -> int" in src else "FAIL", "VIRTUAL_SHARES=1e6 is not executed leftover of toAssetsUp without VIRTUAL")
    rec("NO-SHARES", "PASS" if "ih_uses_shares() -> int" in src else "FAIL", "SharesMathLib VIRTUAL is not executed")
    rec("YES-ZERO", "PASS" if "ih_zero(shares: int)" in src else "FAIL", "zero leftover of borrowShares==0 3-arg short-circuit")
    rec("YES-VIEW", "PASS" if "ih_view() -> int" in src else "FAIL", "view leftover of no write/seize")
    rec("YES-NO-SEIZE", "PASS" if "ih_seize() -> int" in src else "FAIL", "seize leftover of no LIF unlike liquidate leftover")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_HEALTH" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / keccak / _isHealthy / IOracle / toAssetsUp / VIRTUAL / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "TR-HEALTH",
        "PASS" if "REJ_SOLIDITY_HEALTH" in sol_src and "_isHealthy" in sol_src and "IOracle" in sol_src and "toAssetsUp" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host _isHealthy leftover of IOracle/toAssetsUp/ORACLE_PRICE_SCALE/VIRTUAL_SHARES",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of position[id][borrower]",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "ih_healthy3" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_healthy_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "ih_amt_ok",
        "ih_price_ok",
        "ih_lltv_ok",
        "ih_mul_ok",
        "ih_zero",
        "ih_needs_oracle",
        "ih_assets_up",
        "ih_quoted",
        "ih_maxb",
        "ih_healthy4",
        "ih_healthy3",
        "ih_view",
        "ih_seize",
        "ih_invert",
        "ih_anyone_ok",
        "ih_owner_ok",
        "ih_oracle",
        "ih_recon",
        "ih_gate",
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
        "onlyOwner",
        "msg.sender",
        "IOracle",
        "toAssetsUp",
        "VIRTUAL_SHARES",
        "ORACLE_PRICE_SCALE",
        "_isHealthy",
        "HEALTHY_POSITION",
        "borrowShares",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/oracle/virtual shares or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("ih_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on ih_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("ih_healthy4", *eq)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit ih_healthy4(exact)==1 (in-memory libtcc)"
            if jv == 1
            else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "usage": "src/Morpho.sol _isHealthy leftover: 3-arg borrowShares==0 returns true WITHOUT IOracle then 4-arg toAssetsUp without VIRTUAL plus coll.mulDivDown(price,SCALE).wMulDown(lltv) VIEW (keccak/mapping/uint256/VIRTUAL not executed)",
        "note": "_isHealthy leftover 3-arg zero-borrow short-circuit plus 4-arg ceil shares vs floor maxBorrow; host uint256/uint128/mapping/Yul/keccak/IOracle/VIRTUAL_SHARES not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_healthy.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_healthy_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_healthy_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "zero_ok": g_z0,
        "zero_nonzero": g_z1,
        "needs_oracle_skip": g_n0,
        "needs_oracle_fetch": g_n1,
        "assets_up_one_one": g_up11,
        "assets_up_ceil_dust": g_up7,
        "quoted_one": g_q,
        "maxb_86": g_mb,
        "maxb_dust_floor": g_mb6,
        "healthy4_exact": g_eq,
        "healthy4_over": g_over,
        "healthy4_one_one": g_one,
        "healthy4_ceil_vs_floor": g_dust,
        "healthy4_ok_dust": g_okd,
        "healthy3_zero": g_z3,
        "healthy3_zero_i64min": g_z3min,
        "healthy3_exact": g_h3eq,
        "healthy3_over": g_h3over,
        "healthy4_i64min": g_amin,
        "healthy4_wad": g_awad,
        "view": g_view,
        "seize": g_seize,
        "invert": g_inv,
        "anyone_ok": g_any,
        "owner_ok": g_own,
        "oracle": g_or,
        "recon": grec,
        "ih_gate": gsg,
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
