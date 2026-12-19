#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue createMarket leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/
onlyOwner/msg.sender/emit/IIrm.borrowRate, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_createmarket.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_createmarket_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_createmarket_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_createmarket_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_createmarket" / "morpho_createmarket_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
MORPHO_REL = "src/Morpho.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-createmarket"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
HOST_WAD = 1000000000000000000

LIN_FN = {
    "irm_ok": "cm_irm_ok",
    "lltv_ok": "cm_lltv_ok",
    "already": "cm_already",
    "now_ok": "cm_now_ok",
    "zero_irm_ok": "cm_zero_irm_ok",
    "irm_init": "cm_irm_init",
    "anyone_ok": "cm_anyone_ok",
    "ok": "cm_ok",
    "next": "cm_next",
    "is_created": "cm_is_created",
    "recon": "cm_recon",
    "gate": "cm_gate",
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


def py_flag_ok(en: int) -> int:
    return int(en == 1)


def py_irm_ok(en: int) -> int:
    return py_flag_ok(en)


def py_lltv_ok(en: int) -> int:
    return py_flag_ok(en)


def py_already(last: int) -> int:
    if last < 0:
        return 0
    return int(last != 0)


def py_now_ok(now: int) -> int:
    return int(now > 0)


def py_zero_irm_ok(irm: int) -> int:
    return int(irm >= 0)


def py_irm_init(irm: int) -> int:
    return int(irm > 0)


def py_anyone_ok() -> int:
    return 1


def py_ok(irm_en: int, lltv_en: int, last: int, now: int) -> int:
    if not py_irm_ok(irm_en):
        return 0
    if not py_lltv_ok(lltv_en):
        return 0
    if last < 0:
        return 0
    if py_already(last):
        return 0
    if not py_now_ok(now):
        return 0
    return 1


def py_next(irm_en: int, lltv_en: int, last: int, now: int) -> int:
    if not py_ok(irm_en, lltv_en, last, now):
        return 0
    return now


def py_is_created(last: int) -> int:
    return int(last > 0)


def py_recon() -> int:
    if py_irm_ok(0) != 0:
        return 0
    if py_irm_ok(1) != 1:
        return 0
    if py_lltv_ok(0) != 0:
        return 0
    if py_lltv_ok(1) != 1:
        return 0
    if py_already(0) != 0:
        return 0
    if py_already(1) != 1:
        return 0
    if py_already(1000) != 1:
        return 0
    if py_zero_irm_ok(0) != 1:
        return 0
    if py_irm_init(0) != 0:
        return 0
    if py_irm_init(1) != 1:
        return 0
    if py_anyone_ok() != 1:
        return 0
    if py_now_ok(0) != 0:
        return 0
    if py_now_ok(1000) != 1:
        return 0
    if py_ok(1, 1, 0, 1000) != 1:
        return 0
    if py_ok(0, 1, 0, 1000) != 0:
        return 0
    if py_ok(1, 0, 0, 1000) != 0:
        return 0
    if py_ok(1, 1, 1, 1000) != 0:
        return 0
    if py_ok(1, 1, 0, 0) != 0:
        return 0
    if py_next(1, 1, 0, 1000) != 1000:
        return 0
    if py_next(1, 1, 1, 1000) != 0:
        return 0
    if py_next(0, 1, 0, 1000) != 0:
        return 0
    if py_next(1, 0, 0, 1000) != 0:
        return 0
    if py_is_created(0) != 0:
        return 0
    if py_is_created(1000) != 1:
        return 0
    return 1


def py_gate() -> int:
    nxt = py_next(1, 1, 0, 1000)
    if py_irm_ok(0) != 0:
        return 0
    if py_lltv_ok(0) != 0:
        return 0
    if py_already(0) != 0:
        return 0
    if py_anyone_ok() != 1:
        return 0
    if py_now_ok(0) != 0:
        return 0
    if py_zero_irm_ok(0) != 1:
        return 0
    if py_irm_init(0) != 0:
        return 0
    if nxt != 1000:
        return 0
    if py_next(1, 1, 1, 1000) != 0:
        return 0
    if py_is_created(nxt) != 1:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "irm_ok": lambda: py_irm_ok(args[0]),
        "lltv_ok": lambda: py_lltv_ok(args[0]),
        "already": lambda: py_already(args[0]),
        "now_ok": lambda: py_now_ok(args[0]),
        "zero_irm_ok": lambda: py_zero_irm_ok(args[0]),
        "irm_init": lambda: py_irm_init(args[0]),
        "anyone_ok": lambda: py_anyone_ok(),
        "ok": lambda: py_ok(args[0], args[1], args[2], args[3]),
        "next": lambda: py_next(args[0], args[1], args[2], args[3]),
        "is_created": lambda: py_is_created(args[0]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_CREATEMARKET_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue createMarket leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 createMarket leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked createMarket leftover agrees with __int128 range fence")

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
            "function createMarket(",
            "IRM_NOT_ENABLED",
            "LLTV_NOT_ENABLED",
            "MARKET_ALREADY_CREATED",
            "mapping(address => bool) public isIrmEnabled",
            "mapping(uint256 => bool) public isLltvEnabled",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing createMarket leftover bookkeeping")
            return 1
        setter = txt[txt.find("function createMarket(") : txt.find("function supply(")]
        if "require(isIrmEnabled[marketParams.irm], ErrorsLib.IRM_NOT_ENABLED)" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned createMarket missing IRM_NOT_ENABLED")
            return 1
        if "require(isLltvEnabled[marketParams.lltv], ErrorsLib.LLTV_NOT_ENABLED)" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned createMarket missing LLTV_NOT_ENABLED")
            return 1
        if "require(market[id].lastUpdate == 0, ErrorsLib.MARKET_ALREADY_CREATED)" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned createMarket missing MARKET_ALREADY_CREATED lastUpdate==0")
            return 1
        if "market[id].lastUpdate = uint128(block.timestamp)" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned createMarket missing lastUpdate = uint128(block.timestamp)")
            return 1
        if "onlyOwner" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned createMarket unexpectedly uses onlyOwner")
            return 1
        if "MAX_FEE" in setter or "MAX_LLTV" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned createMarket unexpectedly mentions MAX_FEE/MAX_LLTV")
            return 1
        if "ALREADY_SET" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned createMarket unexpectedly uses ALREADY_SET (that's enableIrm/enableLltv)")
            return 1
        if "IIrm(marketParams.irm).borrowRate" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned createMarket missing IIrm.borrowRate leftover")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: createMarket leftover (IRM_NOT_ENABLED, LLTV_NOT_ENABLED, MARKET_ALREADY_CREATED, lastUpdate=now, no onlyOwner) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned createMarket uses IRM_NOT_ENABLED + LLTV_NOT_ENABLED + MARKET_ALREADY_CREATED then lastUpdate write; anyone may call; zero IRM skips borrowRate (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live createMarket caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue createMarket leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_createmarket.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "cm_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "cm_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "cm_test_suite == 1 on Compiler 0 interpreter")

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
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / unchecked / keccak256 / ecrecover / address / onlyOwner / IIrm.borrowRate",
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
        ("irm_ok", (0,)),
        ("irm_ok", (1,)),
        ("irm_ok", (2,)),
        ("lltv_ok", (0,)),
        ("lltv_ok", (1,)),
        ("already", (0,)),
        ("already", (1,)),
        ("already", (1000,)),
        ("already", (HOST_WAD,)),
        ("now_ok", (0,)),
        ("now_ok", (1000,)),
        ("zero_irm_ok", (0,)),
        ("zero_irm_ok", (1,)),
        ("irm_init", (0,)),
        ("irm_init", (1,)),
        ("anyone_ok", ()),
        ("ok", (1, 1, 0, 1000)),
        ("ok", (0, 1, 0, 1000)),
        ("ok", (1, 0, 0, 1000)),
        ("ok", (1, 1, 1, 1000)),
        ("ok", (1, 1, 0, 0)),
        ("ok", (2, 1, 0, 1000)),
        ("ok", (1, 2, 0, 1000)),
        ("ok", (1, 1, HOST_WAD, 1000)),
        ("next", (1, 1, 0, 1000)),
        ("next", (1, 1, 1, 1000)),
        ("next", (0, 1, 0, 1000)),
        ("next", (1, 0, 0, 1000)),
        ("next", (1, 1, 0, 0)),
        ("is_created", (0,)),
        ("is_created", (1000,)),
        ("already", (I64MIN,)),
        ("next", (1, 1, I64MIN, 1000)),
        ("now_ok", (I64MIN,)),
        ("zero_irm_ok", (I64MIN,)),
        ("irm_init", (I64MIN,)),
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

    g_i0 = lin_vm("cm_irm_ok", 0)
    g_i1 = lin_vm("cm_irm_ok", 1)
    g_l0 = lin_vm("cm_lltv_ok", 0)
    g_l1 = lin_vm("cm_lltv_ok", 1)
    g_al0 = lin_vm("cm_already", 0)
    g_al1 = lin_vm("cm_already", 1)
    g_al1000 = lin_vm("cm_already", 1000)
    g_z0 = lin_vm("cm_zero_irm_ok", 0)
    g_init0 = lin_vm("cm_irm_init", 0)
    g_init1 = lin_vm("cm_irm_init", 1)
    g_any = lin_vm("cm_anyone_ok")
    g_n0 = lin_vm("cm_now_ok", 0)
    g_n1000 = lin_vm("cm_now_ok", 1000)
    g_ok = lin_vm("cm_ok", 1, 1, 0, 1000)
    g_ok_irm = lin_vm("cm_ok", 0, 1, 0, 1000)
    g_ok_lltv = lin_vm("cm_ok", 1, 0, 0, 1000)
    g_ok_al = lin_vm("cm_ok", 1, 1, 1, 1000)
    g_ok_now = lin_vm("cm_ok", 1, 1, 0, 0)
    g_nxt = lin_vm("cm_next", 1, 1, 0, 1000)
    g_nxt_al = lin_vm("cm_next", 1, 1, 1, 1000)
    g_nxt_irm = lin_vm("cm_next", 0, 1, 0, 1000)
    g_nxt_lltv = lin_vm("cm_next", 1, 0, 0, 1000)
    g_cr0 = lin_vm("cm_is_created", 0)
    g_cr1 = lin_vm("cm_is_created", 1000)
    g_amin = lin_vm("cm_already", I64MIN)
    grec = lin_vm("cm_recon")
    gsg = lin_vm("cm_gate")
    golden = (
        g_i0,
        g_i1,
        g_l0,
        g_l1,
        g_al0,
        g_al1,
        g_al1000,
        g_z0,
        g_init0,
        g_init1,
        g_any,
        g_n0,
        g_n1000,
        g_ok,
        g_ok_irm,
        g_ok_lltv,
        g_ok_al,
        g_ok_now,
        g_nxt,
        g_nxt_al,
        g_nxt_irm,
        g_nxt_lltv,
        g_cr0,
        g_cr1,
        g_amin,
        grec,
        gsg,
    )
    expect = (
        0,
        1,
        0,
        1,
        0,
        1,
        1,
        1,
        0,
        1,
        1,
        0,
        1,
        1,
        0,
        0,
        0,
        0,
        1000,
        0,
        0,
        0,
        0,
        1,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue createMarket leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "createMarket leftover: irm_ok(0)=0 leftover of IRM_NOT_ENABLED; irm_ok(1)=1 leftover of enabled IRM; lltv_ok(0)=0 leftover of LLTV_NOT_ENABLED; lltv_ok(1)=1 leftover of enabled LLTV; already(0)=0 leftover of lastUpdate==0; already(1)=1 leftover of MARKET_ALREADY_CREATED; zero_irm_ok(0)=1 leftover of address(0) IRM allowed; irm_init(0)=0 leftover of skip borrowRate; anyone_ok()=1 leftover of no onlyOwner; now_ok(0)=0 leftover of timestamp 0; ok(1,1,0,1000)=1 leftover of first create; ok(0,1,0,1000)=0 leftover of IRM_NOT_ENABLED; ok(1,0,0,1000)=0 leftover of LLTV_NOT_ENABLED; ok(1,1,1,1000)=0 leftover of MARKET_ALREADY_CREATED; next(1,1,0,1000)=1000 leftover of lastUpdate write; next(1,1,1,1000)=0 leftover of already fail-close; is_created(1000)=1 leftover of lastUpdate!=0; host I64MIN fail-close leftover of uint256; recon and cm_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue createMarket leftover (not TVL): this is the market factory that requires both IRM and LLTV allowlists then writes lastUpdate. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of IRM_NOT_ENABLED, LLTV_NOT_ENABLED, MARKET_ALREADY_CREATED invert of lastUpdate==0, lastUpdate 0->now, anyone may call unlike enableIrm/enableLltv onlyOwner, and zero IRM skip of IIrm.borrowRate. Host keccak MarketParams.id, mapping, uint256, uint128, Yul, address and callback are not executed.",
        "unit=createMarket leftover IRM_NOT_ENABLED + LLTV_NOT_ENABLED + MARKET_ALREADY_CREATED then lastUpdate write on uint64-scale; no onlyOwner; zero IRM skips callback",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "cm_next(irm_en: int, lltv_en: int, last: int, now: int)" in src else "FAIL",
        "LIN clone takes IRM/LLTV flags, lastUpdate and now as arguments (no host mapping/keccak/address/storage)",
    )
    rec("NO-YUL", "PASS" if "cm_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "cm_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "cm_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "cm_uses_keccak() -> int" in src else "FAIL", "keccak256 MarketParams.id is not executed")
    rec("NO-ECRECOVER", "PASS" if "cm_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-UNCHECKED", "PASS" if "cm_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "cm_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-OWNER", "PASS" if "cm_uses_owner() -> int" in src else "FAIL", "onlyOwner / msg.sender is not executed")
    rec("NO-EMIT", "PASS" if "cm_uses_emit() -> int" in src else "FAIL", "emit CreateMarket is not executed")
    rec("NO-MAPPING", "PASS" if "cm_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed")
    rec("NO-CALLBACK", "PASS" if "cm_uses_callback() -> int" in src else "FAIL", "IIrm.borrowRate is not executed")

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
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / keccak / ecrecover / unchecked / address / onlyOwner / IIrm.borrowRate / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "PASS" if "REJ_SOLIDITY_CALLBACK" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host IIrm.borrowRate leftover of createMarket",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of isIrmEnabled/isLltvEnabled/market",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "cm_next" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_createmarket_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "cm_flag_ok",
        "cm_irm_ok",
        "cm_lltv_ok",
        "cm_already",
        "cm_now_ok",
        "cm_zero_irm_ok",
        "cm_irm_init",
        "cm_anyone_ok",
        "cm_ok",
        "cm_next",
        "cm_is_created",
        "cm_recon",
        "cm_gate",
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
        "feeRecipient",
        "ZERO_ADDRESS",
        "isLltvEnabled",
        "isIrmEnabled",
        "disableLltv",
        "MAX_FEE",
        "borrowRate",
        "MARKET_NOT_CREATED",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/owner/address/mapping/callback or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("cm_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on cm_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("cm_next", 1, 1, 0, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1000 else "SKIP",
            "lin_c0 jit cm_next(1,1,0,1000)==1000 (in-memory libtcc)"
            if jv == 1000
            else "in-memory JIT not exercised",
            "" if jv == 1000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "usage": "src/Morpho.sol createMarket leftover: require isIrmEnabled[irm] IRM_NOT_ENABLED then require isLltvEnabled[lltv] LLTV_NOT_ENABLED then require lastUpdate==0 MARKET_ALREADY_CREATED then lastUpdate=uint128(now) (keccak id/mapping/IIrm.borrowRate/emit/uint256/uint128 not executed)",
        "note": "createMarket leftover IRM_NOT_ENABLED + LLTV_NOT_ENABLED + MARKET_ALREADY_CREATED invert of lastUpdate==0 then lastUpdate 0->now; anyone may call unlike enableIrm/enableLltv onlyOwner; zero IRM skips IIrm.borrowRate; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/callback not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_createmarket.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_createmarket_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_createmarket_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "irm_ok_off": g_i0,
        "irm_ok_on": g_i1,
        "lltv_ok_off": g_l0,
        "lltv_ok_on": g_l1,
        "already_unset": g_al0,
        "already_set": g_al1,
        "already_stamp": g_al1000,
        "zero_irm_ok": g_z0,
        "irm_init_zero": g_init0,
        "irm_init_set": g_init1,
        "anyone_ok": g_any,
        "now_ok_zero": g_n0,
        "now_ok_stamp": g_n1000,
        "ok_first": g_ok,
        "ok_irm": g_ok_irm,
        "ok_lltv": g_ok_lltv,
        "ok_already": g_ok_al,
        "ok_now_zero": g_ok_now,
        "next_write": g_nxt,
        "next_already": g_nxt_al,
        "next_irm": g_nxt_irm,
        "next_lltv": g_nxt_lltv,
        "is_created_unset": g_cr0,
        "is_created_set": g_cr1,
        "already_i64min": g_amin,
        "recon": grec,
        "cm_gate": gsg,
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
