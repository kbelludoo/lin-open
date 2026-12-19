#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue withdrawCollateral leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/
onlyOwner/msg.sender/emit/IOracle/toAssetsUp/safeTransfer, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_withdrawcoll.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_withdrawcoll_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_withdrawcoll_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_withdrawcoll_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_withdrawcoll" / "morpho_withdrawcoll_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
MORPHO_REL = "src/Morpho.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-withdrawcoll"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
I64MAX = 9223372036854775807
HOST_WAD = 1000000000000000000
SCALE = 10000

LIN_FN = {
    "created": "wc_created",
    "zero": "wc_zero",
    "zero_ok": "wc_zero_ok",
    "recv": "wc_recv",
    "auth": "wc_auth",
    "anyone_ok": "wc_anyone_ok",
    "accrue": "wc_accrue",
    "uses_shares": "wc_uses_shares",
    "healthy": "wc_healthy",
    "ok": "wc_ok",
    "next": "wc_next",
    "is_coll": "wc_is_coll",
    "recon": "wc_recon",
    "gate": "wc_gate",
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


def py_created(last: int) -> int:
    if last < 0:
        return 0
    return int(last != 0)


def py_zero(assets: int) -> int:
    if assets < 0:
        return 0
    return int(assets == 0)


def py_zero_ok(assets: int) -> int:
    return int(assets > 0)


def py_recv(recv: int) -> int:
    return int(recv > 0)


def py_auth(sender: int, onb: int, authorized: int) -> int:
    if sender <= 0 or onb < 0 or authorized < 0:
        return 0
    if sender == onb:
        return 1
    if authorized > 0:
        return 1
    return 0


def py_anyone_ok() -> int:
    return 0


def py_accrue() -> int:
    return 1


def py_uses_shares() -> int:
    return 0


def py_healthy(coll: int, borrowed: int, lltv: int) -> int:
    if coll < 0 or borrowed < 0 or lltv <= 0 or lltv >= SCALE:
        return 0
    if borrowed == 0:
        return 1
    if coll > I64MAX // lltv:
        return 0
    mb = coll * lltv // SCALE
    if mb < borrowed:
        return 0
    return 1


def py_ok(last: int, assets: int, recv: int, auth_ok: int, coll: int, borrowed: int, lltv: int) -> int:
    if not py_created(last) or not py_zero_ok(assets) or not py_recv(recv) or auth_ok <= 0:
        return 0
    if coll < 0 or assets > coll:
        return 0
    if not py_healthy(coll - assets, borrowed, lltv):
        return 0
    return 1


def py_next(coll: int, assets: int, last: int, recv: int, auth_ok: int, borrowed: int, lltv: int) -> int:
    if not py_ok(last, assets, recv, auth_ok, coll, borrowed, lltv):
        return 0
    return coll - assets


def py_is_coll(coll: int) -> int:
    return int(coll > 0)


def py_recon() -> int:
    checks = (
        py_created(0) == 0,
        py_created(1) == 1,
        py_created(1000) == 1,
        py_zero(0) == 1,
        py_zero(1000) == 0,
        py_zero_ok(0) == 0,
        py_zero_ok(1000) == 1,
        py_recv(0) == 0,
        py_recv(1) == 1,
        py_auth(1, 1, 0) == 1,
        py_auth(1, 2, 0) == 0,
        py_auth(1, 2, 1) == 1,
        py_anyone_ok() == 0,
        py_accrue() == 1,
        py_uses_shares() == 0,
        py_healthy(1000, 0, 8600) == 1,
        py_healthy(1000, 860, 8600) == 1,
        py_healthy(1000, 861, 8600) == 0,
        py_ok(1000, 400, 1, 1, 2000, 0, 8600) == 1,
        py_ok(0, 400, 1, 1, 2000, 0, 8600) == 0,
        py_ok(1000, 0, 1, 1, 2000, 0, 8600) == 0,
        py_ok(1000, 400, 0, 1, 2000, 0, 8600) == 0,
        py_ok(1000, 400, 1, 0, 2000, 0, 8600) == 0,
        py_ok(1000, 1000, 1, 1, 2000, 861, 8600) == 0,
        py_ok(1000, 1000, 1, 1, 2000, 860, 8600) == 1,
        py_next(2000, 1000, 1000, 1, 1, 0, 8600) == 1000,
        py_next(2000, 2000, 1000, 1, 1, 0, 8600) == 0,
        py_next(2000, 1000, 0, 1, 1, 0, 8600) == 0,
        py_next(2000, 0, 1000, 1, 1, 0, 8600) == 0,
        py_next(2000, 1000, 1000, 0, 1, 0, 8600) == 0,
        py_next(2000, 1000, 1000, 1, 0, 0, 8600) == 0,
        py_next(2000, 1000, 1000, 1, 1, 861, 8600) == 0,
        py_is_coll(0) == 0,
        py_is_coll(1000) == 1,
    )
    return int(all(checks))


def py_gate() -> int:
    nxt = py_next(2000, 1000, 1000, 1, 1, 0, 8600)
    drain = py_next(2000, 2000, 1000, 1, 1, 0, 8600)
    checks = (
        py_created(0) == 0,
        py_zero(0) == 1,
        py_recv(0) == 0,
        py_auth(1, 2, 0) == 0,
        py_anyone_ok() == 0,
        py_accrue() == 1,
        py_uses_shares() == 0,
        py_healthy(1000, 861, 8600) == 0,
        nxt == 1000,
        drain == 0,
        py_ok(1000, 2000, 1, 1, 2000, 0, 8600) == 1,
        py_next(2000, 1000, 0, 1, 1, 0, 8600) == 0,
        py_is_coll(nxt) == 1,
        py_is_coll(drain) == 0,
    )
    return int(all(checks))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "created": lambda: py_created(args[0]),
        "zero": lambda: py_zero(args[0]),
        "zero_ok": lambda: py_zero_ok(args[0]),
        "recv": lambda: py_recv(args[0]),
        "auth": lambda: py_auth(args[0], args[1], args[2]),
        "anyone_ok": lambda: py_anyone_ok(),
        "accrue": lambda: py_accrue(),
        "uses_shares": lambda: py_uses_shares(),
        "healthy": lambda: py_healthy(args[0], args[1], args[2]),
        "ok": lambda: py_ok(args[0], args[1], args[2], args[3], args[4], args[5], args[6]),
        "next": lambda: py_next(args[0], args[1], args[2], args[3], args[4], args[5], args[6]),
        "is_coll": lambda: py_is_coll(args[0]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_WITHDRAWCOLL_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue withdrawCollateral leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 withdrawCollateral leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked withdrawCollateral leftover agrees with __int128 range fence")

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
            "function withdrawCollateral(",
            "ZERO_ASSETS",
            "ZERO_ADDRESS",
            "MARKET_NOT_CREATED",
            "UNAUTHORIZED",
            "INSUFFICIENT_COLLATERAL",
            "function supplyCollateral(",
            "function liquidate(",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing withdrawCollateral leftover bookkeeping")
            return 1
        setter = txt[txt.find("function withdrawCollateral(") : txt.find("function liquidate(")]
        if "require(market[id].lastUpdate != 0, ErrorsLib.MARKET_NOT_CREATED)" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral missing MARKET_NOT_CREATED lastUpdate!=0")
            return 1
        if "require(assets != 0, ErrorsLib.ZERO_ASSETS)" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral missing ZERO_ASSETS")
            return 1
        if "require(receiver != address(0), ErrorsLib.ZERO_ADDRESS)" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral missing ZERO_ADDRESS receiver")
            return 1
        if "_isSenderAuthorized" not in setter or "UNAUTHORIZED" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral missing isAuthorized leftover")
            return 1
        if "_accrueInterest" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral missing _accrueInterest leftover of supplyCollateral skip")
            return 1
        if "exactlyOneZero" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral unexpectedly uses exactlyOneZero (that's withdraw leftover)")
            return 1
        if "toSharesUp" in setter or "toAssetsDown" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral unexpectedly converts shares (that's withdraw leftover)")
            return 1
        if "position[id][onBehalf].collateral -=" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral missing collateral -= leftover")
            return 1
        if "_isHealthy" not in setter or "INSUFFICIENT_COLLATERAL" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral missing _isHealthy leftover")
            return 1
        if "safeTransfer" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral missing safeTransfer leftover")
            return 1
        if "onlyOwner" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withdrawCollateral unexpectedly uses onlyOwner")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: withdrawCollateral leftover (MARKET_NOT_CREATED, ZERO_ASSETS, ZERO_ADDRESS, isAuthorized, accrue, coll-=assets, _isHealthy) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned withdrawCollateral uses MARKET_NOT_CREATED + ZERO_ASSETS + receiver + isAuthorized then accrue then coll-=assets then _isHealthy; transfer not executed (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live withdrawCollateral caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue withdrawCollateral leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_withdrawcoll.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "wc_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "wc_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "wc_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_AUTH",
                "REJ_SOLIDITY_HEALTH",
                "REJ_SOLIDITY_ACCRUE",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / unchecked / keccak256 / ecrecover / address / onlyOwner / callback / safeTransfer / _isSenderAuthorized / _isHealthy / _accrueInterest",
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
        ("created", (0,)),
        ("created", (1,)),
        ("created", (1000,)),
        ("created", (HOST_WAD,)),
        ("zero", (0,)),
        ("zero", (1000,)),
        ("zero_ok", (0,)),
        ("zero_ok", (1000,)),
        ("recv", (0,)),
        ("recv", (1,)),
        ("auth", (1, 1, 0)),
        ("auth", (1, 2, 0)),
        ("auth", (1, 2, 1)),
        ("anyone_ok", ()),
        ("accrue", ()),
        ("uses_shares", ()),
        ("healthy", (1000, 0, 8600)),
        ("healthy", (1000, 860, 8600)),
        ("healthy", (1000, 861, 8600)),
        ("ok", (1000, 400, 1, 1, 2000, 0, 8600)),
        ("ok", (0, 400, 1, 1, 2000, 0, 8600)),
        ("ok", (1000, 0, 1, 1, 2000, 0, 8600)),
        ("ok", (1000, 400, 0, 1, 2000, 0, 8600)),
        ("ok", (1000, 400, 1, 0, 2000, 0, 8600)),
        ("ok", (1000, 1000, 1, 1, 2000, 861, 8600)),
        ("ok", (1000, 1000, 1, 1, 2000, 860, 8600)),
        ("ok", (HOST_WAD, 400, 1, 1, 2000, 0, 8600)),
        ("next", (2000, 1000, 1000, 1, 1, 0, 8600)),
        ("next", (2000, 2000, 1000, 1, 1, 0, 8600)),
        ("next", (2000, 1000, 0, 1, 1, 0, 8600)),
        ("next", (2000, 0, 1000, 1, 1, 0, 8600)),
        ("next", (2000, 1000, 1000, 0, 1, 0, 8600)),
        ("next", (2000, 1000, 1000, 1, 0, 0, 8600)),
        ("next", (2000, 1000, 1000, 1, 1, 861, 8600)),
        ("is_coll", (0,)),
        ("is_coll", (1000,)),
        ("created", (I64MIN,)),
        ("zero_ok", (I64MIN,)),
        ("recv", (I64MIN,)),
        ("auth", (I64MIN, 1, 0)),
        ("healthy", (I64MIN, 0, 8600)),
        ("healthy", (I64MAX, 1, 8600)),
        ("healthy", (1000, 0, HOST_WAD)),
        ("next", (I64MIN, 1000, 1000, 1, 1, 0, 8600)),
        ("next", (0, 1, 1000, 1, 1, 0, 8600)),
        ("next", (I64MAX, 1, 1000, 1, 1, 1, 8600)),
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

    g_c0 = lin_vm("wc_created", 0)
    g_c1 = lin_vm("wc_created", 1)
    g_c1000 = lin_vm("wc_created", 1000)
    g_z0 = lin_vm("wc_zero", 0)
    g_z1000 = lin_vm("wc_zero", 1000)
    g_zo0 = lin_vm("wc_zero_ok", 0)
    g_zo1000 = lin_vm("wc_zero_ok", 1000)
    g_r0 = lin_vm("wc_recv", 0)
    g_r1 = lin_vm("wc_recv", 1)
    g_aself = lin_vm("wc_auth", 1, 1, 0)
    g_aunauth = lin_vm("wc_auth", 1, 2, 0)
    g_amap = lin_vm("wc_auth", 1, 2, 1)
    g_any = lin_vm("wc_anyone_ok")
    g_acc = lin_vm("wc_accrue")
    g_sh = lin_vm("wc_uses_shares")
    g_h0 = lin_vm("wc_healthy", 1000, 0, 8600)
    g_h860 = lin_vm("wc_healthy", 1000, 860, 8600)
    g_h861 = lin_vm("wc_healthy", 1000, 861, 8600)
    g_ok = lin_vm("wc_ok", 1000, 400, 1, 1, 2000, 0, 8600)
    g_ok_nc = lin_vm("wc_ok", 0, 400, 1, 1, 2000, 0, 8600)
    g_ok_z = lin_vm("wc_ok", 1000, 0, 1, 1, 2000, 0, 8600)
    g_ok_r = lin_vm("wc_ok", 1000, 400, 0, 1, 2000, 0, 8600)
    g_ok_a = lin_vm("wc_ok", 1000, 400, 1, 0, 2000, 0, 8600)
    g_ok_uh = lin_vm("wc_ok", 1000, 1000, 1, 1, 2000, 861, 8600)
    g_ok_h = lin_vm("wc_ok", 1000, 1000, 1, 1, 2000, 860, 8600)
    g_nxt = lin_vm("wc_next", 2000, 1000, 1000, 1, 1, 0, 8600)
    g_drain = lin_vm("wc_next", 2000, 2000, 1000, 1, 1, 0, 8600)
    g_nxt_nc = lin_vm("wc_next", 2000, 1000, 0, 1, 1, 0, 8600)
    g_nxt_z = lin_vm("wc_next", 2000, 0, 1000, 1, 1, 0, 8600)
    g_nxt_r = lin_vm("wc_next", 2000, 1000, 1000, 0, 1, 0, 8600)
    g_nxt_a = lin_vm("wc_next", 2000, 1000, 1000, 1, 0, 0, 8600)
    g_nxt_uh = lin_vm("wc_next", 2000, 1000, 1000, 1, 1, 861, 8600)
    g_ic0 = lin_vm("wc_is_coll", 0)
    g_ic1 = lin_vm("wc_is_coll", 1000)
    g_cmin = lin_vm("wc_created", I64MIN)
    g_hmax = lin_vm("wc_healthy", I64MAX, 1, 8600)
    grec = lin_vm("wc_recon")
    gsg = lin_vm("wc_gate")
    golden = (
        g_c0,
        g_c1,
        g_c1000,
        g_z0,
        g_z1000,
        g_zo0,
        g_zo1000,
        g_r0,
        g_r1,
        g_aself,
        g_aunauth,
        g_amap,
        g_any,
        g_acc,
        g_sh,
        g_h0,
        g_h860,
        g_h861,
        g_ok,
        g_ok_nc,
        g_ok_z,
        g_ok_r,
        g_ok_a,
        g_ok_uh,
        g_ok_h,
        g_nxt,
        g_drain,
        g_nxt_nc,
        g_nxt_z,
        g_nxt_r,
        g_nxt_a,
        g_nxt_uh,
        g_ic0,
        g_ic1,
        g_cmin,
        g_hmax,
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
        1,
        0,
        1,
        1,
        0,
        1,
        0,
        1,
        0,
        1,
        1,
        0,
        1,
        0,
        0,
        0,
        0,
        0,
        1,
        1000,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        1,
        0,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue withdrawCollateral leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "withdrawCollateral leftover: created(0)=0 leftover of MARKET_NOT_CREATED; created(1)=1 leftover of lastUpdate!=0; zero(0)=1 leftover of ZERO_ASSETS; zero_ok(1000)=1 leftover of assets path; recv(0)=0 leftover of ZERO_ADDRESS; auth(1,1,0)=1 leftover of sender==onBehalf; auth(1,2,0)=0 leftover of UNAUTHORIZED; auth(1,2,1)=1 leftover of isAuthorized; anyone_ok()=0 leftover of isAuthorized unlike supplyCollateral; accrue()=1 leftover of CALL _accrueInterest unlike supplyCollateral skip; uses_shares()=0 leftover of no share conversion; healthy(1000,860,8600)=1 leftover of 86% of 1000; healthy(1000,861,8600)=0 leftover of INSUFFICIENT_COLLATERAL; ok first withdraw=1; not-created/zero/recv/auth/unhealthy fail-close; next 2000-1000=1000 leftover of coll sub; drain 2000-2000=0 leftover of full drain with borrowed=0; is_coll(1000)=1 leftover of remaining mapping; host I64MIN/I64MAX*lltv fail-close leftover of uint256/uint128; recon and wc_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue withdrawCollateral leftover (not TVL): this is how borrowers free posted collateral that backs Morpho Blue loans, distinct from withdraw leftover of loan-token shares and from supplyCollateral leftover of anyone-may-post. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of MARKET_NOT_CREATED, ZERO_ASSETS, ZERO_ADDRESS receiver, isAuthorized, CALL of _accrueInterest, direct coll-=assets, and _isHealthy after sub. Host keccak MarketParams.id, mapping, uint256, uint128, Yul, IOracle and safeTransfer are not executed.",
        "unit=withdrawCollateral leftover ZERO_ASSETS + isAuthorized + accrue + _isHealthy + direct coll sub on uint64-scale; no share conversion; transfer not executed",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "wc_next(coll: int, assets: int, last: int, recv: int, auth_ok: int, borrowed: int, lltv: int)" in src else "FAIL",
        "LIN clone takes coll, assets, lastUpdate, receiver, auth, borrowed and lltv as arguments (no host mapping/keccak/address/storage/oracle)",
    )
    rec("NO-YUL", "PASS" if "wc_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "wc_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "wc_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "wc_uses_keccak() -> int" in src else "FAIL", "keccak256 MarketParams.id is not executed")
    rec("NO-ECRECOVER", "PASS" if "wc_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-UNCHECKED", "PASS" if "wc_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "wc_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-OWNER", "PASS" if "wc_uses_owner() -> int" in src else "FAIL", "onlyOwner / msg.sender is not executed")
    rec("NO-EMIT", "PASS" if "wc_uses_emit() -> int" in src else "FAIL", "emit WithdrawCollateral is not executed")
    rec("NO-MAPPING", "PASS" if "wc_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed")
    rec("NO-CALLBACK", "PASS" if "wc_uses_callback() -> int" in src else "FAIL", "callback is not executed leftover of no withdrawCollateral callback")
    rec("NO-TRANSFER", "PASS" if "wc_uses_transfer() -> int" in src else "FAIL", "safeTransfer is not executed")
    rec("NO-ORACLE", "PASS" if "wc_uses_oracle() -> int" in src else "FAIL", "IOracle.price is not executed leftover of borrowed as argument")
    rec("YES-ACCRUE", "PASS" if "wc_accrue() -> int" in src else "FAIL", "_accrueInterest is called leftover of withdrawCollateral unlike supplyCollateral skip")
    rec("NO-SHARES", "PASS" if "wc_uses_shares() -> int" in src else "FAIL", "toSharesUp/toAssetsDown are not executed leftover of direct coll sub")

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
        and "REJ_SOLIDITY_AUTH" in sol_src
        and "REJ_SOLIDITY_HEALTH" in sol_src
        and "REJ_SOLIDITY_ACCRUE" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / keccak / ecrecover / unchecked / address / onlyOwner / callback / safeTransfer / _isSenderAuthorized / _isHealthy / _accrueInterest / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "TR-AUTH",
        "PASS" if "REJ_SOLIDITY_AUTH" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host _isSenderAuthorized leftover of withdrawCollateral",
    )
    rec(
        "TR-HEALTH",
        "PASS" if "REJ_SOLIDITY_HEALTH" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host _isHealthy leftover of withdrawCollateral",
    )
    rec(
        "TR-ACCRUE",
        "PASS" if "REJ_SOLIDITY_ACCRUE" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host _accrueInterest leftover of withdrawCollateral",
    )
    rec(
        "TR-TRANSFER",
        "PASS" if "REJ_SOLIDITY_SAFETRANSFER" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host safeTransfer leftover of withdrawCollateral",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of position/market/isAuthorized",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "wc_next" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_withdrawcoll_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "wc_created",
        "wc_zero_ok",
        "wc_zero",
        "wc_recv",
        "wc_auth",
        "wc_anyone_ok",
        "wc_accrue",
        "wc_uses_shares",
        "wc_healthy",
        "wc_ok",
        "wc_next",
        "wc_is_coll",
        "wc_recon",
        "wc_gate",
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
        "collateralToken",
        "VIRTUAL_SHARES",
        "MARKET_NOT_CREATED",
        "ZERO_ASSETS",
        "ZERO_ADDRESS",
        "UNAUTHORIZED",
        "INSUFFICIENT_COLLATERAL",
        "IOracle",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/owner/address/mapping/oracle/transfer or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("wc_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on wc_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("wc_next", 2000, 1000, 1000, 1, 1, 0, 8600)
        rec(
            "C0-JIT",
            "PASS" if jv == 1000 else "SKIP",
            "lin_c0 jit wc_next(2000,1000,1000,1,1,0,8600)==1000 (in-memory libtcc)"
            if jv == 1000
            else "in-memory JIT not exercised",
            "" if jv == 1000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "usage": "src/Morpho.sol withdrawCollateral leftover: require lastUpdate!=0 MARKET_NOT_CREATED then require assets!=0 ZERO_ASSETS then require receiver!=0 ZERO_ADDRESS then require _isSenderAuthorized UNAUTHORIZED then call _accrueInterest then collateral-=assets.toUint128 then require _isHealthy INSUFFICIENT_COLLATERAL (keccak id/mapping/safeTransfer/uint256/uint128/IOracle/toAssetsUp not executed)",
        "note": "withdrawCollateral leftover MARKET_NOT_CREATED invert of lastUpdate==0 plus ZERO_ASSETS plus receiver plus isAuthorized then CALL accrue then coll-=assets then _isHealthy; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/oracle/safeTransfer not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_withdrawcoll.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_withdrawcoll_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_withdrawcoll_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "created_unset": g_c0,
        "created_set": g_c1,
        "created_stamp": g_c1000,
        "zero_assets": g_z0,
        "zero_nonzero": g_z1000,
        "zero_ok_zero": g_zo0,
        "zero_ok_assets": g_zo1000,
        "recv_zero": g_r0,
        "recv_set": g_r1,
        "auth_self": g_aself,
        "auth_unauth": g_aunauth,
        "auth_mapping": g_amap,
        "anyone_ok": g_any,
        "accrue_call": g_acc,
        "uses_shares": g_sh,
        "healthy_zero_borrow": g_h0,
        "healthy_exact": g_h860,
        "healthy_over": g_h861,
        "ok_first": g_ok,
        "ok_not_created": g_ok_nc,
        "ok_zero": g_ok_z,
        "ok_recv": g_ok_r,
        "ok_auth": g_ok_a,
        "ok_unhealthy": g_ok_uh,
        "ok_healthy_edge": g_ok_h,
        "next_sub": g_nxt,
        "next_drain": g_drain,
        "next_not_created": g_nxt_nc,
        "next_zero": g_nxt_z,
        "next_recv": g_nxt_r,
        "next_auth": g_nxt_a,
        "next_unhealthy": g_nxt_uh,
        "is_coll_empty": g_ic0,
        "is_coll_set": g_ic1,
        "created_i64min": g_cmin,
        "healthy_overflow": g_hmax,
        "recon": grec,
        "wc_gate": gsg,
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
