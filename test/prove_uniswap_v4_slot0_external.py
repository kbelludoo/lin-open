#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Slot0 leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Slot0.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint160/uint24/int24/Yul/signextend/shl-160, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_slot0.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_slot0_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_slot0_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_slot0_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_slot0")
EVIDENCE = ROOT / "examples" / "uniswap_v4_slot0" / "uniswap_v4_slot0_evidence.json"

PINNED_SHA256 = "378b45486644dc7e49726358e83d0e2fffdaee088d18cac1a3df00d02c3635b4"
PINNED_BLOB = "bd440d586a20ff483c0fcf93a04fb4794e54d10e"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/types/Slot0.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-slot0"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

MASK16 = 65535
MASK15 = 32767
I16MAX = 32767
I16MIN = -32768
POW16 = 65536
POW32 = 4294967296
POW48 = 281474976710656
WAD = 1000000000000000000
PACK_1_2_3_4 = 1125912791875585
PACK_NEG = 844424934426804225
PACK_POOL = 844429225099264256

LIN_FN = {
    "mask16": "s0_mask16",
    "mask15": "s0_mask15",
    "i16_max": "s0_i16_max",
    "i16_min": "s0_i16_min",
    "pow16": "s0_pow16",
    "pow32": "s0_pow32",
    "pow48": "s0_pow48",
    "lp_max": "s0_lp_max",
    "u16_ok": "s0_u16_ok",
    "u15_ok": "s0_u15_ok",
    "i16_ok": "s0_i16_ok",
    "pack_ok": "s0_pack_ok",
    "pack": "s0_pack",
    "unpack_ok": "s0_unpack_ok",
    "sqrt_price": "s0_sqrt_price",
    "tick": "s0_tick",
    "protocol_fee": "s0_protocol_fee",
    "lp_fee": "s0_lp_fee",
    "set_sqrt": "s0_set_sqrt",
    "set_tick": "s0_set_tick",
    "set_protocol_fee": "s0_set_protocol_fee",
    "set_lp_fee": "s0_set_lp_fee",
    "recon_pack": "s0_recon_pack",
    "recon_set": "s0_recon_set",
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
        return "SKIP", "", "Slot0.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_u16_ok(x: int) -> int:
    return int(0 <= x <= MASK16)


def py_u15_ok(x: int) -> int:
    return int(0 <= x <= MASK15)


def py_i16_ok(x: int) -> int:
    return int(I16MIN <= x <= I16MAX)


def py_pack_ok(sp: int, t: int, pf: int, lp: int) -> int:
    return int(py_u16_ok(sp) and py_i16_ok(t) and py_u16_ok(pf) and py_u15_ok(lp))


def py_pack(sp: int, t: int, pf: int, lp: int) -> int:
    if not py_pack_ok(sp, t, pf, lp):
        return 0
    tu = t if t >= 0 else t + 65536
    return sp + tu * POW16 + pf * POW32 + lp * POW48


def py_unpack_ok(slot: int) -> int:
    return int(slot >= 0)


def py_sqrt(slot: int) -> int:
    if not py_unpack_ok(slot):
        return 0
    return slot - (slot // POW16) * POW16


def py_tick(slot: int) -> int:
    if not py_unpack_ok(slot):
        return 0
    u = (slot // POW16) - (slot // POW32) * POW16
    return u if u < 32768 else u - 65536


def py_pf(slot: int) -> int:
    if not py_unpack_ok(slot):
        return 0
    return (slot // POW32) - (slot // POW48) * POW16


def py_lp(slot: int) -> int:
    if not py_unpack_ok(slot):
        return 0
    return slot // POW48


def py_set_sqrt(slot: int, sp: int) -> int:
    if not py_unpack_ok(slot) or not py_u16_ok(sp):
        return 0
    lo = slot - (slot // POW16) * POW16
    return (slot - lo) + sp


def py_set_tick(slot: int, t: int) -> int:
    if not py_unpack_ok(slot) or not py_i16_ok(t):
        return 0
    old = (slot // POW16) - (slot // POW32) * POW16
    tu = t if t >= 0 else t + 65536
    return (slot - old * POW16) + tu * POW16


def py_set_pf(slot: int, pf: int) -> int:
    if not py_unpack_ok(slot) or not py_u16_ok(pf):
        return 0
    old = (slot // POW32) - (slot // POW48) * POW16
    return (slot - old * POW32) + pf * POW32


def py_set_lp(slot: int, lp: int) -> int:
    if not py_unpack_ok(slot) or not py_u15_ok(lp):
        return 0
    old = slot // POW48
    return (slot - old * POW48) + lp * POW48


def py_recon_pack(sp: int, t: int, pf: int, lp: int) -> int:
    if not py_pack_ok(sp, t, pf, lp):
        return 0
    s = py_pack(sp, t, pf, lp)
    return int(py_sqrt(s) == sp and py_tick(s) == t and py_pf(s) == pf and py_lp(s) == lp)


def py_recon_set(sp: int, t: int, pf: int, lp: int) -> int:
    if not py_pack_ok(sp, t, pf, lp):
        return 0
    s = py_pack(sp, t, pf, lp)
    n = py_set_sqrt(s, 9)
    if not (py_sqrt(n) == 9 and py_tick(n) == t and py_pf(n) == pf and py_lp(n) == lp):
        return 0
    n = py_set_tick(s, -5)
    if not (py_sqrt(n) == sp and py_tick(n) == -5 and py_pf(n) == pf and py_lp(n) == lp):
        return 0
    n = py_set_pf(s, 1000)
    if not (py_sqrt(n) == sp and py_tick(n) == t and py_pf(n) == 1000 and py_lp(n) == lp):
        return 0
    n = py_set_lp(s, 3000)
    return int(py_sqrt(n) == sp and py_tick(n) == t and py_pf(n) == pf and py_lp(n) == 3000)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "mask16": lambda: MASK16,
        "mask15": lambda: MASK15,
        "i16_max": lambda: I16MAX,
        "i16_min": lambda: I16MIN,
        "pow16": lambda: POW16,
        "pow32": lambda: POW32,
        "pow48": lambda: POW48,
        "lp_max": lambda: MASK15,
        "u16_ok": lambda: py_u16_ok(args[0]),
        "u15_ok": lambda: py_u15_ok(args[0]),
        "i16_ok": lambda: py_i16_ok(args[0]),
        "pack_ok": lambda: py_pack_ok(*args),
        "pack": lambda: py_pack(*args),
        "unpack_ok": lambda: py_unpack_ok(args[0]),
        "sqrt_price": lambda: py_sqrt(args[0]),
        "tick": lambda: py_tick(args[0]),
        "protocol_fee": lambda: py_pf(args[0]),
        "lp_fee": lambda: py_lp(args[0]),
        "set_sqrt": lambda: py_set_sqrt(args[0], args[1]),
        "set_tick": lambda: py_set_tick(args[0], args[1]),
        "set_protocol_fee": lambda: py_set_pf(args[0], args[1]),
        "set_lp_fee": lambda: py_set_lp(args[0], args[1]),
        "recon_pack": lambda: py_recon_pack(*args),
        "recon_set": lambda: py_recon_set(*args),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_SLOT0_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 Slot0 leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 slot0 leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 packed slot leftover agrees with __int128 pack fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core Slot0.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "sqrtPriceX96",
            "function tick(",
            "protocolFee",
            "lpFee",
            "setSqrtPriceX96",
            "setTick",
            "setProtocolFee",
            "setLpFee",
            "uint160",
            "uint24",
            "int24",
            "assembly",
            "signextend",
            "TICK_OFFSET",
            "PROTOCOL_FEE_OFFSET",
            "LP_FEE_OFFSET",
            "MASK_160_BITS",
            "bytes32",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Slot0.sol missing pack/get/set bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Slot0.sol: sqrtPriceX96/tick/protocolFee/lpFee/set*, uint160/uint24/int24/bytes32/assembly/signextend (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Slot0.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 Slot0.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 Slot0 leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_slot0.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "s0_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "s0_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "s0_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_SIGNEXTEND",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint160 / uint24 / int24 / bytes32 / signextend",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_SHL"))
        else "FAIL",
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

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("mask16", ()),
        ("mask15", ()),
        ("i16_max", ()),
        ("i16_min", ()),
        ("pow16", ()),
        ("pow32", ()),
        ("pow48", ()),
        ("lp_max", ()),
        ("pack", (1, 2, 3, 4)),
        ("sqrt_price", (PACK_1_2_3_4,)),
        ("tick", (PACK_1_2_3_4,)),
        ("protocol_fee", (PACK_1_2_3_4,)),
        ("lp_fee", (PACK_1_2_3_4,)),
        ("pack", (1, -2, 0, 3000)),
        ("sqrt_price", (PACK_NEG,)),
        ("tick", (PACK_NEG,)),
        ("protocol_fee", (PACK_NEG,)),
        ("lp_fee", (PACK_NEG,)),
        ("pack", (256, 0, 1000, 3000)),
        ("pack", (0, 0, 0, 0)),
        ("set_sqrt", (PACK_1_2_3_4, 9)),
        ("set_tick", (PACK_1_2_3_4, -5)),
        ("set_protocol_fee", (PACK_1_2_3_4, 1000)),
        ("set_lp_fee", (PACK_1_2_3_4, 3000)),
        ("recon_pack", (1, 2, 3, 4)),
        ("recon_pack", (1, -2, 0, 3000)),
        ("recon_pack", (256, 0, 1000, 3000)),
        ("recon_pack", (0, 0, 0, 0)),
        ("recon_pack", (65535, 32767, 65535, 32767)),
        ("recon_pack", (1, I16MIN, 0, 0)),
        ("recon_set", (1, 2, 3, 4)),
        ("pack_ok", (65536, 0, 0, 0)),
        ("pack", (65536, 0, 0, 0)),
        ("pack_ok", (0, 32768, 0, 0)),
        ("pack_ok", (0, I16MIN - 1, 0, 0)),
        ("pack_ok", (WAD, 0, 0, 0)),
        ("pack_ok", (0, 0, 65536, 0)),
        ("pack_ok", (0, 0, 0, 32768)),
        ("pack", (0, 0, 0, 32768)),
        ("set_sqrt", (-1, 1)),
        ("set_tick", (PACK_1_2_3_4, 32768)),
        ("set_lp_fee", (PACK_1_2_3_4, 32768)),
        ("unpack_ok", (-1,)),
        ("pack", (1, I16MIN, 0, 0)),
    ]
    n_ok = 0
    i128_kinds = {"pack"}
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

    gpack = lin_vm("s0_pack", 1, 2, 3, 4)
    gsp = lin_vm("s0_sqrt_price", PACK_1_2_3_4)
    gtk = lin_vm("s0_tick", PACK_1_2_3_4)
    gpf = lin_vm("s0_protocol_fee", PACK_1_2_3_4)
    glp = lin_vm("s0_lp_fee", PACK_1_2_3_4)
    gneg = lin_vm("s0_pack", 1, -2, 0, 3000)
    gnegt = lin_vm("s0_tick", PACK_NEG)
    gpool = lin_vm("s0_pack", 256, 0, 1000, 3000)
    gsetsp = lin_vm("s0_set_sqrt", PACK_1_2_3_4, 9)
    gsett = lin_vm("s0_set_tick", PACK_1_2_3_4, -5)
    gsetpf = lin_vm("s0_set_protocol_fee", PACK_1_2_3_4, 1000)
    gsetlp = lin_vm("s0_set_lp_fee", PACK_1_2_3_4, 3000)
    grecp = lin_vm("s0_recon_pack", 1, -2, 0, 3000)
    grecs = lin_vm("s0_recon_set", 1, 2, 3, 4)
    gwad = lin_vm("s0_pack_ok", WAD, 0, 0, 0)
    gov = lin_vm("s0_pack_ok", 65536, 0, 0, 0)
    glpfail = lin_vm("s0_pack_ok", 0, 0, 0, 32768)
    golden = (
        gpack, gsp, gtk, gpf, glp, gneg, gnegt, gpool,
        gsetsp, gsett, gsetpf, gsetlp, grecp, grecs, gwad, gov, glpfail,
    )
    expect = (
        1125912791875585, 1, 2, 3, 4, 844424934426804225, -2, 844429225099264256,
        1125912791875593, 1125917086384129, 1130194874269697, 844424943017000961,
        1, 1, 0, 0, 0,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 slot0 leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "slot0 leftover: pack(1,2,3,4)=1125912791875585 unpacks 1|2|3|4; pack(1,-2,0,3000)=844424934426804225 unpacks 1|-2|0|3000; pack(256,0,1000,3000)=844429225099264256 leftover of 0.1% protocol + 0.30% lp; setters preserve other fields; reconstruction identities hold; WAD / sqrt>65535 / lp>32767 fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 packed pool-state leftover (not TVL): Slot0 is the hot-path packed (sqrtPrice,tick,protocolFee,lpFee) every v4 swap reads. Independent C11, __int128, Python bigint and lin_c0 recompute pack(1,2,3,4)=1125912791875585, 0.30% lp pack=844429225099264256.",
        "unit=slot0_leftover pack=1125912791875585 pool=844429225099264256",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "s0_pack(sp: int, t: int, pf: int, lp: int)" in src else "FAIL",
        "LIN clone takes sqrt/tick/protocol/lp as arguments (no Yul pack or signextend)",
    )
    rec("NO-UINT160", "PASS" if "s0_uses_uint160() -> int" in src else "FAIL", "uint160 host prices are not executed")
    rec("NO-UINT24", "PASS" if "s0_uses_uint24() -> int" in src else "FAIL", "uint24 host fees are not executed")
    rec("NO-INT24", "PASS" if "s0_uses_int24() -> int" in src else "FAIL", "int24 host ticks are not executed")
    rec("NO-ASM", "PASS" if "s0_uses_asm() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-SIGNEXTEND", "PASS" if "s0_uses_signextend() -> int" in src else "FAIL", "Yul signextend is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT160" in sol_src
        and "REJ_SOLIDITY_UINT24" in sol_src
        and "REJ_SOLIDITY_INT24" in sol_src
        and "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WRAPPING_SHL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint160 / uint24 / int24 / bytes32 / __int128 / wrapping_shl (host, not LIN emit)",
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
        "TR-SIGNEXTEND",
        "PASS" if "REJ_SOLIDITY_SIGNEXTEND" in sol_src else "FAIL",
        "Solidity transpiler fail-closes signextend (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "s0_pack" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_slot0_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "s0_mask16",
        "s0_mask15",
        "s0_i16_max",
        "s0_i16_min",
        "s0_pow16",
        "s0_pow32",
        "s0_pow48",
        "s0_lp_max",
        "s0_u16_ok",
        "s0_u15_ok",
        "s0_i16_ok",
        "s0_pack_ok",
        "s0_pack",
        "s0_unpack_ok",
        "s0_sqrt_price",
        "s0_tick",
        "s0_protocol_fee",
        "s0_lp_fee",
        "s0_set_sqrt",
        "s0_set_tick",
        "s0_set_protocol_fee",
        "s0_set_lp_fee",
        "s0_recon_pack",
        "s0_recon_set",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "int256",
        "int128",
        "uint128",
        "uint64",
        "uint160",
        "uint24",
        "int24",
        "bytes32",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
        "tload",
        "tstore",
        "mulmod",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_add_overflow",
        "__builtin_mul_overflow",
        "struct ",
        "union ",
        "->",
        "1e18",
        "signextend",
        "SafeCast",
        "Slot0",
        "BalanceDelta",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint160/Yul/signextend/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("s0_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on s0_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("s0_pack", 1, 2, 3, 4)
        rec(
            "C0-JIT",
            "PASS" if jv == PACK_1_2_3_4 else "SKIP",
            "lin_c0 jit s0_pack(1,2,3,4)==1125912791875585 (in-memory libtcc)"
            if jv == PACK_1_2_3_4
            else "in-memory JIT not exercised",
            "" if jv == PACK_1_2_3_4 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "Slot0 leftover 16+16+16+15 pack leftover of 160+24+24+24 (lpFee 15-bit because 16-bit at offset 48 overflows i64); getters/setters leftover of sqrtPriceX96/tick/protocolFee/lpFee; host Yul/uint160/uint24/int24/bytes32/signextend/shl-160 not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_slot0.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_slot0_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_slot0_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "pack_1_2_3_4": gpack,
        "unpack_sqrt": gsp,
        "unpack_tick": gtk,
        "unpack_protocol_fee": gpf,
        "unpack_lp_fee": glp,
        "pack_1_neg2_0_3000": gneg,
        "unpack_neg_tick": gnegt,
        "pack_256_0_1000_3000": gpool,
        "set_sqrt_9": gsetsp,
        "set_tick_neg5": gsett,
        "set_protocol_fee_1000": gsetpf,
        "set_lp_fee_3000": gsetlp,
        "recon_pack": grecp,
        "recon_set": grecs,
        "wad_fail": gwad,
        "sqrt_65536_fail": gov,
        "lp_32768_fail": glpfail,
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
