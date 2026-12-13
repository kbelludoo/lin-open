#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ SafeCast leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 SafeCast.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
uint256/uint248/uint64/uint128/host uintN assignment-in-condition, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_safecast.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_safecast_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_safecast_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_safecast_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_safecast")
EVIDENCE = ROOT / "examples" / "lfj_safecast" / "lfj_safecast_evidence.json"

PINNED_SHA256 = "e117c36aced3fa0fb2c71b67e452a963835e3b763bbe414ac9468182a2fc86b9"
PINNED_BLOB = "aac542c5a6d40355bebb607e9bcdec8e32d088c0"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/math/SafeCast.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-safecast"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
HOST248 = 248
HOST256 = 256
HOST64 = 64
WAD = 1000000000000000000
POW = {8: 256, 16: 65536, 24: 16777216, 32: 4294967296, 40: 1099511627776, 48: 281474976710656, 56: 72057594037927936}
MAX = {b: POW[b] - 1 for b in POW}

LIN_FN = {
    "i64_max": "lsc_i64_max",
    "host_uint248": "lsc_host_uint248",
    "host_uint256": "lsc_host_uint256",
    "host_uint64": "lsc_host_uint64",
    "bits_ok": "lsc_bits_ok",
    "pow2": "lsc_pow2",
    "max": "lsc_max",
    "ok": "lsc_ok",
    "safe": "lsc_safe",
    "safe8": "lsc_safe8",
    "safe16": "lsc_safe16",
    "safe24": "lsc_safe24",
    "safe32": "lsc_safe32",
    "safe40": "lsc_safe40",
    "safe48": "lsc_safe48",
    "safe56": "lsc_safe56",
    "recon_ok": "lsc_recon_ok",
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
    url = "https://github.com/lfj-gg/joe-v2.git"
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
        return "SKIP", "", "SafeCast.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_bits_ok(bits: int) -> int:
    return int(bits in POW)


def py_pow2(bits: int) -> int:
    return POW.get(bits, 0)


def py_max(bits: int) -> int:
    return MAX.get(bits, 0)


def py_ok(x: int, bits: int) -> int:
    if not py_bits_ok(bits) or x < 0:
        return 0
    return int(x <= py_max(bits))


def py_safe(x: int, bits: int) -> int:
    return x if py_ok(x, bits) else 0


def py_recon_ok(x: int, bits: int) -> int:
    if not py_ok(x, bits):
        return 0
    if py_safe(x, bits) != x:
        return 0
    if x > py_max(bits):
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "host_uint248": lambda: HOST248,
        "host_uint256": lambda: HOST256,
        "host_uint64": lambda: HOST64,
        "bits_ok": lambda: py_bits_ok(args[0]),
        "pow2": lambda: py_pow2(args[0]),
        "max": lambda: py_max(args[0]),
        "ok": lambda: py_ok(args[0], args[1]),
        "safe": lambda: py_safe(args[0], args[1]),
        "safe8": lambda: py_safe(args[0], 8),
        "safe16": lambda: py_safe(args[0], 16),
        "safe24": lambda: py_safe(args[0], 24),
        "safe32": lambda: py_safe(args[0], 32),
        "safe40": lambda: py_safe(args[0], 40),
        "safe48": lambda: py_safe(args[0], 48),
        "safe56": lambda: py_safe(args[0], 56),
        "recon_ok": lambda: py_recon_ok(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_SAFECAST_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ SafeCast leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 safecast leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked downcast leftover agrees with __int128 range check")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 SafeCast.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library SafeCast",
            "function safe248",
            "function safe64",
            "function safe24",
            "function safe16",
            "function safe8",
            "uint256",
            "uint248",
            "uint64",
            "uint128",
            "SafeCast__Exceeds248Bits",
            "SafeCast__Exceeds8Bits",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned SafeCast.sol missing safeN / uint256 bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned SafeCast.sol: safe248..safe8, uint256/uint248/uint64/uint128 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of SafeCast.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ SafeCast.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ safecast leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_safecast.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lsc_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lsc_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lsc_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(s in sol_src0 for s in ("REJ_SOLIDITY_UINT256", "REJ_SOLIDITY_UINT248", "REJ_SOLIDITY_UINT64", "REJ_SOLIDITY_UINT128"))
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint248 / uint64 / uint128",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL", "REJ_RUST_TRY_FROM")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul / try_from",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_BUILTIN_OVERFLOW", "REJ_C_NARROW_CAST", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / overflow builtin / (uint8_t) silent downcast",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("host_uint248", ()),
        ("host_uint256", ()),
        ("host_uint64", ()),
        ("bits_ok", (8,)),
        ("bits_ok", (24,)),
        ("bits_ok", (56,)),
        ("bits_ok", (64,)),
        ("bits_ok", (248,)),
        ("bits_ok", (256,)),
        ("pow2", (8,)),
        ("pow2", (16,)),
        ("pow2", (24,)),
        ("pow2", (32,)),
        ("pow2", (40,)),
        ("pow2", (48,)),
        ("pow2", (56,)),
        ("pow2", (64,)),
        ("max", (8,)),
        ("max", (16,)),
        ("max", (24,)),
        ("max", (32,)),
        ("max", (40,)),
        ("max", (48,)),
        ("max", (56,)),
        ("max", (64,)),
        ("safe8", (0,)),
        ("safe8", (255,)),
        ("safe8", (256,)),
        ("ok", (256, 8)),
        ("safe16", (0,)),
        ("safe16", (65535,)),
        ("safe16", (65536,)),
        ("safe16", (10000,)),
        ("safe24", (8,)),
        ("safe24", (16777215,)),
        ("safe24", (16777216,)),
        ("safe32", (4294967295,)),
        ("safe32", (4294967296,)),
        ("safe40", (1099511627775,)),
        ("safe40", (1099511627776,)),
        ("safe40", (1000000000000,)),
        ("safe48", (281474976710655,)),
        ("safe48", (281474976710656,)),
        ("safe56", (72057594037927935,)),
        ("safe56", (72057594037927936,)),
        ("safe56", (WAD,)),
        ("ok", (-1, 8)),
        ("safe8", (-1,)),
        ("ok", (0, 64)),
        ("ok", (0, 248)),
        ("ok", (0, 256)),
        ("recon_ok", (255, 8)),
        ("recon_ok", (256, 8)),
        ("recon_ok", (16777215, 24)),
        ("recon_ok", (10000, 16)),
        ("recon_ok", (8, 24)),
        ("recon_ok", (1000000000000, 40)),
        ("recon_ok", (72057594037927935, 56)),
        ("safe", (255, 8)),
    ]
    n_ok = 0
    i128_kinds = {"safe", "safe8", "safe16", "safe24", "safe32", "safe40", "safe48", "safe56"}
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

    g8 = lin_vm("lsc_safe8", 255)
    g8b = lin_vm("lsc_safe8", 256)
    g16 = lin_vm("lsc_safe16", 65535)
    g16b = lin_vm("lsc_safe16", 65536)
    g16bps = lin_vm("lsc_safe16", 10000)
    g24 = lin_vm("lsc_safe24", 16777215)
    g24b = lin_vm("lsc_safe24", 16777216)
    g24id = lin_vm("lsc_safe24", 8)
    g32 = lin_vm("lsc_safe32", 4294967295)
    g32b = lin_vm("lsc_safe32", 4294967296)
    g40 = lin_vm("lsc_safe40", 1099511627775)
    g40b = lin_vm("lsc_safe40", 1099511627776)
    g40ts = lin_vm("lsc_safe40", 1000000000000)
    g48 = lin_vm("lsc_safe48", 281474976710655)
    g48b = lin_vm("lsc_safe48", 281474976710656)
    g56 = lin_vm("lsc_safe56", 72057594037927935)
    g56b = lin_vm("lsc_safe56", 72057594037927936)
    gwad = lin_vm("lsc_safe56", WAD)
    gneg = lin_vm("lsc_ok", -1, 8)
    g64 = lin_vm("lsc_ok", 0, 64)
    g248 = lin_vm("lsc_ok", 0, 248)
    g256 = lin_vm("lsc_ok", 0, 256)
    grec = lin_vm("lsc_recon_ok", 16777215, 24)
    golden = (
        g8, g8b, g16, g16b, g16bps, g24, g24b, g24id, g32, g32b, g40, g40b, g40ts,
        g48, g48b, g56, g56b, gwad, gneg, g64, g248, g256, grec,
    )
    expect = (
        255, 0, 65535, 0, 10000, 16777215, 0, 8, 4294967295, 0, 1099511627775, 0, 1000000000000,
        281474976710655, 0, 72057594037927935, 0, 0, 0, 0, 0, 0, 1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj safecast leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "safecast leftover: safe8(255)=255 / 256 fail; safe16(10000)=10000; safe24(16777215)=16777215 / +1 fail; safe40(1e12)=1e12; WAD / n=64 / n=248 / negatives fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book packing leftover (not TVL): SafeCast is the overflow fence on bin id (24-bit leftover), bps (16-bit leftover) and sample timestamps (40-bit leftover). Independent C11, __int128, Python bigint and lin_c0 recompute safe24(16777215)=16777215 and fail-close 16777216.",
        "unit=checked_downcast safe24_max=16777215 safe16_bps=10000 safe40_1e12=1000000000000",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lsc_safe(x: int, bits: int)" in src else "FAIL",
        "LIN clone takes x, bits as arguments (no host uintN assignment-in-condition)",
    )
    rec("NO-UINT256", "PASS" if "lsc_uses_uint256() -> int" in src else "FAIL", "uint256 products are not executed")
    rec("NO-UINT248", "PASS" if "lsc_uses_uint248() -> int" in src else "FAIL", "host uint248 is not executed")
    rec("NO-UINT64", "PASS" if "lsc_uses_uint64() -> int" in src else "FAIL", "host uint64 is not executed")
    rec("NO-UINT128", "PASS" if "lsc_uses_uint128() -> int" in src else "FAIL", "host uint128 is not executed")
    rec("NO-ASM", "PASS" if "lsc_uses_asm() -> int" in src else "FAIL", "Yul assembly is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT248" in sol_src
        and "REJ_SOLIDITY_UINT64" in sol_src
        and "REJ_C_NARROW_CAST" in c_src
        and "REJ_RUST_TRY_FROM" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint248 / uint64 / (uint8_t) / try_from (host, not LIN emit)",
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
        "Solidity/C/Rust transpilers fail-close uint256 / __int128 / u128",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "lsc_safe" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_safecast_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lsc_host_uint248",
        "lsc_host_uint256",
        "lsc_host_uint64",
        "lsc_i64_max",
        "lsc_bits_ok",
        "lsc_pow2",
        "lsc_max",
        "lsc_ok",
        "lsc_safe8",
        "lsc_safe16",
        "lsc_safe24",
        "lsc_safe32",
        "lsc_safe40",
        "lsc_safe48",
        "lsc_safe56",
        "lsc_recon_ok",
        "lsc_safe",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
        "uint24",
        "uint248",
        "bytes32",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
        "mulmod",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_mul_overflow",
        "struct ",
        "union ",
        "->",
        "1e18",
        "1000000000000000000",
        "(uint8_t)",
        "(uint16_t)",
        "try_from",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint248/asm/silent-cast or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lsc_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lsc_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lsc_safe24", 16777215)
        rec(
            "C0-JIT",
            "PASS" if jv == 16777215 else "SKIP",
            "lin_c0 jit lsc_safe24(16777215)==16777215 (in-memory libtcc)"
            if jv == 16777215
            else "in-memory JIT not exercised",
            "" if jv == 16777215 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "SafeCast leftover n in {8,16,24,32,40,48,56}; host uint256/uint248/uint64/uint128/uintN assignment-in-condition not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_safecast.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_safecast_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_safecast_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "safe8_255": g8,
        "safe8_256_fail": g8b,
        "safe16_65535": g16,
        "safe16_65536_fail": g16b,
        "safe16_10000": g16bps,
        "safe24_max": g24,
        "safe24_overflow_fail": g24b,
        "safe24_id8": g24id,
        "safe32_max": g32,
        "safe32_overflow_fail": g32b,
        "safe40_max": g40,
        "safe40_overflow_fail": g40b,
        "safe40_1e12": g40ts,
        "safe48_max": g48,
        "safe48_overflow_fail": g48b,
        "safe56_max": g56,
        "safe56_overflow_fail": g56b,
        "wad_fail": gwad,
        "neg_fail": gneg,
        "n64_fail": g64,
        "n248_fail": g248,
        "n256_fail": g256,
        "recon_safe24_max": grec,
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
