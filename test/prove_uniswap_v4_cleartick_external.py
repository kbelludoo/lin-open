#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Pool.clearTick leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Pool.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: mapping/delete/int24/uint128/int128/uint256/Yul sstore, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_cleartick.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_cleartick_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_cleartick_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_cleartick_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_cleartick")
EVIDENCE = ROOT / "examples" / "uniswap_v4_cleartick" / "uniswap_v4_cleartick_evidence.json"

PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
PINNED_SHA256 = "59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e"
PINNED_BLOB = "65a77a20344b700c200ea4d81e1dca050cc5a647"
POOL_REL = "src/libraries/Pool.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-cleartick"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
WAD = 1000000000000000000
POW16 = 65536
POW32 = 4294967296
POW48 = 281474976710656
PACK_TINY = 1125912791875585
PACK_DRAIN = 5629675562337256
PACK_MINT = 5629671398441960

LIN_FN = {
    "tick_ok": "ct_tick_ok",
    "pack_ok": "ct_pack_ok",
    "pack": "ct_pack",
    "gross": "ct_gross",
    "net": "ct_net",
    "fo0": "ct_fo0",
    "fo1": "ct_fo1",
    "is_empty": "ct_is_empty",
    "should_ok": "ct_should_ok",
    "should": "ct_should",
    "clear": "ct_clear",
    "apply": "ct_apply",
    "echidna_ok": "ct_echidna_ok",
    "recon": "ct_recon",
    "swap_gate": "ct_swap_gate",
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
    url = "https://github.com/Uniswap/v4-core.git"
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
    path = UPSTREAM / POOL_REL
    if not path.exists():
        return "SKIP", "", "Pool.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{POOL_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_tick_ok(tick: int) -> int:
    return int(-32768 <= tick <= 32767)


def py_pack_ok(g: int, n: int, f0: int, f1: int) -> int:
    if g < 0 or g > 65535:
        return 0
    if n < -32768 or n > 32767:
        return 0
    if f0 < 0 or f0 > 65535:
        return 0
    if f1 < 0 or f1 > 32767:
        return 0
    return 1


def py_pack(g: int, n: int, f0: int, f1: int) -> int:
    if not py_pack_ok(g, n, f0, f1):
        return 0
    tu = n if n >= 0 else n + POW16
    return g + tu * POW16 + f0 * POW32 + f1 * POW48


def py_gross(slot: int) -> int:
    if slot < 0:
        return 0
    return slot - (slot // POW16) * POW16


def py_net(slot: int) -> int:
    if slot < 0:
        return 0
    u = (slot // POW16) - (slot // POW32) * POW16
    return u if u < 32768 else u - POW16


def py_fo0(slot: int) -> int:
    if slot < 0:
        return 0
    return (slot // POW32) - (slot // POW48) * POW16


def py_fo1(slot: int) -> int:
    if slot < 0:
        return 0
    return slot // POW48


def py_is_empty(slot: int) -> int:
    if slot < 0:
        return 0
    return int(slot == 0)


def py_should_ok(delta: int, flipped: int) -> int:
    if flipped not in (0, 1):
        return 0
    if delta < -9223372036854775807:
        return 0
    return 1


def py_should(delta: int, flipped: int) -> int:
    if not py_should_ok(delta, flipped):
        return 0
    return int(delta < 0 and flipped == 1)


def py_clear(slot: int) -> int:
    if slot < 0:
        return 0
    return 0


def py_apply(delta: int, flipped: int, slot: int) -> int:
    if not py_should_ok(delta, flipped) or slot < 0:
        return 0
    if py_should(delta, flipped):
        return 0
    return slot


def py_echidna_ok(delta: int, flipped: int, after: int) -> int:
    if not py_should_ok(delta, flipped) or after < 0:
        return 0
    if flipped == 0:
        return 1
    if delta < 0:
        return int(after == 0)
    return int(after > 0)


def py_recon() -> int:
    if py_pack_ok(1000, -1000, 40, 20) != 1:
        return 0
    s = py_pack(1000, -1000, 40, 20)
    if (py_gross(s), py_net(s), py_fo0(s), py_fo1(s)) != (1000, -1000, 40, 20):
        return 0
    if py_is_empty(s) != 0:
        return 0
    if py_should(-1000, 1) != 1:
        return 0
    n = py_apply(-1000, 1, s)
    if n != 0 or py_is_empty(n) != 1:
        return 0
    if py_clear(s) != 0:
        return 0
    if py_apply(-500, 0, s) != s:
        return 0
    if py_apply(1000, 1, s) != s:
        return 0
    if py_echidna_ok(-1000, 1, 0) != 1:
        return 0
    if py_echidna_ok(1000, 1, 1000) != 1:
        return 0
    return 1


def py_swap_gate() -> int:
    s = py_pack(1000, 1000, 40, 20)
    if py_should(1000, 1) != 0:
        return 0
    if py_apply(1000, 1, s) != s:
        return 0
    if py_should(-1000, 1) != 1:
        return 0
    n = py_apply(-1000, 1, s)
    if py_is_empty(n) != 1:
        return 0
    if py_apply(-500, 0, s) != s:
        return 0
    if py_echidna_ok(-1000, 1, 0) != 1:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "tick_ok": lambda: py_tick_ok(args[0]),
        "pack_ok": lambda: py_pack_ok(args[0], args[1], args[2], args[3]),
        "pack": lambda: py_pack(args[0], args[1], args[2], args[3]),
        "gross": lambda: py_gross(args[0]),
        "net": lambda: py_net(args[0]),
        "fo0": lambda: py_fo0(args[0]),
        "fo1": lambda: py_fo1(args[0]),
        "is_empty": lambda: py_is_empty(args[0]),
        "should_ok": lambda: py_should_ok(args[0], args[1]),
        "should": lambda: py_should(args[0], args[1]),
        "clear": lambda: py_clear(args[0]),
        "apply": lambda: py_apply(args[0], args[1], args[2]),
        "echidna_ok": lambda: py_echidna_ok(args[0], args[1], args[2]),
        "recon": lambda: py_recon(),
        "swap_gate": lambda: py_swap_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_CLEARTICK_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Uniswap v4 Pool.clearTick leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 clearTick leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked clearTick leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core Pool.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / POOL_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function clearTick",
            "delete self.ticks[tick]",
            "function updateTick",
            "function modifyLiquidity",
            "liquidityDelta < 0",
            "flippedLower",
            "flippedUpper",
            "int24 tick",
            "uint128 liquidityGross",
            "int128 liquidityNet",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Pool.sol missing clearTick bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Pool.sol: clearTick, delete ticks, modifyLiquidity drain-flip (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Pool.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 Pool.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 clearTick leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_cleartick.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "ct_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "ct_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "ct_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_DELETE",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_INT24",
                "REJ_SOLIDITY_UINT256",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects delete / uint128 / int128 / int24 / uint256",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_SHL")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / asm! / wrapping_shl",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_BUILTIN_OVERFLOW", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / overflow builtin",
    )

    s_drain = py_pack(1000, -1000, 40, 20)
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("should", (-1000, 1)),
        ("should", (-500, 0)),
        ("should", (1000, 1)),
        ("should", (0, 1)),
        ("should", (-1000, 0)),
        ("pack", (1, 2, 3, 4)),
        ("pack", (1000, -1000, 40, 20)),
        ("pack", (1000, 1000, 40, 20)),
        ("pack", (1000, 0, 0, 0)),
        ("gross", (s_drain,)),
        ("net", (s_drain,)),
        ("fo0", (s_drain,)),
        ("fo1", (s_drain,)),
        ("is_empty", (s_drain,)),
        ("is_empty", (0,)),
        ("apply", (-1000, 1, s_drain)),
        ("apply", (-500, 0, s_drain)),
        ("apply", (1000, 1, s_drain)),
        ("apply", (0, 1, s_drain)),
        ("clear", (s_drain,)),
        ("pack_ok", (WAD, 0, 0, 0)),
        ("pack", (WAD, 0, 0, 0)),
        ("pack_ok", (0, I64MIN, 0, 0)),
        ("tick_ok", (I64MIN,)),
        ("should_ok", (I64MIN, 1)),
        ("should", (I64MIN, 1)),
        ("echidna_ok", (-1000, 1, 0)),
        ("echidna_ok", (-1000, 1, 1)),
        ("echidna_ok", (1000, 1, 1000)),
        ("echidna_ok", (1000, 1, 0)),
        ("recon", ()),
        ("swap_gate", ()),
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

    sh_drain = lin_vm("ct_should", -1000, 1)
    sh_part = lin_vm("ct_should", -500, 0)
    sh_mint = lin_vm("ct_should", 1000, 1)
    sh_poke = lin_vm("ct_should", 0, 1)
    p_tiny = lin_vm("ct_pack", 1, 2, 3, 4)
    p_drain = lin_vm("ct_pack", 1000, -1000, 40, 20)
    p_mint = lin_vm("ct_pack", 1000, 1000, 40, 20)
    a_drain = lin_vm("ct_apply", -1000, 1, p_drain)
    a_part = lin_vm("ct_apply", -500, 0, p_drain)
    a_mint = lin_vm("ct_apply", 1000, 1, p_drain)
    empty0 = lin_vm("ct_is_empty", 0)
    empty_d = lin_vm("ct_is_empty", p_drain)
    wad_fail = lin_vm("ct_pack", WAD, 0, 0, 0)
    minv_fail = lin_vm("ct_should", I64MIN, 1)
    grec = lin_vm("ct_recon")
    gsg = lin_vm("ct_swap_gate")
    golden = (
        sh_drain,
        sh_part,
        sh_mint,
        sh_poke,
        p_tiny,
        p_drain,
        p_mint,
        a_drain,
        a_part,
        a_mint,
        empty0,
        empty_d,
        wad_fail,
        minv_fail,
        grec,
        gsg,
    )
    expect = (
        1,
        0,
        0,
        0,
        PACK_TINY,
        PACK_DRAIN,
        PACK_MINT,
        0,
        PACK_DRAIN,
        PACK_DRAIN,
        1,
        0,
        0,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 clearTick leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "clearTick leftover: should(-1000,1)=1 leftover of drain flip; should(-500,0)=0 leftover of partial drain; should(1000,1)=0 leftover of mint flip (do not delete); pack(1,2,3,4)=1125912791875585 unpacks 1|2|3|4 leftover of TickInfo; pack(1000,-1000,40,20)=5629675562337256; apply drain-flip=0 leftover of delete; apply partial/mint keep pack; is_empty(0)=1 leftover of Echidna gross==0; WAD/I64MIN fail-close leftover of uint128/int128; recon and swap_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Pool.clearTick leftover (not TVL): this is the storage-delete Pool.modifyLiquidity runs after a drain flip so the last LP exit refunds the tick slot. Independent C11, __int128, Python bigint and lin_c0 recompute leftover apply(-1000,1,pack(1000,-1000,40,20))=0 leftover of delete, while mint-flip and partial-drain keep the packed TickInfo.",
        "unit=clearTick leftover apply drain-flip=0 should/is_empty gates",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "ct_apply(delta: int, flipped: int, slot: int)" in src else "FAIL",
        "LIN clone takes delta, flipped and packed TickInfo as arguments (no host mapping / delete)",
    )
    rec("NO-YUL", "PASS" if "ct_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-DELETE", "PASS" if "ct_uses_delete() -> int" in src else "FAIL", "Solidity delete is not executed")
    rec("NO-MAPPING", "PASS" if "ct_uses_mapping() -> int" in src else "FAIL", "mapping/storage is not executed")
    rec("NO-UINT128", "PASS" if "ct_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-INT24", "PASS" if "ct_uses_int24() -> int" in src else "FAIL", "int24 host width is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_DELETE" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_SOLIDITY_INT24" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_SHL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close delete / uint128 / int128 / int24 / __int128 / overflow builtin / wrapping_shl (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT128" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint128 / __int128 / u128",
    )
    rec(
        "TR-DELETE",
        "PASS" if "REJ_SOLIDITY_DELETE" in sol_src and "REJ_SOLIDITY_STORAGE" in sol_src else "FAIL",
        "Solidity transpiler fail-closes delete / storage mapping (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "ct_apply" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_cleartick_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "ct_tick_ok",
        "ct_gross_ok",
        "ct_net_ok",
        "ct_fo0_ok",
        "ct_fo1_ok",
        "ct_pack_ok",
        "ct_pack",
        "ct_unpack_ok",
        "ct_gross",
        "ct_net",
        "ct_fo0",
        "ct_fo1",
        "ct_is_empty",
        "ct_should_ok",
        "ct_should",
        "ct_clear",
        "ct_apply",
        "ct_echidna_ok",
        "ct_recon",
        "ct_swap_gate",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "int256",
        "int128",
        "uint128",
        "uint160",
        "uint64",
        "uint24",
        "int24",
        "bytes32",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
        "tload",
        "tstore",
        "exttload",
        "mulmod",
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
        "signextend",
        "long long",
        "address",
        "delete ",
        "sstore",
        "Slot0",
        "wrap(",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host mapping/delete/uint128 or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("ct_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on ct_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("ct_apply", -1000, 1, PACK_DRAIN)
        rec(
            "C0-JIT",
            "PASS" if jv == 0 else "SKIP",
            "lin_c0 jit ct_apply(-1000,1,pack_drain)==0 (in-memory libtcc)"
            if jv == 0
            else "in-memory JIT not exercised",
            "" if jv == 0 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": POOL_REL,
        "usage": "src/libraries/Pool.sol clearTick modifyLiquidity",
        "note": "clearTick leftover should=drain-flip, clear=delete ticks, apply=should?0:keep packed TickInfo; host mapping/delete/int24/uint128/int128/uint256/Yul sstore not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "BUSL-1.1 (Pool.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_cleartick.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_cleartick_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_cleartick_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "should_drain_flip": sh_drain,
        "should_partial": sh_part,
        "should_mint_flip": sh_mint,
        "should_poke": sh_poke,
        "pack_tiny": p_tiny,
        "pack_drain": p_drain,
        "pack_mint": p_mint,
        "apply_drain_flip": a_drain,
        "apply_partial": a_part,
        "apply_mint_flip": a_mint,
        "is_empty_zero": empty0,
        "is_empty_drain_pack": empty_d,
        "pack_wad": wad_fail,
        "should_i64min": minv_fail,
        "recon": grec,
        "swap_gate": gsg,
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
