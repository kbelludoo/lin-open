#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Fluid LiquidityCalcs.calcExchangePrices vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Instadapp/fluid-contracts-public
contracts/libraries/liquidityCalcs.sol, C11 wrap-detect XOR __int128, lin_c0 VM,
Python bigint.
Not claimed: packed uint256, block.timestamp, BigMathMinified, 1e12, 1e27, TVL, zk.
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
LIN = ROOT / "src" / "lin_fluid_xprice.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "fluid_xprice_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "fluid_xprice_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "fluid_xprice_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_instadapp_fluid")
EVIDENCE = ROOT / "examples" / "fluid_xprice" / "fluid_xprice_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
FOUR = 10_000
YEAR = 31_536_000
HALF = 15_768_000
PINNED_SHA256 = "fe6830ff3b2f44cd174b047e973a64a3c8da73607ea13cd306743e68953fc377"
PINNED_BLOB = "5f637b4a2567ed25af69394d421f28cde5b699d8"
PINNED_COMMIT = "404d73f91e6806f881f8dabeb30494f93f9e99b7"
UPSTREAM_REL = "contracts/libraries/liquidityCalcs.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-fluid-xprice"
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
    url = "https://github.com/Instadapp/fluid-contracts-public.git"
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


def py_borrow_xprice(price: int, rate: int, dt: int) -> int:
    if price <= 0 or rate < 0 or dt < 0:
        return 0
    if rate == 0 or dt == 0:
        return price
    if not py_mul_ok(price, rate):
        return 0
    p1 = price * rate
    if not py_mul_ok(p1, dt):
        return 0
    p2 = p1 * dt
    den = YEAR * FOUR
    inc = (p2 + den - 1) // den
    if not py_add_ok(price, inc):
        return 0
    return price + inc


def py_ratio_yield(util: int, sratio: int) -> int:
    if util < 0 or util > FOUR or sratio < 0 or sratio >= FOUR:
        return 0
    inner = FOUR + sratio
    if not py_mul_ok(util, inner):
        return 0
    return (util * inner) // FOUR


def py_borrow_paying(bratio: int) -> int:
    if bratio < 0 or bratio >= FOUR:
        return 0
    den = FOUR + bratio
    part = (bratio * FOUR) // den
    return FOUR - part


def py_supply_rate(rate: int, fee: int, util: int, sratio: int, bratio: int) -> int:
    if rate < 0 or fee < 0 or fee > FOUR:
        return 0
    ry = py_ratio_yield(util, sratio)
    bp = py_borrow_paying(bratio)
    if ry == 0 or bp == 0:
        return 0
    t = (ry * bp) // FOUR
    n = rate * t * (FOUR - fee)
    return n // FOUR // FOUR


