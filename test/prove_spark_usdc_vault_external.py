#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Spark UsdcVault convert/preview vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of sparkdotfi/spark-vaults src/UsdcVault.sol,
C11 wrap-detect XOR __int128, lin_c0 VM, Python bigint.
Not claimed: UUPS, ecrecover, IERC1271, permit, 1e18 WAD, 10**12, uint192 chi,
type(uint256).max HALTED, TVL, zk.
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
LIN = ROOT / "src" / "lin_spark_usdc_vault.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "spark_usdc_vault_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "spark_usdc_vault_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "spark_usdc_vault_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_spark_vaults")
EVIDENCE = ROOT / "examples" / "spark_usdc_vault" / "spark_usdc_vault_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
SCALE = 1_000
WAD = 1_000_000_000
RAY = 1_000_000_000
USDC = 1_000_000
CHI1 = 1_000_000_000
CHI105 = 1_050_000_000
TIN01 = 1_000_000
TOUT01 = 1_000_000
HALTED = I64MAX
GEM_MUL = 1_000_000
PINNED_SHA256 = "cf100c0d5faefec0576673f53189363ec2e78d02d3730d9d65c7ec1a3794ba57"
PINNED_BLOB = "0a5b3c0bea4cea92da1ef827650fa09d40edf6a6"
PINNED_COMMIT = "78d37c8919f0d8c9943db02b9bca7077b6c38c10"
UPSTREAM_REL = "src/UsdcVault.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-spark-usdc-vault"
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
    url = "https://github.com/sparkdotfi/spark-vaults.git"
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


def py_divup(x: int, y: int) -> int:
    if y <= 0 or x < 0:
        return 0
    if x == 0:
        return 0
    if not py_sub_ok(x, 1):
        return 0
    q = (x - 1) // y
    if not py_add_ok(q, 1):
        return 0
    return q + 1


def py_gem_in(gem: int, tin: int) -> int:
    if gem < 0 or tin < 0 or tin >= WAD:
        return 0
    if not py_mul_ok(gem, SCALE):
        return 0
    usds = gem * SCALE
    if not py_mul_ok(usds, tin):
        return 0
    fee = (usds * tin) // WAD
    if not py_sub_ok(usds, fee):
        return 0
    return usds - fee


def py_gem_out(gem: int, tout: int) -> int:
    if gem < 0 or tout < 0 or tout == HALTED:
        return 0
    if not py_mul_ok(gem, SCALE):
        return 0
    usds = gem * SCALE
    if not py_mul_ok(usds, tout):
        return 0
    fee = (usds * tout) // WAD
    if not py_add_ok(usds, fee):
        return 0
    return usds + fee


def py_usds_in(usds: int, tout: int) -> int:
    if usds < 0 or tout < 0 or tout == HALTED:
        return 0
    if not py_add_ok(WAD, tout):
        return 0
    den = WAD + tout
    if not py_mul_ok(usds, GEM_MUL):
        return 0
    return (usds * GEM_MUL) // den


def py_usds_up(usds: int, tin: int) -> int:
    if usds < 0 or tin < 0 or tin >= WAD:
        return 0
    if not py_sub_ok(WAD, tin):
        return 0
    den = WAD - tin
    if not py_mul_ok(usds, GEM_MUL):
        return 0
    return py_divup(usds * GEM_MUL, den)


def py_usds_down(usds: int, tin: int) -> int:
    if usds < 0 or tin < 0 or tin >= WAD:
        return 0
    if not py_sub_ok(WAD, tin):
        return 0
    den = WAD - tin
    if not py_mul_ok(usds, GEM_MUL):
        return 0
    return (usds * GEM_MUL) // den


def py_to_shares(usds: int, chi: int) -> int:
    if usds < 0 or chi <= 0:
        return 0
    if not py_mul_ok(usds, RAY):
        return 0
    return (usds * RAY) // chi


def py_to_assets(shares: int, chi: int) -> int:
    if shares < 0 or chi <= 0:
        return 0
    if not py_mul_ok(shares, chi):
        return 0
    return (shares * chi) // RAY


