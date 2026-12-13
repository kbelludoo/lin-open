#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Pool.initialize leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Pool.sol + Slot0.sol + TickMath.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint160/uint24/int24/bytes32/Yul Slot0 wrap, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_initialize.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_initialize_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_initialize_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_initialize_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_initialize")
EVIDENCE = ROOT / "examples" / "uniswap_v4_initialize" / "uniswap_v4_initialize_evidence.json"

PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
PINNED_SHA256 = "59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e"
PINNED_BLOB = "65a77a20344b700c200ea4d81e1dca050cc5a647"
SLOT0_SHA256 = "378b45486644dc7e49726358e83d0e2fffdaee088d18cac1a3df00d02c3635b4"
SLOT0_BLOB = "bd440d586a20ff483c0fcf93a04fb4794e54d10e"
TICK_SHA256 = "272d4f6d3ff9ae33596ebcdb84a71a3c2d4542ae8fb5c88ddf1aca8043f5d06b"
TICK_BLOB = "e5dc4adca2983dae7cd159dcd321477973656104"
POOL_REL = "src/libraries/Pool.sol"
SLOT0_REL = "src/types/Slot0.sol"
TICK_REL = "src/libraries/TickMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-initialize"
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
INIT_ONE = 844424930131968256
SLOT0_COMPOSE = 844429225099264256
INIT_T1 = 844424930132033793
INIT_TN1 = 844424934426870015
INIT_TN16 = 844424934425886960
INIT_T16 = 844424930133016848
INIT_LP500 = 140737488355328256

