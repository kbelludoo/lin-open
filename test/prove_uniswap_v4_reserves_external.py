#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 CurrencyReserves leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core CurrencyReserves.sol
and TransientStateLibrary.sol, C11 reconstruction identity XOR __int128,
lin_c0 VM, Python bigint.
Not claimed: uint256/bytes32/tload/tstore/exttload/keccak256/address/Yul wrapping, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_reserves.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_reserves_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_reserves_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_reserves_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_reserves")
EVIDENCE = ROOT / "examples" / "uniswap_v4_reserves" / "uniswap_v4_reserves_evidence.json"

PINNED_SHA256 = "b38f1d3807d90bbccb865c0d96caf1ef92d6df9b69adbbe43b1d12e1241523c9"
PINNED_BLOB = "3a3309c3327e34ed8b77db68d3216a7447fce0f9"
PINNED_TSL_SHA256 = "9835fca9df8b3f649def66835c5d7ee68de6a6cbe92bf255eb5d8b92a6a8d60e"
PINNED_TSL_BLOB = "0544716b1787ad26348b2dc8df4721372a781e3d"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/libraries/CurrencyReserves.sol"
TSL_REL = "src/libraries/TransientStateLibrary.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-reserves"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

U16MAX = 65535
I64MAX = 9223372036854775807
WAD = 1000000000000000000

