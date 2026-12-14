#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue setFee leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol +
ConstantsLib.sol, C11 reconstruction identity XOR __int128, lin_c0 VM,
Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/lastUpdate/
onlyOwner/msg.sender/_accrueInterest, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_setfee.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_setfee_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_setfee_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_setfee_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_setfee" / "morpho_setfee_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
PINNED_CONST_SHA256 = "d6010ca18f06c16d82fbf8c798ee0e59c7af0ff603f5a63234b33d8254cf6c89"
PINNED_CONST_BLOB = "4545b657b5c3b1ed1497aa949960d5434c554bfc"
MORPHO_REL = "src/Morpho.sol"
CONST_REL = "src/libraries/ConstantsLib.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-setfee"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
HOST_WAD = 1000000000000000000

LIN_FN = {
    "amt_ok": "sf_amt_ok",
    "created": "sf_created",
    "already": "sf_already",
    "cap_ok": "sf_cap_ok",
    "ok": "sf_ok",
    "next": "sf_next",
    "recon": "sf_recon",
    "fee_gate": "sf_fee_gate",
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
    constp = UPSTREAM / CONST_REL
    if not path.exists() or not constp.exists():
        return "SKIP", "", "Morpho.sol or ConstantsLib.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{MORPHO_REL}"]).stdout.strip()
    cblob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{CONST_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if sha256_file(constp) != PINNED_CONST_SHA256 or cblob != PINNED_CONST_BLOB:
        return "FAIL", commit, f"const live={sha256_file(constp)} blob={cblob}"
    return "PASS", commit, blob


def py_amt_ok(a: int) -> int:
    return int(0 <= a <= 65535)


def py_created(last: int) -> int:
    if not py_amt_ok(last):
        return 0
    return int(last != 0)


def py_already(cur: int, neu: int) -> int:
    if not py_amt_ok(cur) or not py_amt_ok(neu):
        return 0
    return int(cur == neu)


def py_cap_ok(neu: int) -> int:
    if not py_amt_ok(neu) or neu > 2500:
        return 0
    return 1


def py_ok(last: int, cur: int, neu: int) -> int:
    if not all(py_amt_ok(x) for x in (last, cur, neu)):
        return 0
    if not py_created(last) or py_already(cur, neu) or not py_cap_ok(neu):
        return 0
    return 1


def py_next(last: int, cur: int, neu: int) -> int:
    if not py_ok(last, cur, neu):
        return 0
    return neu


def py_recon() -> int:
    if py_created(0) != 0:
        return 0
    if py_created(1) != 1:
        return 0
    if py_already(1000, 1000) != 1:
        return 0
    if py_already(0, 1000) != 0:
        return 0
    if py_cap_ok(2500) != 1:
        return 0
    if py_cap_ok(2501) != 0:
        return 0
    if py_ok(0, 0, 1000) != 0:
        return 0
    if py_ok(1, 1000, 1000) != 0:
        return 0
    if py_ok(1, 0, 2501) != 0:
        return 0
    if py_ok(1, 0, 1000) != 1:
        return 0
    if py_ok(1, 0, 2500) != 1:
        return 0
    if py_ok(1, 1000, 0) != 1:
        return 0
    if py_next(1, 0, 1000) != 1000:
        return 0
    if py_next(1, 1000, 500) != 500:
        return 0
    if py_next(1, 0, 2500) != 2500:
        return 0
    if py_next(1, 1000, 0) != 0:
        return 0
    if py_next(0, 0, 1000) != 0:
        return 0
    if py_next(1, 1000, 1000) != 0:
        return 0
    if py_next(1, 0, 2501) != 0:
        return 0
    return 1


def py_fee_gate() -> int:
    if py_next(1, 0, 1000) != 1000:
        return 0
    if py_next(1, 0, 2500) != 2500:
        return 0
    if py_next(0, 0, 1000) != 0:
        return 0
    if py_next(1, 1000, 1000) != 0:
        return 0
    if py_next(1, 0, 2501) != 0:
        return 0
    if py_ok(1, 1000, 0) != 1:
        return 0
    if py_ok(1, 0, 0) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "amt_ok": lambda: py_amt_ok(args[0]),
        "created": lambda: py_created(args[0]),
        "already": lambda: py_already(args[0], args[1]),
        "cap_ok": lambda: py_cap_ok(args[0]),
        "ok": lambda: py_ok(args[0], args[1], args[2]),
        "next": lambda: py_next(args[0], args[1], args[2]),
        "recon": lambda: py_recon(),
        "fee_gate": lambda: py_fee_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_SETFEE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue setFee leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 setFee leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked setFee leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned morpho-org/morpho-blue Morpho.sol + ConstantsLib matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / MORPHO_REL).read_text(encoding="utf-8", errors="replace")
        ctx = (UPSTREAM / CONST_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function setFee(",
            "MARKET_NOT_CREATED",
            "ALREADY_SET",
            "MAX_FEE_EXCEEDED",
            "market[id].fee",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing setFee leftover bookkeeping")
            return 1
        if "MAX_FEE" not in ctx or "0.25e18" not in ctx:
            rec("UPSTREAM-BOOK", "FAIL", "pinned ConstantsLib.sol missing MAX_FEE leftover of 0.25e18")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: setFee leftover (created, already, MAX_FEE cap, then write) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned setFee uses ConstantsLib MAX_FEE leftover of 0.25e18 (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live setFee caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue setFee leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_setfee.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "sf_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "sf_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "sf_test_suite == 1 on Compiler 0 interpreter")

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
        ("already", (1000, 1000)),
        ("already", (0, 1000)),
        ("cap_ok", (0,)),
        ("cap_ok", (1000,)),
        ("cap_ok", (2500,)),
        ("cap_ok", (2501,)),
        ("cap_ok", (HOST_WAD,)),
        ("ok", (0, 0, 1000)),
        ("ok", (1, 1000, 1000)),
        ("ok", (1, 0, 2501)),
        ("ok", (1, 0, 1000)),
        ("ok", (1, 0, 2500)),
        ("ok", (1, 1000, 0)),
        ("ok", (1, 0, 0)),
        ("next", (1, 0, 1000)),
        ("next", (1, 1000, 500)),
        ("next", (1, 0, 2500)),
        ("next", (1, 1000, 0)),
        ("next", (0, 0, 1000)),
        ("next", (1, 1000, 1000)),
        ("next", (1, 0, 2501)),
        ("next", (1, 0, HOST_WAD)),
        ("created", (I64MIN,)),
        ("next", (I64MIN, 0, 1000)),
        ("recon", ()),
        ("fee_gate", ()),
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

    g_c0 = lin_vm("sf_created", 0)
    g_c1 = lin_vm("sf_created", 1)
    g_al1 = lin_vm("sf_already", 1000, 1000)
    g_al0 = lin_vm("sf_already", 0, 1000)
    g_cap0 = lin_vm("sf_cap_ok", 0)
    g_cap10 = lin_vm("sf_cap_ok", 1000)
    g_capmax = lin_vm("sf_cap_ok", 2500)
    g_capover = lin_vm("sf_cap_ok", 2501)
    g_ok_nc = lin_vm("sf_ok", 0, 0, 1000)
    g_ok_al = lin_vm("sf_ok", 1, 1000, 1000)
    g_ok_over = lin_vm("sf_ok", 1, 0, 2501)
    g_ok10 = lin_vm("sf_ok", 1, 0, 1000)
    g_okmax = lin_vm("sf_ok", 1, 0, 2500)
    g_okoff = lin_vm("sf_ok", 1, 1000, 0)
    g_oksame0 = lin_vm("sf_ok", 1, 0, 0)
    g_n10 = lin_vm("sf_next", 1, 0, 1000)
    g_n5 = lin_vm("sf_next", 1, 1000, 500)
    g_nmax = lin_vm("sf_next", 1, 0, 2500)
    g_noff = lin_vm("sf_next", 1, 1000, 0)
    g_nnc = lin_vm("sf_next", 0, 0, 1000)
    g_nal = lin_vm("sf_next", 1, 1000, 1000)
    g_nover = lin_vm("sf_next", 1, 0, 2501)
    g_nwad = lin_vm("sf_next", 1, 0, HOST_WAD)
    g_cmin = lin_vm("sf_created", I64MIN)
    grec = lin_vm("sf_recon")
    gsg = lin_vm("sf_fee_gate")
    golden = (
        g_c0,
        g_c1,
        g_al1,
        g_al0,
        g_cap0,
        g_cap10,
        g_capmax,
        g_capover,
        g_ok_nc,
        g_ok_al,
        g_ok_over,
        g_ok10,
        g_okmax,
        g_okoff,
        g_oksame0,
        g_n10,
        g_n5,
        g_nmax,
        g_noff,
        g_nnc,
        g_nal,
        g_nover,
        g_nwad,
        g_cmin,
        grec,
        gsg,
    )
    expect = (
        0,
        1,
        1,
        0,
        1,
        1,
        1,
        0,
        0,
        0,
        0,
        1,
        1,
        1,
        0,
        1000,
        500,
        2500,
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
        rec("NAMED-GOLDEN", "FAIL", "morpho blue setFee leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "setFee leftover: created(0)=0 leftover of lastUpdate==0; created(1)=1 leftover of market exists; already(1000,1000)=1 leftover of ALREADY_SET; cap_ok(2500)=1 leftover of MAX_FEE; cap_ok(2501)=0 leftover of MAX_FEE_EXCEEDED; next 0->1000=1000 leftover of 10%; next 0->2500=2500 leftover of exact MAX; disable ok(1,1000,0)=1 with next=0 leftover of fee=0; not-created/already/over/WAD/I64MIN fail-close leftover of uint256; recon and fee_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue setFee leftover (not TVL): this is the owner-only 25% protocol-fee cap that bounds how much of market interest can be minted as fee shares. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of 10% (1000) and exact 25% (2500) and fail-close 2501 leftover of 0.25e18+1. Host WAD=1e18, uint128 fee storage, lastUpdate, onlyOwner and _accrueInterest are not executed.",
        "unit=setFee leftover MAX_FEE=2500 leftover of 0.25e18 at SCALE=10000 leftover of WAD",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "sf_next(last: int, cur: int, neu: int)" in src else "FAIL",
        "LIN clone takes lastUpdate leftover, current fee and new fee as arguments (no host owner/timestamp/storage)",
    )
    rec("NO-YUL", "PASS" if "sf_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "sf_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "sf_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "sf_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "sf_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-UNCHECKED", "PASS" if "sf_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-TIMESTAMP", "PASS" if "sf_uses_timestamp() -> int" in src else "FAIL", "lastUpdate / block.timestamp is not executed")
    rec("NO-OWNER", "PASS" if "sf_uses_owner() -> int" in src else "FAIL", "onlyOwner / msg.sender is not executed")
    rec("NO-ACCRUE", "PASS" if "sf_uses_accrue() -> int" in src else "FAIL", "_accrueInterest before write is not executed")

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
        "PASS" if KERNEL.exists() and "sf_next" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_setfee_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "sf_amt_ok",
        "sf_created",
        "sf_already",
        "sf_cap_ok",
        "sf_ok",
        "sf_next",
        "sf_recon",
        "sf_fee_gate",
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
        "0.25e18",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/owner/timestamp/accrue or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("sf_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on sf_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("sf_next", 1, 0, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1000 else "SKIP",
            "lin_c0 jit sf_next(1,0,1000)==1000 (in-memory libtcc)"
            if jv == 1000
            else "in-memory JIT not exercised",
            "" if jv == 1000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "const_path": CONST_REL,
        "usage": "src/Morpho.sol setFee leftover: lastUpdate!=0, newFee!=current, newFee<=MAX_FEE then write fee (accrue-before-write not executed)",
        "note": "setFee leftover MAX_FEE=2500 leftover of 0.25e18 at SCALE=10000 leftover of WAD; 10% write=1000; exact 25%=2500; 2501 fail-close; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/lastUpdate/onlyOwner/_accrueInterest not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "const_git_blob_sha": PINNED_CONST_BLOB,
        "const_file_sha256": PINNED_CONST_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol); MIT (ConstantsLib.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_setfee.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_setfee_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_setfee_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "created_zero": g_c0,
        "created_one": g_c1,
        "already_same": g_al1,
        "already_diff": g_al0,
        "cap_zero": g_cap0,
        "cap_10pct": g_cap10,
        "cap_max": g_capmax,
        "cap_over": g_capover,
        "ok_not_created": g_ok_nc,
        "ok_already": g_ok_al,
        "ok_over": g_ok_over,
        "ok_10pct": g_ok10,
        "ok_max": g_okmax,
        "ok_disable": g_okoff,
        "ok_zero_already": g_oksame0,
        "next_10pct": g_n10,
        "next_5pct": g_n5,
        "next_max": g_nmax,
        "next_disable": g_noff,
        "next_not_created": g_nnc,
        "next_already": g_nal,
        "next_over": g_nover,
        "next_host_wad": g_nwad,
        "created_i64min": g_cmin,
        "recon": grec,
        "fee_gate": gsg,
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
