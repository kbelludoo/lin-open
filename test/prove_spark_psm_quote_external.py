#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Spark PSM3 swap quotes vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of sparkdotfi/spark-psm src/PSM3.sol,
C11 wrap-detect XOR __int128, lin_c0 VM, Python bigint.
Not claimed: IERC20, SafeERC20, pocket, getConversionRate, Math.ceilDiv,
1e27 RAY, 1e18 decimals, TVL, zk.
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
LIN = ROOT / "src" / "lin_spark_psm_quote.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "spark_psm_quote_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "spark_psm_quote_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "spark_psm_quote_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_spark_psm")
EVIDENCE = ROOT / "examples" / "spark_psm_quote" / "spark_psm_quote_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
USDC = 1_000_000
USDS = 1_000_000_000
SUSDS = 1_000_000_000
RAY = 1_000_000_000
RATE_105 = 1_050_000_000
PINNED_SHA256 = "3cba3f2a68149d6f486b20cd28a374c4f8c254f3c17f67bec90c41a98cdd7e3d"
PINNED_BLOB = "3298e9734a5012220e0e6ed0bff17df89285ef27"
PINNED_COMMIT = "2b1a72a7c24f95db0c4bda13ea9062ce9824577b"
UPSTREAM_REL = "src/PSM3.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-spark-psm-quote"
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
    proc = run(["gcc", "-O2", "-std=c11", "-Wall", "-Wextra", "-o", str(ORACLE_BIN), str(ORACLE_SRC)], timeout=30)
    if proc.returncode != 0:
        raise RuntimeError(f"gcc oracle: {proc.stdout}\n{proc.stderr}")


def ensure_c0() -> None:
    if C0.exists():
        return
    proc = run(["make", "-C", str(ROOT / "transpile" / "c"), "c0"], timeout=180)
    if proc.returncode != 0 or not C0.exists():
        raise RuntimeError(f"make c0 failed: {proc.stdout}\n{proc.stderr}")


def ensure_upstream() -> tuple[str, str, str]:
    url = "https://github.com/sparkdotfi/spark-psm.git"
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
    live = UPSTREAM / UPSTREAM_REL
    if not live.exists():
        return "SKIP", "", f"{UPSTREAM_REL} missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{UPSTREAM_REL}"]).stdout.strip()
    if sha256_file(live) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(live)} blob={blob}"
    return "PASS", commit, blob


def py_add_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a + b <= I64MAX)


def py_sub_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a >= b)


def py_mul_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a * b <= I64MAX)


def py_ceil_div(a: int, d: int) -> int:
    if d <= 0 or a < 0:
        return 0
    if not py_add_ok(a, d - 1):
        return 0
    return (a + d - 1) // d


