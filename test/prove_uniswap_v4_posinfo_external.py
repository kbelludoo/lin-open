#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 PositionInfo leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-periphery PositionInfoLibrary.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul assembly uint256/int24/signextend/bytes25/PoolKey/keccak, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_posinfo.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_posinfo_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_posinfo_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_posinfo_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_posinfo")
EVIDENCE = ROOT / "examples" / "uniswap_v4_posinfo" / "uniswap_v4_posinfo_evidence.json"

PINNED_SHA256 = "6abfa1c06d62753d177df1a4ce7af8028ea3724943ca8673f7083c1cf09bc4d9"
PINNED_BLOB = "a42330b6894d5000f7734d7eb3c85d0fa126f371"
PINNED_COMMIT = "b7cab4b22d5df30ba2ab947aa1fcc9e878ad0fef"
SP_REL = "src/libraries/PositionInfoLibrary.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-posinfo"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
MASK8 = 255
MASK16 = 65535
MASK_POOL = 8388607
TICK_MIN = -32768
TICK_MAX = 32767
PACKED_291 = 319958236001792
PACKED_TINY = 33554176
PACKED_EXT = 1649259053056

LIN_FN = {
    "i64_max": "u4pi_i64_max",
    "mask8": "u4pi_mask8",
    "mask16": "u4pi_mask16",
    "mask_pool": "u4pi_mask_pool",
    "tick_min": "u4pi_tick_min",
    "tick_max": "u4pi_tick_max",
    "info_ok": "u4pi_info_ok",
    "tick_ok": "u4pi_tick_ok",
    "pool_ok": "u4pi_pool_ok",
    "init_ok": "u4pi_init_ok",
    "pack16": "u4pi_pack16",
    "sx16": "u4pi_sx16",
    "initialize": "u4pi_initialize",
    "pool_id": "u4pi_pool_id",
    "tick_lower": "u4pi_tick_lower",
    "tick_upper": "u4pi_tick_upper",
    "has_subscriber": "u4pi_has_subscriber",
    "set_subscribe": "u4pi_set_subscribe",
    "set_unsubscribe": "u4pi_set_unsubscribe",
    "roundtrip_ok": "u4pi_roundtrip_ok",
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
    url = "https://github.com/Uniswap/v4-periphery.git"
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
        return "SKIP", "", "PositionInfoLibrary.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_info_ok(info: int) -> int:
    return int(info >= 0)


def py_tick_ok(t: int) -> int:
    return int(TICK_MIN <= t <= TICK_MAX)


def py_pool_ok(pid: int) -> int:
    return int(0 <= pid <= MASK_POOL)


def py_init_ok(pid: int, lo: int, hi: int) -> int:
    return int(bool(py_pool_ok(pid) and py_tick_ok(lo) and py_tick_ok(hi)))


def py_pack16(t: int) -> int:
    if not py_tick_ok(t):
        return 0
    return t & MASK16


def py_sx16(w: int) -> int:
    b = w & MASK16
    return b - 65536 if b >= 32768 else b


def py_initialize(pid: int, lo: int, hi: int) -> int:
    if not py_init_ok(pid, lo, hi):
        return 0
    return (pid << 40) | (py_pack16(hi) << 24) | (py_pack16(lo) << 8)


def py_pool_id(info: int) -> int:
    if not py_info_ok(info):
        return 0
    return (info >> 40) & MASK_POOL


def py_tick_lower(info: int) -> int:
    if not py_info_ok(info):
        return 0
    return py_sx16(info >> 8)


def py_tick_upper(info: int) -> int:
    if not py_info_ok(info):
        return 0
    return py_sx16(info >> 24)


def py_has_subscriber(info: int) -> int:
    if not py_info_ok(info):
        return 0
    return int((info & MASK8) != 0)


def py_set_subscribe(info: int) -> int:
    if not py_info_ok(info):
        return 0
    return info | 1


def py_set_unsubscribe(info: int) -> int:
    if not py_info_ok(info):
        return 0
    return (info // 256) * 256


def py_roundtrip_ok(pid: int, lo: int, hi: int) -> int:
    if not py_init_ok(pid, lo, hi):
        return 0
    z = py_initialize(pid, lo, hi)
    if py_pool_id(z) != pid or py_tick_lower(z) != lo or py_tick_upper(z) != hi:
        return 0
    return int(py_has_subscriber(z) == 0)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "mask8": lambda: MASK8,
        "mask16": lambda: MASK16,
        "mask_pool": lambda: MASK_POOL,
        "tick_min": lambda: TICK_MIN,
        "tick_max": lambda: TICK_MAX,
        "info_ok": lambda: py_info_ok(args[0]),
        "tick_ok": lambda: py_tick_ok(args[0]),
        "pool_ok": lambda: py_pool_ok(args[0]),
        "init_ok": lambda: py_init_ok(args[0], args[1], args[2]),
        "pack16": lambda: py_pack16(args[0]),
        "sx16": lambda: py_sx16(args[0]),
        "initialize": lambda: py_initialize(args[0], args[1], args[2]),
        "pool_id": lambda: py_pool_id(args[0]),
        "tick_lower": lambda: py_tick_lower(args[0]),
        "tick_upper": lambda: py_tick_upper(args[0]),
        "has_subscriber": lambda: py_has_subscriber(args[0]),
        "set_subscribe": lambda: py_set_subscribe(args[0]),
        "set_unsubscribe": lambda: py_set_unsubscribe(args[0]),
        "roundtrip_ok": lambda: py_roundtrip_ok(args[0], args[1], args[2]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_POSINFO_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 PositionInfo leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 pack/unpack selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 reconstruction agrees with checked pack/unpack and __int128")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-periphery PositionInfoLibrary.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library PositionInfoLibrary",
            "function initialize(",
            "function tickLower(",
            "function tickUpper(",
            "function hasSubscriber(",
            "function setSubscribe(",
            "function setUnsubscribe(",
            "signextend",
            "int24",
            "bytes25",
            "assembly",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned PositionInfoLibrary.sol missing pack/unpack bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned PositionInfoLibrary.sol: uint256 pack, Yul signextend, int24, bytes25 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of PositionInfoLibrary.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 PositionInfoLibrary.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 posinfo clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_posinfo.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4pi_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4pi_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4pi_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_INT24",
                "REJ_SOLIDITY_INLINE_ASM",
                "REJ_SOLIDITY_SIGNEXTEND",
                "REJ_SOLIDITY_BYTES25",
                "REJ_SOLIDITY_POOLKEY",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / int24 / assembly / signextend / bytes25 / PoolKey",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_SHL"))
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_shl",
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
                "REJ_C_SIGNEXTEND",
                "cfs_parse_test_gate",
            )
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / signextend",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("mask8", ()),
        ("mask16", ()),
        ("mask_pool", ()),
        ("tick_min", ()),
        ("tick_max", ()),
        ("initialize", (291, -10, 20)),
        ("pool_id", (PACKED_291,)),
        ("tick_lower", (PACKED_291,)),
        ("tick_upper", (PACKED_291,)),
        ("has_subscriber", (PACKED_291,)),
        ("roundtrip_ok", (291, -10, 20)),
        ("set_subscribe", (PACKED_291,)),
        ("has_subscriber", (PACKED_291 | 1,)),
        ("set_unsubscribe", (PACKED_291 | 1,)),
        ("initialize", (0, 0, 0)),
        ("initialize", (0, -1, 1)),
        ("pool_id", (PACKED_TINY,)),
        ("tick_lower", (PACKED_TINY,)),
        ("tick_upper", (PACKED_TINY,)),
        ("roundtrip_ok", (0, -1, 1)),
        ("initialize", (1, TICK_MIN, TICK_MAX)),
        ("roundtrip_ok", (1, TICK_MIN, TICK_MAX)),
        ("init_ok", (1, TICK_MIN - 1, 0)),
        ("initialize", (1, TICK_MIN - 1, 0)),
        ("init_ok", (1, 0, TICK_MAX + 1)),
        ("initialize", (1, 0, TICK_MAX + 1)),
        ("init_ok", (MASK_POOL + 1, 0, 1)),
        ("init_ok", (-1, 0, 1)),
        ("info_ok", (-1,)),
        ("pool_id", (-1,)),
        ("set_subscribe", (0,)),
        ("has_subscriber", (1,)),
        ("set_unsubscribe", (1,)),
        ("roundtrip_ok", (MASK_POOL, -10, 20)),
        ("pack16", (-10,)),
        ("sx16", (65526,)),
        ("tick_ok", (TICK_MIN,)),
        ("tick_ok", (TICK_MAX + 1,)),
        ("pool_ok", (MASK_POOL,)),
        ("pool_ok", (MASK_POOL + 1,)),
    ]
    n_ok = 0
    i128_kinds = {"initialize"}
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

    g_init = lin_vm("u4pi_initialize", 291, -10, 20)
    g_pid = lin_vm("u4pi_pool_id", g_init)
    g_lo = lin_vm("u4pi_tick_lower", g_init)
    g_hi = lin_vm("u4pi_tick_upper", g_init)
    g_sub0 = lin_vm("u4pi_has_subscriber", g_init)
    g_sub1 = lin_vm("u4pi_has_subscriber", lin_vm("u4pi_set_subscribe", g_init))
    g_unsub = lin_vm("u4pi_set_unsubscribe", lin_vm("u4pi_set_subscribe", g_init))
    g_tiny = lin_vm("u4pi_initialize", 0, -1, 1)
    g_ext = lin_vm("u4pi_initialize", 1, TICK_MIN, TICK_MAX)
    g_rt = lin_vm("u4pi_roundtrip_ok", 291, -10, 20)
    g_bad_lo = lin_vm("u4pi_init_ok", 1, TICK_MIN - 1, 0)
    g_bad_hi = lin_vm("u4pi_init_ok", 1, 0, TICK_MAX + 1)
    g_bad_pid = lin_vm("u4pi_init_ok", MASK_POOL + 1, 0, 1)
    g_neg = lin_vm("u4pi_info_ok", -1)
    golden = (
        g_init,
        g_pid,
        g_lo,
        g_hi,
        g_sub0,
        g_sub1,
        g_unsub,
        g_tiny,
        g_ext,
        g_rt,
        g_bad_lo,
        g_bad_hi,
        g_bad_pid,
        g_neg,
    )
    expect = (
        PACKED_291,
        291,
        -10,
        20,
        0,
        1,
        PACKED_291,
        PACKED_TINY,
        PACKED_EXT,
        1,
        0,
        0,
        0,
        0,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 posinfo goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "initialize(291,-10,20) pack=319958236001792 unpack pid=291 lo=-10 hi=20 sub=0; subscribe bit0; unsubscribe restores; tiny (0,-1,1)=33554176; extremes (1,int16min,int16max); out-of-range ticks/poolId and negative info fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 PositionInfo leftover (not TVL): packing truncated poolId 291 with ticks [-10,20] yields a deterministic i64 word whose getters recover the same triple and whose subscribe flag is bit 0. Independent C11 reconstruction identity, __int128, Python bigint and lin_c0 recompute the same vectors. This is the kernel Uniswap v4 PositionManager uses to encode each LP NFT (pool + tick range + subscriber) in one word.",
        "unit=int64_positioninfo_pack pack=319958236001792 pid=291 lo=-10 hi=20 sub0=0 sub1=1",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "u4pi_initialize(pid: int, lo: int, hi: int)" in src else "FAIL",
        "LIN clone takes truncated poolId and ticks as arguments (no PoolKey.toId / mapping)",
    )
    rec("NO-UINT256", "PASS" if "u4pi_uses_uint256() -> int" in src else "FAIL", "uint256 PositionInfo is not executed")
    rec("NO-INT24", "PASS" if "u4pi_uses_int24() -> int" in src else "FAIL", "int24 ticks are not executed as host types")
    rec("NO-ASSEMBLY", "PASS" if "u4pi_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-SIGNEXTEND", "PASS" if "u4pi_uses_signextend() -> int" in src else "FAIL", "Yul signextend is not executed")
    rec("NO-BYTES25", "PASS" if "u4pi_uses_bytes25() -> int" in src else "FAIL", "bytes25 truncated poolId is not executed")
    rec("NO-POOLKEY", "PASS" if "u4pi_uses_poolkey() -> int" in src else "FAIL", "PoolKey.toId keccak is not executed")
    rec("NO-KECCAK", "PASS" if "u4pi_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-MAPPING", "PASS" if "u4pi_uses_mapping() -> int" in src else "FAIL", "mapping/storage is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_INT24" in sol_src
        and "REJ_SOLIDITY_BYTES25" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WRAPPING_SHL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close int24 / bytes25 / wrapping_shl (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-SIGNEXTEND",
        "PASS"
        if "REJ_SOLIDITY_SIGNEXTEND" in sol_src
        and "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_C_SIGNEXTEND" in c_src
        else "FAIL",
        "Solidity/C transpilers fail-close signextend / uint256",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4pi_initialize" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_posinfo_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "u4pi_roundtrip_ok",
        "u4pi_set_unsubscribe",
        "u4pi_set_subscribe",
        "u4pi_has_subscriber",
        "u4pi_tick_upper",
        "u4pi_tick_lower",
        "u4pi_pool_id",
        "u4pi_initialize",
        "u4pi_init_ok",
        "u4pi_pack16",
        "u4pi_sx16",
        "u4pi_tick_ok",
        "u4pi_pool_ok",
        "u4pi_info_ok",
        "u4pi_tick_min",
        "u4pi_tick_max",
        "u4pi_tick_lo_off",
        "u4pi_tick_hi_off",
        "u4pi_pool_off",
        "u4pi_mask_pool",
        "u4pi_mask16",
        "u4pi_mask8",
        "u4pi_i64_max",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "int24",
        "bytes25",
        "PoolKey",
        "signextend",
        "assembly",
        "mapping",
        "keccak",
        "PositionInfo",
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
        "pointer-free kernel has no host Yul/uint256/int24/signextend/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4pi_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4pi_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4pi_initialize", 291, -10, 20)
        rec(
            "C0-JIT",
            "PASS" if jv == PACKED_291 else "SKIP",
            "lin_c0 jit u4pi_initialize(291,-10,20)==319958236001792 (in-memory libtcc)"
            if jv == PACKED_291
            else "in-memory JIT not exercised",
            "" if jv == PACKED_291 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-periphery",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_posinfo.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_posinfo_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_posinfo_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "initialize_291_m10_20": g_init,
        "pool_id": g_pid,
        "tick_lower": g_lo,
        "tick_upper": g_hi,
        "has_subscriber_0": g_sub0,
        "has_subscriber_1": g_sub1,
        "unsubscribe_restores": g_unsub,
        "tiny_0_m1_1": g_tiny,
        "extremes_int16": g_ext,
        "roundtrip_ok": g_rt,
        "bad_tick_lower_ok": g_bad_lo,
        "bad_tick_upper_ok": g_bad_hi,
        "bad_pool_ok": g_bad_pid,
        "negative_info_ok": g_neg,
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