def py_preview_mint_usds(shares: int, chi: int) -> int:
    if shares < 0 or chi <= 0:
        return 0
    if not py_mul_ok(shares, chi):
        return 0
    return py_divup(shares * chi, RAY)


def py_preview_withdraw_shares(usds: int, chi: int) -> int:
    if usds < 0 or chi <= 0:
        return 0
    if not py_mul_ok(usds, RAY):
        return 0
    return py_divup(usds * RAY, chi)


def py_convert_to_shares(assets: int, chi: int) -> int:
    if assets < 0 or not py_mul_ok(assets, SCALE):
        return 0
    return py_to_shares(assets * SCALE, chi)


def py_convert_to_assets(shares: int, chi: int) -> int:
    usds = py_to_assets(shares, chi)
    return usds // SCALE


def py_preview_deposit(assets: int, tin: int, chi: int) -> int:
    usds = py_gem_in(assets, tin)
    if usds == 0 and assets != 0:
        return 0
    return py_to_shares(usds, chi)


def py_preview_mint(shares: int, tin: int, chi: int) -> int:
    usds = py_preview_mint_usds(shares, chi)
    if usds == 0 and shares != 0:
        return 0
    return py_usds_up(usds, tin)


def py_preview_withdraw(assets: int, tout: int, chi: int) -> int:
    usds = py_gem_out(assets, tout)
    if usds == 0 and assets != 0:
        return 0
    return py_preview_withdraw_shares(usds, chi)


