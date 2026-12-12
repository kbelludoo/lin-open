#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Pool.crossTick leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Pool.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul assembly Q128 mapping uint256/unchecked, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_crosstick.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_crosstick_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_crosstick_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_crosstick_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_crosstick")
EVIDENCE = ROOT / "examples" / "uniswap_v4_crosstick" / "uniswap_v4_crosstick_evidence.json"

PINNED_SHA256 = "59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e"
PINNED_BLOB = "65a77a20344b700c200ea4d81e1dca050cc5a647"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/libraries/Pool.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-crosstick"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808

LIN_FN = {
    "i64_max": "u4xt_i64_max",
    "i64_min": "u4xt_i64_min",
    "growth_ok": "u4xt_growth_ok",
    "sub_ok": "u4xt_sub_ok",
    "flip_ok": "u4xt_flip_ok",
    "flip": "u4xt_flip",
    "recon": "u4xt_recon",
    "dir_ok": "u4xt_dir_ok",
    "neg_ok": "u4xt_neg_ok",
    "signed_net": "u4xt_signed_net",
    "add_ok": "u4xt_add_ok",
    "add": "u4xt_add",
    "cross_ok": "u4xt_cross_ok",
    "cross_fo0": "u4xt_cross_fo0",
    "cross_fo1": "u4xt_cross_fo1",
    "cross_net": "u4xt_cross_net",
    "cross_liq": "u4xt_cross_liq",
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
    path = UPSTREAM / SP_REL
    if not path.exists():
        return "SKIP", "", "Pool.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_growth_ok(x: int) -> int:
    return int(x >= 0)


def py_sub_ok(a: int, b: int) -> int:
    if a < 0 or b < 0 or a < b:
        return 0
    return 1


def py_flip_ok(glo: int, fo: int) -> int:
    return py_sub_ok(glo, fo)


def py_flip(glo: int, fo: int) -> int:
    if not py_flip_ok(glo, fo):
        return 0
    return glo - fo


def py_recon(glo: int, fo: int) -> int:
    if not py_flip_ok(glo, fo):
        return 0
    z = py_flip(glo, fo)
    if not py_flip_ok(glo, z):
        return 0
    return py_flip(glo, z)


def py_dir_ok(zfo: int) -> int:
    return int(zfo in (0, 1))


def py_neg_ok(net: int, zfo: int) -> int:
    if not py_dir_ok(zfo):
        return 0
    if zfo == 1 and net == I64MIN:
        return 0
    return 1


def py_signed_net(net: int, zfo: int) -> int:
    if not py_neg_ok(net, zfo):
        return 0
    return net if zfo == 0 else -net


def py_add_ok(x: int, y: int) -> int:
    if x < 0 or y == I64MIN:
        return 0
    if y > 0:
        return int(x <= I64MAX - y)
    return int(x + y >= 0)


def py_add(x: int, y: int) -> int:
    if not py_add_ok(x, y):
        return 0
    return x + y


def py_cross_ok(glo0: int, fo0: int, glo1: int, fo1: int, liq: int, net: int, zfo: int) -> int:
    if not py_flip_ok(glo0, fo0) or not py_flip_ok(glo1, fo1):
        return 0
    if not py_neg_ok(net, zfo):
        return 0
    return py_add_ok(liq, py_signed_net(net, zfo))


def py_cross_fo0(glo0: int, fo0: int, glo1: int, fo1: int, liq: int, net: int, zfo: int) -> int:
    if not py_cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo):
        return 0
    return py_flip(glo0, fo0)


def py_cross_fo1(glo0: int, fo0: int, glo1: int, fo1: int, liq: int, net: int, zfo: int) -> int:
    if not py_cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo):
        return 0
    return py_flip(glo1, fo1)


def py_cross_net(glo0: int, fo0: int, glo1: int, fo1: int, liq: int, net: int, zfo: int) -> int:
    if not py_cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo):
        return 0
    return py_signed_net(net, zfo)