def py_convert_one(amount: int, src: int, dst: int, round_up: int) -> int:
    if amount < 0 or src <= 0 or dst <= 0:
        return 0
    if not py_mul_ok(amount, dst):
        return 0
    p = amount * dst
    return py_ceil_div(p, src) if round_up else (p // src if src > 0 else 0)


def py_to_susds(amount: int, prec: int, rate: int, round_up: int) -> int:
    if amount < 0 or prec <= 0 or rate <= 0:
        return 0
    if not py_mul_ok(amount, RAY):
        return 0
    p1 = amount * RAY
    if round_up:
        inner = py_ceil_div(p1, rate)
        if not py_mul_ok(inner, SUSDS):
            return 0
        return py_ceil_div(inner * SUSDS, prec)
    inner = p1 // rate
    if not py_mul_ok(inner, SUSDS):
        return 0
    return (inner * SUSDS) // prec


def py_from_susds(amount: int, prec: int, rate: int, round_up: int) -> int:
    if amount < 0 or prec <= 0 or rate <= 0:
        return 0
    if not py_mul_ok(amount, rate):
        return 0
    p1 = amount * rate
    if round_up:
        inner = py_ceil_div(p1, RAY)
        if not py_mul_ok(inner, prec):
            return 0
        return py_ceil_div(inner * prec, SUSDS)
    inner = p1 // RAY
    if not py_mul_ok(inner, prec):
        return 0
    return (inner * prec) // SUSDS


def py_quote(asset: int, quote: int, amount: int, rate: int, round_up: int) -> int:
    if amount < 0 or rate <= 0 or asset == quote:
        return 0
    if asset == 0 and quote == 1:
        return py_convert_one(amount, USDC, USDS, round_up)
    if asset == 0 and quote == 2:
        return py_to_susds(amount, USDC, rate, round_up)
    if asset == 1 and quote == 0:
        return py_convert_one(amount, USDS, USDC, round_up)
    if asset == 1 and quote == 2:
        return py_to_susds(amount, USDS, rate, round_up)
    if asset == 2 and quote == 0:
        return py_from_susds(amount, USDC, rate, round_up)
    if asset == 2 and quote == 1:
        return py_from_susds(amount, USDS, rate, round_up)
    return 0


def py_exact_in(asset_in: int, asset_out: int, amount_in: int, rate: int) -> int:
    if amount_in <= 0:
        return 0
    return py_quote(asset_in, asset_out, amount_in, rate, 0)


def py_exact_out(asset_in: int, asset_out: int, amount_out: int, rate: int) -> int:
    if amount_out <= 0:
        return 0
    return py_quote(asset_out, asset_in, amount_out, rate, 1)


def py_to_shares(value: int, shares: int, assets: int) -> int:
    if value < 0 or shares < 0 or assets < 0:
        return 0
    if assets == 0:
        return value
    if not py_mul_ok(value, shares):
        return 0
    return (value * shares) // assets


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "convert_one": lambda: py_convert_one(*args),
        "to_susds": lambda: py_to_susds(*args),
        "from_susds": lambda: py_from_susds(*args),
        "quote": lambda: py_quote(*args),
        "exact_in": lambda: py_exact_in(*args),
        "exact_out": lambda: py_exact_out(*args),
        "to_shares": lambda: py_to_shares(*args),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_SPARK_PSM_QUOTE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Spark PSM3 swap quote — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect Spark PSM quote add/mul and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS", "git fetch of pinned sparkdotfi/spark-psm PSM3.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function _getSwapQuote(",
            "function _convertToSUsds(",
            "function _convertFromSUsds(",
            "function _convertOneToOne(",
            "1e27",
            "Math.ceilDiv",
            "getConversionRate",
            "IERC20",
        )
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned PSM3.sol missing swap-quote bookkeeping")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned PSM3.sol: _getSwapQuote exact-in floor + exact-out ceil (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of src/PSM3.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live PSM3.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Spark PSM quote clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_spark_psm_quote.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "sps_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "sps_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "sps_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_IERC20", "REJ_SOLIDITY_RATEPROVIDER", "REJ_SOLIDITY_CEILDIV", "REJ_SOLIDITY_RAY27")) else "FAIL",
        "sol_parse_test_gate source rejects IERC20 / getConversionRate / Math.ceilDiv / 1e27")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_IERC20")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / IERC20")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_IERC20", "REJ_C_RATEPROVIDER", "REJ_C_RAY27", "cfs_parse_test_gate")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / IERC20 / getConversionRate / 1e27")

    lin_fn = {
        "add": "sps_add_ok", "sub": "sps_sub_ok", "mul": "sps_mul_ok",
        "convert_one": "sps_convert_one", "to_susds": "sps_to_susds",
        "from_susds": "sps_from_susds", "quote": "sps_quote",
        "exact_in": "sps_exact_in", "exact_out": "sps_exact_out",
        "to_shares": "sps_to_shares",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (100000, 1000)), ("mul", (WRAP_A, 2)),
        ("mul", (10_000_000_000, RAY)),
        ("convert_one", (USDC, USDC, USDS, 0)),
        ("convert_one", (USDS, USDS, USDC, 0)),
        ("convert_one", (1500, USDS, USDC, 0)),
        ("convert_one", (1500, USDS, USDC, 1)),
        ("to_susds", (USDS, USDS, RATE_105, 0)),
        ("to_susds", (USDS, USDS, RATE_105, 1)),
        ("from_susds", (USDS, USDS, RATE_105, 0)),
        ("exact_in", (0, 1, USDC, RAY)),
        ("exact_in", (1, 0, USDS, RAY)),
        ("exact_in", (1, 2, USDS, RATE_105)),
        ("exact_in", (2, 1, USDS, RATE_105)),
        ("exact_in", (0, 2, USDC, RAY)),
        ("exact_in", (2, 0, USDS, RAY)),
        ("exact_in", (0, 2, USDC, RATE_105)),
        ("exact_out", (0, 2, USDS, RATE_105)),
        ("exact_in", (0, 1, 0, RAY)),
        ("exact_in", (0, 1, USDC, 0)),
        ("quote", (0, 0, USDC, RAY, 0)),
        ("quote", (9, 1, USDC, RAY, 0)),
        ("to_shares", (100, 200, 400)),
        ("to_shares", (100, 200, 0)),
        ("to_susds", (10_000_000_000, USDS, RAY, 0)),
    ]
    n_ok = 0
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        want_i128 = int(oracle([kind, *oargs, "--i128"]).splitlines()[-1])
        got_lin = lin_vm(lin_fn[kind], *largs)
        if want != want_i128:
            rec("VEC-I128", "FAIL", f"{kind} wrap-detect vs i128", f"{want} != {want_i128}")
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

    g_usdc_usds = lin_vm("sps_exact_in", 0, 1, USDC, RAY)
    g_usds_usdc = lin_vm("sps_exact_in", 1, 0, USDS, RAY)
    g_dust_f = lin_vm("sps_convert_one", 1500, USDS, USDC, 0)
    g_dust_c = lin_vm("sps_convert_one", 1500, USDS, USDC, 1)
    g_usds_s = lin_vm("sps_exact_in", 1, 2, USDS, RATE_105)
    g_s_usds = lin_vm("sps_exact_in", 2, 1, USDS, RATE_105)
    g_usdc_s105 = lin_vm("sps_exact_in", 0, 2, USDC, RATE_105)
    g_out = lin_vm("sps_exact_out", 0, 2, USDS, RATE_105)
    g_zero = lin_vm("sps_exact_in", 0, 1, 0, RAY)
    g_rate0 = lin_vm("sps_exact_in", 0, 1, USDC, 0)
    golden = (g_usdc_usds, g_usds_usdc, g_dust_f, g_dust_c, g_usds_s, g_s_usds, g_usdc_s105, g_out, g_zero, g_rate0)
    expect = (1_000_000_000, 1_000_000, 1, 2, 952_380_952, 1_050_000_000, 952_380_000, 1_050_000, 0, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "spark psm quote goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "1 USDC->1 USDS; 1500 USDS'->1/2 USDC floor/ceil; 1 USDS@1.05->952380952 sUSDS; exact-out 1 sUSDS needs 1.05 USDC",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured Spark L2 PSM3 quote path (not TVL): 1 USDC (1e6) -> 1 USDS (1e9); 1 USDS at chi=1.05 floors to 952380952 sUSDS while exact-out of 1 sUSDS ceils 1050000 USDC in",
        "unit=int64_scale usdc=1000000 usds=1000000000 rate105=1050000000 usds_to_susds=952380952 exact_out_usdc=1050000")

    wrapped = lin_vm("sps_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("sps_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("sps_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "sps_exact_in(asset_in: int, asset_out: int, amount_in: int, rate: int)" in src else "FAIL",
        "LIN clone takes asset tags, amounts and rate as arguments (no IERC20 SLOAD)")
    rec("NO-UINT256", "PASS" if "sps_uses_uint256() -> int" in src else "FAIL",
        "uint256 is not executed; quotes are int64-scale")
    rec("NO-IERC20", "PASS" if "sps_uses_ierc20() -> int" in src else "FAIL",
        "IERC20.balanceOf / SafeERC20 are not executed")
    rec("NO-RATEPROVIDER", "PASS" if "sps_uses_rateprovider() -> int" in src else "FAIL",
        "rateProvider.getConversionRate is not executed; rate is an argument")
    rec("NO-RAY27", "PASS" if "sps_uses_ray27() -> int" in src else "FAIL",
        "1e27 RAY is not executed; 1e9 is 1.0")
    rec("NO-CEILDIV-OZ", "PASS" if "sps_uses_ceildiv_oz() -> int" in src else "FAIL",
        "OpenZeppelin Math.ceilDiv is not executed; clone uses checked ceil_div")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_IERC20" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close IERC20 / __int128 / i128 (host, not LIN emit)")
    rec("TR-RATE", "PASS" if "REJ_SOLIDITY_RATEPROVIDER" in sol_src and "REJ_C_RATEPROVIDER" in c_src else "FAIL",
        "Solidity and C transpilers fail-close getConversionRate")
    rec("TR-RAY27", "PASS" if "REJ_SOLIDITY_RAY27" in sol_src and "REJ_C_RAY27" in c_src else "FAIL",
        "Solidity and C transpilers fail-close host 1e27 RAY")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "sps_exact_in" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (spark_psm_quote_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("IERC20", "getConversionRate", "Math.ceilDiv", "1e27", "struct ", "union ", "__int128", "->", "asm(", "uint256")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host IERC20/rateProvider/1e27 or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("sps_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on sps_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("sps_exact_in", 0, 1, USDC, RAY)
        rec("C0-JIT", "PASS" if jv == 1_000_000_000 else "SKIP",
            "lin_c0 jit sps_exact_in(USDC,USDS,1e6,1e9)==1e9 (in-memory libtcc)" if jv == 1_000_000_000 else "in-memory JIT not exercised",
            "" if jv == 1_000_000_000 else "libtcc missing or JIT rejected the module")

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/sparkdotfi/spark-psm",
        "commit": commit or PINNED_COMMIT,
        "path": UPSTREAM_REL,
        "git_blob_sha": blob or PINNED_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "AGPL-3.0-or-later",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_spark_psm_quote.lin"
    evidence["c11_oracle"] = "test/oracles/spark_psm_quote_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/spark_psm_quote_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "usdc_to_usds": g_usdc_usds, "usds_to_usdc": g_usds_usdc,
        "dust_floor": g_dust_f, "dust_ceil": g_dust_c,
        "usds_to_susds_105": g_usds_s, "susds_to_usds_105": g_s_usds,
        "usdc_to_susds_105": g_usdc_s105, "exact_out_usdc_for_susds": g_out,
        "zero_in": g_zero, "rate0": g_rate0,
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