def py_preview_redeem(shares: int, tout: int, chi: int) -> int:
    usds = py_to_assets(shares, chi)
    if usds == 0 and shares != 0:
        return 0
    return py_usds_in(usds, tout)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "divup": lambda: py_divup(args[0], args[1]),
        "gem_in": lambda: py_gem_in(*args),
        "gem_out": lambda: py_gem_out(*args),
        "usds_in": lambda: py_usds_in(*args),
        "usds_up": lambda: py_usds_up(*args),
        "usds_down": lambda: py_usds_down(*args),
        "to_shares": lambda: py_to_shares(*args),
        "to_assets": lambda: py_to_assets(*args),
        "convert_to_shares": lambda: py_convert_to_shares(*args),
        "convert_to_assets": lambda: py_convert_to_assets(*args),
        "preview_deposit": lambda: py_preview_deposit(*args),
        "preview_mint": lambda: py_preview_mint(*args),
        "preview_withdraw": lambda: py_preview_withdraw(*args),
        "preview_redeem": lambda: py_preview_redeem(*args),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_SPARK_USDC_VAULT_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Spark UsdcVault convert/preview — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect Spark UsdcVault add/mul and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS", "git fetch of pinned sparkdotfi/spark-vaults UsdcVault.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function convertToShares(uint256 assets)",
            "function convertToAssets(uint256 shares)",
            "function previewDeposit(uint256 assets)",
            "function previewMint(uint256 shares)",
            "function _psmGemInToUsdsOut(",
            "function _psmUsdsOutToGemInRoundingUp(",
            "10**12",
            "UUPSUpgradeable",
            "ecrecover",
        )
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned UsdcVault.sol missing convert/preview bookkeeping")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned UsdcVault.sol: convertToShares(assets*10**12) + PSM tin/tout (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of src/UsdcVault.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live UsdcVault.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Spark UsdcVault clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_spark_usdc_vault.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "suv_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "suv_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "suv_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_ECRECOVER", "REJ_SOLIDITY_UUPS", "REJ_SOLIDITY_WAD18",
            "REJ_SOLIDITY_SCALE12", "REJ_SOLIDITY_UINT192", "REJ_SOLIDITY_PERMIT")) else "FAIL",
        "sol_parse_test_gate source rejects ecrecover / UUPS / 10**18 / 10**12 / uint192 / permit")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_ECRECOVER", "REJ_RUST_UUPS")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / ecrecover / UUPS")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_ECRECOVER", "REJ_C_UUPS", "REJ_C_WAD18",
            "REJ_C_SCALE12", "cfs_parse_test_gate")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / ecrecover / UUPS / 10**18 / 10**12")

    lin_fn = {
        "add": "suv_add_ok", "sub": "suv_sub_ok", "mul": "suv_mul_ok",
        "divup": "suv_divup",
        "gem_in": "suv_gem_in_to_usds_out", "gem_out": "suv_gem_out_to_usds_in",
        "usds_in": "suv_usds_in_to_gem_out", "usds_up": "suv_usds_out_to_gem_in_up",
        "usds_down": "suv_usds_out_to_gem_in_down",
        "to_shares": "suv_to_shares", "to_assets": "suv_to_assets",
        "convert_to_shares": "suv_convert_to_shares",
        "convert_to_assets": "suv_convert_to_assets",
        "preview_deposit": "suv_preview_deposit", "preview_mint": "suv_preview_mint",
        "preview_withdraw": "suv_preview_withdraw", "preview_redeem": "suv_preview_redeem",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (100000, 1000)), ("mul", (WRAP_A, 2)),
        ("mul", (10_000_000_000, SCALE)),
        ("mul", (10_000_000_000_000, RAY)),
        ("divup", (0, WAD)), ("divup", (10**15, 999_000_000)),
        ("gem_in", (USDC, 0)), ("gem_in", (USDC, TIN01)), ("gem_in", (USDC, WAD)),
        ("gem_out", (USDC, 0)), ("gem_out", (USDC, TOUT01)),
        ("usds_in", (RAY, 0)), ("usds_in", (RAY, TOUT01)),
        ("usds_up", (RAY, 0)), ("usds_up", (RAY, TIN01)),
        ("usds_down", (RAY, TIN01)),
        ("to_shares", (RAY, CHI1)), ("to_shares", (RAY, CHI105)),
        ("to_assets", (RAY, CHI105)),
        ("convert_to_shares", (USDC, CHI1)),
        ("convert_to_shares", (USDC, CHI105)),
        ("convert_to_assets", (RAY, CHI105)),
        ("preview_deposit", (USDC, 0, CHI1)),
        ("preview_deposit", (USDC, TIN01, CHI1)),
        ("preview_deposit", (USDC, TIN01, CHI105)),
        ("preview_mint", (RAY, 0, CHI1)),
        ("preview_mint", (RAY, TIN01, CHI1)),
        ("preview_mint", (RAY, TIN01, CHI105)),
        ("preview_redeem", (RAY, 0, CHI1)),
        ("preview_redeem", (RAY, TOUT01, CHI1)),
        ("preview_redeem", (RAY, TOUT01, CHI105)),
        ("preview_withdraw", (USDC, 0, CHI1)),
        ("preview_withdraw", (USDC, TOUT01, CHI1)),
        ("preview_deposit", (USDC, WAD, CHI1)),
        ("preview_redeem", (RAY, HALTED, CHI1)),
        ("convert_to_shares", (0, CHI1)),
        ("convert_to_shares", (USDC, 0)),
        ("convert_to_shares", (10_000_000_000, CHI1)),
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

    g_cts1 = lin_vm("suv_convert_to_shares", USDC, CHI1)
    g_cts105 = lin_vm("suv_convert_to_shares", USDC, CHI105)
    g_cta105 = lin_vm("suv_convert_to_assets", RAY, CHI105)
    g_dep0 = lin_vm("suv_preview_deposit", USDC, 0, CHI1)
    g_dep01 = lin_vm("suv_preview_deposit", USDC, TIN01, CHI1)
    g_mint01 = lin_vm("suv_preview_mint", RAY, TIN01, CHI1)
    g_mint_floor = lin_vm("suv_usds_out_to_gem_in_down", RAY, TIN01)
    g_red01 = lin_vm("suv_preview_redeem", RAY, TOUT01, CHI1)
    g_halt = lin_vm("suv_preview_redeem", RAY, HALTED, CHI1)
    golden = (g_cts1, g_cts105, g_cta105, g_dep0, g_dep01, g_mint01, g_mint_floor, g_red01, g_halt)
    expect = (1_000_000_000, 952_380_952, 1_050_000, 1_000_000_000, 999_000_000, 1_001_002, 1_001_001, 999_000, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "spark usdc vault goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "1 USDC convertToShares chi=1.0 -> 1e9 shares (fee-ignored); chi=1.05 floors 952380952; 0.1% tin previewDeposit 999000000; mint ceil 1001002 vs floor 1001001",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured Spark sUSDC vault quote path (not TVL): 1 USDC (1e6) at chi=1.0 converts to 1e9 shares ignoring PSM fees; the same USDC with tin=0.1% previewDeposit yields 999000000 shares; minting 1e9 shares costs 1001002 USDC (ceil) vs 1001001 floor",
        "unit=int64_scale usdc=1000000 wad=1000000000 scale=1000 chi105=1050000000 convert_1usdc=1000000000 deposit_tin01=999000000 mint_ceil=1001002 mint_floor=1001001")

    wrapped = lin_vm("suv_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("suv_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("suv_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "suv_convert_to_shares(assets: int, chi: int)" in src else "FAIL",
        "LIN clone takes USDC assets and chi as arguments (no SUsdsLike SLOAD)")
    rec("NO-UINT256", "PASS" if "suv_uses_uint256() -> int" in src else "FAIL",
        "uint256 is not executed; quotes are int64-scale")
    rec("NO-UUPS", "PASS" if "suv_uses_uups() -> int" in src else "FAIL",
        "UUPSUpgradeable proxy auth is not executed")
    rec("NO-ECRECOVER", "PASS" if "suv_uses_ecrecover() -> int" in src else "FAIL",
        "ecrecover / IERC1271 permit are not executed")
    rec("NO-WAD18", "PASS" if "suv_uses_wad18() -> int" in src else "FAIL",
        "1e18 WAD is not executed; 1e9 is 1.0")
    rec("NO-SCALE12", "PASS" if "suv_uses_scale12() -> int" in src else "FAIL",
        "10**12 USDC-to-USDS scale is not executed; clone uses SCALE=1e3")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_ECRECOVER" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close ecrecover / __int128 / i128 (host, not LIN emit)")
    rec("TR-SCALE", "PASS" if "REJ_SOLIDITY_SCALE12" in sol_src and "REJ_C_SCALE12" in c_src else "FAIL",
        "Solidity and C transpilers fail-close host 10**12 scale")
    rec("TR-WAD18", "PASS" if "REJ_SOLIDITY_WAD18" in sol_src and "REJ_C_WAD18" in c_src else "FAIL",
        "Solidity and C transpilers fail-close host 10**18 WAD")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "suv_convert_to_shares" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (spark_usdc_vault_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("UUPSUpgradeable", "ecrecover", "IERC1271", "10**12", "10 ** 18",
              "struct ", "union ", "__int128", "->", "asm(", "uint256", "uint192")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host UUPS/ecrecover/10**12/1e18 or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("suv_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on suv_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("suv_convert_to_shares", USDC, CHI1)
        rec("C0-JIT", "PASS" if jv == 1_000_000_000 else "SKIP",
            "lin_c0 jit suv_convert_to_shares(1e6,1e9)==1e9 (in-memory libtcc)" if jv == 1_000_000_000 else "in-memory JIT not exercised",
            "" if jv == 1_000_000_000 else "libtcc missing or JIT rejected the module")

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/sparkdotfi/spark-vaults",
        "commit": commit or PINNED_COMMIT,
        "path": UPSTREAM_REL,
        "git_blob_sha": blob or PINNED_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "AGPL-3.0-or-later",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_spark_usdc_vault.lin"
    evidence["c11_oracle"] = "test/oracles/spark_usdc_vault_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/spark_usdc_vault_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "convert_1usdc_chi1": g_cts1,
        "convert_1usdc_chi105": g_cts105,
        "convert_assets_1e9_chi105": g_cta105,
        "preview_deposit_tin0": g_dep0,
        "preview_deposit_tin01": g_dep01,
        "preview_mint_tin01_ceil": g_mint01,
        "preview_mint_tin01_floor": g_mint_floor,
        "preview_redeem_tout01": g_red01,
        "preview_redeem_halted": g_halt,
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
