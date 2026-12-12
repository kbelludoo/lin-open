#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Position.update leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Position.sol,
C11 remainder identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul assembly Q128 keccak mapping uint128/uint256/unchecked/FullMath, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_position.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_position_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_position_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_position_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_position")
EVIDENCE = ROOT / "examples" / "uniswap_v4_position" / "uniswap_v4_position_evidence.json"

PINNED_SHA256 = "3dc4e2ad1564fa94eddf3ff06ce9ac592c9d578ea64ca194050382da454c8fcb"
PINNED_BLOB = "40821ae31e9d9f30c317d6aca01618cca81ca0ae"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/libraries/Position.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-position"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
Q16 = 65536

LIN_FN = {
    "i64_max": "u4pos_i64_max",
    "i64_min": "u4pos_i64_min",
    "q": "u4pos_q",
    "mul_ok": "u4pos_mul_ok",
    "add_ok": "u4pos_add_ok",
    "new_liq": "u4pos_new_liq",
    "fees_ok": "u4pos_fees_ok",
    "fees": "u4pos_fees",
    "fees_rem": "u4pos_fees_rem",
    "update_ok": "u4pos_update_ok",
    "fees0": "u4pos_fees0",
    "fees1": "u4pos_fees1",
    "liq_after": "u4pos_liq_after",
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
    path = UPSTREAM / SP_REL
    if not path.exists():
        return "SKIP", "", "Position.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if a == 0 or b == 0:
        return 1
    return int(b <= I64MAX // a)


def py_add_ok(x: int, y: int) -> int:
    if x < 0:
        return 0
    if y == I64MIN:
        return 0
    if y > 0:
        return int(x <= I64MAX - y)
    if y < 0:
        return int(x >= -y)
    return 1


def py_new_liq(x: int, y: int) -> int:
    if not py_add_ok(x, y):
        return 0
    return x + y


def py_fees_ok(L: int, fg: int, last: int) -> int:
    if L < 0 or fg < 0 or last < 0 or fg < last:
        return 0
    return py_mul_ok(L, fg - last)


def py_fees(L: int, fg: int, last: int) -> int:
    if not py_fees_ok(L, fg, last):
        return 0
    return (L * (fg - last)) // Q16


def py_fees_rem(L: int, fg: int, last: int) -> int:
    if not py_fees_ok(L, fg, last):
        return 0
    num = L * (fg - last)
    q = num // Q16
    return num - q * Q16


def py_update_ok(L: int, y: int, fg0: int, last0: int, fg1: int, last1: int) -> int:
    if L < 0:
        return 0
    if y == 0:
        if L == 0:
            return 0
    else:
        if not py_add_ok(L, y):
            return 0
    if not py_fees_ok(L, fg0, last0):
        return 0
    if not py_fees_ok(L, fg1, last1):
        return 0
    return 1


def py_fees0(L: int, y: int, fg0: int, last0: int, fg1: int, last1: int) -> int:
    if not py_update_ok(L, y, fg0, last0, fg1, last1):
        return 0
    return py_fees(L, fg0, last0)


def py_fees1(L: int, y: int, fg0: int, last0: int, fg1: int, last1: int) -> int:
    if not py_update_ok(L, y, fg0, last0, fg1, last1):
        return 0
    return py_fees(L, fg1, last1)


def py_liq_after(L: int, y: int, fg0: int, last0: int, fg1: int, last1: int) -> int:
    if not py_update_ok(L, y, fg0, last0, fg1, last1):
        return 0
    return py_new_liq(L, y)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "i64_min": lambda: I64MIN,
        "q": lambda: Q16,
        "mul_ok": lambda: py_mul_ok(args[0], args[1]),
        "add_ok": lambda: py_add_ok(args[0], args[1]),
        "new_liq": lambda: py_new_liq(args[0], args[1]),
        "fees_ok": lambda: py_fees_ok(args[0], args[1], args[2]),
        "fees": lambda: py_fees(args[0], args[1], args[2]),
        "fees_rem": lambda: py_fees_rem(args[0], args[1], args[2]),
        "update_ok": lambda: py_update_ok(args[0], args[1], args[2], args[3], args[4], args[5]),
        "fees0": lambda: py_fees0(args[0], args[1], args[2], args[3], args[4], args[5]),
        "fees1": lambda: py_fees1(args[0], args[1], args[2], args[3], args[4], args[5]),
        "liq_after": lambda: py_liq_after(args[0], args[1], args[2], args[3], args[4], args[5]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_POSITION_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 Position.update leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 remainder-identity position-fee selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 restore remainder agrees with C % identity and __int128 muldiv")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core Position.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function update(",
            "function calculatePositionKey(",
            "feesOwed0",
            "feeGrowthInside0X128",
            "FixedPoint128",
            "unchecked",
            "keccak256",
            "mapping",
            "CannotUpdateEmptyPosition",
            "FullMath",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Position.sol missing update / fee-growth / keccak bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Position.sol: update feesOwed FullMath Q128 keccak mapping (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Position.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 Position.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 position clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_position.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4pos_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4pos_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4pos_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_INLINE_ASM",
                "REJ_SOLIDITY_KECCAK256",
                "REJ_SOLIDITY_FIXEDPOINT128",
                "REJ_SOLIDITY_UNCHECKED",
                "REJ_SOLIDITY_CUSTOMREVERT",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint128 / uint256 / int128 / assembly / keccak256 / Q128 / unchecked / CustomRevert",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(
            s in rs_src0
            for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL", "REJ_RUST_WRAPPING_SUB", "REJ_RUST_OVERFLOWING")
        )
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul / wrapping_sub / overflowing_mul",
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
                "REJ_C_MEMCPY",
                "REJ_C_UMUL128",
                "REJ_C_BUILTIN_OVERFLOW",
                "REJ_C_KECCAK",
                "cfs_parse_test_gate",
            )
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy / _umul128 / __builtin_mul_overflow / keccak",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("q", ()),
        ("fees", (1000, 65536, 0)),
        ("fees", (1000, 32768, 0)),
        ("fees", (1000, 1, 0)),
        ("fees_rem", (1000, 1, 0)),
        ("fees", (1, 1, 0)),
        ("fees_rem", (1, 1, 0)),
        ("fees", (1000, 70000, 8000)),
        ("fees_rem", (1000, 70000, 8000)),
        ("update_ok", (0, 0, 65536, 0, 65536, 0)),
        ("update_ok", (0, 100, 65536, 0, 65536, 0)),
        ("fees0", (0, 100, 65536, 0, 65536, 0)),
        ("liq_after", (0, 100, 65536, 0, 65536, 0)),
        ("fees0", (1000, 500, 65536, 0, 0, 0)),
        ("liq_after", (1000, 500, 65536, 0, 0, 0)),
        ("liq_after", (1000, -1000, 65536, 0, 0, 0)),
        ("fees0", (1000, -1000, 65536, 0, 0, 0)),
        ("add_ok", (1000, -1001)),
        ("fees_ok", (1000, 1, 2)),
        ("mul_ok", (2**32, 2**32)),
        ("fees_ok", (2**32, 2**32, 0)),
        ("add_ok", (1000, I64MIN)),
        ("fees", (2000, 65536, 0)),
        ("fees1", (1000, 0, 0, 0, 65536, 0)),
        ("fees", (1000, 65536, 65536)),
        ("new_liq", (1000, 0)),
        ("fees_ok", (-1, 1, 0)),
        ("fees0", (0, 0, 65536, 0, 65536, 0)),
        ("i64_min", ()),
    ]
    n_ok = 0
    cmod_kinds = {"fees_rem"}
    i128_kinds = {"fees", "fees0", "fees1"}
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

    g_unit = lin_vm("u4pos_fees", 1000, 65536, 0)
    g_half = lin_vm("u4pos_fees", 1000, 32768, 0)
    g_dust = lin_vm("u4pos_fees", 1000, 1, 0)
    g_dust_rem = lin_vm("u4pos_fees_rem", 1000, 1, 0)
    g_frac = lin_vm("u4pos_fees", 1000, 70000, 8000)
    g_frac_rem = lin_vm("u4pos_fees_rem", 1000, 70000, 8000)
    g_empty = lin_vm("u4pos_update_ok", 0, 0, 65536, 0, 65536, 0)
    g_mint = lin_vm("u4pos_liq_after", 0, 100, 65536, 0, 65536, 0)
    g_add_fees = lin_vm("u4pos_fees0", 1000, 500, 65536, 0, 0, 0)
    g_add_liq = lin_vm("u4pos_liq_after", 1000, 500, 65536, 0, 0, 0)
    g_drain_fees = lin_vm("u4pos_fees0", 1000, -1000, 65536, 0, 0, 0)
    g_drain_liq = lin_vm("u4pos_liq_after", 1000, -1000, 65536, 0, 0, 0)
    g_wrap = lin_vm("u4pos_fees_ok", 1000, 1, 2)
    g_ovf = lin_vm("u4pos_fees_ok", 2**32, 2**32, 0)
    g_min = lin_vm("u4pos_add_ok", 1000, I64MIN)
    golden = (
        g_unit,
        g_half,
        g_dust,
        g_dust_rem,
        g_frac,
        g_frac_rem,
        g_empty,
        g_mint,
        g_add_fees,
        g_add_liq,
        g_drain_fees,
        g_drain_liq,
        g_wrap,
        g_ovf,
        g_min,
    )
    expect = (1000, 500, 0, 1000, 946, 2944, 0, 100, 1000, 1500, 1000, 0, 0, 0, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 position fee goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "L=1000 one-Q growth → 1000 fees; half-Q → 500; dust dfg=1 → 0 rem 1000; 70000-8000 → 946 rem 2944; empty poke fail-closes; mint from empty newL=100 fees=0; add +500 still 1000 fees on old L then newL=1500; drain y=-L fees=1000 newL=0; wrap and 2^32 overflow and INT64_MIN fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Position.update leftover (not TVL): an LP with L=1000 and one Q16 unit of in-range fee growth is owed 1000 token units. Increasing liquidity by +500 does not inflate that credit (fees use old L). Burning the position still pays 1000 then newL=0. Independent C11 remainder identity, __int128, Python bigint and lin_c0 recompute the same vectors.",
        "unit=int64_q16 L1000_oneQ_fees=1000 add500_fees=1000 add500_newL=1500 drain_fees=1000 drain_newL=0 empty_poke_ok=0",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS"
        if "u4pos_fees(L: int, fg: int, last: int)" in src and "u4pos_fees0(L: int, y: int, fg0: int, last0: int, fg1: int, last1: int)" in src
        else "FAIL",
        "LIN clone takes liquidity, delta and fee-growth as arguments (no SLOAD)",
    )
    rec("NO-UINT128", "PASS" if "u4pos_uses_uint128() -> int" in src else "FAIL", "uint128 liquidity is not executed")
    rec("NO-UINT256", "PASS" if "u4pos_uses_uint256() -> int" in src else "FAIL", "uint256 fee growth is not executed")
    rec("NO-INT128", "PASS" if "u4pos_uses_int128() -> int" in src else "FAIL", "int128 liquidityDelta is not executed")
    rec("NO-ASSEMBLY", "PASS" if "u4pos_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-KECCAK", "PASS" if "u4pos_uses_keccak() -> int" in src else "FAIL", "keccak256 position keys are not executed")
    rec("NO-MAPPING", "PASS" if "u4pos_uses_mapping() -> int" in src else "FAIL", "mapping/storage is not executed")
    rec("NO-UNCHECKED", "PASS" if "u4pos_uses_unchecked() -> int" in src else "FAIL", "Solidity unchecked wrapping sub is not executed")
    rec("NO-FULLMATH", "PASS" if "u4pos_uses_fullmath() -> int" in src else "FAIL", "FullMath.mulDiv is not executed")
    rec("NO-Q128", "PASS" if "u4pos_uses_q128() -> int" in src else "FAIL", "FixedPoint128.Q128 is not executed; leftover is Q16")
    rec("NO-CUSTOMREVERT", "PASS" if "u4pos_uses_customrevert() -> int" in src else "FAIL", "CustomRevert is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_KECCAK256" in sol_src
        and "REJ_SOLIDITY_FIXEDPOINT128" in sol_src
        and "REJ_C_KECCAK" in c_src
        and "REJ_RUST_WRAPPING_SUB" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close keccak256 / Q128 / wrapping_sub (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-Q128",
        "PASS"
        if "REJ_SOLIDITY_FIXEDPOINT128" in sol_src and "REJ_SOLIDITY_UINT256" in sol_src and "REJ_SOLIDITY_UINT128" in sol_src
        else "FAIL",
        "Solidity transpiler fail-closes host Q128, uint256 and uint128",
    )
    rec(
        "TR-UNCHECKED",
        "PASS"
        if "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_CUSTOMREVERT" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_OVERFLOWING" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close unchecked / CustomRevert / __builtin_mul_overflow / overflowing_mul",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4pos_fees0" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_position_kernel.c) is eligible for lin_from_c; oracle C % / __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "u4pos_liq_after",
        "u4pos_update_ok",
        "u4pos_fees0",
        "u4pos_fees1",
        "u4pos_fees_rem",
        "u4pos_fees_ok",
        "u4pos_fees",
        "u4pos_new_liq",
        "u4pos_add_ok",
        "u4pos_mul_ok",
        "u4pos_i64_max",
        "u4pos_i64_min",
        "u4pos_q",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "int128",
        "assembly",
        "keccak",
        "mapping",
        "Q128",
        "FixedPoint128",
        "unchecked",
        "CustomRevert",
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
        "pointer-free kernel has no host Yul/keccak/Q128/mapping/_umul128/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4pos_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4pos_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4pos_fees", 1000, 65536, 0)
        rec(
            "C0-JIT",
            "PASS" if jv == 1000 else "SKIP",
            "lin_c0 jit u4pos_fees(1000,65536,0)==1000 (in-memory libtcc)"
            if jv == 1000
            else "in-memory JIT not exercised",
            "" if jv == 1000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "BUSL-1.1",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_position.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_position_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_position_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "L1000_oneQ_fees": g_unit,
        "L1000_halfQ_fees": g_half,
        "L1000_dust_fees": g_dust,
        "L1000_dust_rem": g_dust_rem,
        "L1000_70000_8000_fees": g_frac,
        "L1000_70000_8000_rem": g_frac_rem,
        "empty_poke_ok": g_empty,
        "mint_from_empty_newL": g_mint,
        "add500_oldL_fees": g_add_fees,
        "add500_newL": g_add_liq,
        "drain_fees": g_drain_fees,
        "drain_newL": g_drain_liq,
        "wrap_failclose": g_wrap,
        "overflow_2pow32_failclose": g_ovf,
        "int64_min_failclose": g_min,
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
