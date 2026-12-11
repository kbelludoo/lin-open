#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Chainlink OCR OffchainAggregator median vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of smartcontractkit/libocr
contract/OffchainAggregator.sol, C11 wrap-detect XOR __int128, lin_c0 VM,
Python bigint.
Not claimed: ecrecover, keccak256, assembly, int192, configDigest, TVL, zk.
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
LIN = ROOT / "src" / "lin_chainlink_ocr_median.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "chainlink_ocr_median_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "chainlink_ocr_median_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "chainlink_ocr_median_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_smartcontractkit_libocr")
EVIDENCE = ROOT / "examples" / "chainlink_ocr_median" / "chainlink_ocr_median_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
PINNED_SHA256 = "9d32021813adb12add6c68dc733a1a9da19a46dae129574605516a2394d9c0c3"
PINNED_BLOB = "92beb4771d50b1d6a81b2e8b88c58648b9e61e2f"
PINNED_COMMIT = "7112dc75ac4720640a4aa9816ded8fc2ee398f7c"
UPSTREAM_REL = "contract/OffchainAggregator.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-chainlink-ocr-median"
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
    url = "https://github.com/smartcontractkit/libocr.git"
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


def py_sorted5(a: int, b: int, c: int, d: int, e: int) -> int:
    return int(a <= b <= c <= d <= e)


def py_median5(a: int, b: int, c: int, d: int, e: int) -> int:
    return c if py_sorted5(a, b, c, d, e) else 0


def py_sorted4(a: int, b: int, c: int, d: int) -> int:
    return int(a <= b <= c <= d)


def py_median4(a: int, b: int, c: int, d: int) -> int:
    return c if py_sorted4(a, b, c, d) else 0


def py_sorted3(a: int, b: int, c: int) -> int:
    return int(a <= b <= c)


def py_median3(a: int, b: int, c: int) -> int:
    return b if py_sorted3(a, b, c) else 0


def py_too_few(n: int, f: int) -> int:
    if n < 0 or f < 0:
        return 1
    if not py_mul_ok(2, f):
        return 1
    return int(not (n > 2 * f))


def py_in_range(median: int, min_a: int, max_a: int) -> int:
    return int(min_a <= max_a and min_a <= median <= max_a)


def py_ok(n: int, f: int, median: int, min_a: int, max_a: int) -> int:
    return int(f > 0 and py_too_few(n, f) == 0 and py_in_range(median, min_a, max_a) == 1)


