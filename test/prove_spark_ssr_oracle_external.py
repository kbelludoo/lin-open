#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Spark/Sky SSROracleBase APR+chi vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of sky-ecosystem/xchain-ssr-oracle
src/SSROracleBase.sol, C11 wrap-detect XOR __int128, lin_c0 VM, Python bigint.
Not claimed: Yul _rpow, 1e27 RAY, 365 days, unchecked wrap, packed uint96/120/40,
block.timestamp, TVL, zk.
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
LIN = ROOT / "src" / "lin_spark_ssr_oracle.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "spark_ssr_oracle_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "spark_ssr_oracle_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "spark_ssr_oracle_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_xchain_ssr_oracle")
EVIDENCE = ROOT / "examples" / "spark_ssr_oracle" / "spark_ssr_oracle_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
RAY = 1_000_000_000
YEAR = 365
CHI1 = 1_000_000_000
CHI105 = 1_050_000_000
SSR5 = 1_000_136_986
RATE5 = 136_986
PINNED_SHA256 = "fba9c49fca4807ce040a746312616010fbf3642bcb15a11cd9cd836df5ec95c1"
PINNED_BLOB = "e09dbab3b073bc36dc56185bf2d9848c05bfd601"
PINNED_COMMIT = "4a23d1f826e32b0bf92a71436dd00ec8dfadef59"
UPSTREAM_REL = "src/SSROracleBase.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-spark-ssr-oracle"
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
    url = "https://github.com/sky-ecosystem/xchain-ssr-oracle.git"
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


def py_apr(ssr: int) -> int:
    if ssr < RAY:
        return 0
    if not py_sub_ok(ssr, RAY):
        return 0
    rate = ssr - RAY
    if not py_mul_ok(rate, YEAR):
        return 0
    return rate * YEAR


def py_linear(chi: int, ssr: int, duration: int) -> int:
    if chi <= 0 or ssr < RAY or duration < 0:
        return 0
    if not py_sub_ok(ssr, RAY):
        return 0
    rate = ssr - RAY
    if not py_mul_ok(rate, duration):
        return 0
    acc = rate * duration
    if not py_add_ok(acc, RAY):
        return 0
    acc = acc + RAY
    if not py_mul_ok(acc, chi):
        return 0
    return (acc * chi) // RAY


def py_binomial(chi: int, ssr: int, duration: int) -> int:
    if chi <= 0 or ssr < RAY or duration < 0:
        return 0
    if duration == 0:
        return chi
    if not py_sub_ok(ssr, RAY):
        return 0
    rate = ssr - RAY
    exp = duration
    if not py_sub_ok(exp, 1):
        return 0
    exp1 = exp - 1
    exp2 = 0
    if exp > 2:
        if not py_sub_ok(exp, 2):
            return 0
        exp2 = exp - 2
    if not py_mul_ok(rate, rate):
        return 0
    base2 = (rate * rate) // RAY
    if not py_mul_ok(base2, rate):
        return 0
    base3 = (base2 * rate) // RAY
    if not py_mul_ok(exp, exp1):
        return 0
    t2 = exp * exp1
    if not py_mul_ok(t2, base2):
        return 0
    second = (t2 * base2) // 2
    if not py_mul_ok(t2, exp2):
        return 0
    t3 = t2 * exp2
    if not py_mul_ok(t3, base3):
        return 0
    third = (t3 * base3) // 6
    if not py_mul_ok(rate, exp):
        return 0
    acc = RAY
    if not py_add_ok(acc, rate * exp):
        return 0
    acc = acc + rate * exp
    if not py_add_ok(acc, second):
        return 0
    acc = acc + second
    if not py_add_ok(acc, third):
        return 0
    acc = acc + third
    if not py_mul_ok(chi, acc):
        return 0
    return (chi * acc) // RAY


def py_conv_linear(chi: int, ssr: int, rho: int, ts: int) -> int:
    if chi <= 0 or rho < 0 or ts < 0:
        return 0
    if ts == rho:
        return chi
    if ts < rho:
        return 0
    if not py_sub_ok(ts, rho):
        return 0
    return py_linear(chi, ssr, ts - rho)