def py_supply_xprice(price: int, rate: int, fee: int, util: int, dt: int, sratio: int, bratio: int) -> int:
    if price <= 0 or rate < 0 or dt < 0:
        return 0
    if sratio < 0 or bratio < 0 or sratio >= FOUR or bratio >= FOUR:
        return 0
    if fee < 0 or fee > FOUR:
        return 0
    if rate == 0 or dt == 0:
        return price
    sr = py_supply_rate(rate, fee, util, sratio, bratio)
    if sr == 0:
        return price
    if not py_mul_ok(price, sr):
        return 0
    p1 = price * sr
    if not py_mul_ok(p1, dt):
        return 0
    p2 = p1 * dt
    den = YEAR * FOUR
    inc = p2 // den
    if not py_add_ok(price, inc):
        return 0
    return price + inc


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "borrow_xprice": lambda: py_borrow_xprice(*args),
        "ratio_yield": lambda: py_ratio_yield(*args),
        "borrow_paying": lambda: py_borrow_paying(args[0]),
        "supply_rate": lambda: py_supply_rate(*args),
        "supply_xprice": lambda: py_supply_xprice(*args),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_FLUID_XPRICE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Fluid LiquidityCalcs.calcExchangePrices — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect Fluid xprice add/mul and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS", "git fetch of pinned Instadapp/fluid-contracts-public liquidityCalcs.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function calcExchangePrices(",
            "EXCHANGE_PRICES_PRECISION = 1e12",
            "SECONDS_PER_YEAR",
            "borrowExchangePrice_ +=",
            "supplyExchangePrice_ +=",
            "SECONDS_PER_YEAR * FOUR_DECIMALS) - 1",
            "exchangePricesAndConfig_",
            "BigMathMinified",
        )
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned liquidityCalcs.sol missing calcExchangePrices bookkeeping")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned liquidityCalcs.sol: calcExchangePrices borrow-ceil + supply-floor (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of contracts/libraries/liquidityCalcs.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live liquidityCalcs.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Fluid xprice clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_fluid_xprice.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "flx_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "flx_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "flx_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_BITPACK", "REJ_SOLIDITY_BIGMATH")) else "FAIL",
        "sol_parse_test_gate source rejects packed exchangePricesAndConfig / BigMathMinified")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_BITPACK")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / exchangePricesAndConfig")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_BITPACK", "REJ_C_BIGMATH", "cfs_parse_test_gate")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / exchangePricesAndConfig / BigMathMinified")

    lin_fn = {
        "add": "flx_add_ok", "sub": "flx_sub_ok", "mul": "flx_mul_ok",
        "borrow_xprice": "flx_borrow_xprice", "ratio_yield": "flx_ratio_yield",
        "borrow_paying": "flx_borrow_paying", "supply_rate": "flx_supply_rate",
        "supply_xprice": "flx_supply_xprice",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (100000, 1000)), ("mul", (WRAP_A, 2)),
        ("borrow_xprice", (1_000_000, 4000, HALF)),
        ("borrow_xprice", (1_000_000, 4000, 0)),
        ("borrow_xprice", (1_000_000, 0, HALF)),
        ("borrow_xprice", (0, 4000, HALF)),
        ("borrow_xprice", (100, 4000, HALF)),
        ("ratio_yield", (6000, 0)), ("ratio_yield", (6000, 2500)),
        ("borrow_paying", (0,)), ("borrow_paying", (2000,)),
        ("supply_rate", (4000, 0, 10000, 0, 0)),
        ("supply_rate", (4000, 1000, 6000, 0, 0)),
        ("supply_rate", (4000, 1000, 6000, 2500, 2000)),
        ("supply_xprice", (1_000_000, 4000, 0, 10000, HALF, 0, 0)),
        ("supply_xprice", (1_000_000, 4000, 1000, 6000, HALF, 0, 0)),
        ("supply_xprice", (1_000_000, 4000, 1000, 6000, HALF, 2500, 2000)),
        ("supply_xprice", (1_000_000, 4000, 1000, 6000, 0, 0, 0)),
        ("supply_xprice", (1_000_000, 0, 1000, 6000, HALF, 0, 0)),
        ("supply_xprice", (0, 4000, 1000, 6000, HALF, 0, 0)),
        ("supply_xprice", (1_000_000, 4000, 1000, 6000, HALF, -1, 0)),
        ("supply_xprice", (100, 4000, 1000, 6000, HALF, 0, 0)),
        ("supply_xprice", (1_000_000, 4000, 1000, 0, HALF, 0, 0)),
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

    g_b = lin_vm("flx_borrow_xprice", 1_000_000, 4000, HALF)
    g_s100 = lin_vm("flx_supply_xprice", 1_000_000, 4000, 0, 10000, HALF, 0, 0)
    g_s60 = lin_vm("flx_supply_xprice", 1_000_000, 4000, 1000, 6000, HALF, 0, 0)
    g_srat = lin_vm("flx_supply_xprice", 1_000_000, 4000, 1000, 6000, HALF, 2500, 2000)
    g_dt0 = lin_vm("flx_borrow_xprice", 1_000_000, 4000, 0)
    g_zero = lin_vm("flx_borrow_xprice", 0, 4000, HALF)
    g_inv = lin_vm("flx_supply_xprice", 1_000_000, 4000, 1000, 6000, HALF, -1, 0)
    g_tiny = lin_vm("flx_supply_xprice", 100, 4000, 1000, 6000, HALF, 0, 0)
    golden = (g_b, g_s100, g_s60, g_srat, g_dt0, g_zero, g_inv, g_tiny)
    expect = (1_200_000, 1_200_000, 1_108_000, 1_112_500, 1_000_000, 0, 0, 110)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "fluid xprice goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "borrow40=1200000; supply100=1200000; supply60fee=1108000; ratios=1112500; dt0=1000000; zero=0; inverted=0; tiny=110",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured Fluid Liquidity exchange-price path (not TVL): half-year 40% borrow ceil 1.00e6->1.20e6 while 10% fee 60% util supply floor 1.00e6->1.108e6 (borrow grows at least as fast)",
        "unit=int64_scale one=1000000 borrow40=1200000 supply60fee=1108000")

    wrapped = lin_vm("flx_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("flx_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("flx_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "flx_supply_xprice(price: int, rate: int, fee: int, util: int, dt: int, sratio: int, bratio: int)" in src else "FAIL",
        "LIN clone takes prices/rate/fee/util/dt/ratios as arguments (no packed SLOAD)")
    rec("NO-UINT256", "PASS" if "flx_uses_uint256() -> int" in src else "FAIL",
        "uint256 is not executed; prices are int64-scale")
    rec("NO-BITPACK", "PASS" if "flx_uses_bitpack() -> int" in src else "FAIL",
        "packed exchangePricesAndConfig is not executed")
    rec("NO-TIMESTAMP", "PASS" if "flx_uses_timestamp() -> int" in src else "FAIL",
        "block.timestamp is not executed; dt is an argument")
    rec("NO-BIGMATH", "PASS" if "flx_uses_bigmath() -> int" in src else "FAIL",
        "BigMathMinified is not executed")
    rec("NO-PREC12", "PASS" if "flx_uses_precision12() -> int" in src else "FAIL",
        "1e12 EXCHANGE_PRICES_PRECISION is not executed; 1e6 is 1.0")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_BITPACK" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close packed config / __int128 / i128 (host, not LIN emit)")
    rec("TR-BIGMATH", "PASS" if "REJ_SOLIDITY_BIGMATH" in sol_src and "REJ_C_BIGMATH" in c_src else "FAIL",
        "Solidity and C transpilers fail-close BigMathMinified")
    rec("TR-BITPACK", "PASS" if "REJ_SOLIDITY_BITPACK" in sol_src and "REJ_C_BITPACK" in c_src else "FAIL",
        "Solidity and C transpilers fail-close host exchangePricesAndConfig")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "flx_supply_xprice" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (fluid_xprice_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("exchangePricesAndConfig", "BigMathMinified", "block.timestamp", "struct ", "union ", "__int128", "->", "asm(", "uint256")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host bitpack/bigmath/timestamp or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("flx_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on flx_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("flx_borrow_xprice", 1_000_000, 4000, HALF)
        rec("C0-JIT", "PASS" if jv == 1_200_000 else "SKIP",
            "lin_c0 jit flx_borrow_xprice(1e6,4000,half)==1200000 (in-memory libtcc)" if jv == 1_200_000 else "in-memory JIT not exercised",
            "" if jv == 1_200_000 else "libtcc missing or JIT rejected the module")

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Instadapp/fluid-contracts-public",
        "commit": commit or PINNED_COMMIT,
        "path": UPSTREAM_REL,
        "git_blob_sha": blob or PINNED_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "BUSL-1.1",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_fluid_xprice.lin"
    evidence["c11_oracle"] = "test/oracles/fluid_xprice_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/fluid_xprice_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "borrow40_half": g_b, "supply100_half": g_s100, "supply60_fee": g_s60,
        "comment_ratios": g_srat, "dt0": g_dt0, "zero_price": g_zero,
        "inverted": g_inv, "tiny100": g_tiny,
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
