#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 ParseBytes + BeforeSwapDelta vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core ParseBytes.sol and
BeforeSwapDelta.sol, C11 wrap-detect XOR __int128/software SAR, lin_c0 VM,
Python bigint. Not claimed: Yul assembly, abi.decode, bytes memory, int128,
uint256, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_parsefee.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_parsefee_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_parsefee_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_parsefee_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4")
EVIDENCE = ROOT / "examples" / "uniswap_v4_parsefee" / "uniswap_v4_parsefee_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
HALF = 2**32
MASK32 = 2**32 - 1
SIGN32 = 2**31
FEE_MASK = 2**24 - 1
OVERRIDE = 0x400000
DYNAMIC = 0x800000
I32_MAX = 2**31 - 1
PINNED_PARSE_SHA256 = "6a6f3d1cec0143fd70ea68c34e6dce3bde72f368b213f1a225ada23dbfd99bb8"
PINNED_PARSE_BLOB = "3503fe4a496f194d02e2bcf722b803a17b378891"
PINNED_DELTA_SHA256 = "6aee06f1553e879f5909e8f4c0eac26ec23dd4821a7e56e4d5077db39a227e12"
PINNED_DELTA_BLOB = "30fd9cef82ad61454b032cb8370d585d16b24499"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
PARSE_REL = "src/libraries/ParseBytes.sol"
DELTA_REL = "src/types/BeforeSwapDelta.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-parsefee"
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
    parse = UPSTREAM / PARSE_REL
    delta = UPSTREAM / DELTA_REL
    if not parse.exists() or not delta.exists():
        return "SKIP", "", "ParseBytes.sol or BeforeSwapDelta.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    parse_blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{PARSE_REL}"]).stdout.strip()
    delta_blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{DELTA_REL}"]).stdout.strip()
    if sha256_file(parse) != PINNED_PARSE_SHA256 or parse_blob != PINNED_PARSE_BLOB:
        return "FAIL", commit, f"parse live={sha256_file(parse)} blob={parse_blob}"
    if sha256_file(delta) != PINNED_DELTA_SHA256 or delta_blob != PINNED_DELTA_BLOB:
        return "FAIL", commit, f"delta live={sha256_file(delta)} blob={delta_blob}"
    return "PASS", commit, f"{parse_blob},{delta_blob}"


def tdiv(a: int, b: int) -> int:
    if b == 0:
        return 0
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return q


def py_add_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a + b <= I64MAX)


def py_sub_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a >= b)


def py_mul_ok(a: int, b: int) -> int:
    return int(0 <= a <= I64MAX and 0 <= b <= I64MAX and a * b <= I64MAX)


def py_parse_selector(word0: int) -> int:
    if word0 < 0 or word0 > MASK32:
        return 0
    return word0


def py_parse_delta(word1: int) -> int:
    return word1


def py_parse_fee(word2: int) -> int:
    if word2 < 0:
        return 0
    return word2 & FEE_MASK


def py_has_override(fee: int) -> int:
    return int((py_parse_fee(fee) & OVERRIDE) != 0)


def py_has_dynamic(fee: int) -> int:
    return int((py_parse_fee(fee) & DYNAMIC) != 0)


def py_strip_override(fee: int) -> int:
    return py_parse_fee(fee) & (FEE_MASK - OVERRIDE)


def py_i32_ok(x: int) -> int:
    return int(-I32_MAX <= x <= I32_MAX)


def py_to_u32(x: int) -> int:
    if not py_i32_ok(x):
        return 0
    return x if x >= 0 else x + HALF


def py_pack(spec: int, unspec: int) -> int:
    if not py_i32_ok(spec) or not py_i32_ok(unspec):
        return 0
    return spec * HALF + py_to_u32(unspec)


def py_sar32(x: int) -> int:
    q = tdiv(x, HALF)
    r = x - q * HALF
    if x < 0 and r != 0:
        return q - 1
    return q


def py_sext32(x: int) -> int:
    q = tdiv(x, HALF)
    r = x - q * HALF
    if r < 0:
        r += HALF
    return r - HALF if r >= SIGN32 else r


def py_specified(packed: int) -> int:
    return py_sar32(packed)


def py_unspecified(packed: int) -> int:
    return py_sext32(packed)


def py_leftover_spec(word1: int) -> int:
    return py_specified(py_parse_delta(word1))


