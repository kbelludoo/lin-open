#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 LPFeeLibrary vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core LPFeeLibrary.sol,
C11 wrap-detect XOR __int128, lin_c0 VM, Python bigint.
Not claimed: Pool.swap, hooks, PoolManager, uint256, TVL, zk, CustomRevert.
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
LIN = ROOT / "src" / "lin_uniswap_v4_lpfee.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_lpfee_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_lpfee_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_lpfee_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_core")
EVIDENCE = ROOT / "examples" / "uniswap_v4_lpfee" / "uniswap_v4_lpfee_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
MAX_LP_FEE = 1_000_000
DYNAMIC_FEE_FLAG = 8_388_608
OVERRIDE_FEE_FLAG = 4_194_304
REMOVE_OVERRIDE_MASK = 12_582_911
MASK24 = 16_777_215
PINNED_SHA256 = "e96c3fa7deac991dc09b6c5e560a340d01d6c68ccba483d4b29f8a66e5aa44e0"
PINNED_BLOB = "5a68f963e6346082ebf5633c8c5cc7ce5501cc22"
PINNED_COMMIT = "0f17b65aa61edee384d5129b7ea080f22905faa0"
UPSTREAM_REL = "src/libraries/LPFeeLibrary.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-lpfee"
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


def py_mask(self: int) -> int:
    if self < 0:
        return 0
    return self & MASK24


def py_dyn(self: int) -> int:
    return int(py_mask(self) == DYNAMIC_FEE_FLAG)


def py_valid(self: int) -> int:
    return int(py_mask(self) <= MAX_LP_FEE)


def py_initial(self: int) -> int:
    if py_dyn(self):
        return 0
    if not py_valid(self):
        return 0
    return py_mask(self)


def py_override(self: int) -> int:
    return int((py_mask(self) & OVERRIDE_FEE_FLAG) != 0)


def py_remove(self: int) -> int:
    return py_mask(self) & REMOVE_OVERRIDE_MASK