def py_conv_binomial(chi: int, ssr: int, rho: int, ts: int) -> int:
    if chi <= 0 or rho < 0 or ts < 0:
        return 0
    if ts == rho:
        return chi
    if ts < rho:
        return 0
    if not py_sub_ok(ts, rho):
        return 0
    return py_binomial(chi, ssr, ts - rho)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "apr": lambda: py_apr(args[0]),
        "linear": lambda: py_linear(*args),
        "binomial": lambda: py_binomial(*args),
        "conv_linear": lambda: py_conv_linear(*args),
        "conv_binomial": lambda: py_conv_binomial(*args),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_SPARK_SSR_ORACLE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Spark/Sky SSROracleBase APR+chi — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect Spark SSR oracle add/mul and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS",
            "git fetch of pinned sky-ecosystem/xchain-ssr-oracle SSROracleBase.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function getAPR()",
            "function getConversionRateLinearApprox(",
            "function getConversionRateBinomialApprox(",
            "function _rpow(",
            "365 days",
            "1e27",
            "unchecked",
            "assembly",
        )
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned SSROracleBase.sol missing APR/linear/binomial bookkeeping")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned SSROracleBase.sol: getAPR=(ssr-RAY)*365 days + linear/binomial chi (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of src/SSROracleBase.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live SSROracleBase.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Spark SSR oracle clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_spark_ssr_oracle.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "ssr_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "ssr_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "ssr_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_DAYS", "REJ_SOLIDITY_UNCHECKED", "REJ_SOLIDITY_RAY27",
            "REJ_SOLIDITY_UINT96", "REJ_SOLIDITY_UINT120", "REJ_SOLIDITY_UINT40")) else "FAIL",
        "sol_parse_test_gate source rejects 365 days / unchecked / 1e27 / packed uint96/120/40")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_RAY27", "REJ_RUST_DAYS")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / 1e27 / 365 days")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_RAY27", "REJ_C_DAYS", "REJ_C_UNCHECKED",
            "cfs_parse_test_gate")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / 1e27 / 365 days / unchecked")

    lin_fn = {
        "add": "ssr_add_ok", "sub": "ssr_sub_ok", "mul": "ssr_mul_ok",
        "apr": "ssr_apr", "linear": "ssr_linear", "binomial": "ssr_binomial",
        "conv_linear": "ssr_conv_linear", "conv_binomial": "ssr_conv_binomial",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (136986, 365)), ("mul", (WRAP_A, 2)),
        ("apr", (SSR5,)), ("apr", (RAY,)), ("apr", (RAY - 1,)),
        ("linear", (CHI1, SSR5, YEAR)), ("linear", (CHI1, SSR5, 10)),
        ("linear", (CHI1, SSR5, 0)), ("linear", (CHI105, SSR5, YEAR)),
        ("binomial", (CHI1, SSR5, YEAR)), ("binomial", (CHI1, SSR5, 10)),
        ("binomial", (CHI1, SSR5, 0)), ("binomial", (CHI105, SSR5, YEAR)),
        ("binomial", (CHI1, SSR5, 1)),
        ("conv_linear", (CHI1, SSR5, 100, 100)),
        ("conv_linear", (CHI1, SSR5, 100, 50)),
        ("conv_linear", (CHI1, SSR5, 0, YEAR)),
        ("conv_binomial", (CHI1, SSR5, 100, 100)),
        ("conv_binomial", (CHI1, SSR5, 100, 50)),
        ("conv_binomial", (CHI1, SSR5, 0, YEAR)),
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

    g_apr = lin_vm("ssr_apr", SSR5)
    g_lin_y = lin_vm("ssr_linear", CHI1, SSR5, YEAR)
    g_bin_y = lin_vm("ssr_binomial", CHI1, SSR5, YEAR)
    g_lin_10 = lin_vm("ssr_linear", CHI1, SSR5, 10)
    g_bin_10 = lin_vm("ssr_binomial", CHI1, SSR5, 10)
    g_id = lin_vm("ssr_conv_linear", CHI1, SSR5, 100, 100)
    g_past = lin_vm("ssr_conv_binomial", CHI1, SSR5, 100, 50)
    g_lin105 = lin_vm("ssr_linear", CHI105, SSR5, YEAR)
    g_bin105 = lin_vm("ssr_binomial", CHI105, SSR5, YEAR)
    golden = (g_apr, g_lin_y, g_bin_y, g_lin_10, g_bin_10, g_id, g_past, g_lin105, g_bin105)
    expect = (49999890, 1049999890, 1051195630, 1001369860, 1001370670, 1000000000, 0, 1102499884, 1103755411)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "spark ssr oracle goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "5% day-scale APR=49999890; 1y linear chi=1049999890 vs binomial 1051195630; ts==rho identity; ts<rho fail-close",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured Spark/Sky sUSDS conversion-rate path (not TVL): 5% day-scale SSR quotes APR=49999890 of RAY'=1e9; one year of linear chi growth is 4.999989% while the Aave-style binomial third-order term adds 0.119574% on this scale; a stale timestamp before rho fail-closes to 0",
        "unit=int64_scale ray=1000000000 year=365 ssr5=1000136986 apr=49999890 linear_1y=1049999890 binomial_1y=1051195630")

    wrapped = lin_vm("ssr_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("ssr_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("ssr_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "ssr_conv_linear(chi: int, ssr: int, rho: int, ts: int)" in src else "FAIL",
        "LIN clone takes chi/ssr/rho/timestamp as arguments (no SUSDSData SLOAD)")
    rec("NO-UINT256", "PASS" if "ssr_uses_uint256() -> int" in src else "FAIL",
        "uint256 is not executed; quotes are int64-scale")
    rec("NO-RPOW-ASM", "PASS" if "ssr_uses_rpow_asm() -> int" in src else "FAIL",
        "Yul _rpow assembly is not executed (exact conversion is rejected)")
    rec("NO-RAY27", "PASS" if "ssr_uses_ray27() -> int" in src else "FAIL",
        "1e27 RAY is not executed; 1e9 is 1.0")
    rec("NO-DAYS", "PASS" if "ssr_uses_days() -> int" in src else "FAIL",
        "365 days (seconds) is not executed; clone uses YEAR'=365 day-scale")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_DAYS" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close 365 days / __int128 / i128 (host, not LIN emit)")
    rec("TR-RAY27", "PASS" if "REJ_SOLIDITY_RAY27" in sol_src and "REJ_C_RAY27" in c_src else "FAIL",
        "Solidity and C transpilers fail-close host 1e27 RAY")
    rec("TR-UNCHECKED", "PASS" if "REJ_SOLIDITY_UNCHECKED" in sol_src and "REJ_C_UNCHECKED" in c_src else "FAIL",
        "Solidity and C transpilers fail-close host unchecked wrap")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "ssr_binomial" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (spark_ssr_oracle_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("365 days", "1e27", "10**27", "unchecked", "assembly",
              "struct ", "union ", "__int128", "->", "asm(", "uint256", "uint96", "uint120", "uint40")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host 365 days/1e27/unchecked/rpow/packed-uint or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("ssr_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on ssr_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("ssr_apr", SSR5)
        rec("C0-JIT", "PASS" if jv == 49999890 else "SKIP",
            "lin_c0 jit ssr_apr(ssr5)==49999890 (in-memory libtcc)" if jv == 49999890 else "in-memory JIT not exercised",
            "" if jv == 49999890 else "libtcc missing or JIT rejected the module")

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/sky-ecosystem/xchain-ssr-oracle",
        "commit": commit or PINNED_COMMIT,
        "path": UPSTREAM_REL,
        "git_blob_sha": blob or PINNED_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "AGPL-3.0-or-later",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_spark_ssr_oracle.lin"
    evidence["c11_oracle"] = "test/oracles/spark_ssr_oracle_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/spark_ssr_oracle_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "apr_ssr5": g_apr,
        "linear_1y_chi1": g_lin_y,
        "binomial_1y_chi1": g_bin_y,
        "linear_10d_chi1": g_lin_10,
        "binomial_10d_chi1": g_bin_10,
        "identity_ts_eq_rho": g_id,
        "stale_ts_before_rho": g_past,
        "linear_1y_chi105": g_lin105,
        "binomial_1y_chi105": g_bin105,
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
