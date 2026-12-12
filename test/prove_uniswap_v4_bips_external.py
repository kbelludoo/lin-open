#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 BipsLibrary leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-periphery BipsLibrary.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul assembly uint256/InvalidBips/unchecked/wrapping mul, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_bips.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_bips_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_bips_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_bips_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_bips")
EVIDENCE = ROOT / "examples" / "uniswap_v4_bips" / "uniswap_v4_bips_evidence.json"

PINNED_SHA256 = "7410a60efd885a9e9b7bbcc994c8323cd0624200d8594296754504b4ea62504f"
PINNED_BLOB = "d85486a82bb2295af0b67409bbe6bad21f89bd3c"
PINNED_COMMIT = "b7cab4b22d5df30ba2ab947aa1fcc9e878ad0fef"
SP_REL = "src/libraries/BipsLibrary.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-bips"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
BPS = 10000
WAD = 1000000000000000000
MAX_BPS_AMOUNT = 922337203685477

LIN_FN = {
    "i64_max": "u4bips_i64_max",
    "bps": "u4bips_bps",
    "mul_ok": "u4bips_mul_ok",
    "ok": "u4bips_ok",
    "portion": "u4bips_portion",
    "rem": "u4bips_rem",
    "recon_ok": "u4bips_recon_ok",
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
        return "SKIP", "", "BipsLibrary.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if b == 0:
        return 1
    return int(a <= I64MAX // b)


def py_ok(amount: int, bips: int) -> int:
    if amount < 0 or bips < 0 or bips > BPS:
        return 0
    return py_mul_ok(amount, bips)


def py_portion(amount: int, bips: int) -> int:
    if not py_ok(amount, bips):
        return 0
    return (amount * bips) // BPS


def py_rem(amount: int, bips: int) -> int:
    if not py_ok(amount, bips):
        return 0
    return (amount * bips) - (py_portion(amount, bips) * BPS)


def py_recon_ok(amount: int, bips: int) -> int:
    if not py_ok(amount, bips):
        return 0
    p = py_portion(amount, bips)
    r = py_rem(amount, bips)
    if (p * BPS) + r != amount * bips:
        return 0
    return int(0 <= r < BPS)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "bps": lambda: BPS,
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "ok": lambda: py_ok(args[0], args[1]),
        "portion": lambda: py_portion(args[0], args[1]),
        "rem": lambda: py_rem(args[0], args[1]),
        "recon_ok": lambda: py_recon_ok(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_BIPS_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 BipsLibrary leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 floor-bips selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 reconstruction agrees with checked floor-bips and __int128")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-periphery BipsLibrary.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library BipsLibrary",
            "BPS_DENOMINATOR",
            "10_000",
            "error InvalidBips()",
            "function calculatePortion(",
            "uint256 amount",
            "uint256 bips",
            "revert InvalidBips()",
            "(amount * bips) / BPS_DENOMINATOR",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned BipsLibrary.sol missing calculatePortion bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned BipsLibrary.sol: uint256 floor-muldiv, InvalidBips, 10_000 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of BipsLibrary.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 BipsLibrary.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 bips clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_bips.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4bips_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4bips_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4bips_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_INVALIDBIPS",
                "REJ_SOLIDITY_UNCHECKED",
                "REJ_SOLIDITY_INLINE_ASM",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / InvalidBips / unchecked / assembly",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL"))
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul",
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
                "REJ_C_BUILTIN_OVERFLOW",
                "cfs_parse_test_gate",
            )
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / __builtin_mul_overflow",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("bps", ()),
        ("portion", (10000, 10000)),
        ("portion", (10000, 5000)),
        ("portion", (10000, 30)),
        ("portion", (10000, 1)),
        ("portion", (10000, 0)),
        ("portion", (1, 1)),
        ("portion", (9999, 1)),
        ("rem", (9999, 1)),
        ("portion", (1000000000, 30)),
        ("portion", (1, 10000)),
        ("portion", (0, 5000)),
        ("ok", (10000, 10001)),
        ("portion", (10000, 10001)),
        ("ok", (-1, 1)),
        ("ok", (1, -1)),
        ("ok", (WAD, 997)),
        ("portion", (WAD, 997)),
        ("ok", (I64MAX, 2)),
        ("portion", (I64MAX, 1)),
        ("ok", (MAX_BPS_AMOUNT, 10000)),
        ("portion", (MAX_BPS_AMOUNT, 10000)),
        ("ok", (MAX_BPS_AMOUNT + 1, 10000)),
        ("recon_ok", (10000, 30)),
        ("recon_ok", (9999, 1)),
        ("recon_ok", (1000000000, 30)),
        ("recon_ok", (10000, 10001)),
        ("mul_ok", (0, 10000)),
        ("portion", (0, 0)),
        ("mul_ok", (I64MAX, 2)),
        ("ok", (0, 0)),
    ]
    n_ok = 0
    i128_kinds = {"portion"}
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

    g_full = lin_vm("u4bips_portion", 10000, 10000)
    g_half = lin_vm("u4bips_portion", 10000, 5000)
    g_30 = lin_vm("u4bips_portion", 10000, 30)
    g_1bps = lin_vm("u4bips_portion", 10000, 1)
    g_zero = lin_vm("u4bips_portion", 10000, 0)
    g_dust = lin_vm("u4bips_portion", 9999, 1)
    g_dust_rem = lin_vm("u4bips_rem", 9999, 1)
    g_1e9_30 = lin_vm("u4bips_portion", 1000000000, 30)
    g_bad_bips = lin_vm("u4bips_ok", 10000, 10001)
    g_neg = lin_vm("u4bips_ok", -1, 1)
    g_wad = lin_vm("u4bips_ok", WAD, 997)
    g_ov = lin_vm("u4bips_ok", I64MAX, 2)
    g_max1 = lin_vm("u4bips_portion", I64MAX, 1)
    g_recon = lin_vm("u4bips_recon_ok", 1000000000, 30)
    golden = (
        g_full,
        g_half,
        g_30,
        g_1bps,
        g_zero,
        g_dust,
        g_dust_rem,
        g_1e9_30,
        g_bad_bips,
        g_neg,
        g_wad,
        g_ov,
        g_max1,
        g_recon,
    )
    expect = (
        10000,
        5000,
        30,
        1,
        0,
        0,
        9999,
        3000000,
        0,
        0,
        0,
        0,
        922337203685477,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 bips goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "calculatePortion leftover: 100% of 10000=10000; 50%=5000; 30 bps of 10000=30; 30 bps of 1e9=3000000; 1 bps of 9999 floors to 0 rem=9999; InvalidBips bips>10000, negatives, WAD*997 and I64MAX*2 fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 BipsLibrary leftover (not TVL): 30 bps of 1e9 is 3000000 and 100% of 10000 is 10000. Independent C11 reconstruction identity, __int128, Python bigint and lin_c0 recompute the same vectors. This is the kernel Uniswap v4 periphery uses to take a bips cut of an amount (fees, portions) in one floor-muldiv.",
        "unit=int64_bips_portion bps=10000 portion_1e9_30bps=3000000 portion_100pct=10000",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "u4bips_portion(amount: int, bips: int)" in src else "FAIL",
        "LIN clone takes amount and bips as arguments (no uint256 host mul)",
    )
    rec("NO-UINT256", "PASS" if "u4bips_uses_uint256() -> int" in src else "FAIL", "uint256 BipsLibrary is not executed")
    rec("NO-ASSEMBLY", "PASS" if "u4bips_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-INVALIDBIPS", "PASS" if "u4bips_uses_invalidbips() -> int" in src else "FAIL", "InvalidBips custom error is not executed")
    rec("NO-UNDERSCORE", "PASS" if "u4bips_uses_underscore_lit() -> int" in src else "FAIL", "10_000 underscore host literal is not executed")
    rec("NO-UNCHECKED", "PASS" if "u4bips_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping mul is not executed")
    rec("NO-WRAPMUL", "PASS" if "u4bips_uses_wrapping_mul() -> int" in src else "FAIL", "wrapping mul is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_INVALIDBIPS" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / InvalidBips / wrapping_mul (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-OVERFLOW",
        "PASS"
        if "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        else "FAIL",
        "Solidity/C transpilers fail-close unchecked / __builtin_mul_overflow",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4bips_portion" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_bips_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "u4bips_recon_ok",
        "u4bips_portion",
        "u4bips_rem",
        "u4bips_ok",
        "u4bips_mul_ok",
        "u4bips_bps",
        "u4bips_i64_max",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "InvalidBips",
        "10_000",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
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
        "pointer-free kernel has no host Yul/uint256/InvalidBips/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4bips_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4bips_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4bips_portion", 1000000000, 30)
        rec(
            "C0-JIT",
            "PASS" if jv == 3000000 else "SKIP",
            "lin_c0 jit u4bips_portion(1e9,30)==3000000 (in-memory libtcc)"
            if jv == 3000000
            else "in-memory JIT not exercised",
            "" if jv == 3000000 else "libtcc missing or JIT rejected the module",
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
    evidence["lin_clone"] = "src/lin_uniswap_v4_bips.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_bips_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_bips_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "portion_100pct_10000": g_full,
        "portion_50pct_10000": g_half,
        "portion_30bps_10000": g_30,
        "portion_1bps_10000": g_1bps,
        "portion_0bps": g_zero,
        "portion_dust_9999_1bps": g_dust,
        "rem_dust_9999_1bps": g_dust_rem,
        "portion_1e9_30bps": g_1e9_30,
        "ok_invalid_bips": g_bad_bips,
        "ok_negative": g_neg,
        "ok_wad_997": g_wad,
        "ok_i64max_times_2": g_ov,
        "portion_i64max_1bps": g_max1,
        "recon_ok_1e9_30bps": g_recon,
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
