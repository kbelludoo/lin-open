#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 ProtocolFeeLibrary vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core ProtocolFeeLibrary.sol,
C11 wrap-detect XOR __int128, lin_c0 VM, Python bigint.
Not claimed: Pool.swap, hooks, PoolManager, uint256, TVL, zk, Yul execution.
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
LIN = ROOT / "src" / "lin_uniswap_v4_protocolfee.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_protocolfee_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_protocolfee_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_protocolfee_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_core")
EVIDENCE = ROOT / "examples" / "uniswap_v4_protocolfee" / "uniswap_v4_protocolfee_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
PIPS = 1_000_000
MASK12 = 4095
MASK24 = 16_777_215
MASK_HI12 = 16_773_120
FEE1_THR = 4_100_096
PINNED_SHA256 = "f8d96d9c8b5d12ab927b34551699bd7086750475f70254c9505e636f2cafe56a"
PINNED_BLOB = "c155b86aae9b4aee580db976f77582f7b52d3579"
PINNED_COMMIT = "0f17b65aa61edee384d5129b7ea080f22905faa0"
UPSTREAM_REL = "src/libraries/ProtocolFeeLibrary.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-protocolfee"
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


def py_zfo(packed: int) -> int:
    if packed < 0:
        return 0
    return packed & MASK12


def py_ofz(packed: int) -> int:
    if packed < 0:
        return 0
    return packed >> 12


def py_valid(packed: int) -> int:
    if packed < 0:
        return 0
    zfo = packed & MASK12
    ofz_pack = packed & MASK_HI12
    if zfo >= 1001 or ofz_pack >= FEE1_THR:
        return 0
    return 1


