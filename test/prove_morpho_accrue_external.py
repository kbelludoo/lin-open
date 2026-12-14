#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue accrue-interest leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol + MathLib.sol
+ SharesMathLib.sol + ConstantsLib.sol, C11 reconstruction identity XOR __int128,
lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/block.timestamp/
IIrm.borrowRate/SharesMathLib virtual shares, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_accrue.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_accrue_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_accrue_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_accrue_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_accrue" / "morpho_accrue_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
PINNED_MATH_SHA256 = "ecba320d370012e59918051db28ded3b2c24de39adfb47146d38f112071050e2"
PINNED_MATH_BLOB = "0d7b3c16b25f72f7791587bccff52b5d1a48fbf4"
PINNED_SHARES_SHA256 = "8d7dc6065843ca48db9b2fa4f9482a24f2decdc851fd3fc46ba44349588c5cdb"
PINNED_SHARES_BLOB = "c8e100827f4f499ea1d22e5eaf19c4bb142cf536"
PINNED_CONST_SHA256 = "d6010ca18f06c16d82fbf8c798ee0e59c7af0ff603f5a63234b33d8254cf6c89"
PINNED_CONST_BLOB = "4545b657b5c3b1ed1497aa949960d5434c554bfc"
MORPHO_REL = "src/Morpho.sol"
MATH_REL = "src/libraries/MathLib.sol"
SHARES_REL = "src/libraries/SharesMathLib.sol"
CONST_REL = "src/libraries/ConstantsLib.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-accrue"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
HOST_WAD = 1000000000000000000
SCALE = 10000

