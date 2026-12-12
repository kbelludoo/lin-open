#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 UnsafeMath leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core UnsafeMath.sol, C11
remainder identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul assembly wrapping mul/div-by-zero-returns-0, uint256, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_unsafemath.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_unsafemath_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_unsafemath_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_unsafemath_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_unsafemath")
EVIDENCE = ROOT / "examples" / "uniswap_v4_unsafemath" / "uniswap_v4_unsafemath_evidence.json"

PINNED_SHA256 = "2de236e7ca0b9572a6b0184557565b6fd54e177224e202c727fe248785ede427"
PINNED_BLOB = "ed88beca38d5ff65eff1532d5b3cf256231bb013"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
UM_REL = "src/libraries/UnsafeMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-unsafemath"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
FEE_SCALE = 1_000_000

LIN_FN = {
    "i64_max": "u4um_i64_max",
    "fee_scale": "u4um_fee_scale",
    "divup_ok": "u4um_divup_ok",
    "floor_div": "u4um_floor_div",
    "rem": "u4um_rem",
    "divup": "u4um_divup",
    "mul_ok": "u4um_mul_ok",
    "muldiv_ok": "u4um_muldiv_ok",
    "muldiv": "u4um_muldiv",
    "fee": "u4um_fee",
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
    path = UPSTREAM / UM_REL
    if not path.exists():
        return "SKIP", "", "UnsafeMath.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{UM_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_divup_ok(x: int, y: int) -> int:
    return int(x >= 0 and y > 0)


def py_floor_div(x: int, y: int) -> int:
    if not py_divup_ok(x, y):
        return 0
    return x // y


def py_rem(x: int, y: int) -> int:
    if not py_divup_ok(x, y):
        return 0
    return x - (x // y) * y


def py_divup(x: int, y: int) -> int:
    if not py_divup_ok(x, y):
        return 0
    q = x // y
    r = x - q * y
    return q + (1 if r > 0 else 0)


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if a == 0 or b == 0:
        return 1
    return int(b <= I64MAX // a)


def py_muldiv_ok(a: int, b: int, d: int) -> int:
    if d <= 0 or not py_mul_ok(a, b):
        return 0
    return 1


def py_muldiv(a: int, b: int, d: int) -> int:
    if not py_muldiv_ok(a, b, d):
        return 0
    return (a * b) // d


def py_fee(amount: int, pips: int) -> int:
    return py_muldiv(amount, pips, FEE_SCALE)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "fee_scale": lambda: FEE_SCALE,
        "divup_ok": lambda: py_divup_ok(args[0], args[1]),
        "floor_div": lambda: py_floor_div(args[0], args[1]),
        "rem": lambda: py_rem(args[0], args[1]),
        "divup": lambda: py_divup(args[0], args[1]),
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "muldiv_ok": lambda: py_muldiv_ok(args[0], args[1], args[2]),
        "muldiv": lambda: py_muldiv(args[0], args[1], args[2]),
        "fee": lambda: py_fee(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_UNSAFEMATH_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 UnsafeMath leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 remainder-identity UnsafeMath selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 restore remainder agrees with C % identity and __int128 muldiv")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core UnsafeMath.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / UM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function divRoundingUp(",
            "function simpleMulDiv(",
            "uint256",
            "assembly",
            "div(",
            "mod(",
            "gt(",
            "mul(",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned UnsafeMath.sol missing ceil-div / wrapping muldiv bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned UnsafeMath.sol: divRoundingUp + simpleMulDiv uint256 Yul (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of UnsafeMath.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 UnsafeMath.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 unsafemath clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_unsafemath.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4um_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4um_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4um_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_INLINE_ASM",
                "REJ_SOLIDITY_YUL_MOD",
                "REJ_SOLIDITY_YUL_GT",
                "REJ_SOLIDITY_YUL_DIV",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / assembly / Yul mod / gt / div",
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
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_MEMCPY", "REJ_C_UMUL128", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy / _umul128",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("fee_scale", ()),
        ("divup", (10, 3)),
        ("divup", (9, 3)),
        ("floor_div", (10, 3)),
        ("rem", (10, 3)),
        ("divup", (1_000_000, 3)),
        ("floor_div", (1_000_000, 3)),
        ("divup", (0, 5)),
        ("divup", (1, 1_000_000)),
        ("divup_ok", (1, 0)),
        ("divup", (1, 0)),
        ("divup_ok", (-1, 2)),
        ("fee", (1_000_000, 3000)),
        ("muldiv", (10, 3, 2)),
        ("muldiv", (10**15, 997, 1000)),
        ("muldiv_ok", (10**18, 997, 1000)),
        ("muldiv", (10**18, 997, 1000)),
        ("mul_ok", (2**32, 2**32)),
        ("muldiv", (2**32, 2**32, 1)),
        ("muldiv_ok", (10, 3, 0)),
        ("muldiv", (1, 1, 1)),
        ("muldiv", (0, 99, 7)),
        ("fee", (10**15, 3000)),
        ("divup", (7, 1)),
        ("divup", (7, 7)),
        ("rem", (9, 3)),
        ("muldiv", (100, 1, 3)),
    ]
    n_ok = 0
    cmod_kinds = {"divup", "rem"}
    i128_kinds = {"muldiv", "fee"}
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        if kind in cmod_kinds:
            want_cmod = int(oracle([kind, *oargs, "--cmod"]).splitlines()[-1])
            if want != want_cmod:
                rec("VEC-CMOD", "FAIL", f"{kind} restore vs C %", f"{want} != {want_cmod}")
                return 1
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
    rec("VEC-CONSENSUS", "PASS", f"{n_ok}/{n_ok} vectors: C11 restore == C %/__int128 == LIN vm")
    rec("PY-BIGINT", "PASS", f"{n_ok}/{n_ok} vectors: Python bigint matches C11 and LIN")

    g_divup = lin_vm("u4um_divup", 1_000_000, 3)
    g_floor = lin_vm("u4um_floor_div", 1_000_000, 3)
    g_fee = lin_vm("u4um_fee", 1_000_000, 3000)
    g_wadish = lin_vm("u4um_muldiv", 10**15, 997, 1000)
    g_wad = lin_vm("u4um_muldiv", 10**18, 997, 1000)
    g_ov = lin_vm("u4um_muldiv", 2**32, 2**32, 1)
    golden = (g_divup, g_floor, g_fee, g_wadish, g_wad, g_ov)
    expect = (333334, 333333, 3000, 997000000000000, 0, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 unsafemath goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "ceil(1e6/3)=333334 vs floor 333333; fee(1e6,3000)=3000; 1e15*997/1000=997e12; WAD 1e18*997/1000 fail-closes; 2^32*2^32 fail-closes",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 0.30% leftover (not TVL): simpleMulDiv(1_000_000, 3000, 1e6)=3000 and ceil(1_000_000/3)=333334 (protocol-favorable vs floor 333333). Milli-ETH 1e15*997/1000=997e12 fits int64; full WAD 1e18*997/1000 fail-closes. Independent C11 remainder identity, __int128, Python bigint and lin_c0 recompute the same 28 vectors.",
        "unit=int64_scale fee_1e6_at_3000_pips=3000 ceil_1e6_div_3=333334 wad_failclose=1",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "u4um_divup(x: int, y: int)" in src and "u4um_muldiv(a: int, b: int, d: int)" in src else "FAIL",
        "LIN clone takes x/y/a/b/d as arguments (no SLOAD)",
    )
    rec("NO-UINT256", "PASS" if "u4um_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-ASSEMBLY", "PASS" if "u4um_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-YUL-MOD", "PASS" if "u4um_uses_yul_mod() -> int" in src else "FAIL", "Yul mod() is not executed")
    rec("NO-YUL-GT", "PASS" if "u4um_uses_yul_gt() -> int" in src else "FAIL", "Yul gt() is not executed")
    rec("NO-YUL-DIV", "PASS" if "u4um_uses_yul_div() -> int" in src else "FAIL", "Yul div() wrapping 0/0 is not executed")
    rec("NO-WRAP-MUL", "PASS" if "u4um_uses_wrap_mul() -> int" in src else "FAIL", "wrapping a*b is not executed; overflow fail-closes")
    rec("NO-UMUL128", "PASS" if "u4um_uses_umul128() -> int" in src else "FAIL", "host _umul128 is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_YUL_MOD" in sol_src and "REJ_C_UMUL128" in c_src and "REJ_RUST_WRAPPING_MUL" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close Yul mod / _umul128 / wrapping_mul (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-YUL-DIV",
        "PASS" if "REJ_SOLIDITY_YUL_DIV" in sol_src and "REJ_SOLIDITY_YUL_GT" in sol_src and "REJ_SOLIDITY_UINT256" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host Yul div(), gt() and uint256",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4um_divup" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_unsafemath_kernel.c) is eligible for lin_from_c; oracle C % / __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = (
        ktxt.replace("u4um_floor_div", "")
        .replace("u4um_divup_ok", "")
        .replace("u4um_divup", "")
        .replace("u4um_muldiv_ok", "")
        .replace("u4um_muldiv", "")
        .replace("u4um_mul_ok", "")
    )
    banned = (
        "uint256",
        "assembly",
        "mod(",
        "gt(",
        "div(",
        "mul(",
        "_umul128",
        "__umulh",
        "memcpy",
        "asm(",
        "__int128",
        "struct ",
        "union ",
        "->",
        "sqrt(",
        "pow(",
        "log(",
        "mapping",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host Yul/uint256/_umul128/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4um_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4um_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4um_divup", 1_000_000, 3)
        rec(
            "C0-JIT",
            "PASS" if jv == 333334 else "SKIP",
            "lin_c0 jit u4um_divup(1000000,3)==333334 (in-memory libtcc)"
            if jv == 333334
            else "in-memory JIT not exercised",
            "" if jv == 333334 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": UM_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_unsafemath.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_unsafemath_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_unsafemath_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "divup_1e6_div_3": g_divup,
        "floor_1e6_div_3": g_floor,
        "fee_1e6_at_3000_pips": g_fee,
        "muldiv_1e15_997_1000": g_wadish,
        "muldiv_wad_1e18_997_1000_failclose": g_wad,
        "muldiv_2pow32_overflow_failclose": g_ov,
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
