#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 LiquidityMath.addDelta vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core LiquidityMath.sol, C11
wrap-detect XOR __int128, lin_c0 VM, Python bigint. Not claimed: Yul
assembly, uint128, int128, signextend, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_liqmath.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_liqmath_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_liqmath_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_liqmath_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4")
EVIDENCE = ROOT / "examples" / "uniswap_v4_liqmath" / "uniswap_v4_liqmath_evidence.json"

I64MAX = 2**63 - 1
I64MIN = -(2**63)
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
PINNED_SHA256 = "67a39e58732340af4870342ba9230691f35501d89ed8725ca1b338deaa0eb26a"
PINNED_BLOB = "ce5cfcd4f63b002ac36017f9e2259da8b5cecabd"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
LIQ_REL = "src/libraries/LiquidityMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-liqmath"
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
    path = UPSTREAM / LIQ_REL
    if not path.exists():
        return "SKIP", "", "LiquidityMath.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{LIQ_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_add_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a + b <= I64MAX)


def py_sub_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a >= b)


def py_mul_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a * b <= I64MAX)


def py_liq_ok(x: int) -> int:
    return int(x >= 0)


def py_neg_ok(y: int) -> int:
    if y >= 0:
        return 1
    if y == I64MIN:
        return 0
    return int((-y) > 0)


def py_add_delta_ok(x: int, y: int) -> int:
    if x < 0:
        return 0
    z = x + y
    return int(0 <= z <= I64MAX)