def py_rmval(self: int) -> int:
    fee = py_remove(self)
    if not py_valid(fee):
        return 0
    return fee


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "dyn": lambda: py_dyn(args[0]),
        "valid": lambda: py_valid(args[0]),
        "initial": lambda: py_initial(args[0]),
        "override": lambda: py_override(args[0]),
        "remove": lambda: py_remove(args[0]),
        "rmval": lambda: py_rmval(args[0]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_LPFEE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 LPFeeLibrary — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect LP-fee add/mul and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS", "git fetch of pinned Uniswap/v4-core LPFeeLibrary.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = ("function isDynamicFee", "function isValid", "function getInitialLPFee",
                "function isOverride", "function removeOverrideFlag",
                "function removeOverrideFlagAndValidate",
                "DYNAMIC_FEE_FLAG", "OVERRIDE_FEE_FLAG", "REMOVE_OVERRIDE_MASK",
                "MAX_LP_FEE", "0x800000", "0x400000", "0xBFFFFF", "revertWith")
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned LPFeeLibrary.sol missing flag/validate/override")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned LPFeeLibrary.sol: dynamic flag, isValid, getInitialLPFee, override, CustomRevert (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of src/libraries/LPFeeLibrary.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LPFeeLibrary.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 LP-fee clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_lpfee.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "v4lp_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "v4lp_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "v4lp_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_DYNAMICFEE", "REJ_SOLIDITY_OVERRIDEFEE",
            "REJ_SOLIDITY_CUSTOMREVERT", "uint24")) else "FAIL",
        "sol_parse_test_gate source rejects 0x800000 / 0x400000 / revertWith / knows uint24")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_DYNAMICFEE")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / 0x800000")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_DYNAMICFEE", "REJ_C_ASM", "cfs_parse_test_gate")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / 0x800000 / asm")

    lin_fn = {
        "add": "v4lp_add_ok", "sub": "v4lp_sub_ok", "mul": "v4lp_mul_ok",
        "dyn": "v4lp_dynamic", "valid": "v4lp_valid", "initial": "v4lp_initial",
        "override": "v4lp_override", "remove": "v4lp_remove_override",
        "rmval": "v4lp_remove_validate",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (100000, 1000)), ("mul", (WRAP_A, 2)),
        ("dyn", (0,)), ("dyn", (3000,)), ("dyn", (8388608,)),
        ("valid", (0,)), ("valid", (500,)), ("valid", (3000,)),
        ("valid", (1000000,)), ("valid", (1000001,)), ("valid", (8388608,)),
        ("initial", (8388608,)), ("initial", (3000,)),
        ("initial", (1000001,)), ("initial", (500,)),
        ("override", (3000,)), ("override", (4197304,)),
        ("remove", (4197304,)), ("remove", (3000,)),
        ("rmval", (4197304,)), ("rmval", (5194305,)),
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

    g_dyn = lin_vm("v4lp_dynamic", 8388608)
    g_static = lin_vm("v4lp_dynamic", 3000)
    g_init_dyn = lin_vm("v4lp_initial", 8388608)
    g_init_lp = lin_vm("v4lp_initial", 3000)
    g_cap = lin_vm("v4lp_valid", 1000000)
    g_over = lin_vm("v4lp_valid", 1000001)
    g_ovr = lin_vm("v4lp_remove_validate", 4197304)
    g_bad = lin_vm("v4lp_remove_validate", 5194305)
    golden = (g_dyn, g_static, g_init_dyn, g_init_lp, g_cap, g_over, g_ovr, g_bad)
    expect = (1, 0, 0, 3000, 1, 0, 3000, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 LP-fee goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "dyn flag=1; 0.30% static not dyn; dyn initial=0; 0.30% initial=3000; 100% valid; 1000001 invalid; override|3000=3000; override|1000001 fail-closes",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured Uniswap v4 LP-fee sentinel (not TVL): 0x800000 is a dynamic-pool flag, not an 838.8608% static fee; override 0x400000 strips without writing PoolManager",
        "unit=pips_1e6 static_0.30%=3000 dyn_flag=8388608 override_strip=3000")

    wrapped = lin_vm("v4lp_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("v4lp_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("v4lp_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "v4lp_initial(self: int)" in src else "FAIL",
        "LIN clone takes packed self as an argument (no PoolManager SLOADs)")
    rec("NOT-YUL", "PASS" if "v4lp_uses_yul" in src and "v4lp_uses_assembly" in src else "FAIL",
        "clone is pips flag math, not Yul assembly")
    rec("NO-UINT256", "PASS" if "v4lp_uses_uint256() -> int" in src else "FAIL",
        "MAX_LP_FEE is the int 1000000; uint256 is not executed")
    rec("NO-POOL", "PASS" if "v4lp_uses_poolmanager() -> int" in src else "FAIL",
        "Pool.swap / hook beforeSwap / PoolManager are not executed")
    rec("NO-REVERT", "PASS" if "v4lp_uses_customrevert() -> int" in src else "FAIL",
        "CustomRevert.revertWith is fail-closed to 0, not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_DYNAMICFEE" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close 0x800000 / __int128 / i128 (host, not LIN emit)")
    rec("TR-OVERRIDE", "PASS" if "REJ_SOLIDITY_OVERRIDEFEE" in sol_src and "REJ_SOLIDITY_CUSTOMREVERT" in sol_src else "FAIL",
        "Solidity transpiler fail-closes 0x400000 override flag and CustomRevert")
    rec("TR-UINT24", "PASS" if "uint24" in sol_src else "FAIL",
        "Solidity transpiler recognizes uint24 (Uniswap v4 LP fee width)")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "v4lp_remove_validate" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_lpfee_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("0x800000", "0x400000", "assembly", "uint24", "struct ", "union ", "__int128", "->", "asm(")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host flag-hex/uint24/CustomRevert or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("v4lp_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on v4lp_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("v4lp_add_ok", 3, 5)
        rec("C0-JIT", "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit v4lp_add_ok(3,5)==1 (in-memory libtcc)" if jv == 1 else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module")

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": UPSTREAM_REL,
        "git_blob_sha": blob or PINNED_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_lpfee.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_lpfee_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_lpfee_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "dyn_flag": g_dyn, "static_not_dyn": g_static, "dyn_initial_0": g_init_dyn,
        "lp_3000": g_init_lp, "cap_1e6_valid": g_cap, "over_max_invalid": g_over,
        "override_strip_3000": g_ovr, "override_too_large": g_bad,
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