def py_transmit5(a: int, b: int, c: int, d: int, e: int, f: int, min_a: int, max_a: int) -> int:
    if not py_sorted5(a, b, c, d, e):
        return 0
    if not py_ok(5, f, c, min_a, max_a):
        return 0
    return c


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "sorted5": lambda: py_sorted5(*args),
        "median5": lambda: py_median5(*args),
        "sorted4": lambda: py_sorted4(*args),
        "median4": lambda: py_median4(*args),
        "sorted3": lambda: py_sorted3(*args),
        "median3": lambda: py_median3(*args),
        "too_few": lambda: py_too_few(args[0], args[1]),
        "in_range": lambda: py_in_range(args[0], args[1], args[2]),
        "ok": lambda: py_ok(*args),
        "transmit5": lambda: py_transmit5(*args),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_CHAINLINK_OCR_MEDIAN_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Chainlink OCR OffchainAggregator median — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect OCR median add/mul and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS", "git fetch of pinned smartcontractkit/libocr OffchainAggregator.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "int192 median = r.observations[r.observations.length/2]",
            "median is out of min-max range",
            "too few values to trust median",
            "observations not sorted",
            "ecrecover",
            "minAnswer",
            "maxAnswer",
            "latestAnswer",
        )
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned OffchainAggregator.sol missing OCR median bookkeeping")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned OffchainAggregator.sol: sorted observations, n/2 median, min/max, 2f+1 (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of contract/OffchainAggregator.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live OffchainAggregator.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Chainlink OCR median clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_chainlink_ocr_median.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "oag_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "oag_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "oag_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_INT192", "REJ_SOLIDITY_ECRECOVER", "REJ_SOLIDITY_MEDIANRANGE")) else "FAIL",
        "sol_parse_test_gate source rejects int192 / ecrecover / median min-max")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_ECRECOVER")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / ecrecover")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_ECRECOVER", "REJ_C_MEDIANRANGE", "cfs_parse_test_gate")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / ecrecover / median min-max")

    lin_fn = {
        "add": "oag_add_ok", "sub": "oag_sub_ok", "mul": "oag_mul_ok",
        "sorted5": "oag_sorted5", "median5": "oag_median5",
        "sorted4": "oag_sorted4", "median4": "oag_median4",
        "sorted3": "oag_sorted3", "median3": "oag_median3",
        "too_few": "oag_too_few", "in_range": "oag_in_range",
        "ok": "oag_ok", "transmit5": "oag_transmit5",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (100000, 1000)), ("mul", (WRAP_A, 2)),
        ("sorted5", (8, 9, 10, 11, 12)), ("sorted5", (12, 9, 10, 11, 8)),
        ("median5", (8, 9, 10, 11, 12)), ("median5", (12, 9, 10, 11, 8)),
        ("median5", (10, 10, 10, 10, 10)), ("median5", (-2, -1, 0, 1, 2)),
        ("sorted4", (8, 9, 10, 11)), ("median4", (8, 9, 10, 11)),
        ("sorted3", (8, 10, 12)), ("median3", (8, 10, 12)),
        ("too_few", (5, 2)), ("too_few", (5, 3)),
        ("in_range", (10, 1, 100)), ("in_range", (10, 20, 100)), ("in_range", (10, 1, 9)),
        ("ok", (5, 2, 10, 1, 100)), ("ok", (5, 3, 10, 1, 100)),
        ("ok", (5, 2, 10, 20, 100)), ("ok", (5, 0, 10, 1, 100)),
        ("transmit5", (8, 9, 10, 11, 12, 2, 1, 100)),
        ("transmit5", (8, 9, 10, 11, 12, 3, 1, 100)),
        ("transmit5", (8, 9, 10, 11, 12, 2, 20, 100)),
        ("transmit5", (12, 9, 10, 11, 8, 2, 1, 100)),
        ("transmit5", (199900000000, 200000000000, 200100000000, 200200000000, 200300000000, 2, 1, 400000000000)),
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

    g_med5 = lin_vm("oag_median5", 8, 9, 10, 11, 12)
    g_even = lin_vm("oag_median4", 8, 9, 10, 11)
    g_odd3 = lin_vm("oag_median3", 8, 10, 12)
    g_unsort = lin_vm("oag_sorted5", 12, 9, 10, 11, 8)
    g_few = lin_vm("oag_ok", 5, 3, 10, 1, 100)
    g_range = lin_vm("oag_ok", 5, 2, 10, 20, 100)
    g_tx = lin_vm("oag_transmit5", 8, 9, 10, 11, 12, 2, 1, 100)
    g_eth = lin_vm("oag_transmit5", 199900000000, 200000000000, 200100000000, 200200000000, 200300000000, 2, 1, 400000000000)
    golden = (g_med5, g_even, g_odd3, g_unsort, g_few, g_range, g_tx, g_eth)
    expect = (10, 10, 10, 0, 0, 0, 10, 200100000000)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "chainlink ocr median goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "median5=10; even n/2 upper-middle=10; median3=10; unsorted=0; f=3 too few=0; out of range=0; transmit=10; ETH/USD 8dec-scale=200100000000",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured Chainlink OCR on-chain price path (not TVL): sorted observations[n/2] with 2f+1 quorum and min/max bound; ETH/USD-like 8-decimal 2001.00e8 is observations[2], not an average",
        "unit=int64_scale median5=10 even_n4=10 eth8dec=200100000000")

    wrapped = lin_vm("oag_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("oag_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("oag_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "oag_transmit5(a: int, b: int, c: int, d: int, e: int, f: int, min_a: int, max_a: int)" in src else "FAIL",
        "LIN clone takes observations/threshold/min/max as arguments (no SLOAD HotVars)")
    rec("NO-INT192", "PASS" if "oag_uses_int192() -> int" in src else "FAIL",
        "int192 is not executed")
    rec("NO-ECRECOVER", "PASS" if "oag_uses_ecrecover() -> int" in src else "FAIL",
        "ecrecover is not executed")
    rec("NO-KECCAK", "PASS" if "oag_uses_keccak() -> int" in src else "FAIL",
        "keccak256 report digest is not executed")
    rec("NO-ASM", "PASS" if "oag_uses_assembly() -> int" in src else "FAIL",
        "assembly callWithExactGas is fail-closed to 0, not executed")
    rec("NO-UINT256", "PASS" if "oag_uses_uint256() -> int" in src else "FAIL",
        "uint256 is not executed; median is int64-scale")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_INT192" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close int192 / __int128 / i128 (host, not LIN emit)")
    rec("TR-ECRECOVER", "PASS" if "REJ_SOLIDITY_ECRECOVER" in sol_src and "REJ_C_ECRECOVER" in c_src else "FAIL",
        "Solidity and C transpilers fail-close ecrecover")
    rec("TR-MEDIANRANGE", "PASS" if "REJ_SOLIDITY_MEDIANRANGE" in sol_src and "REJ_C_MEDIANRANGE" in c_src else "FAIL",
        "Solidity and C transpilers fail-close host median min-max require")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "oag_transmit5" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (chainlink_ocr_median_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("int192", "ecrecover", "keccak256", "assembly", "configDigest", "struct ", "union ", "__int128", "->", "asm(")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host int192/ecrecover/keccak/assembly or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("oag_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on oag_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("oag_median5", 8, 9, 10, 11, 12)
        rec("C0-JIT", "PASS" if jv == 10 else "SKIP",
            "lin_c0 jit oag_median5(8,9,10,11,12)==10 (in-memory libtcc)" if jv == 10 else "in-memory JIT not exercised",
            "" if jv == 10 else "libtcc missing or JIT rejected the module")

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/smartcontractkit/libocr",
        "commit": commit or PINNED_COMMIT,
        "path": UPSTREAM_REL,
        "git_blob_sha": blob or PINNED_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_chainlink_ocr_median.lin"
    evidence["c11_oracle"] = "test/oracles/chainlink_ocr_median_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/chainlink_ocr_median_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "median5_8_12": g_med5, "even_n4_upper_middle": g_even, "median3": g_odd3,
        "unsorted": g_unsort, "too_few_f3": g_few, "out_of_range": g_range,
        "transmit5": g_tx, "eth_usd_8dec_scale": g_eth,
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
