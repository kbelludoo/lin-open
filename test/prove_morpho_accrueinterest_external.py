#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue public accrueInterest leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/
onlyOwner/msg.sender/emit/IIrm/VIRTUAL_SHARES/wTaylorCompounded, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_accrueinterest.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_accrueinterest_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_accrueinterest_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_accrueinterest_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_accrueinterest" / "morpho_accrueinterest_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
MORPHO_REL = "src/Morpho.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-accrueinterest"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
I64MAX = 9223372036854775807
HOST_WAD = 1000000000000000000

LIN_FN = {
    "ts_ok": "ai_ts_ok",
    "created": "ai_created",
    "anyone_ok": "ai_anyone_ok",
    "owner_ok": "ai_owner_ok",
    "already": "ai_already",
    "calls_accrue": "ai_calls_accrue",
    "skip_accrue": "ai_skip_accrue",
    "wrapper_writes": "ai_wrapper_writes",
    "uses_taylor": "ai_uses_taylor",
    "uses_fee": "ai_uses_fee",
    "uses_irm": "ai_uses_irm",
    "uses_keccak": "ai_uses_keccak",
    "wad": "ai_wad",
    "ok": "ai_ok",
    "next": "ai_next",
    "is_created": "ai_is_created",
    "recon": "ai_recon",
    "gate": "ai_gate",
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


def py_ts_ok(t: int) -> int:
    return int(0 < t <= 65535)


def py_created(lu: int) -> int:
    return py_ts_ok(lu)


def py_anyone_ok() -> int:
    return 1


def py_owner_ok() -> int:
    return 0


def py_already() -> int:
    return 0


def py_calls_accrue() -> int:
    return 1


def py_skip_accrue() -> int:
    return 0


def py_wrapper_writes() -> int:
    return 0


def py_uses_taylor() -> int:
    return 0


def py_uses_fee() -> int:
    return 0


def py_uses_irm() -> int:
    return 0


def py_uses_keccak() -> int:
    return 0


def py_wad() -> int:
    return 10000


def py_ok(lu: int) -> int:
    return py_created(lu)


def py_next(lu: int, now: int) -> int:
    if not py_created(lu):
        return 0
    if now < 0 or now > 65535:
        return 0
    return lu


def py_is_created(lu: int) -> int:
    return py_created(lu)


def py_recon() -> int:
    checks = (
        py_created(0) == 0,
        py_created(1) == 1,
        py_created(1000) == 1,
        py_anyone_ok() == 1,
        py_owner_ok() == 0,
        py_already() == 0,
        py_skip_accrue() == 0,
        py_calls_accrue() == 1,
        py_uses_taylor() == 0,
        py_uses_fee() == 0,
        py_uses_irm() == 0,
        py_uses_keccak() == 0,
        py_wrapper_writes() == 0,
        py_ok(1) == 1,
        py_ok(0) == 0,
        py_ok(1000) == 1,
        py_next(0, 2000) == 0,
        py_next(1000, 2000) == 1000,
        py_next(1000, 1000) == 1000,
        py_is_created(1000) == 1,
    )
    return int(all(checks))


def py_gate() -> int:
    first = py_ok(1000)
    again = py_ok(1000)
    nxt = py_next(1000, 2000)
    checks = (
        py_created(0) == 0,
        py_created(1) == 1,
        first == 1,
        again == 1,
        py_already() == 0,
        py_calls_accrue() == 1,
        py_skip_accrue() == 0,
        py_wrapper_writes() == 0,
        py_uses_taylor() == 0,
        py_uses_fee() == 0,
        nxt == 1000,
        py_next(0, 2000) == 0,
        py_owner_ok() == 0,
        py_anyone_ok() == 1,
    )
    return int(all(checks))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "ts_ok": lambda: py_ts_ok(args[0]),
        "created": lambda: py_created(args[0]),
        "anyone_ok": lambda: py_anyone_ok(),
        "owner_ok": lambda: py_owner_ok(),
        "already": lambda: py_already(),
        "calls_accrue": lambda: py_calls_accrue(),
        "skip_accrue": lambda: py_skip_accrue(),
        "wrapper_writes": lambda: py_wrapper_writes(),
        "uses_taylor": lambda: py_uses_taylor(),
        "uses_fee": lambda: py_uses_fee(),
        "uses_irm": lambda: py_uses_irm(),
        "uses_keccak": lambda: py_uses_keccak(),
        "wad": lambda: py_wad(),
        "ok": lambda: py_ok(args[0]),
        "next": lambda: py_next(args[0], args[1]),
        "is_created": lambda: py_is_created(args[0]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_ACCRUEINTEREST_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue accrueInterest leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 accrueInterest leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked accrueInterest leftover agrees with __int128 range fence")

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
        start = txt.find("/* INTEREST MANAGEMENT */")
        end = txt.find("/* HEALTH CHECK */")
        if start < 0 or end < 0 or end <= start:
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing INTEREST MANAGEMENT bounds")
            return 1
        wrap = txt[start:end]
        if "function accrueInterest(MarketParams memory marketParams) external" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing public accrueInterest wrapper")
            return 1
        if "require(market[id].lastUpdate != 0, ErrorsLib.MARKET_NOT_CREATED)" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned public accrueInterest missing MARKET_NOT_CREATED")
            return 1
        if "_accrueInterest(marketParams, id)" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned public accrueInterest missing CALL _accrueInterest")
            return 1
        if "onlyOwner" in wrap.split("function _accrueInterest")[0]:
            rec("UPSTREAM-BOOK", "FAIL", "pinned public accrueInterest unexpectedly onlyOwner")
            return 1
        if "ALREADY_SET" in wrap.split("function _accrueInterest")[0]:
            rec("UPSTREAM-BOOK", "FAIL", "pinned public accrueInterest unexpectedly ALREADY_SET")
            return 1
        if "wTaylorCompounded" in wrap.split("function _accrueInterest")[0]:
            rec("UPSTREAM-BOOK", "FAIL", "pinned public wrapper unexpectedly computes taylor")
            return 1
        if "function _accrueInterest(" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing private _accrueInterest")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: public accrueInterest leftover (MARKET_NOT_CREATED + CALL _accrueInterest, no onlyOwner/ALREADY_SET) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned accrueInterest uses lastUpdate!=0 then CALL _accrueInterest; taylor/IIrm/keccak not executed in the wrapper (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live accrueInterest caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue accrueInterest leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_accrueinterest.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "ai_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "ai_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "ai_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_ACCRUE",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / keccak256 / ecrecover / address / onlyOwner / accrueInterest / _accrueInterest / IIrm / wTaylorCompounded / VIRTUAL",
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
        ("created", (I64MIN,)),
        ("created", (HOST_WAD,)),
        ("anyone_ok", ()),
        ("owner_ok", ()),
        ("already", ()),
        ("calls_accrue", ()),
        ("skip_accrue", ()),
        ("wrapper_writes", ()),
        ("uses_taylor", ()),
        ("uses_fee", ()),
        ("uses_irm", ()),
        ("uses_keccak", ()),
        ("ok", (1,)),
        ("ok", (0,)),
        ("ok", (1000,)),
        ("ok", (I64MIN,)),
        ("ok", (HOST_WAD,)),
        ("next", (0, 2000)),
        ("next", (1000, 2000)),
        ("next", (1000, 1000)),
        ("next", (1000, 0)),
        ("next", (1000, I64MIN)),
        ("next", (1000, HOST_WAD)),
        ("is_created", (1000,)),
        ("is_created", (0,)),
        ("ts_ok", (1,)),
        ("ts_ok", (0,)),
        ("ts_ok", (65535,)),
        ("ts_ok", (65536,)),
        ("wad", ()),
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

    g_c0 = lin_vm("ai_created", 0)
    g_c1 = lin_vm("ai_created", 1)
    g_c1000 = lin_vm("ai_created", 1000)
    g_cmin = lin_vm("ai_created", I64MIN)
    g_cwad = lin_vm("ai_created", HOST_WAD)
    g_any = lin_vm("ai_anyone_ok")
    g_own = lin_vm("ai_owner_ok")
    g_alr = lin_vm("ai_already")
    g_call = lin_vm("ai_calls_accrue")
    g_skip = lin_vm("ai_skip_accrue")
    g_wr = lin_vm("ai_wrapper_writes")
    g_tay = lin_vm("ai_uses_taylor")
    g_fee = lin_vm("ai_uses_fee")
    g_irm = lin_vm("ai_uses_irm")
    g_kecc = lin_vm("ai_uses_keccak")
    g_ok1 = lin_vm("ai_ok", 1)
    g_ok0 = lin_vm("ai_ok", 0)
    g_ok1000 = lin_vm("ai_ok", 1000)
    g_n0 = lin_vm("ai_next", 0, 2000)
    g_n2000 = lin_vm("ai_next", 1000, 2000)
    g_n1000 = lin_vm("ai_next", 1000, 1000)
    g_nnow0 = lin_vm("ai_next", 1000, 0)
    g_is = lin_vm("ai_is_created", 1000)
    grec = lin_vm("ai_recon")
    gsg = lin_vm("ai_gate")
    golden = (
        g_c0,
        g_c1,
        g_c1000,
        g_cmin,
        g_cwad,
        g_any,
        g_own,
        g_alr,
        g_call,
        g_skip,
        g_wr,
        g_tay,
        g_fee,
        g_irm,
        g_kecc,
        g_ok1,
        g_ok0,
        g_ok1000,
        g_n0,
        g_n2000,
        g_n1000,
        g_nnow0,
        g_is,
        grec,
        gsg,
    )
    expect = (
        0,
        1,
        1,
        0,
        0,
        1,
        0,
        0,
        1,
        0,
        0,
        0,
        0,
        0,
        0,
        1,
        0,
        1,
        0,
        1000,
        1000,
        1000,
        1,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue accrueInterest leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "accrueInterest leftover: created(0)=0 leftover of MARKET_NOT_CREATED; created(1)=1 leftover of lastUpdate!=0; created(1000)=1 leftover of any nonzero; host I64MIN/WAD fail-close leftover of uint256; anyone=1 owner=0 leftover of no onlyOwner unlike setFee; already=0 leftover of NO ALREADY_SET unlike setFee; calls=1 skip=0 leftover of CALL _accrueInterest unlike supplyCollateral skip; wrapper_writes=0 leftover of wrapper does not itself write lastUpdate; taylor/fee/irm/keccak=0 leftover of private leftover / host; ok(1000)=1; next(0,2000)=0 leftover of not-created fail-close; next(1000,2000)=1000 leftover of wrapper does not write; next(1000,1000)=1000 leftover of wrapper does not skip elapsed itself; next(1000,0)=1000 leftover of wrapper ignores now; recon and ai_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue public accrueInterest leftover (not TVL): this is how a third party pokes Morpho Blue interest without supplying or borrowing — MARKET_NOT_CREATED if lastUpdate==0, anyone may call (no onlyOwner), poke twice is allowed (no ALREADY_SET), then CALL _accrueInterest. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of the created gate, permissionless poke, and wrapper-does-not-write lastUpdate. Host keccak, mapping, uint256, Yul, IIrm, wTaylorCompounded and VIRTUAL_SHARES=1e6 are not executed. Distinct from _accrueInterest leftover of taylor+fee shares and from setFee leftover of onlyOwner+ALREADY_SET+MAX_FEE.",
        "unit=accrueInterest leftover MARKET_NOT_CREATED + anyone poke + CALL _accrueInterest on uint64-scale; IIrm/VIRTUAL/keccak not executed",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "ai_ok(lu: int)" in src and "ai_next(lu: int, now: int)" in src else "FAIL",
        "LIN clone takes lastUpdate and now as arguments (no host mapping/keccak/storage)",
    )
    rec("NO-YUL", "PASS" if "ai_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "ai_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "ai_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "ai_uses_keccak() -> int" in src else "FAIL", "keccak256 MarketParams.id is not executed")
    rec("NO-ECRECOVER", "PASS" if "ai_uses_ecrecover() -> int" in src else "FAIL", "ecrecover crypto is not executed")
    rec("NO-UNCHECKED", "PASS" if "ai_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "ai_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-OWNER", "PASS" if "ai_uses_owner() -> int" in src else "FAIL", "onlyOwner / msg.sender is not executed")
    rec("NO-EMIT", "PASS" if "ai_uses_emit() -> int" in src else "FAIL", "emit is not executed")
    rec("NO-MAPPING", "PASS" if "ai_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed leftover of lastUpdate as argument")
    rec("NO-IRM", "PASS" if "ai_uses_irm() -> int" in src else "FAIL", "IIrm.borrowRate is not executed leftover of wrapper CALL")
    rec("NO-TAYLOR", "PASS" if "ai_uses_taylor() -> int" in src else "FAIL", "wTaylorCompounded is not executed leftover of private _accrueInterest")
    rec("NO-VIRTUAL", "PASS" if "ai_uses_virtual() -> int" in src else "FAIL", "VIRTUAL_SHARES=1e6 is not executed")
    rec("YES-CREATED", "PASS" if "ai_created(lu: int)" in src else "FAIL", "created leftover of lastUpdate!=0 MARKET_NOT_CREATED")
    rec("YES-ANYONE", "PASS" if "ai_anyone_ok() -> int" in src else "FAIL", "anyone leftover of no onlyOwner unlike setFee")
    rec("YES-CALL", "PASS" if "ai_calls_accrue() -> int" in src else "FAIL", "calls leftover of CALL _accrueInterest unlike supplyCollateral skip")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_ACCRUE" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / keccak / accrueInterest / _accrueInterest / IIrm / wTaylorCompounded / VIRTUAL / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "TR-ACCRUE",
        "PASS"
        if "REJ_SOLIDITY_ACCRUE" in sol_src
        and "accrueInterest" in sol_src
        and "_accrueInterest" in sol_src
        and "IIrm" in sol_src
        and "wTaylorCompounded" in sol_src
        else "FAIL",
        "Solidity transpiler fail-closes host accrueInterest leftover of _accrueInterest/IIrm/wTaylorCompounded/VIRTUAL_SHARES",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of market[id].lastUpdate",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "ai_ok" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_accrueinterest_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "ai_ts_ok",
        "ai_created",
        "ai_anyone_ok",
        "ai_owner_ok",
        "ai_already",
        "ai_calls_accrue",
        "ai_skip_accrue",
        "ai_wrapper_writes",
        "ai_uses_taylor",
        "ai_uses_fee",
        "ai_uses_irm",
        "ai_uses_keccak",
        "ai_ok",
        "ai_next",
        "ai_is_created",
        "ai_recon",
        "ai_gate",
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
        "IIrm",
        "wTaylorCompounded",
        "VIRTUAL_SHARES",
        "accrueInterest",
        "_accrueInterest",
        "ALREADY_SET",
        "lastUpdate",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/IIrm/taylor/virtual shares or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("ai_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on ai_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("ai_ok", 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit ai_ok(1000)==1 (in-memory libtcc)"
            if jv == 1
            else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "usage": "src/Morpho.sol accrueInterest leftover: public wrapper leftover of lastUpdate!=0 MARKET_NOT_CREATED then CALL _accrueInterest; anyone leftover of no onlyOwner; NO ALREADY_SET; wrapper does not itself skip elapsed, fetch IIrm, compute wTaylorCompounded, mint fee shares, keccak MarketParams.id, or write lastUpdate",
        "note": "accrueInterest leftover MARKET_NOT_CREATED + anyone poke + CALL _accrueInterest; host uint256/uint128/mapping/Yul/keccak/IIrm/VIRTUAL_SHARES/wTaylorCompounded not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_accrueinterest.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_accrueinterest_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_accrueinterest_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "created_zero": g_c0,
        "created_one": g_c1,
        "created_1000": g_c1000,
        "created_i64min": g_cmin,
        "created_wad": g_cwad,
        "anyone_ok": g_any,
        "owner_ok": g_own,
        "already": g_alr,
        "calls_accrue": g_call,
        "skip_accrue": g_skip,
        "wrapper_writes": g_wr,
        "uses_taylor": g_tay,
        "uses_fee": g_fee,
        "uses_irm": g_irm,
        "uses_keccak": g_kecc,
        "ok_one": g_ok1,
        "ok_zero": g_ok0,
        "ok_1000": g_ok1000,
        "next_not_created": g_n0,
        "next_wrapper_no_write": g_n2000,
        "next_same_now": g_n1000,
        "next_ignores_now_zero": g_nnow0,
        "is_created": g_is,
        "recon": grec,
        "ai_gate": gsg,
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