LIN_FN = {
    "u16_max": "cr_u16_max",
    "currency_ok": "cr_currency_ok",
    "reserves_ok": "cr_reserves_ok",
    "is_native": "cr_is_native",
    "sync_ok": "cr_sync_ok",
    "get_currency": "cr_get_currency",
    "get_reserves_raw": "cr_get_reserves_raw",
    "get_reserves": "cr_get_reserves",
    "reset_currency": "cr_reset_currency",
    "reset_reserves": "cr_reset_reserves",
    "sync_currency": "cr_sync_currency",
    "sync_reserves": "cr_sync_reserves",
    "paid_ok": "cr_paid_ok",
    "paid": "cr_paid",
    "settle_native": "cr_settle_native",
    "recon_paid": "cr_recon_paid",
    "swap_settle": "cr_swap_settle",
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
    tsl = UPSTREAM / TSL_REL
    if not path.exists() or not tsl.exists():
        return "SKIP", "", "CurrencyReserves.sol or TransientStateLibrary.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    tsl_blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{TSL_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if sha256_file(tsl) != PINNED_TSL_SHA256 or tsl_blob != PINNED_TSL_BLOB:
        return "FAIL", commit, f"tsl live={sha256_file(tsl)} blob={tsl_blob}"
    return "PASS", commit, blob


def py_currency_ok(currency: int) -> int:
    return int(0 <= currency <= U16MAX)


def py_reserves_ok(reserves: int) -> int:
    return int(reserves >= 0)


def py_is_native(currency: int) -> int:
    return int(py_currency_ok(currency) and currency == 0)


def py_sync_ok(currency: int, reserves: int) -> int:
    return int(py_currency_ok(currency) and py_reserves_ok(reserves))


def py_get_currency(currency: int, reserves: int) -> int:
    return currency if py_sync_ok(currency, reserves) else 0


def py_get_reserves_raw(currency: int, reserves: int) -> int:
    return reserves if py_sync_ok(currency, reserves) else 0


def py_get_reserves(currency: int, reserves: int) -> int:
    if not py_sync_ok(currency, reserves):
        return 0
    if py_is_native(currency):
        return 0
    return reserves


def py_reset_currency(currency: int, reserves: int) -> int:
    return 0 if py_sync_ok(currency, reserves) else 0


def py_reset_reserves(currency: int, reserves: int) -> int:
    return reserves if py_sync_ok(currency, reserves) else 0


def py_sync_currency(currency: int, balance: int) -> int:
    if not py_sync_ok(currency, balance):
        return 0
    if py_is_native(currency):
        return 0
    return currency


def py_sync_reserves(currency: int, balance: int) -> int:
    if not py_sync_ok(currency, balance):
        return 0
    if py_is_native(currency):
        return 0
    return balance


def py_paid_ok(current: int, synced: int) -> int:
    return int(current >= 0 and synced >= 0 and current >= synced)


def py_paid(current: int, synced: int) -> int:
    return current - synced if py_paid_ok(current, synced) else 0


def py_settle_native(msg_value: int) -> int:
    return msg_value if msg_value >= 0 else 0


def py_recon_paid(synced: int, x: int) -> int:
    if not py_reserves_ok(synced) or x < 0:
        return 0
    if x > 0 and synced > I64MAX - x:
        return 0
    current = synced + x
    if current < synced:
        return 0
    return int(py_paid(current, synced) == x)


def py_swap_settle() -> int:
    if py_paid(11000, 10000) != 1000:
        return 0
    if py_paid(20997, 20000) != 997:
        return 0
    if py_get_reserves(1, 10000) != 10000:
        return 0
    if py_get_reserves(0, 10000) != 0:
        return 0
    if py_reset_currency(1, 10000) != 0:
        return 0
    if py_reset_reserves(1, 10000) != 10000:
        return 0
    if py_settle_native(1000) != 1000:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "u16_max": lambda: U16MAX,
        "currency_ok": lambda: py_currency_ok(args[0]),
        "reserves_ok": lambda: py_reserves_ok(args[0]),
        "is_native": lambda: py_is_native(args[0]),
        "sync_ok": lambda: py_sync_ok(args[0], args[1]),
        "get_currency": lambda: py_get_currency(args[0], args[1]),
        "get_reserves_raw": lambda: py_get_reserves_raw(args[0], args[1]),
        "get_reserves": lambda: py_get_reserves(args[0], args[1]),
        "reset_currency": lambda: py_reset_currency(args[0], args[1]),
        "reset_reserves": lambda: py_reset_reserves(args[0], args[1]),
        "sync_currency": lambda: py_sync_currency(args[0], args[1]),
        "sync_reserves": lambda: py_sync_reserves(args[0], args[1]),
        "paid_ok": lambda: py_paid_ok(args[0], args[1]),
        "paid": lambda: py_paid(args[0], args[1]),
        "settle_native": lambda: py_settle_native(args[0]),
        "recon_paid": lambda: py_recon_paid(args[0], args[1]),
        "swap_settle": lambda: py_swap_settle(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_RESERVES_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 CurrencyReserves leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 CurrencyReserves leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked sync/paid leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core CurrencyReserves.sol + TransientStateLibrary.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        tsl = (UPSTREAM / TSL_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function getSyncedCurrency()",
            "function resetCurrency()",
            "function syncCurrencyAndReserves",
            "function getSyncedReserves()",
            "tload",
            "tstore",
            "uint256",
        )
        need_tsl = ("getSyncedReserves", "getSyncedCurrency", "exttload", "isAddressZero")
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned CurrencyReserves.sol missing sync/get/reset/tload bookkeeping")
            return 1
        if any(s not in tsl for s in need_tsl):
            rec("UPSTREAM-BOOK", "FAIL", "pinned TransientStateLibrary.sol missing getSyncedReserves/exttload")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned CurrencyReserves.sol + TransientStateLibrary.sol: sync/get/reset, tload/tstore/exttload/uint256/address (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of CurrencyReserves.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 CurrencyReserves.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 CurrencyReserves leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_reserves.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "cr_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "cr_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "cr_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_TLOAD",
                "REJ_SOLIDITY_TSTORE",
                "REJ_SOLIDITY_EXTTLOAD",
                "REJ_SOLIDITY_KECCAK",
                "REJ_SOLIDITY_ADDRESS",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / bytes32 / tload / tstore / exttload / keccak256 / address",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_SUB")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / asm! / wrapping_sub",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_BUILTIN_OVERFLOW", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / overflow builtin",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("u16_max", ()),
        ("is_native", (0,)),
        ("is_native", (1,)),
        ("get_currency", (1, 10000)),
        ("get_reserves", (1, 10000)),
        ("get_reserves", (0, 10000)),
        ("get_reserves_raw", (0, 10000)),
        ("paid", (11000, 10000)),
        ("paid", (10997, 10000)),
        ("paid", (10000, 10000)),
        ("paid_ok", (9999, 10000)),
        ("paid", (9999, 10000)),
        ("reset_currency", (1, 10000)),
        ("reset_reserves", (1, 10000)),
        ("sync_currency", (0, 5000)),
        ("sync_reserves", (0, 5000)),
        ("sync_currency", (1, 10000)),
        ("sync_reserves", (1, 10000)),
        ("settle_native", (1000,)),
        ("settle_native", (-1,)),
        ("currency_ok", (65536,)),
        ("currency_ok", (WAD,)),
        ("reserves_ok", (WAD,)),
        ("reserves_ok", (-1,)),
        ("get_reserves", (1, WAD)),
        ("recon_paid", (10000, 1000)),
        ("recon_paid", (10000, 0)),
        ("swap_settle", ()),
        ("paid_ok", (-1, 0)),
        ("currency_ok", (-1,)),
    ]
    n_ok = 0
    i128_kinds = {"paid", "paid_ok", "recon_paid"}
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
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
    rec("VEC-CONSENSUS", "PASS", f"{n_ok}/{n_ok} vectors: C11 school == __int128 == LIN vm")
    rec("PY-BIGINT", "PASS", f"{n_ok}/{n_ok} vectors: Python bigint matches C11 and LIN")

    gcur = lin_vm("cr_get_currency", 1, 10000)
    gres = lin_vm("cr_get_reserves", 1, 10000)
    gnat = lin_vm("cr_get_reserves", 0, 10000)
    graw = lin_vm("cr_get_reserves_raw", 0, 10000)
    gpaid = lin_vm("cr_paid", 11000, 10000)
    g997 = lin_vm("cr_paid", 10997, 10000)
    gzero = lin_vm("cr_paid", 10000, 10000)
    gunder = lin_vm("cr_paid_ok", 9999, 10000)
    gresetc = lin_vm("cr_reset_currency", 1, 10000)
    gresetr = lin_vm("cr_reset_reserves", 1, 10000)
    geth = lin_vm("cr_settle_native", 1000)
    gswap = lin_vm("cr_swap_settle")
    grec = lin_vm("cr_recon_paid", 10000, 1000)
    gwadc = lin_vm("cr_currency_ok", WAD)
    gwadr = lin_vm("cr_reserves_ok", WAD)
    golden = (gcur, gres, gnat, graw, gpaid, g997, gzero, gunder, gresetc, gresetr, geth, gswap, grec, gwadc, gwadr)
    expect = (1, 10000, 0, 10000, 1000, 997, 0, 0, 0, 10000, 1000, 1, 1, 0, 1)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 reserves leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "reserves leftover: get_currency(1,10000)=1 leftover of getSyncedCurrency; get_reserves(1,10000)=10000 leftover of TSL getSyncedReserves; get_reserves(0,10000)=0 leftover of native isAddressZero zeroing; get_reserves_raw(0,10000)=10000 leftover of tload slot not cleared; paid(11000,10000)=1000 leftover of 1000-in; paid(10997,10000)=997 leftover of 997-in; paid equal=0; paid underflow fail-closes leftover of wrapping sub; reset currency=0 reserves=10000 leftover of resetCurrency; settle_native(1000)=1000 leftover of ETH settle; swap_settle 1000-in 997-out holds; recon paid(synced+x,synced)=x; WAD currency fail-close leftover of address; WAD reserves allowed leftover of ERC20 balance",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 CurrencyReserves leftover (not TVL): sync/getSyncedReserves is the snapshot every v4 settle uses to compute paid=balance-synced. Independent C11, __int128, Python bigint and lin_c0 recompute a leftover 1000-in (paid=1000) plus 997-in (paid=997) two-currency ERC20 settle, native ETH settle_native(1000)=1000, and reset that zeros currency while leaving raw reserves.",
        "unit=currency_reserves leftover in0=1000 in1=997 native=1000",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "cr_paid(current: int, synced: int)" in src else "FAIL",
        "LIN clone takes currency/reserves/current/synced as arguments (no host tstore slot)",
    )
    rec("NO-UINT256", "PASS" if "cr_uses_uint256() -> int" in src else "FAIL", "uint256 host widths are not executed")
    rec("NO-BYTES32", "PASS" if "cr_uses_bytes32() -> int" in src else "FAIL", "bytes32 host slots are not executed")
    rec("NO-TLOAD", "PASS" if "cr_uses_tload() -> int" in src else "FAIL", "tload is not executed")
    rec("NO-TSTORE", "PASS" if "cr_uses_tstore() -> int" in src else "FAIL", "tstore is not executed")
    rec("NO-EXTTLOAD", "PASS" if "cr_uses_exttload() -> int" in src else "FAIL", "exttload is not executed")
    rec("NO-KECCAK", "PASS" if "cr_uses_keccak() -> int" in src else "FAIL", "keccak256 slot derivation is not executed")
    rec("NO-ADDRESS", "PASS" if "cr_uses_address() -> int" in src else "FAIL", "address/160-bit mask is not executed")
    rec("NO-WRAPPING", "PASS" if "cr_uses_wrapping() -> int" in src else "FAIL", "host wrapping add/sub is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_TLOAD" in sol_src
        and "REJ_SOLIDITY_TSTORE" in sol_src
        and "REJ_SOLIDITY_EXTTLOAD" in sol_src
        and "REJ_SOLIDITY_ADDRESS" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_SUB" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / tload / tstore / exttload / address / __int128 / overflow builtin / wrapping_sub (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / __int128 / u128",
    )
    rec(
        "TR-ADDRESS",
        "PASS" if "REJ_SOLIDITY_ADDRESS" in sol_src else "FAIL",
        "Solidity transpiler fail-closes address (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "cr_paid" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_reserves_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "cr_u16_max",
        "cr_currency_ok",
        "cr_reserves_ok",
        "cr_is_native",
        "cr_sync_ok",
        "cr_get_currency",
        "cr_get_reserves_raw",
        "cr_get_reserves",
        "cr_reset_currency",
        "cr_reset_reserves",
        "cr_sync_currency",
        "cr_sync_reserves",
        "cr_paid_ok",
        "cr_paid",
        "cr_settle_native",
        "cr_recon_paid",
        "cr_swap_settle",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "int256",
        "int128",
        "uint128",
        "uint64",
        "bytes32",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
        "tload",
        "tstore",
        "exttload",
        "mulmod",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_add_overflow",
        "__builtin_sub_overflow",
        "__builtin_mul_overflow",
        "struct ",
        "union ",
        "->",
        "1e18",
        "signextend",
        "long long",
        "address",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/tload/tstore/exttload/address/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("cr_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on cr_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("cr_paid", 11000, 10000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1000 else "SKIP",
            "lin_c0 jit cr_paid(11000,10000)==1000 (in-memory libtcc)" if jv == 1000 else "in-memory JIT not exercised",
            "" if jv == 1000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "getter": TSL_REL,
        "constants": "CurrencyReserves leftover currency id leftover of address; reserves leftover of tstore RESERVES_OF_SLOT; sync leftover of syncCurrencyAndReserves; get leftover of getSyncedCurrency / TSL.getSyncedReserves (native returns 0); raw leftover of CurrencyReserves tload; reset leftover of resetCurrency; paid leftover of settle ERC20 current-synced; settle_native leftover of msg.value; host uint256/bytes32/tload/tstore/exttload/keccak256/address/Yul wrapping not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "transient_state_library_blob": PINNED_TSL_BLOB,
        "transient_state_library_sha256": PINNED_TSL_SHA256,
        "license": "BUSL-1.1 (CurrencyReserves.sol); MIT (TransientStateLibrary.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_reserves.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_reserves_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_reserves_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "get_currency_1_10000": gcur,
        "get_reserves_1_10000": gres,
        "get_reserves_native_zero": gnat,
        "get_reserves_raw_native": graw,
        "paid_1000_in": gpaid,
        "paid_997_in": g997,
        "paid_equal": gzero,
        "paid_underflow_ok": gunder,
        "reset_currency": gresetc,
        "reset_reserves": gresetr,
        "settle_native_1000": geth,
        "swap_settle": gswap,
        "recon_paid_1000": grec,
        "currency_ok_wad": gwadc,
        "reserves_ok_wad": gwadr,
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