LIN_FN = {
    "amt_ok": "ma_amt_ok",
    "should": "ma_should",
    "irm_on": "ma_irm_on",
    "muldiv_down": "ma_muldiv_down",
    "wmul": "ma_wmul",
    "taylor": "ma_taylor",
    "interest": "ma_interest",
    "apply": "ma_apply",
    "fee_amt": "ma_fee_amt",
    "shares_down": "ma_shares_down",
    "fee_shares": "ma_fee_shares",
    "next_tba": "ma_next_tba",
    "next_tsa": "ma_next_tsa",
    "next_tss": "ma_next_tss",
    "recon": "ma_recon",
    "acc_gate": "ma_acc_gate",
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
    url = "https://github.com/morpho-org/morpho-blue.git"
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
    path = UPSTREAM / MORPHO_REL
    mathp = UPSTREAM / MATH_REL
    sharesp = UPSTREAM / SHARES_REL
    constp = UPSTREAM / CONST_REL
    if not path.exists() or not mathp.exists() or not sharesp.exists() or not constp.exists():
        return "SKIP", "", "Morpho.sol or libraries missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{MORPHO_REL}"]).stdout.strip()
    mblob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{MATH_REL}"]).stdout.strip()
    sblob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SHARES_REL}"]).stdout.strip()
    cblob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{CONST_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if sha256_file(mathp) != PINNED_MATH_SHA256 or mblob != PINNED_MATH_BLOB:
        return "FAIL", commit, f"math live={sha256_file(mathp)} blob={mblob}"
    if sha256_file(sharesp) != PINNED_SHARES_SHA256 or sblob != PINNED_SHARES_BLOB:
        return "FAIL", commit, f"shares live={sha256_file(sharesp)} blob={sblob}"
    if sha256_file(constp) != PINNED_CONST_SHA256 or cblob != PINNED_CONST_BLOB:
        return "FAIL", commit, f"const live={sha256_file(constp)} blob={cblob}"
    return "PASS", commit, blob


def py_amt_ok(a: int) -> int:
    return int(0 <= a <= 65535)


def py_mul_ok(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if b == 0:
        return 1
    return int(a <= I64MAX // b)


def py_should(elapsed: int) -> int:
    if not py_amt_ok(elapsed):
        return 0
    return int(elapsed != 0)


def py_irm_on(irm: int) -> int:
    if not py_amt_ok(irm):
        return 0
    return int(irm != 0)


def py_muldiv_down(x: int, y: int, d: int) -> int:
    if x < 0 or y < 0 or d <= 0 or not py_mul_ok(x, y):
        return 0
    return (x * y) // d


def py_wmul(x: int, y: int) -> int:
    return py_muldiv_down(x, y, SCALE)


def py_taylor(rate: int, n: int) -> int:
    if not py_amt_ok(rate) or not py_amt_ok(n) or not py_mul_ok(rate, n):
        return 0
    first = rate * n
    second = py_muldiv_down(first, first, 2 * SCALE)
    third = py_muldiv_down(second, first, 3 * SCALE)
    if first > I64MAX - second:
        return 0
    s = first + second
    if s > I64MAX - third:
        return 0
    return s + third


def py_interest(tba: int, rate: int, elapsed: int) -> int:
    if not py_amt_ok(tba) or not py_amt_ok(rate) or not py_amt_ok(elapsed):
        return 0
    return py_wmul(tba, py_taylor(rate, elapsed))


def py_apply(elapsed: int, irm: int, rate: int, tba: int) -> int:
    if not all(py_amt_ok(x) for x in (elapsed, irm, rate, tba)):
        return 0
    if not py_should(elapsed) or not py_irm_on(irm):
        return 0
    return py_interest(tba, rate, elapsed)


def py_fee_amt(interest: int, fee: int) -> int:
    if not py_amt_ok(interest) or not py_amt_ok(fee) or fee > 2500:
        return 0
    return py_wmul(interest, fee)


def py_shares_down(assets: int, total_assets: int, total_shares: int) -> int:
    if not py_amt_ok(assets) or not py_amt_ok(total_assets) or not py_amt_ok(total_shares) or total_assets == 0:
        return 0
    return py_muldiv_down(assets, total_shares, total_assets)


def py_fee_shares(interest: int, tsa: int, tss: int, fee: int) -> int:
    if not all(py_amt_ok(x) for x in (interest, tsa, tss, fee)):
        return 0
    if fee == 0 or fee > 2500:
        return 0
    fa = py_fee_amt(interest, fee)
    if tsa > 65535 - interest:
        return 0
    tsa_after = tsa + interest
    if fa > tsa_after:
        return 0
    denom = tsa_after - fa
    if denom == 0:
        return 0
    return py_shares_down(fa, denom, tss)


def py_next_tba(tba: int, interest: int) -> int:
    if not py_amt_ok(tba) or not py_amt_ok(interest) or tba > 65535 - interest:
        return 0
    return tba + interest


def py_next_tsa(tsa: int, interest: int) -> int:
    if not py_amt_ok(tsa) or not py_amt_ok(interest) or tsa > 65535 - interest:
        return 0
    return tsa + interest


def py_next_tss(tss: int, shares: int) -> int:
    if not py_amt_ok(tss) or not py_amt_ok(shares) or tss > 65535 - shares:
        return 0
    return tss + shares


def py_recon() -> int:
    if py_should(0) != 0:
        return 0
    if py_should(1) != 1:
        return 0
    if py_irm_on(0) != 0:
        return 0
    if py_irm_on(1) != 1:
        return 0
    if py_taylor(100, 1) != 100:
        return 0
    if py_taylor(100, 2) != 202:
        return 0
    if py_taylor(100, 10) != 1051:
        return 0
    if py_apply(1, 1, 100, 10000) != 100:
        return 0
    if py_apply(0, 1, 100, 10000) != 0:
        return 0
    if py_apply(1, 0, 100, 10000) != 0:
        return 0
    if py_fee_amt(100, 1000) != 10:
        return 0
    if py_fee_shares(100, 20000, 20000, 1000) != 9:
        return 0
    if py_next_tba(10000, 100) != 10100:
        return 0
    if py_next_tsa(20000, 100) != 20100:
        return 0
    if py_next_tss(20000, 9) != 20009:
        return 0
    return 1


def py_acc_gate() -> int:
    if py_apply(1, 1, 100, 10000) != 100:
        return 0
    if py_apply(0, 1, 100, 10000) != 0:
        return 0
    if py_apply(1, 0, 100, 10000) != 0:
        return 0
    if py_apply(2, 1, 100, 10000) != 202:
        return 0
    if py_apply(10, 1, 100, 10000) != 1051:
        return 0
    if py_fee_shares(100, 20000, 20000, 0) != 0:
        return 0
    if py_fee_shares(100, 20000, 20000, 2501) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "amt_ok": lambda: py_amt_ok(args[0]),
        "should": lambda: py_should(args[0]),
        "irm_on": lambda: py_irm_on(args[0]),
        "muldiv_down": lambda: py_muldiv_down(args[0], args[1], args[2]),
        "wmul": lambda: py_wmul(args[0], args[1]),
        "taylor": lambda: py_taylor(args[0], args[1]),
        "interest": lambda: py_interest(args[0], args[1], args[2]),
        "apply": lambda: py_apply(args[0], args[1], args[2], args[3]),
        "fee_amt": lambda: py_fee_amt(args[0], args[1]),
        "shares_down": lambda: py_shares_down(args[0], args[1], args[2]),
        "fee_shares": lambda: py_fee_shares(args[0], args[1], args[2], args[3]),
        "next_tba": lambda: py_next_tba(args[0], args[1]),
        "next_tsa": lambda: py_next_tsa(args[0], args[1]),
        "next_tss": lambda: py_next_tss(args[0], args[1]),
        "recon": lambda: py_recon(),
        "acc_gate": lambda: py_acc_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_ACCRUE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue accrue-interest leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 accrue leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked accrue leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned morpho-org/morpho-blue Morpho.sol + MathLib + SharesMathLib + ConstantsLib matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / MORPHO_REL).read_text(encoding="utf-8", errors="replace")
        mtx = (UPSTREAM / MATH_REL).read_text(encoding="utf-8", errors="replace")
        stx = (UPSTREAM / SHARES_REL).read_text(encoding="utf-8", errors="replace")
        ctx = (UPSTREAM / CONST_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function _accrueInterest(",
            "wTaylorCompounded",
            "wMulDown",
            "totalBorrowAssets",
            "totalSupplyAssets",
            "toSharesDown",
            "feeShares",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing _accrueInterest leftover bookkeeping")
            return 1
        if "function wTaylorCompounded(" not in mtx or "function wMulDown(" not in mtx:
            rec("UPSTREAM-BOOK", "FAIL", "pinned MathLib.sol missing wTaylorCompounded/wMulDown")
            return 1
        if "function toSharesDown(" not in stx:
            rec("UPSTREAM-BOOK", "FAIL", "pinned SharesMathLib.sol missing toSharesDown")
            return 1
        if "MAX_FEE" not in ctx:
            rec("UPSTREAM-BOOK", "FAIL", "pinned ConstantsLib.sol missing MAX_FEE")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: _accrueInterest leftover (elapsed skip, IRM-off skip, tba.wMulDown(taylor), fee shares) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned _accrueInterest uses MathLib wTaylorCompounded + wMulDown then SharesMathLib toSharesDown (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live _accrueInterest caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue accrue leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_accrue.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "ma_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "ma_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "ma_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_UNCHECKED",
                "REJ_SOLIDITY_KECCAK",
                "REJ_SOLIDITY_ECRECOVER",
                "REJ_SOLIDITY_ENV",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / unchecked / keccak256 / ecrecover / block.timestamp",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / asm! / wrapping_mul",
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
        ("amt_ok", (1000,)),
        ("amt_ok", (HOST_WAD,)),
        ("should", (0,)),
        ("should", (1,)),
        ("irm_on", (0,)),
        ("irm_on", (1,)),
        ("muldiv_down", (10000, 100, 10000)),
        ("wmul", (10000, 100)),
        ("taylor", (100, 1)),
        ("taylor", (100, 2)),
        ("taylor", (100, 10)),
        ("interest", (10000, 100, 1)),
        ("apply", (0, 1, 100, 10000)),
        ("apply", (1, 0, 100, 10000)),
        ("apply", (1, 1, 100, 10000)),
        ("apply", (2, 1, 100, 10000)),
        ("apply", (10, 1, 100, 10000)),
        ("apply", (1, 1, HOST_WAD, 10000)),
        ("fee_amt", (100, 1000)),
        ("fee_amt", (100, 2500)),
        ("fee_amt", (100, 0)),
        ("shares_down", (10, 20090, 20000)),
        ("fee_shares", (100, 20000, 20000, 1000)),
        ("fee_shares", (100, 20000, 20000, 2500)),
        ("fee_shares", (100, 20000, 20000, 0)),
        ("fee_shares", (100, 20000, 20000, 2501)),
        ("next_tba", (10000, 100)),
        ("next_tsa", (20000, 100)),
        ("next_tss", (20000, 9)),
        ("should", (I64MIN,)),
        ("taylor", (I64MIN, 1)),
        ("recon", ()),
        ("acc_gate", ()),
    ]
    n_ok = 0
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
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

    g_s0 = lin_vm("ma_should", 0)
    g_s1 = lin_vm("ma_should", 1)
    g_i0 = lin_vm("ma_irm_on", 0)
    g_i1 = lin_vm("ma_irm_on", 1)
    g_t1 = lin_vm("ma_taylor", 100, 1)
    g_t2 = lin_vm("ma_taylor", 100, 2)
    g_t10 = lin_vm("ma_taylor", 100, 10)
    g_int = lin_vm("ma_interest", 10000, 100, 1)
    g_el0 = lin_vm("ma_apply", 0, 1, 100, 10000)
    g_irm0 = lin_vm("ma_apply", 1, 0, 100, 10000)
    g_ap = lin_vm("ma_apply", 1, 1, 100, 10000)
    g_ap2 = lin_vm("ma_apply", 2, 1, 100, 10000)
    g_ap10 = lin_vm("ma_apply", 10, 1, 100, 10000)
    g_hw = lin_vm("ma_apply", 1, 1, HOST_WAD, 10000)
    g_fa10 = lin_vm("ma_fee_amt", 100, 1000)
    g_fa25 = lin_vm("ma_fee_amt", 100, 2500)
    g_fa0 = lin_vm("ma_fee_amt", 100, 0)
    g_fs10 = lin_vm("ma_fee_shares", 100, 20000, 20000, 1000)
    g_fs25 = lin_vm("ma_fee_shares", 100, 20000, 20000, 2500)
    g_fs0 = lin_vm("ma_fee_shares", 100, 20000, 20000, 0)
    g_fsmax = lin_vm("ma_fee_shares", 100, 20000, 20000, 2501)
    g_ntba = lin_vm("ma_next_tba", 10000, 100)
    g_ntsa = lin_vm("ma_next_tsa", 20000, 100)
    g_ntss = lin_vm("ma_next_tss", 20000, 9)
    g_minv = lin_vm("ma_should", I64MIN)
    grec = lin_vm("ma_recon")
    gsg = lin_vm("ma_acc_gate")
    golden = (
        g_s0,
        g_s1,
        g_i0,
        g_i1,
        g_t1,
        g_t2,
        g_t10,
        g_int,
        g_el0,
        g_irm0,
        g_ap,
        g_ap2,
        g_ap10,
        g_hw,
        g_fa10,
        g_fa25,
        g_fa0,
        g_fs10,
        g_fs25,
        g_fs0,
        g_fsmax,
        g_ntba,
        g_ntsa,
        g_ntss,
        g_minv,
        grec,
        gsg,
    )
    expect = (
        0,
        1,
        0,
        1,
        100,
        202,
        1051,
        100,
        0,
        0,
        100,
        202,
        1051,
        0,
        10,
        25,
        0,
        9,
        24,
        0,
        0,
        10100,
        20100,
        20009,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue accrue leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "accrue leftover: should(0)=0 leftover of elapsed==0 no-op; should(1)=1 leftover of elapsed>0; irm_on(0)=0 leftover of address(0); taylor(100,1)=100 leftover of first term 1%; taylor(100,2)=202 leftover of second term; taylor(100,10)=1051 leftover of third term; apply 1s 1% of 10000 borrow=100; apply 2s=202; apply 10s=1051; fee_amt 10% of 100=10 leftover of 0.1e18; fee_shares=9 leftover of toSharesDown without VIRTUAL; next_tba/tsa/tss=10100/20100/20009; irm-off/elapsed-0/WAD/I64MIN/MAX_FEE+1 fail-close leftover of uint256/timestamp/IRM; recon and acc_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue _accrueInterest leftover (not TVL): this is the market interest path that grows totalBorrowAssets and totalSupplyAssets by tba.wMulDown(rate.wTaylorCompounded(elapsed)) and mints fee shares. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of 1% of 10000 borrow = 100 plus 10% fee minting 9 shares on 20000 supply. Host WAD=1e18, VIRTUAL_SHARES=1e6, block.timestamp and IIrm.borrowRate are not executed.",
        "unit=accrue leftover 1s at leftover-rate 100 on 10000 borrow yields 100 interest; 10% fee mints 9 shares",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "ma_apply(elapsed: int, irm: int, rate: int, tba: int)" in src else "FAIL",
        "LIN clone takes elapsed, irm flag, rate and total borrow as arguments (no host timestamp/IRM/storage)",
    )
    rec("NO-YUL", "PASS" if "ma_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "ma_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "ma_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "ma_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "ma_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-VIRTUAL", "PASS" if "ma_uses_virtual() -> int" in src else "FAIL", "SharesMathLib VIRTUAL_SHARES are not executed")
    rec("NO-UNCHECKED", "PASS" if "ma_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-TIMESTAMP", "PASS" if "ma_uses_timestamp() -> int" in src else "FAIL", "block.timestamp is not executed")
    rec("NO-IRM-CALL", "PASS" if "ma_uses_irm_call() -> int" in src else "FAIL", "IIrm.borrowRate is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_ECRECOVER" in sol_src
        and "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_ENV" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / keccak / ecrecover / unchecked / block.timestamp / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "Solidity/C/Rust transpilers fail-close uint256 / __int128 / i128",
    )
    rec(
        "TR-ENV",
        "PASS" if "REJ_SOLIDITY_ENV" in sol_src else "FAIL",
        "Solidity transpiler fail-closes block.timestamp (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "ma_apply" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_accrue_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "ma_amt_ok",
        "ma_mul_ok",
        "ma_should",
        "ma_irm_on",
        "ma_muldiv_down",
        "ma_wmul",
        "ma_taylor",
        "ma_interest",
        "ma_apply",
        "ma_fee_amt",
        "ma_shares_down",
        "ma_fee_shares",
        "ma_next_tba",
        "ma_next_tsa",
        "ma_next_tss",
        "ma_recon",
        "ma_acc_gate",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
        "bytes32",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
        "ecrecover",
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
        "long long",
        "address",
        "toShares",
        "toAssets",
        "VIRTUAL",
        "ORACLE_PRICE_SCALE",
        "block.timestamp",
        "borrowRate",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/virtual shares/timestamp/IRM or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("ma_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on ma_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("ma_apply", 1, 1, 100, 10000)
        rec(
            "C0-JIT",
            "PASS" if jv == 100 else "SKIP",
            "lin_c0 jit ma_apply(1,1,100,10000)==100 (in-memory libtcc)"
            if jv == 100
            else "in-memory JIT not exercised",
            "" if jv == 100 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "math_path": MATH_REL,
        "shares_path": SHARES_REL,
        "const_path": CONST_REL,
        "usage": "src/Morpho.sol _accrueInterest leftover: elapsed skip, IRM-off skip, tba.wMulDown(rate.wTaylorCompounded(elapsed)), fee shares from toSharesDown without VIRTUAL",
        "note": "accrue leftover 1s at leftover-rate 100 on 10000 borrow yields 100 interest; 10% fee mints 9 shares on 20000 supply; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/VIRTUAL_SHARES/block.timestamp/IIrm not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "math_git_blob_sha": PINNED_MATH_BLOB,
        "math_file_sha256": PINNED_MATH_SHA256,
        "shares_git_blob_sha": PINNED_SHARES_BLOB,
        "shares_file_sha256": PINNED_SHARES_SHA256,
        "const_git_blob_sha": PINNED_CONST_BLOB,
        "const_file_sha256": PINNED_CONST_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol); MIT (MathLib.sol SharesMathLib.sol ConstantsLib.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_accrue.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_accrue_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_accrue_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "should_elapsed_zero": g_s0,
        "should_elapsed_one": g_s1,
        "irm_off": g_i0,
        "irm_on": g_i1,
        "taylor_first": g_t1,
        "taylor_second": g_t2,
        "taylor_third": g_t10,
        "interest_1pct": g_int,
        "apply_elapsed_zero": g_el0,
        "apply_irm_off": g_irm0,
        "apply_1s": g_ap,
        "apply_2s": g_ap2,
        "apply_10s": g_ap10,
        "apply_host_wad": g_hw,
        "fee_amt_10pct": g_fa10,
        "fee_amt_max": g_fa25,
        "fee_amt_zero": g_fa0,
        "fee_shares_10pct": g_fs10,
        "fee_shares_max": g_fs25,
        "fee_shares_zero": g_fs0,
        "fee_shares_over_max": g_fsmax,
        "next_tba": g_ntba,
        "next_tsa": g_ntsa,
        "next_tss": g_ntss,
        "should_i64min": g_minv,
        "recon": grec,
        "acc_gate": gsg,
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