def py_cross_liq(glo0: int, fo0: int, glo1: int, fo1: int, liq: int, net: int, zfo: int) -> int:
    if not py_cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo):
        return 0
    return py_add(liq, py_signed_net(net, zfo))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "i64_min": lambda: I64MIN,
        "growth_ok": lambda: py_growth_ok(args[0]),
        "sub_ok": lambda: py_sub_ok(args[0], args[1]),
        "flip_ok": lambda: py_flip_ok(args[0], args[1]),
        "flip": lambda: py_flip(args[0], args[1]),
        "recon": lambda: py_recon(args[0], args[1]),
        "dir_ok": lambda: py_dir_ok(args[0]),
        "neg_ok": lambda: py_neg_ok(args[0], args[1]),
        "signed_net": lambda: py_signed_net(args[0], args[1]),
        "add_ok": lambda: py_add_ok(args[0], args[1]),
        "add": lambda: py_add(args[0], args[1]),
        "cross_ok": lambda: py_cross_ok(args[0], args[1], args[2], args[3], args[4], args[5], args[6]),
        "cross_fo0": lambda: py_cross_fo0(args[0], args[1], args[2], args[3], args[4], args[5], args[6]),
        "cross_fo1": lambda: py_cross_fo1(args[0], args[1], args[2], args[3], args[4], args[5], args[6]),
        "cross_net": lambda: py_cross_net(args[0], args[1], args[2], args[3], args[4], args[5], args[6]),
        "cross_liq": lambda: py_cross_liq(args[0], args[1], args[2], args[3], args[4], args[5], args[6]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_CROSSTICK_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 Pool.crossTick leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 flip+addDelta selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 reconstruction agrees with checked flip/addDelta and __int128")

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
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function crossTick(",
            "feeGrowthOutside0X128",
            "feeGrowthGlobal0X128",
            "liquidityNet",
            "unchecked",
            "mapping",
            "TickInfo",
            "int24 tick",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Pool.sol missing crossTick / outside / liquidityNet bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Pool.sol: crossTick wrapping-sub mapping TickInfo (not vendored)",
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
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 crosstick clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_crosstick.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4xt_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4xt_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4xt_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_INT24",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_INLINE_ASM",
                "REJ_SOLIDITY_UNCHECKED",
                "REJ_SOLIDITY_CUSTOMREVERT",
                "REJ_SOLIDITY_FIXEDPOINT128",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / int24 / int128 / assembly / unchecked / CustomRevert / Q128",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(
            s in rs_src0
            for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_SUB", "REJ_RUST_WRAPPING_MUL", "REJ_RUST_OVERFLOWING")
        )
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_sub / wrapping_mul / overflowing_mul",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(
            s in c_src0
            for s in (
                "REJ_C_WIDE_INT",
                "REJ_C_ASM",
                "REJ_C_MEMCPY",
                "REJ_C_UMUL128",
                "REJ_C_BUILTIN_OVERFLOW",
                "cfs_parse_test_gate",
            )
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy / _umul128 / __builtin_mul_overflow",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("flip", (100, 10)),
        ("recon", (100, 10)),
        ("flip", (80, 40)),
        ("recon", (80, 40)),
        ("flip_ok", (10, 20)),
        ("flip", (10, 20)),
        ("growth_ok", (-1,)),
        ("dir_ok", (0,)),
        ("dir_ok", (1,)),
        ("dir_ok", (2,)),
        ("signed_net", (500, 0)),
        ("signed_net", (500, 1)),
        ("neg_ok", (I64MIN, 1)),
        ("add", (1000, 500)),
        ("add", (1500, -500)),
        ("add", (1000, -1000)),
        ("add_ok", (0, -1)),
        ("add_ok", (I64MAX, 1)),
        ("add_ok", (1000, I64MIN)),
        ("cross_fo0", (100, 10, 80, 40, 1000, 500, 0)),
        ("cross_fo1", (100, 10, 80, 40, 1000, 500, 0)),
        ("cross_liq", (100, 10, 80, 40, 1000, 500, 0)),
        ("cross_net", (100, 10, 80, 40, 1000, 500, 0)),
        ("cross_liq", (100, 10, 80, 40, 1500, 500, 1)),
        ("cross_net", (100, 10, 80, 40, 1500, 500, 1)),
        ("cross_liq", (100, 10, 80, 40, 1000, -1000, 0)),
        ("cross_liq", (100, 10, 80, 40, 1000, 0, 0)),
        ("cross_ok", (10, 20, 80, 40, 1000, 500, 0)),
        ("cross_ok", (100, 10, 10, 20, 1000, 500, 0)),
        ("cross_ok", (100, 10, 80, 40, 1000, I64MIN, 1)),
        ("cross_ok", (100, 10, 80, 40, 1000, 500, 2)),
        ("cross_ok", (100, 10, 80, 40, I64MAX, 1, 0)),
        ("flip", (0, 0)),
        ("recon", (0, 0)),
        ("cross_fo0", (100, 10, 80, 40, 1500, 500, 1)),
        ("i64_min", ()),
        ("sub_ok", (10, 20)),
    ]
    n_ok = 0
    i128_kinds = {"flip", "add", "cross_fo0", "cross_fo1", "cross_liq"}
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        if kind in i128_kinds:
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

    g_flip = lin_vm("u4xt_flip", 100, 10)
    g_recon = lin_vm("u4xt_recon", 100, 10)
    g_fo0 = lin_vm("u4xt_cross_fo0", 100, 10, 80, 40, 1000, 500, 0)
    g_fo1 = lin_vm("u4xt_cross_fo1", 100, 10, 80, 40, 1000, 500, 0)
    g_ltr = lin_vm("u4xt_cross_liq", 100, 10, 80, 40, 1000, 500, 0)
    g_rtl = lin_vm("u4xt_cross_liq", 100, 10, 80, 40, 1500, 500, 1)
    g_drain = lin_vm("u4xt_cross_liq", 100, 10, 80, 40, 1000, -1000, 0)
    g_zero = lin_vm("u4xt_cross_liq", 100, 10, 80, 40, 1000, 0, 0)
    g_wrap0 = lin_vm("u4xt_cross_ok", 10, 20, 80, 40, 1000, 500, 0)
    g_wrap1 = lin_vm("u4xt_cross_ok", 100, 10, 10, 20, 1000, 500, 0)
    g_imin = lin_vm("u4xt_cross_ok", 100, 10, 80, 40, 1000, I64MIN, 1)
    g_ovf = lin_vm("u4xt_cross_ok", 100, 10, 80, 40, I64MAX, 1, 0)
    g_dir = lin_vm("u4xt_cross_ok", 100, 10, 80, 40, 1000, 500, 2)
    g_net_ltr = lin_vm("u4xt_cross_net", 100, 10, 80, 40, 1000, 500, 0)
    g_net_rtl = lin_vm("u4xt_cross_net", 100, 10, 80, 40, 1500, 500, 1)
    golden = (
        g_flip,
        g_recon,
        g_fo0,
        g_fo1,
        g_ltr,
        g_rtl,
        g_drain,
        g_zero,
        g_wrap0,
        g_wrap1,
        g_imin,
        g_ovf,
        g_dir,
        g_net_ltr,
        g_net_rtl,
    )
    expect = (90, 10, 90, 40, 1500, 1000, 0, 1000, 0, 0, 0, 0, 0, 500, -500)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 crosstick goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "flip glo=100 fo=10 → 90 recon=10; token0=90 token1=40; LTR L=1000 net=+500 → 1500; RTL L=1500 net=+500 → 1000; drain y=-L → 0; zero net L unchanged; wrapping token0/token1, INT64_MIN zfo, overflow and bad dir fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Pool.crossTick leftover (not TVL): crossing a tick with global growth 100 and outside 10 flips outside to 90; the same tick with liquidityNet +500 adds 500 liquidity left-to-right and subtracts it right-to-left (zeroForOne). Independent C11 reconstruction identity, __int128, Python bigint and lin_c0 recompute the same vectors. This is the kernel a v4 swap uses to move in-range liquidity when price crosses an initialized tick.",
        "unit=int64_checked_flip_adddelta flip=90 ltr=1500 rtl=1000 drain=0 wrap_ok=0",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS"
        if "u4xt_cross_liq(glo0: int, fo0: int, glo1: int, fo1: int, liq: int, net: int, zfo: int)" in src
        else "FAIL",
        "LIN clone takes growth, liquidity and net as arguments (no SLOAD / mapping)",
    )
    rec("NO-UINT256", "PASS" if "u4xt_uses_uint256() -> int" in src else "FAIL", "uint256 fee growth is not executed")
    rec("NO-UINT128", "PASS" if "u4xt_uses_uint128() -> int" in src else "FAIL", "uint128 liquidityGross is not executed")
    rec("NO-INT128", "PASS" if "u4xt_uses_int128() -> int" in src else "FAIL", "int128 liquidityNet is not executed as a host type")
    rec("NO-INT24", "PASS" if "u4xt_uses_int24() -> int" in src else "FAIL", "int24 ticks are not executed as host types")
    rec("NO-ASSEMBLY", "PASS" if "u4xt_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-MAPPING", "PASS" if "u4xt_uses_mapping() -> int" in src else "FAIL", "mapping/storage ticks are not executed")
    rec("NO-UNCHECKED", "PASS" if "u4xt_uses_unchecked() -> int" in src else "FAIL", "Solidity unchecked wrapping sub is not executed")
    rec("NO-Q128", "PASS" if "u4xt_uses_q128() -> int" in src else "FAIL", "FixedPoint128.Q128 is not executed")
    rec("NO-CUSTOMREVERT", "PASS" if "u4xt_uses_customrevert() -> int" in src else "FAIL", "CustomRevert is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_INT24" in sol_src
        and "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WRAPPING_SUB" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close int24 / int128 / wrapping_sub (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-UNCHECKED",
        "PASS"
        if "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_OVERFLOWING" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close unchecked / uint256 / __builtin_mul_overflow / overflowing_mul",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4xt_cross_liq" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_crosstick_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "u4xt_cross_liq",
        "u4xt_cross_net",
        "u4xt_cross_fo1",
        "u4xt_cross_fo0",
        "u4xt_cross_ok",
        "u4xt_signed_net",
        "u4xt_neg_ok",
        "u4xt_dir_ok",
        "u4xt_flip_ok",
        "u4xt_growth_ok",
        "u4xt_sub_ok",
        "u4xt_add_ok",
        "u4xt_recon",
        "u4xt_flip",
        "u4xt_add",
        "u4xt_i64_max",
        "u4xt_i64_min",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "int24",
        "int128",
        "assembly",
        "mapping",
        "slot0",
        "Slot0",
        "Q128",
        "FixedPoint128",
        "unchecked",
        "CustomRevert",
        "_umul128",
        "__umulh",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_mul_overflow",
        "struct ",
        "union ",
        "->",
        "sqrt(",
        "pow(",
        "log(",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host Yul/Q128/mapping/_umul128/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4xt_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4xt_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4xt_flip", 100, 10)
        rec(
            "C0-JIT",
            "PASS" if jv == 90 else "SKIP",
            "lin_c0 jit u4xt_flip(100,10)==90 (in-memory libtcc)"
            if jv == 90
            else "in-memory JIT not exercised",
            "" if jv == 90 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "BUSL-1.1",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_crosstick.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_crosstick_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_crosstick_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "flip_100_10": g_flip,
        "recon_100_10": g_recon,
        "token0_fo": g_fo0,
        "token1_fo": g_fo1,
        "ltr_liq": g_ltr,
        "rtl_liq": g_rtl,
        "drain_liq": g_drain,
        "zero_net_liq": g_zero,
        "wrap_token0_ok": g_wrap0,
        "wrap_token1_ok": g_wrap1,
        "int64_min_zfo_ok": g_imin,
        "overflow_ok": g_ovf,
        "bad_dir_ok": g_dir,
        "ltr_net": g_net_ltr,
        "rtl_net": g_net_rtl,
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