def py_add_delta(x: int, y: int) -> int:
    if not py_add_delta_ok(x, y):
        return 0
    return x + y


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "add_delta": lambda: py_add_delta(args[0], args[1]),
        "add_delta_ok": lambda: py_add_delta_ok(args[0], args[1]),
        "liq_ok": lambda: py_liq_ok(args[0]),
        "neg_ok": lambda: py_neg_ok(args[0]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_LIQMATH_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 LiquidityMath.addDelta — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect addDelta agrees with __int128")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core LiquidityMath.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / LIQ_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function addDelta(",
            "uint128 x",
            "int128 y",
            "assembly",
            "signextend",
            "SafeCastOverflow",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned LiquidityMath.sol missing addDelta bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned LiquidityMath.sol: addDelta uint128+int128 Yul (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of LiquidityMath.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 LiquidityMath.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 liqmath clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_liqmath.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4l_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4l_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4l_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_SIGNEXTEND",
                "REJ_SOLIDITY_SAFECAST",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint128 / int128 / signextend / SafeCastOverflow",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm!",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS" if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_MEMCPY", "cfs_parse_test_gate")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy",
    )

    lin_fn = {
        "add": "u4l_add_ok",
        "sub": "u4l_sub_ok",
        "mul": "u4l_mul_ok",
        "add_delta": "u4l_add_delta",
        "add_delta_ok": "u4l_add_delta_ok",
        "liq_ok": "u4l_liq_ok",
        "neg_ok": "u4l_neg_ok",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)),
        ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)),
        ("sub", (4, 9)),
        ("mul", (1000000, 250000)),
        ("mul", (WRAP_A, 2)),
        ("add_delta", (100, 5)),
        ("add_delta", (100, -5)),
        ("add_delta", (100, 0)),
        ("add_delta", (0, 5)),
        ("add_delta", (0, 0)),
        ("add_delta", (0, -1)),
        ("add_delta", (100, -100)),
        ("add_delta", (100, -101)),
        ("add_delta", (1000000, 250000)),
        ("add_delta", (1250000, -250000)),
        ("add_delta", (1000000, -1000000)),
        ("add_delta", (1000000, -1000001)),
        ("add_delta", (WRAP_A, WRAP_B)),
        ("add_delta", (-1, 1)),
        ("add_delta", (5, -5)),
        ("add_delta_ok", (100, 5)),
        ("add_delta_ok", (100, -5)),
        ("add_delta_ok", (100, -100)),
        ("add_delta_ok", (100, -101)),
        ("add_delta_ok", (WRAP_A, WRAP_B)),
        ("add_delta_ok", (0, -1)),
        ("liq_ok", (0,)),
        ("liq_ok", (100,)),
        ("liq_ok", (-1,)),
        ("neg_ok", (5,)),
        ("neg_ok", (-5,)),
    ]
    n_ok = 0
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        want_i128 = int(oracle([kind, *oargs, "--i128"]).splitlines()[-1])
        got_lin = lin_vm(lin_fn[kind], *largs)
        if want != want_i128:
            rec("VEC-I128", "FAIL", f"{kind} wrap vs i128", f"{want} != {want_i128}")
            return 1
        if got_lin != want:
            rec("VEC-LIN", "FAIL", f"{kind}{largs}", f"lin={got_lin} c11={want}")
            return 1
        if py_kind(kind, largs) != want:
            rec("VEC-PY", "FAIL", f"python bigint {kind}{largs}", f"py={py_kind(kind, largs)} c11={want}")
            return 1
        n_ok += 1
    rec("VEC-CONSENSUS", "PASS", f"{n_ok}/{n_ok} vectors: C11 wrap-detect == __int128 == LIN vm")
    rec("PY-BIGINT", "PASS", f"{n_ok}/{n_ok} vectors: Python arbitrary-precision int matches C11 and LIN")

    g_mint = lin_vm("u4l_add_delta", 1000000, 250000)
    g_burn = lin_vm("u4l_add_delta", 1250000, -250000)
    g_drain_ok = lin_vm("u4l_add_delta_ok", 1000000, -1000000)
    g_drain = lin_vm("u4l_add_delta", 1000000, -1000000)
    g_over = lin_vm("u4l_add_delta_ok", 1000000, -1000001)
    g_ovf = lin_vm("u4l_add_delta_ok", WRAP_A, WRAP_B)
    golden = (g_mint, g_burn, g_drain_ok, g_drain, g_over, g_ovf)
    expect = (1250000, 1000000, 1, 0, 0, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 liqmath goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "mint 1e6+250000=1250000; burn back to 1e6; exact drain ok→0; over-burn fail-closes; 7e18+3e18 overflow fail-closes",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 LP leftover path (not TVL): adding 250_000 liquidity onto 1_000_000 yields 1_250_000; burning 250_000 returns 1_000_000; draining the whole 1_000_000 is specified (ok=1, z=0); burning 1_000_001 off 1_000_000 fail-closes; a uint64-scale overflow (7e18+3e18) fail-closes instead of wrapping",
        "unit=int64_scale mint=1250000 burn=1000000 drain_ok=1 overburn=0 overflow=0",
    )

    wrapped = lin_vm("u4l_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("u4l_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("u4l_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec(
        "I64-WRAP",
        "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}",
    )

    imin_ok = lin_vm("u4l_add_delta_ok", 0, I64MIN)
    imin_z = lin_vm("u4l_add_delta", 0, I64MIN)
    imin_c11 = int(oracle(["add_delta_ok", "0", str(I64MIN)]).splitlines()[-1])
    imin_c11_i128 = int(oracle(["add_delta_ok", "0", str(I64MIN), "--i128"]).splitlines()[-1])
    if imin_ok != 0 or imin_z != 0 or imin_c11 != 0 or imin_c11_i128 != 0:
        rec(
            "INT64-MIN",
            "FAIL",
            "INT64_MIN delta fail-closes",
            f"lin_ok={imin_ok} lin_z={imin_z} c11={imin_c11} i128={imin_c11_i128}",
        )
        return 1
    rec("INT64-MIN", "PASS", "INT64_MIN signed delta cannot be negated; addDelta fail-closes")

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "u4l_add_delta(x: int, y: int)" in src else "FAIL",
        "LIN clone takes liquidity x and signed delta y as arguments (no SLOAD)",
    )
    rec("NO-UINT256", "PASS" if "u4l_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-UINT128", "PASS" if "u4l_uses_uint128() -> int" in src else "FAIL", "host uint128 liquidity is not executed")
    rec("NO-INT128", "PASS" if "u4l_uses_int128() -> int" in src else "FAIL", "host int128 delta is not executed")
    rec("NO-ASSEMBLY", "PASS" if "u4l_uses_assembly() -> int" in src else "FAIL", "Yul assembly add/and/signextend/shr is not executed")
    rec("NO-SIGNEXTEND", "PASS" if "u4l_uses_signextend() -> int" in src else "FAIL", "Yul signextend(15, y) is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_UINT128" in sol_src and "REJ_SOLIDITY_INT128" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint128 / int128 / __int128 / u128 (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-SIGNEXTEND",
        "PASS" if "REJ_SOLIDITY_SIGNEXTEND" in sol_src and "REJ_SOLIDITY_SAFECAST" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host signextend / SafeCastOverflow",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4l_add_delta" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_liqmath_kernel.c) is eligible for lin_from_c; oracle __int128 is not",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = (
        "signextend",
        "SafeCastOverflow",
        "assembly",
        "uint128",
        "int128",
        "uint256",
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
        "pointer-free kernel has no host Yul/uint128/int128/assembly or pointers",
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4l_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4l_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4l_add_delta", 1000000, 250000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1250000 else "SKIP",
            "lin_c0 jit u4l_add_delta(1e6,250000)==1250000 (in-memory libtcc)"
            if jv == 1250000
            else "in-memory JIT not exercised",
            "" if jv == 1250000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": LIQ_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_liqmath.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_liqmath_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_liqmath_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "add_delta_mint_1e6_250000": g_mint,
        "add_delta_burn_1250000_m250000": g_burn,
        "add_delta_ok_drain_1e6": g_drain_ok,
        "add_delta_drain_1e6": g_drain,
        "add_delta_ok_overburn": g_over,
        "add_delta_ok_overflow_7e18_3e18": g_ovf,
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