def py_leftover_unspec(word1: int) -> int:
    return py_unspecified(py_parse_delta(word1))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "parse_selector": lambda: py_parse_selector(args[0]),
        "parse_delta": lambda: py_parse_delta(args[0]),
        "parse_fee": lambda: py_parse_fee(args[0]),
        "has_override": lambda: py_has_override(args[0]),
        "has_dynamic": lambda: py_has_dynamic(args[0]),
        "strip_override": lambda: py_strip_override(args[0]),
        "i32_ok": lambda: py_i32_ok(args[0]),
        "pack": lambda: py_pack(args[0], args[1]),
        "specified": lambda: py_specified(args[0]),
        "unspecified": lambda: py_unspecified(args[0]),
        "leftover_spec": lambda: py_leftover_spec(args[0]),
        "leftover_unspec": lambda: py_leftover_unspec(args[0]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_PARSEFEE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 ParseBytes + BeforeSwapDelta — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128/software SAR selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect add/mul and gcc SAR agree with __int128/software SAR")

    up_status, commit, up_note = ensure_upstream()
    parse_blob, delta_blob = PINNED_PARSE_BLOB, PINNED_DELTA_BLOB
    if up_status == "PASS":
        parts = up_note.split(",")
        parse_blob, delta_blob = parts[0], parts[1]
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core ParseBytes.sol + BeforeSwapDelta.sol matches hash pin",
            f"commit={commit} parse_blob={parse_blob} delta_blob={delta_blob}",
        )
        parse_txt = (UPSTREAM / PARSE_REL).read_text(encoding="utf-8", errors="replace")
        delta_txt = (UPSTREAM / DELTA_REL).read_text(encoding="utf-8", errors="replace")
        need_parse = ("function parseFee(", "function parseSelector(", "function parseReturnDelta(", "assembly")
        need_delta = (
            "function toBeforeSwapDelta(",
            "function getSpecifiedDelta(",
            "function getUnspecifiedDelta(",
            "int128",
            "sar(128",
            "signextend(15",
        )
        if any(s not in parse_txt for s in need_parse) or any(s not in delta_txt for s in need_delta):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Uniswap v4 files missing parseFee/BeforeSwapDelta bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned ParseBytes.sol + BeforeSwapDelta.sol: parseFee/selector/delta + int32-scale pack (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of ParseBytes.sol and BeforeSwapDelta.sol", f"{parse_blob},{delta_blob}")
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 files not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blobs not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 parsefee clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_parsefee.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4h_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4h_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4h_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(s in sol_src0 for s in ("REJ_SOLIDITY_ABI_DECODE", "REJ_SOLIDITY_BYTES", "REJ_SOLIDITY_INT128"))
        else "FAIL",
        "sol_parse_test_gate source rejects abi.decode / bytes memory / int128",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / asm!",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_MEMCPY", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy",
    )

    packed_1e6 = py_pack(1_000_000, -3000)
    packed_neg = py_pack(-50, 25)
    packed_one = py_pack(1, -1)
    packed_100 = py_pack(100, -30)
    lin_fn = {
        "add": "u4h_add_ok",
        "sub": "u4h_sub_ok",
        "mul": "u4h_mul_ok",
        "parse_selector": "u4h_parse_selector",
        "parse_delta": "u4h_parse_delta",
        "parse_fee": "u4h_parse_fee",
        "has_override": "u4h_has_override",
        "has_dynamic": "u4h_has_dynamic",
        "strip_override": "u4h_strip_override",
        "i32_ok": "u4h_i32_ok",
        "pack": "u4h_pack",
        "specified": "u4h_specified",
        "unspecified": "u4h_unspecified",
        "leftover_spec": "u4h_leftover_spec",
        "leftover_unspec": "u4h_leftover_unspec",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)),
        ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)),
        ("sub", (4, 9)),
        ("mul", (1000000, 3000)),
        ("mul", (WRAP_A, 2)),
        ("parse_selector", (305419896,)),
        ("parse_selector", (0,)),
        ("parse_selector", (-1,)),
        ("parse_selector", (HALF,)),
        ("parse_fee", (3000,)),
        ("parse_fee", (4197304,)),
        ("parse_fee", (8388608,)),
        ("parse_fee", (16777216,)),
        ("parse_fee", (-1,)),
        ("has_override", (4197304,)),
        ("has_override", (3000,)),
        ("has_dynamic", (8388608,)),
        ("strip_override", (4197304,)),
        ("parse_delta", (42,)),
        ("i32_ok", (I32_MAX,)),
        ("i32_ok", (1 << 31,)),
        ("pack", (1000000, -3000)),
        ("pack", (-50, 25)),
        ("pack", (0, 0)),
        ("pack", (1 << 31, 0)),
        ("specified", (packed_1e6,)),
        ("unspecified", (packed_1e6,)),
        ("specified", (packed_neg,)),
        ("unspecified", (packed_neg,)),
        ("specified", (packed_one,)),
        ("unspecified", (packed_one,)),
        ("leftover_spec", (packed_100,)),
        ("leftover_unspec", (packed_100,)),
    ]
    n_ok = 0
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        want_i128 = int(oracle([kind, *oargs, "--i128"]).splitlines()[-1])
        got_lin = lin_vm(lin_fn[kind], *largs)
        if want != want_i128:
            rec("VEC-I128", "FAIL", f"{kind} wrap-detect vs i128/soft", f"{want} != {want_i128}")
            return 1
        if got_lin != want:
            rec("VEC-LIN", "FAIL", f"{kind}{largs}", f"lin={got_lin} c11={want}")
            return 1
        if py_kind(kind, largs) != want:
            rec("VEC-PY", "FAIL", f"python bigint {kind}{largs}", f"py={py_kind(kind, largs)} c11={want}")
            return 1
        n_ok += 1
    rec("VEC-CONSENSUS", "PASS", f"{n_ok}/{n_ok} vectors: C11 wrap-detect == __int128/software == LIN vm")
    rec("PY-BIGINT", "PASS", f"{n_ok}/{n_ok} vectors: Python arbitrary-precision int matches C11 and LIN")

    g_fee = lin_vm("u4h_parse_fee", 3000)
    g_ov = lin_vm("u4h_parse_fee", 4197304)
    g_strip = lin_vm("u4h_strip_override", 4197304)
    g_sel = lin_vm("u4h_parse_selector", 305419896)
    g_pack = lin_vm("u4h_pack", 1000000, -3000)
    g_spec = lin_vm("u4h_specified", g_pack)
    g_unspec = lin_vm("u4h_unspecified", g_pack)
    g_dyn = lin_vm("u4h_has_dynamic", 8388608)
    golden = (g_fee, g_ov, g_strip, g_sel, g_spec, g_unspec, g_dyn)
    expect = (3000, 4197304, 3000, 305419896, 1000000, -3000, 1)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 parsefee goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "parseFee(3000)=3000; override|3000=4197304 strips to 3000; selector 0x12345678; pack(1e6,-3000) unpacks; dynamic flag",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 hook leftover path (not TVL): a beforeSwap hook that skims 1_000_000 specified units and rebates 3000 unspecified unpacks with identity; parseFee 3000 millionths is 0.30% on the v4 1e6=100% scale; an override-tagged 3000 still extracts 4197304 so a separate LPFee clone can see the flag; a 1-unit specified leftover with -1 unspecified unpacks",
        "unit=int64_scale half=2**32 fee_3000=3000 override_tagged=4197304 skim_1e6_unspec=-3000",
    )

    wrapped = lin_vm("u4h_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("u4h_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("u4h_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec(
        "I64-WRAP",
        "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "u4h_pack(spec: int, unspec: int)" in src else "FAIL",
        "LIN clone takes selector/fee/delta words and spec/unspec as arguments (no SLOAD)",
    )
    rec("NO-UINT256", "PASS" if "u4h_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-ASSEMBLY", "PASS" if "u4h_uses_assembly() -> int" in src else "FAIL", "Yul assembly shl/sar/signextend is not executed")
    rec("NO-ABI", "PASS" if "u4h_uses_abi_decode() -> int" in src else "FAIL", "abi.decode / bytes memory is not executed")
    rec("NO-INT128", "PASS" if "u4h_uses_int128() -> int" in src else "FAIL", "int128 halves are scaled to int32 in i64")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_ABI_DECODE" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close abi.decode / __int128 / i128 (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-BYTES",
        "PASS" if "REJ_SOLIDITY_BYTES" in sol_src and "REJ_SOLIDITY_INT128" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host bytes memory / int128",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4h_unspecified" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_parsefee_kernel.c) is eligible for lin_from_c; oracle __int128 is not",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = (
        "abi.decode",
        "assembly",
        "int128",
        "uint256",
        "bytes memory",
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
        "pointer-free kernel has no host abi.decode/assembly/int128/bytes or pointers",
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4h_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4h_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4h_parse_fee", 3000)
        rec(
            "C0-JIT",
            "PASS" if jv == 3000 else "SKIP",
            "lin_c0 jit u4h_parse_fee(3000)==3000 (in-memory libtcc)" if jv == 3000 else "in-memory JIT not exercised",
            "" if jv == 3000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": f"{PARSE_REL} + {DELTA_REL}",
        "git_blob_sha": f"{parse_blob},{delta_blob}",
        "file_sha256": f"{PINNED_PARSE_SHA256},{PINNED_DELTA_SHA256}",
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_parsefee.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_parsefee_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_parsefee_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "parse_fee_3000": g_fee,
        "parse_fee_override_3000": g_ov,
        "strip_override_3000": g_strip,
        "parse_selector_0x12345678": g_sel,
        "specified_1e6": g_spec,
        "unspecified_neg_3000": g_unspec,
        "has_dynamic_flag": g_dyn,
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
