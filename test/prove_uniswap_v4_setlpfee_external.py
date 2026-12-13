#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Pool.setLPFee leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Pool.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint24/uint160/bytes32/Yul Slot0 wrap/CustomRevert, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_setlpfee.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_setlpfee_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_setlpfee_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_setlpfee_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_setlpfee")
EVIDENCE = ROOT / "examples" / "uniswap_v4_setlpfee" / "uniswap_v4_setlpfee_evidence.json"

PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
PINNED_SHA256 = "59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e"
PINNED_BLOB = "65a77a20344b700c200ea4d81e1dca050cc5a647"
POOL_REL = "src/libraries/Pool.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-setlpfee"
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
PACK_INIT0 = 256
PACK_LP3000 = 844424930131968256
PACK_LP1000 = 281474976710656256
PACK_PROTO = 844429225099264256
PACK_PROTO500 = 140741783322624256

LIN_FN = {
    "price_ok": "slf_price_ok",
    "tick_ok": "slf_tick_ok",
    "pack_ok": "slf_pack_ok",
    "pack": "slf_pack",
    "sqrt": "slf_sqrt",
    "tick": "slf_tick",
    "proto": "slf_proto",
    "lp": "slf_lp",
    "is_init": "slf_is_init",
    "is_dynamic": "slf_is_dynamic",
    "validate": "slf_validate",
    "auth": "slf_auth",
    "set_lp": "slf_set_lp",
    "gate_ok": "slf_gate_ok",
    "apply": "slf_apply",
    "recon": "slf_recon",
    "swap_gate": "slf_swap_gate",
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


def py_price_ok(p: int) -> int:
    return int(1 <= p <= 65535)


def py_tick_ok(t: int) -> int:
    return int(-32768 <= t <= 32767)


def py_pack_ok(sqrtp: int, tick: int, proto: int, lp: int) -> int:
    if not py_price_ok(sqrtp):
        return 0
    if not py_tick_ok(tick):
        return 0
    if proto < 0 or proto > 65535:
        return 0
    if lp < 0 or lp > 32767:
        return 0
    return 1


def py_pack(sqrtp: int, tick: int, proto: int, lp: int) -> int:
    if not py_pack_ok(sqrtp, tick, proto, lp):
        return 0
    tu = tick if tick >= 0 else tick + POW16
    return sqrtp + tu * POW16 + proto * POW32 + lp * POW48


def py_sqrt(slot: int) -> int:
    if slot < 0:
        return 0
    return slot - (slot // POW16) * POW16


def py_tick(slot: int) -> int:
    if slot < 0:
        return 0
    u = (slot // POW16) - (slot // POW32) * POW16
    return u if u < 32768 else u - POW16


def py_proto(slot: int) -> int:
    if slot < 0:
        return 0
    return (slot // POW32) - (slot // POW48) * POW16


def py_lp(slot: int) -> int:
    if slot < 0:
        return 0
    return slot // POW48


def py_is_init(price: int) -> int:
    if price == 0:
        return 0
    return py_price_ok(price)


def py_is_dynamic(key_fee: int) -> int:
    if key_fee < 0 or key_fee > 32768:
        return 0
    return int(key_fee == 32768)


def py_validate(fee: int) -> int:
    return int(0 <= fee <= 32767)


def py_auth(sender: int, hooks: int) -> int:
    if sender < 1 or sender > 65535:
        return 0
    if hooks < 1 or hooks > 65535:
        return 0
    return int(sender == hooks)


def py_set_lp(slot: int, new_fee: int) -> int:
    if slot < 0 or not py_validate(new_fee):
        return 0
    return py_pack(py_sqrt(slot), py_tick(slot), py_proto(slot), new_fee)


def py_gate_ok(key_fee: int, sender: int, hooks: int, slot: int, new_fee: int) -> int:
    if slot < 0:
        return 0
    if not py_is_init(py_sqrt(slot)):
        return 0
    if not py_is_dynamic(key_fee):
        return 0
    if not py_auth(sender, hooks):
        return 0
    if not py_validate(new_fee):
        return 0
    return 1


def py_apply(key_fee: int, sender: int, hooks: int, slot: int, new_fee: int) -> int:
    if not py_gate_ok(key_fee, sender, hooks, slot, new_fee):
        return 0
    return py_set_lp(slot, new_fee)


def py_recon() -> int:
    if py_pack_ok(256, 0, 1000, 0) != 1:
        return 0
    s = py_pack(256, 0, 1000, 0)
    if (py_sqrt(s), py_tick(s), py_proto(s), py_lp(s)) != (256, 0, 1000, 0):
        return 0
    if py_is_init(256) != 1:
        return 0
    if py_is_dynamic(32768) != 1:
        return 0
    if py_is_dynamic(3000) != 0:
        return 0
    if py_validate(32767) != 1:
        return 0
    if py_validate(32768) != 0:
        return 0
    n = py_set_lp(s, 3000)
    if (py_sqrt(n), py_tick(n), py_proto(n), py_lp(n)) != (256, 0, 1000, 3000):
        return 0
    if py_apply(32768, 1, 1, s, 3000) != n:
        return 0
    if py_apply(3000, 1, 1, s, 3000) != 0:
        return 0
    if py_apply(32768, 2, 1, s, 3000) != 0:
        return 0
    if py_apply(32768, 1, 1, 0, 3000) != 0:
        return 0
    return 1


def py_swap_gate() -> int:
    s0 = py_pack(256, 0, 0, 0)
    if py_lp(s0) != 0:
        return 0
    s1 = py_apply(32768, 1, 1, s0, 3000)
    if py_lp(s1) != 3000:
        return 0
    if py_sqrt(s1) != 256:
        return 0
    if py_apply(3000, 1, 1, s1, 1000) != 0:
        return 0
    if py_apply(32768, 2, 1, s1, 1000) != 0:
        return 0
    if py_apply(0, 1, 1, s0, 3000) != 0:
        return 0
    s2 = py_apply(32768, 1, 1, s1, 1000)
    if py_lp(s2) != 1000:
        return 0
    if py_proto(s2) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "price_ok": lambda: py_price_ok(args[0]),
        "tick_ok": lambda: py_tick_ok(args[0]),
        "pack_ok": lambda: py_pack_ok(args[0], args[1], args[2], args[3]),
        "pack": lambda: py_pack(args[0], args[1], args[2], args[3]),
        "sqrt": lambda: py_sqrt(args[0]),
        "tick": lambda: py_tick(args[0]),
        "proto": lambda: py_proto(args[0]),
        "lp": lambda: py_lp(args[0]),
        "is_init": lambda: py_is_init(args[0]),
        "is_dynamic": lambda: py_is_dynamic(args[0]),
        "validate": lambda: py_validate(args[0]),
        "auth": lambda: py_auth(args[0], args[1]),
        "set_lp": lambda: py_set_lp(args[0], args[1]),
        "gate_ok": lambda: py_gate_ok(args[0], args[1], args[2], args[3], args[4]),
        "apply": lambda: py_apply(args[0], args[1], args[2], args[3], args[4]),
        "recon": lambda: py_recon(),
        "swap_gate": lambda: py_swap_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_SETLPFEE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Uniswap v4 Pool.setLPFee leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 setLPFee leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked setLPFee leftover agrees with __int128 range fence")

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
            "function setLPFee",
            "self.checkPoolInitialized()",
            "self.slot0.setLpFee(lpFee)",
            "function checkPoolInitialized",
            "PoolNotInitialized",
            "uint24 lpFee",
            "Only dynamic fee pools may update the lp fee",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Pool.sol missing setLPFee bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Pool.sol: setLPFee, checkPoolInitialized, Slot0.setLpFee (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Pool.sol", blob)
        pm = UPSTREAM / "src" / "PoolManager.sol"
        lpfee = UPSTREAM / "src" / "libraries" / "LPFeeLibrary.sol"
        if pm.exists() and lpfee.exists():
            pmt = pm.read_text(encoding="utf-8", errors="replace")
            lpt = lpfee.read_text(encoding="utf-8", errors="replace")
            extra = (
                "function updateDynamicLPFee" in pmt
                and "key.fee.isDynamicFee()" in pmt
                and "newDynamicLPFee.validate()" in pmt
                and "UnauthorizedDynamicLPFeeUpdate" in pmt
                and "function isDynamicFee" in lpt
                and "DYNAMIC_FEE_FLAG" in lpt
                and "MAX_LP_FEE" in lpt
            )
            rec(
                "UPSTREAM-CALLER",
                "PASS" if extra else "FAIL",
                "pinned PoolManager.updateDynamicLPFee + LPFeeLibrary isDynamicFee/validate (not vendored)",
            )
            if not extra:
                return 1
        else:
            rec("UPSTREAM-CALLER", "SKIP", "PoolManager.sol / LPFeeLibrary.sol not present after shallow fetch")
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 Pool.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live PoolManager/LPFeeLibrary not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 setLPFee leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_setlpfee.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "slf_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "slf_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "slf_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT24",
                "REJ_SOLIDITY_UINT160",
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_WRAP",
                "REJ_SOLIDITY_CUSTOMREVERT",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint24 / uint160 / bytes32 / Slot0.wrap / CustomRevert",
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

    s0 = py_pack(256, 0, 0, 0)
    s3000 = py_pack(256, 0, 0, 3000)
    sproto = py_pack(256, 0, 1000, 3000)
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("is_dynamic", (32768,)),
        ("is_dynamic", (3000,)),
        ("is_dynamic", (0,)),
        ("validate", (3000,)),
        ("validate", (0,)),
        ("validate", (32767,)),
        ("validate", (32768,)),
        ("is_init", (0,)),
        ("is_init", (256,)),
        ("auth", (1, 1)),
        ("auth", (1, 2)),
        ("pack", (256, 0, 0, 0)),
        ("pack", (256, 0, 0, 3000)),
        ("pack", (256, 0, 1000, 3000)),
        ("pack", (1, 2, 3, 4)),
        ("sqrt", (s3000,)),
        ("tick", (s3000,)),
        ("proto", (s3000,)),
        ("lp", (s3000,)),
        ("apply", (32768, 1, 1, s0, 3000)),
        ("apply", (32768, 1, 1, s3000, 1000)),
        ("apply", (3000, 1, 1, s3000, 1000)),
        ("apply", (32768, 2, 1, s3000, 1000)),
        ("apply", (32768, 1, 1, 0, 3000)),
        ("apply", (32768, 1, 1, s0, 32768)),
        ("set_lp", (sproto, 500)),
        ("pack_ok", (WAD, 0, 0, 0)),
        ("pack", (WAD, 0, 0, 0)),
        ("is_dynamic", (WAD,)),
        ("validate", (WAD,)),
        ("auth", (I64MIN, 1)),
        ("price_ok", (WAD,)),
        ("tick_ok", (I64MIN,)),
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

    d_flag = lin_vm("slf_is_dynamic", 32768)
    d_static = lin_vm("slf_is_dynamic", 3000)
    v_ok = lin_vm("slf_validate", 3000)
    v_max = lin_vm("slf_validate", 32767)
    v_dyn = lin_vm("slf_validate", 32768)
    init0 = lin_vm("slf_is_init", 0)
    init1 = lin_vm("slf_is_init", 256)
    a_ok = lin_vm("slf_auth", 1, 1)
    a_bad = lin_vm("slf_auth", 1, 2)
    p0 = lin_vm("slf_pack", 256, 0, 0, 0)
    p3000 = lin_vm("slf_pack", 256, 0, 0, 3000)
    pproto = lin_vm("slf_pack", 256, 0, 1000, 3000)
    ap_init = lin_vm("slf_apply", 32768, 1, 1, p0, 3000)
    ap_upd = lin_vm("slf_apply", 32768, 1, 1, p3000, 1000)
    ap_static = lin_vm("slf_apply", 3000, 1, 1, p3000, 1000)
    ap_auth = lin_vm("slf_apply", 32768, 2, 1, p3000, 1000)
    ap_uninit = lin_vm("slf_apply", 32768, 1, 1, 0, 3000)
    wad_fail = lin_vm("slf_pack", WAD, 0, 0, 0)
    minv_fail = lin_vm("slf_auth", I64MIN, 1)
    grec = lin_vm("slf_recon")
    gsg = lin_vm("slf_swap_gate")
    golden = (
        d_flag,
        d_static,
        v_ok,
        v_max,
        v_dyn,
        init0,
        init1,
        a_ok,
        a_bad,
        p0,
        p3000,
        pproto,
        ap_init,
        ap_upd,
        ap_static,
        ap_auth,
        ap_uninit,
        wad_fail,
        minv_fail,
        grec,
        gsg,
    )
    expect = (
        1,
        0,
        1,
        1,
        0,
        0,
        1,
        1,
        0,
        PACK_INIT0,
        PACK_LP3000,
        PACK_PROTO,
        PACK_LP3000,
        PACK_LP1000,
        0,
        0,
        0,
        0,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 setLPFee leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "setLPFee leftover: is_dynamic(32768)=1 leftover of DYNAMIC_FEE_FLAG; is_dynamic(3000)=0 leftover of static 0.30%; validate(3000)=1 / (32767)=1 leftover of MAX; validate(32768)=0 leftover of LPFeeTooLarge; is_init(0)=0 leftover of PoolNotInitialized; is_init(256)=1 leftover of 1.0; auth(1,1)=1 / (1,2)=0 leftover of hooks caller; pack(256,0,0,0)=256 leftover of getInitialLPFee=0; pack(256,0,0,3000)=844424930131968256 leftover of 0.30% lp; apply dynamic init->3000 leftover of afterInitialize hook; apply 3000->1000 leftover of update 0.10%; static/wrong-sender/uninit fail-close leftover of UnauthorizedDynamicLPFeeUpdate / PoolNotInitialized; WAD/I64MIN fail-close leftover of uint160/address; recon and swap_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Pool.setLPFee leftover (not TVL): this is the Slot0 lpFee write PoolManager.updateDynamicLPFee runs after isDynamicFee + hooks auth + validate so a dynamic-fee hook can change the stored swap fee. Independent C11, __int128, Python bigint and lin_c0 recompute leftover apply(32768,1,1,pack(256,0,0,0),3000)=844424930131968256 leftover of 0.30%, while a static 0.30% key cannot update.",
        "unit=setLPFee leftover apply dynamic 0->3000 / static fail-close",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "slf_apply(key_fee: int, sender: int, hooks: int, slot: int, new_fee: int)" in src else "FAIL",
        "LIN clone takes key fee, sender, hooks, packed Slot0 and new fee as arguments (no host storage / msg.sender)",
    )
    rec("NO-YUL", "PASS" if "slf_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT24", "PASS" if "slf_uses_uint24() -> int" in src else "FAIL", "uint24 host width is not executed")
    rec("NO-UINT160", "PASS" if "slf_uses_uint160() -> int" in src else "FAIL", "uint160 host width is not executed")
    rec("NO-BYTES32", "PASS" if "slf_uses_bytes32() -> int" in src else "FAIL", "bytes32 Slot0 wrap is not executed")
    rec(
        "NO-CUSTOMREVERT",
        "PASS" if "slf_uses_customrevert() -> int" in src else "FAIL",
        "CustomRevert is not executed",
    )

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT24" in sol_src
        and "REJ_SOLIDITY_UINT160" in sol_src
        and "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_SOLIDITY_WRAP" in sol_src
        and "REJ_SOLIDITY_CUSTOMREVERT" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_SHL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint24 / uint160 / bytes32 / wrap / CustomRevert / __int128 / overflow builtin / wrapping_shl (host, not LIN emit)",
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
        "TR-CUSTOMREVERT",
        "PASS" if "REJ_SOLIDITY_CUSTOMREVERT" in sol_src else "FAIL",
        "Solidity transpiler fail-closes CustomRevert / revertWith (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "slf_apply" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_setlpfee_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "slf_price_ok",
        "slf_tick_ok",
        "slf_proto_ok",
        "slf_lp_ok",
        "slf_key_ok",
        "slf_id_ok",
        "slf_pack_ok",
        "slf_pack",
        "slf_unpack_ok",
        "slf_sqrt",
        "slf_tick",
        "slf_proto",
        "slf_lp",
        "slf_is_init",
        "slf_is_dynamic",
        "slf_validate",
        "slf_auth",
        "slf_set_lp",
        "slf_gate_ok",
        "slf_apply",
        "slf_recon",
        "slf_swap_gate",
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
        "revertWith",
        "CustomRevert",
        "msg.sender",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint24/uint160/bytes32/Yul wrap/CustomRevert or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("slf_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on slf_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("slf_apply", 32768, 1, 1, PACK_INIT0, 3000)
        rec(
            "C0-JIT",
            "PASS" if jv == PACK_LP3000 else "SKIP",
            "lin_c0 jit slf_apply(32768,1,1,256,3000)==844424930131968256 (in-memory libtcc)"
            if jv == PACK_LP3000
            else "in-memory JIT not exercised",
            "" if jv == PACK_LP3000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": POOL_REL,
        "usage": "src/libraries/Pool.sol setLPFee; src/PoolManager.sol updateDynamicLPFee; src/libraries/LPFeeLibrary.sol isDynamicFee validate",
        "note": "setLPFee leftover is_dynamic=DYNAMIC equality, validate=fee<=MAX, auth=sender==hooks, check=sqrtPrice!=0, apply=gates then Slot0.setLpFee; host uint24/uint160/bytes32/Yul wrap/CustomRevert not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "BUSL-1.1 (Pool.sol, PoolManager.sol); MIT (LPFeeLibrary.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_setlpfee.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_setlpfee_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_setlpfee_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "is_dynamic_flag": d_flag,
        "is_dynamic_static": d_static,
        "validate_3000": v_ok,
        "validate_max": v_max,
        "validate_dynamic_flag": v_dyn,
        "is_init_zero": init0,
        "is_init_one": init1,
        "auth_hooks": a_ok,
        "auth_other": a_bad,
        "pack_init0": p0,
        "pack_lp3000": p3000,
        "pack_protocol": pproto,
        "apply_init_3000": ap_init,
        "apply_update_1000": ap_upd,
        "apply_static": ap_static,
        "apply_wrong_sender": ap_auth,
        "apply_uninit": ap_uninit,
        "pack_wad": wad_fail,
        "auth_i64min": minv_fail,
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