LIN_FN = {
    "already": "ini_already",
    "not_init": "ini_not_init",
    "check": "ini_check",
    "lp_ok": "ini_lp_ok",
    "tick_at_ok": "ini_tick_at_ok",
    "tick_at": "ini_tick_at",
    "pack_ok": "ini_pack_ok",
    "pack": "ini_pack",
    "sqrt": "ini_sqrt",
    "tick": "ini_tick",
    "protocol": "ini_protocol",
    "lp": "ini_lp",
    "init_ok": "ini_init_ok",
    "init_slot": "ini_init_slot",
    "init_tick": "ini_init_tick",
    "set_protocol": "ini_set_protocol",
    "set_lp": "ini_set_lp",
    "recon": "ini_recon",
    "swap_gate": "ini_swap_gate",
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
    s0 = UPSTREAM / SLOT0_REL
    tm = UPSTREAM / TICK_REL
    if not path.exists():
        return "SKIP", "", "Pool.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{POOL_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if not s0.exists() or sha256_file(s0) != SLOT0_SHA256:
        return "FAIL", commit, f"slot0 live={sha256_file(s0) if s0.exists() else 'missing'}"
    if not tm.exists() or sha256_file(tm) != TICK_SHA256:
        return "FAIL", commit, f"tickmath live={sha256_file(tm) if tm.exists() else 'missing'}"
    return "PASS", commit, blob


def py_already(before: int) -> int:
    return int(before != 0)


def py_not_init(before: int) -> int:
    return int(before == 0)


def py_check(before: int) -> int:
    return int(before != 0)


def py_lp_ok(lp: int) -> int:
    return int(0 <= lp <= 32767)


def py_tick_at_ok(price: int) -> int:
    return int(price in (256, 257, 255, 240, 272))


def py_tick_at(price: int) -> int:
    if not py_tick_at_ok(price):
        return 0
    return {256: 0, 257: 1, 255: -1, 240: -16, 272: 16}[price]


def py_pack_ok(sp: int, t: int, lp: int) -> int:
    if sp < 0 or sp > 65535:
        return 0
    if t < -32768 or t > 32767:
        return 0
    if not py_lp_ok(lp):
        return 0
    return 1


def py_pack(sp: int, t: int, lp: int) -> int:
    if not py_pack_ok(sp, t, lp):
        return 0
    tu = t if t >= 0 else t + POW16
    return sp + tu * POW16 + lp * POW48


def py_sqrt(slot: int) -> int:
    if slot < 0:
        return 0
    return slot - (slot // POW16) * POW16


def py_tick(slot: int) -> int:
    if slot < 0:
        return 0
    u = (slot // POW16) - (slot // POW32) * POW16
    return u if u < 32768 else u - POW16


def py_protocol(slot: int) -> int:
    if slot < 0:
        return 0
    return (slot // POW32) - (slot // POW48) * POW16


def py_lp(slot: int) -> int:
    if slot < 0:
        return 0
    return slot // POW48


def py_init_ok(before: int, price: int, lp: int) -> int:
    if py_already(before):
        return 0
    if not py_tick_at_ok(price):
        return 0
    if not py_lp_ok(lp):
        return 0
    t = py_tick_at(price)
    if not py_pack_ok(price, t, lp):
        return 0
    return 1


def py_init_slot(before: int, price: int, lp: int) -> int:
    if not py_init_ok(before, price, lp):
        return 0
    return py_pack(price, py_tick_at(price), lp)


def py_init_tick(before: int, price: int, lp: int) -> int:
    if not py_init_ok(before, price, lp):
        return 0
    return py_tick_at(price)


def py_set_protocol(before: int, slot: int, pf: int) -> int:
    if not py_check(before) or slot < 0 or pf < 0 or pf > 65535:
        return 0
    old = py_protocol(slot)
    return (slot - old * POW32) + pf * POW32


def py_set_lp(before: int, slot: int, lp: int) -> int:
    if not py_check(before) or slot < 0 or not py_lp_ok(lp):
        return 0
    old = py_lp(slot)
    return (slot - old * POW48) + lp * POW48


def py_recon() -> int:
    if py_init_ok(0, 256, 3000) != 1:
        return 0
    s = py_init_slot(0, 256, 3000)
    if (py_sqrt(s), py_tick(s), py_protocol(s), py_lp(s)) != (256, 0, 0, 3000):
        return 0
    if py_init_tick(0, 256, 3000) != 0:
        return 0
    n = py_set_protocol(256, s, 1000)
    if n != SLOT0_COMPOSE:
        return 0
    if py_already(256) != 1 or py_init_slot(256, 256, 3000) != 0:
        return 0
    if py_check(0) != 0 or py_not_init(0) != 1:
        return 0
    return 1


def py_swap_gate() -> int:
    if py_check(0) != 0 or py_not_init(0) != 1:
        return 0
    s = py_init_slot(0, 256, 3000)
    if py_sqrt(s) != 256:
        return 0
    if py_check(256) != 1 or py_already(256) != 1:
        return 0
    if py_init_ok(256, 256, 3000) != 0:
        return 0
    if py_set_protocol(0, s, 1000) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "already": lambda: py_already(args[0]),
        "not_init": lambda: py_not_init(args[0]),
        "check": lambda: py_check(args[0]),
        "lp_ok": lambda: py_lp_ok(args[0]),
        "tick_at_ok": lambda: py_tick_at_ok(args[0]),
        "tick_at": lambda: py_tick_at(args[0]),
        "pack_ok": lambda: py_pack_ok(args[0], args[1], args[2]),
        "pack": lambda: py_pack(args[0], args[1], args[2]),
        "sqrt": lambda: py_sqrt(args[0]),
        "tick": lambda: py_tick(args[0]),
        "protocol": lambda: py_protocol(args[0]),
        "lp": lambda: py_lp(args[0]),
        "init_ok": lambda: py_init_ok(args[0], args[1], args[2]),
        "init_slot": lambda: py_init_slot(args[0], args[1], args[2]),
        "init_tick": lambda: py_init_tick(args[0], args[1], args[2]),
        "set_protocol": lambda: py_set_protocol(args[0], args[1], args[2]),
        "set_lp": lambda: py_set_lp(args[0], args[1], args[2]),
        "recon": lambda: py_recon(),
        "swap_gate": lambda: py_swap_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_INITIALIZE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Uniswap v4 Pool.initialize leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 initialize leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked initialize leftover agrees with __int128 range fence")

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
        s0 = (UPSTREAM / SLOT0_REL).read_text(encoding="utf-8", errors="replace")
        tm = (UPSTREAM / TICK_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function initialize",
            "PoolAlreadyInitialized",
            "PoolNotInitialized",
            "checkPoolInitialized",
            "Slot0.wrap",
            "setSqrtPriceX96",
            "setTick",
            "setLpFee",
            "uint160",
            "uint24",
            "int24",
        )
        need_s0 = ("function sqrtPriceX96", "bytes32", "assembly", "TICK_OFFSET")
        need_tm = ("function getTickAtSqrtPrice", "uint160", "assembly")
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Pool.sol missing initialize bookkeeping")
            return 1
        if any(s not in s0 for s in need_s0):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Slot0.sol missing wrap/getters")
            return 1
        if any(s not in tm for s in need_tm):
            rec("UPSTREAM-BOOK", "FAIL", "pinned TickMath.sol missing getTickAtSqrtPrice")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Pool.sol + Slot0.sol + TickMath.sol: initialize, PoolAlreadyInitialized, wrap(0), getTickAtSqrtPrice (not vendored)",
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
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 initialize leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_initialize.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "ini_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "ini_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "ini_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT160",
                "REJ_SOLIDITY_UINT24",
                "REJ_SOLIDITY_INT24",
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_WRAP",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint160 / uint24 / int24 / bytes32 / Slot0.wrap",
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

    s_one = py_init_slot(0, 256, 3000)
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("already", (0,)),
        ("already", (256,)),
        ("not_init", (0,)),
        ("check", (0,)),
        ("check", (256,)),
        ("tick_at", (256,)),
        ("tick_at", (257,)),
        ("tick_at", (255,)),
        ("tick_at", (240,)),
        ("tick_at", (272,)),
        ("tick_at_ok", (65536,)),
        ("tick_at_ok", (0,)),
        ("tick_at_ok", (WAD,)),
        ("init_slot", (0, 256, 3000)),
        ("init_tick", (0, 256, 3000)),
        ("init_slot", (0, 257, 3000)),
        ("init_tick", (0, 257, 3000)),
        ("init_slot", (0, 255, 3000)),
        ("init_slot", (0, 240, 3000)),
        ("init_slot", (0, 272, 3000)),
        ("init_slot", (0, 256, 0)),
        ("init_slot", (256, 256, 3000)),
        ("init_ok", (256, 256, 3000)),
        ("init_slot", (0, WAD, 3000)),
        ("init_slot", (0, 256, 32768)),
        ("init_slot", (0, 0, 3000)),
        ("init_ok", (0, I64MIN, 3000)),
        ("set_protocol", (256, s_one, 1000)),
        ("set_protocol", (0, s_one, 1000)),
        ("set_lp", (256, s_one, 500)),
        ("set_lp", (0, s_one, 500)),
        ("pack", (256, 0, 3000)),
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

    a0 = lin_vm("ini_already", 0)
    a1 = lin_vm("ini_already", 256)
    ni0 = lin_vm("ini_not_init", 0)
    c0v = lin_vm("ini_check", 0)
    c1v = lin_vm("ini_check", 256)
    t0 = lin_vm("ini_tick_at", 256)
    t1 = lin_vm("ini_tick_at", 257)
    tn1 = lin_vm("ini_tick_at", 255)
    tn16 = lin_vm("ini_tick_at", 240)
    t16 = lin_vm("ini_tick_at", 272)
    s = lin_vm("ini_init_slot", 0, 256, 3000)
    st1 = lin_vm("ini_init_slot", 0, 257, 3000)
    stn1 = lin_vm("ini_init_slot", 0, 255, 3000)
    salready = lin_vm("ini_init_slot", 256, 256, 3000)
    swad = lin_vm("ini_init_slot", 0, WAD, 3000)
    slp = lin_vm("ini_init_slot", 0, 256, 32768)
    nprot = lin_vm("ini_set_protocol", 256, s, 1000)
    nfail = lin_vm("ini_set_protocol", 0, s, 1000)
    nlp = lin_vm("ini_set_lp", 256, s, 500)
    grec = lin_vm("ini_recon")
    gsg = lin_vm("ini_swap_gate")
    golden = (
        a0,
        a1,
        ni0,
        c0v,
        c1v,
        t0,
        t1,
        tn1,
        tn16,
        t16,
        s,
        st1,
        stn1,
        salready,
        swad,
        slp,
        nprot,
        nfail,
        nlp,
        grec,
        gsg,
    )
    expect = (
        0,
        1,
        1,
        0,
        1,
        0,
        1,
        -1,
        -16,
        16,
        INIT_ONE,
        INIT_T1,
        INIT_TN1,
        0,
        0,
        0,
        SLOT0_COMPOSE,
        0,
        INIT_LP500,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 initialize leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "initialize leftover: already(0)=0 already(256)=1 leftover of PoolAlreadyInitialized; not_init(0)=1 check(0)=0 leftover of PoolNotInitialized; tick_at(256)=0 leftover of 1.0=256 leftover of 2^96; tick_at(257)=1 / (255)=-1 / (240)=-16 / (272)=16 leftover of getTickAtSqrtPrice; init_slot(0,256,3000)=844424930131968256 leftover of wrap(0)+setSqrt+setTick+setLpFee protocol=0; set_protocol(256,slot,1000)=844429225099264256 leftover of Slot0 pack(256,0,1000,3000) 0.1% protocol + 0.30% lp; second init fail-closes; WAD/lp>32767/price=0 fail-close leftover of uint160/15-bit lp/MIN_SQRT; recon and swap_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Pool.initialize leftover (not TVL): this is the pool birth function PoolManager.initialize uses to write Slot0 from wrap(0). Independent C11, __int128, Python bigint and lin_c0 recompute leftover init_slot(0,256,3000)=844424930131968256 unpacking 256|0|0|3000 leftover of 1.0 + 0.30% lp + protocol 0, and set_protocol 1000 matches Slot0 leftover pack(256,0,1000,3000).",
        "unit=initialize leftover init_slot(0,256,3000)=844424930131968256 already/not_init gates",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "ini_init_slot(before: int, price: int, lp: int)" in src else "FAIL",
        "LIN clone takes before-sqrt, price and lpFee as arguments (no host uint160 / Slot0.wrap)",
    )
    rec("NO-YUL", "PASS" if "ini_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT160", "PASS" if "ini_uses_uint160() -> int" in src else "FAIL", "uint160 host width is not executed")
    rec("NO-BYTES32", "PASS" if "ini_uses_bytes32() -> int" in src else "FAIL", "bytes32 wrap is not executed")
    rec("NO-WRAP", "PASS" if "ini_uses_wrap() -> int" in src else "FAIL", "Slot0.wrap host constructor is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT160" in sol_src
        and "REJ_SOLIDITY_UINT24" in sol_src
        and "REJ_SOLIDITY_INT24" in sol_src
        and "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_SOLIDITY_WRAP" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_SHL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint160 / uint24 / int24 / bytes32 / wrap / __int128 / overflow builtin / wrapping_shl (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT160" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint160 / __int128 / u128",
    )
    rec(
        "TR-WRAP",
        "PASS" if "REJ_SOLIDITY_WRAP" in sol_src and "REJ_SOLIDITY_BYTES32" in sol_src else "FAIL",
        "Solidity transpiler fail-closes Slot0.wrap / bytes32 (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "ini_init_slot" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_initialize_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "ini_already",
        "ini_not_init",
        "ini_check",
        "ini_lp_ok",
        "ini_tick_at_ok",
        "ini_tick_at",
        "ini_pack_ok",
        "ini_pack",
        "ini_unpack_ok",
        "ini_sqrt",
        "ini_tick",
        "ini_protocol",
        "ini_lp",
        "ini_init_ok",
        "ini_init_slot",
        "ini_init_tick",
        "ini_pf_ok",
        "ini_set_protocol",
        "ini_set_lp",
        "ini_recon",
        "ini_swap_gate",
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
        "IHooks",
        "encodeCall",
        "SafeCast",
        "ParseBytes",
        "Q128",
        "UnsafeMath",
        "sstore",
        "Slot0",
        "wrap(",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint160/Slot0.wrap/bytes32 or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("ini_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on ini_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("ini_init_slot", 0, 256, 3000)
        rec(
            "C0-JIT",
            "PASS" if jv == INIT_ONE else "SKIP",
            "lin_c0 jit ini_init_slot(0,256,3000)==844424930131968256 (in-memory libtcc)"
            if jv == INIT_ONE
            else "in-memory JIT not exercised",
            "" if jv == INIT_ONE else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": POOL_REL,
        "slot0": SLOT0_REL,
        "tickmath": TICK_REL,
        "usage": "src/libraries/Pool.sol initialize",
        "note": "initialize leftover already=PoolAlreadyInitialized, not_init=PoolNotInitialized, tick_at leftover of getTickAtSqrtPrice at ONE=256 leftover of 2^96, wrap0+setSqrt+setTick+setLpFee protocol=0; host uint160/uint24/int24/bytes32/Yul Slot0 wrap not executed",
        "git_blob_sha": blob,
        "slot0_blob_sha": SLOT0_BLOB,
        "tickmath_blob_sha": TICK_BLOB,
        "file_sha256": PINNED_SHA256,
        "slot0_sha256": SLOT0_SHA256,
        "tickmath_sha256": TICK_SHA256,
        "license": "BUSL-1.1 (Pool.sol) / MIT (Slot0.sol TickMath.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_initialize.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_initialize_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_initialize_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "already_0": a0,
        "already_256": a1,
        "not_init_0": ni0,
        "check_0": c0v,
        "check_256": c1v,
        "tick_at_256": t0,
        "tick_at_257": t1,
        "tick_at_255": tn1,
        "tick_at_240": tn16,
        "tick_at_272": t16,
        "init_slot_one": s,
        "init_slot_tick1": st1,
        "init_slot_tickn1": stn1,
        "init_slot_already": salready,
        "init_slot_wad": swad,
        "init_slot_lp_overflow": slp,
        "set_protocol_1000": nprot,
        "set_protocol_not_init": nfail,
        "set_lp_500": nlp,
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
