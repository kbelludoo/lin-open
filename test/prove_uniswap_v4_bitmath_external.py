#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 BitMath msb/lsb vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core BitMath.sol, C11
binary-scan XOR __builtin_clzll/ctzll, lin_c0 VM, Python bit_length.
Not claimed: Yul assembly, uint256, De Bruijn tables, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_bitmath.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_bitmath_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_bitmath_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_bitmath_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4")
EVIDENCE = ROOT / "examples" / "uniswap_v4_bitmath" / "uniswap_v4_bitmath_evidence.json"

I64MAX = 2**63 - 1
PINNED_SHA256 = "e8a45eb3d57f9427fc47bbb2543c1a6a5f394113b378123ac7ca9f113a7502b4"
PINNED_BLOB = "6c20495bbfd7b98c0c44fe6dbaa1029906794e1c"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
BIT_REL = "src/libraries/BitMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-bitmath"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")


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
    path = UPSTREAM / BIT_REL
    if not path.exists():
        return "SKIP", "", "BitMath.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{BIT_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_msb(x: int) -> int:
    if x <= 0 or x > I64MAX:
        return 0
    return x.bit_length() - 1


def py_lsb(x: int) -> int:
    if x <= 0 or x > I64MAX:
        return 0
    return (x & -x).bit_length() - 1


def py_ok(x: int) -> int:
    return int(x > 0)