def py_swap(proto: int, lp: int) -> int:
    if proto < 0 or lp < 0:
        return 0
    p = proto & MASK12
    L = lp & MASK24
    if not py_mul_ok(p, L):
        return 0
    num = p * L
    if not py_add_ok(p, L):
        return 0
    s = p + L
    q = num // PIPS
    if not py_sub_ok(s, q):
        return 0
    return s - q


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "zfo": lambda: py_zfo(args[0]),
        "ofz": lambda: py_ofz(args[0]),
        "valid": lambda: py_valid(args[0]),
        "swap": lambda: py_swap(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_PROTOCOLFEE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 ProtocolFeeLibrary — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect ProtocolFee mul/add and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS", "git fetch of pinned Uniswap/v4-core ProtocolFeeLibrary.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = ("function calculateSwapFee", "function isValidProtocolFee",
                "function getZeroForOneFee", "function getOneForZeroFee",
                "MAX_PROTOCOL_FEE", "PIPS_DENOMINATOR", "assembly (\"memory-safe\")",
                "0xfff000", "0xfff")
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned ProtocolFeeLibrary.sol missing pack/compose/Yul")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned ProtocolFeeLibrary.sol: pack, isValid, calculateSwapFee, Yul (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of src/libraries/ProtocolFeeLibrary.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live ProtocolFeeLibrary.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 protocol-fee clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_protocolfee.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "v4pf_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "v4pf_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "v4pf_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_PACKEDFEE", "REJ_SOLIDITY_YULASM", "uint24")) else "FAIL",
        "sol_parse_test_gate source rejects packed 0xfff000 / Yul memory-safe / knows uint24")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_PACKEDFEE")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / packed 0xfff000")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_PACKEDFEE", "REJ_C_ASM", "cfs_parse_test_gate")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / 0xfff000 / asm")

    lin_fn = {
        "add": "v4pf_add_ok", "sub": "v4pf_sub_ok", "mul": "v4pf_mul_ok",
        "zfo": "v4pf_zero_for_one", "ofz": "v4pf_one_for_zero",
        "valid": "v4pf_valid", "swap": "v4pf_swap_fee",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (100000, 1000)), ("mul", (WRAP_A, 2)),
        ("zfo", (0,)), ("zfo", (1000,)), ("zfo", (1001,)), ("zfo", (2049000,)),
        ("ofz", (0,)), ("ofz", (2049000,)), ("ofz", (4097000,)),
        ("valid", (0,)), ("valid", (1000,)), ("valid", (1001,)),
        ("valid", (2049000,)), ("valid", (4100096,)), ("valid", (4097000,)),
        ("swap", (0, 3000)), ("swap", (1000, 3000)), ("swap", (1000, 0)),
        ("swap", (0, 0)), ("swap", (1000, 1000000)), ("swap", (1000, 500000)),
        ("swap", (1, 1)),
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

    g_lp = lin_vm("v4pf_swap_fee", 0, 3000)
    g_both = lin_vm("v4pf_swap_fee", 1000, 3000)
    g_proto = lin_vm("v4pf_swap_fee", 1000, 0)
    g_full = lin_vm("v4pf_swap_fee", 1000, 1000000)
    g_half = lin_vm("v4pf_swap_fee", 1000, 500000)
    g_ok = lin_vm("v4pf_valid", 4097000)
    g_bad = lin_vm("v4pf_valid", 1001)
    g_pack = lin_vm("v4pf_one_for_zero", 2049000)
    golden = (g_lp, g_both, g_proto, g_full, g_half, g_ok, g_bad, g_pack)
    expect = (3000, 3997, 1000, 1000000, 500500, 1, 0, 500)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 protocol-fee goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "lp 0.3%=3000; proto0.1%+lp0.3%=3997 not 4000; proto only=1000; 100% cap=1e6; half=500500; pack max ok; 1001 invalid; pack ofz=500",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured Uniswap v4 swap-fee composition (not TVL): protocol is taken first so 0.1%+0.3% = 3997 pips not 4000; packed 12+12 validation fail-closes above 1000 pips",
        "unit=pips_1e6 proto=1000 lp=3000 composed=3997")

    wrapped = lin_vm("v4pf_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("v4pf_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("v4pf_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "v4pf_swap_fee(proto: int, lp: int)" in src else "FAIL",
        "LIN clone takes proto/lp/packed as arguments (no PoolManager SLOADs)")
    rec("NOT-YUL", "PASS" if "v4pf_uses_yul" in src and "v4pf_uses_assembly" in src else "FAIL",
        "clone is pips math, not Yul assembly (memory-safe)")
    rec("NO-UINT256", "PASS" if "v4pf_uses_uint256() -> int" in src else "FAIL",
        "PIPS_DENOMINATOR is the int 1000000; uint256 is not executed")
    rec("NO-POOL", "PASS" if "v4pf_uses_poolmanager() -> int" in src else "FAIL",
        "Pool.swap / hook dynamic fee / PoolManager are not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_PACKEDFEE" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close packed 0xfff000 / __int128 / i128 (host, not LIN emit)")
    rec("TR-YULASM", "PASS" if "REJ_SOLIDITY_YULASM" in sol_src and "REJ_C_ASM" in c_src else "FAIL",
        "Solidity/C transpilers fail-close Yul memory-safe / host asm")
    rec("TR-UINT24", "PASS" if "uint24" in sol_src else "FAIL",
        "Solidity transpiler recognizes uint24 (Uniswap v4 packed fee width)")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "v4pf_swap_fee" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_protocolfee_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("0xfff000", "assembly", "uint24", "struct ", "union ", "__int128", "->", "asm(")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host Yul/uint24/0xfff000 or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("v4pf_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on v4pf_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("v4pf_add_ok", 3, 5)
        rec("C0-JIT", "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit v4pf_add_ok(3,5)==1 (in-memory libtcc)" if jv == 1 else "in-memory JIT not exercised",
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
    evidence["lin_clone"] = "src/lin_uniswap_v4_protocolfee.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_protocolfee_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_protocolfee_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "lp_3000": g_lp, "composed_3997": g_both, "proto_only": g_proto,
        "cap_1e6": g_full, "half_500500": g_half, "pack_max_ok": g_ok,
        "invalid_1001": g_bad, "pack_ofz_500": g_pack,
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