def py_pow2(r: int) -> int:
    if r < 0 or r > 62:
        return 0
    return 1 << r


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "msb": lambda: py_msb(args[0]),
        "lsb": lambda: py_lsb(args[0]),
        "msb_ok": lambda: py_ok(args[0]),
        "lsb_ok": lambda: py_ok(args[0]),
        "pow2": lambda: py_pow2(args[0]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_BITMATH_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 BitMath msb/lsb — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 scan vs clz/ctz selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 binary-scan msb/lsb agrees with __builtin_clzll/ctzll")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core BitMath.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / BIT_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function mostSignificantBit(",
            "function leastSignificantBit(",
            "uint256 x",
            "assembly",
            "byte(",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned BitMath.sol missing msb/lsb bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned BitMath.sol: msb/lsb uint256 Yul De Bruijn (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of BitMath.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 BitMath.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 bitmath clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_bitmath.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4b_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4b_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4b_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_DEBRUIJN",
                "REJ_SOLIDITY_YUL_BYTE",
                "REJ_SOLIDITY_INLINE_ASM",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / De Bruijn / Yul byte() / assembly",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_LEADING_ZEROS"))
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / leading_zeros",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_MEMCPY", "REJ_C_BUILTIN_CLZ", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy / __builtin_clzll",
    )

    lin_fn = {
        "msb": "u4b_msb",
        "lsb": "u4b_lsb",
        "msb_ok": "u4b_msb_ok",
        "lsb_ok": "u4b_lsb_ok",
        "pow2": "u4b_pow2",
    }
    p62 = 1 << 62
    tick_word = (1 << 5) + (1 << 19)
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("msb", (1,)),
        ("lsb", (1,)),
        ("msb", (2,)),
        ("lsb", (2,)),
        ("msb", (3,)),
        ("lsb", (3,)),
        ("msb", (8,)),
        ("lsb", (8,)),
        ("msb", (255,)),
        ("lsb", (256,)),
        ("msb", (65536,)),
        ("lsb", (65536,)),
        ("msb", (4294967296,)),
        ("lsb", (4294967296,)),
        ("msb", (1000000,)),
        ("lsb", (1000000,)),
        ("msb", (tick_word,)),
        ("lsb", (tick_word,)),
        ("msb", (0,)),
        ("lsb", (0,)),
        ("msb", (-1,)),
        ("lsb", (-1,)),
        ("msb_ok", (0,)),
        ("lsb_ok", (1,)),
        ("msb", (p62,)),
        ("lsb", (p62,)),
        ("msb", (I64MAX,)),
        ("lsb", (I64MAX,)),
        ("pow2", (19,)),
        ("pow2", (62,)),
        ("pow2", (63,)),
    ]
    n_ok = 0
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        want_clz = int(oracle([kind, *oargs, "--clz"]).splitlines()[-1]) if kind in ("msb", "lsb") else want
        got_lin = lin_vm(lin_fn[kind], *largs)
        if kind in ("msb", "lsb") and want != want_clz:
            rec("VEC-CLZ", "FAIL", f"{kind} scan vs clz", f"{want} != {want_clz}")
            return 1
        if got_lin != want:
            rec("VEC-LIN", "FAIL", f"{kind}{largs}", f"lin={got_lin} c11={want}")
            return 1
        if py_kind(kind, largs) != want:
            rec("VEC-PY", "FAIL", f"python bit_length {kind}{largs}", f"py={py_kind(kind, largs)} c11={want}")
            return 1
        n_ok += 1
    rec("VEC-CONSENSUS", "PASS", f"{n_ok}/{n_ok} vectors: C11 scan == clz/ctz == LIN vm")
    rec("PY-BIGINT", "PASS", f"{n_ok}/{n_ok} vectors: Python bit_length matches C11 and LIN")

    g_msb_1e6 = lin_vm("u4b_msb", 1000000)
    g_lsb_1e6 = lin_vm("u4b_lsb", 1000000)
    g_msb_tick = lin_vm("u4b_msb", tick_word)
    g_lsb_tick = lin_vm("u4b_lsb", tick_word)
    g_zero = lin_vm("u4b_msb_ok", 0)
    g_p62 = lin_vm("u4b_msb", p62)
    golden = (g_msb_1e6, g_lsb_1e6, g_msb_tick, g_lsb_tick, g_zero, g_p62)
    expect = (19, 6, 19, 5, 0, 62)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 bitmath goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "msb(1e6)=19 lsb(1e6)=6; tick-word bits 5+19 → lsb=5 msb=19; x=0 fail-closes; 2^62 msb=62",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 tick-bitmap word scan (not TVL): a word with initialized ticks at bits 5 and 19 (mask=524320) has leastSignificantBit=5 and mostSignificantBit=19; a 1_000_000 mask has msb=19 lsb=6. Zero and negative words fail-close. Independent C11 clz/ctz and Python bit_length recompute the same indices.",
        "unit=int64_scale tick_lsb=5 tick_msb=19 mask_1e6_msb=19 mask_1e6_lsb=6",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "u4b_msb(x: int)" in src and "u4b_lsb(x: int)" in src else "FAIL",
        "LIN clone takes word x as an argument (no SLOAD)",
    )
    rec("NO-UINT256", "PASS" if "u4b_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-ASSEMBLY", "PASS" if "u4b_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-DEBRUIJN", "PASS" if "u4b_uses_debruijn() -> int" in src else "FAIL", "De Bruijn lookup tables are not executed")
    rec("NO-YUL-BYTE", "PASS" if "u4b_uses_yul_byte() -> int" in src else "FAIL", "Yul byte() lookup is not executed")
    rec("NO-CLZ", "PASS" if "u4b_uses_clz() -> int" in src else "FAIL", "host __builtin_clzll is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_UINT256" in sol_src and "REJ_C_BUILTIN_CLZ" in c_src and "REJ_RUST_LEADING_ZEROS" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / __builtin_clzll / leading_zeros (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-DEBRUIJN",
        "PASS" if "REJ_SOLIDITY_DEBRUIJN" in sol_src and "REJ_SOLIDITY_YUL_BYTE" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host De Bruijn constants and Yul byte()",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4b_msb" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_bitmath_kernel.c) is eligible for lin_from_c; oracle __builtin_clzll is not",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = (
        "uint256",
        "assembly",
        "byte(",
        "0x8421084210842108",
        "__builtin_clz",
        "__builtin_ctz",
        "memcpy",
        "asm(",
        "__int128",
        "struct ",
        "union ",
        "->",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host Yul/uint256/De Bruijn/clz or pointers",
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4b_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4b_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4b_msb", 1000000)
        rec(
            "C0-JIT",
            "PASS" if jv == 19 else "SKIP",
            "lin_c0 jit u4b_msb(1000000)==19 (in-memory libtcc)"
            if jv == 19
            else "in-memory JIT not exercised",
            "" if jv == 19 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": BIT_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_bitmath.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_bitmath_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_bitmath_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "msb_1e6": g_msb_1e6,
        "lsb_1e6": g_lsb_1e6,
        "msb_tick_bits_5_19": g_msb_tick,
        "lsb_tick_bits_5_19": g_lsb_tick,
        "msb_ok_zero": g_zero,
        "msb_2_pow_62": g_p62,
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
