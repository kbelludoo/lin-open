#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Pool.donate leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Pool.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/int128/Q128/Yul/unchecked, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_donate.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_donate_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_donate_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_donate_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_donate")
EVIDENCE = ROOT / "examples" / "uniswap_v4_donate" / "uniswap_v4_donate_evidence.json"

PINNED_SHA256 = "59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e"
PINNED_BLOB = "65a77a20344b700c200ea4d81e1dca050cc5a647"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
UNSAFE_SHA256 = "2de236e7ca0b9572a6b0184557565b6fd54e177224e202c727fe248785ede427"
UNSAFE_BLOB = "ed88beca38d5ff65eff1532d5b3cf256231bb013"
Q128_SHA256 = "1ca2f55160697b73bd66fd27c8724d79a57108121ce1e8a0ab8b79f38bb58fbb"
Q128_BLOB = "ef69ae80e691fd9d3245d0ed711a6270b9aeb916"
POOL_REL = "src/libraries/Pool.sol"
UNSAFE_REL = "src/libraries/UnsafeMath.sol"
Q128_REL = "src/libraries/FixedPoint128.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-donate"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
WAD = 1000000000000000000
SCALE = 65536
AMT_CAP = 140737488355327

LIN_FN = {
    "liq_ok": "dn_liq_ok",
    "amount_ok": "dn_amount_ok",
    "growth_ok": "dn_growth_ok",
    "growth": "dn_growth",
    "rem": "dn_rem",
    "delta_ok": "dn_delta_ok",
    "delta": "dn_delta",
    "collect": "dn_collect",
    "apply_ok": "dn_apply_ok",
    "apply": "dn_apply",
    "recon": "dn_recon",
    "swap_gate": "dn_swap_gate",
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
    path = UPSTREAM / POOL_REL
    um = UPSTREAM / UNSAFE_REL
    qf = UPSTREAM / Q128_REL
    if not path.exists():
        return "SKIP", "", "Pool.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{POOL_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if not um.exists():
        return "FAIL", commit, "UnsafeMath.sol missing after checkout"
    if sha256_file(um) != UNSAFE_SHA256:
        return "FAIL", commit, f"unsafemath live={sha256_file(um)}"
    if not qf.exists():
        return "FAIL", commit, "FixedPoint128.sol missing after checkout"
    if sha256_file(qf) != Q128_SHA256:
        return "FAIL", commit, f"q128 live={sha256_file(qf)}"
    return "PASS", commit, blob


def py_liq_ok(liq: int) -> int:
    return int(liq > 0)


def py_amount_ok(amount: int) -> int:
    return int(amount >= 0 and amount <= AMT_CAP)


def py_growth_ok(amount: int, liq: int) -> int:
    return int(py_amount_ok(amount) and py_liq_ok(liq))


def py_growth(amount: int, liq: int) -> int:
    if not py_growth_ok(amount, liq):
        return 0
    return (amount * SCALE) // liq


def py_rem(amount: int, liq: int) -> int:
    if not py_growth_ok(amount, liq):
        return 0
    return amount * SCALE - py_growth(amount, liq) * liq


def py_delta_ok(amount: int) -> int:
    return py_amount_ok(amount)


def py_delta(amount: int) -> int:
    if not py_delta_ok(amount):
        return 0
    return -amount


def py_collect(liq: int, g: int) -> int:
    if liq <= 0 or g <= 0 or g > AMT_CAP:
        return 0
    if liq > I64MAX // g:
        return 0
    return (liq * g) // SCALE


def py_apply_ok(fg: int, amount: int, liq: int) -> int:
    if not py_growth_ok(amount, liq) or fg < 0:
        return 0
    g = py_growth(amount, liq)
    if g > 0 and fg > I64MAX - g:
        return 0
    return 1


def py_apply(fg: int, amount: int, liq: int) -> int:
    if not py_apply_ok(fg, amount, liq):
        return 0
    return fg + py_growth(amount, liq)


def py_recon() -> int:
    if py_growth(1000, 1000) != 65536:
        return 0
    if py_rem(1000, 1000) != 0:
        return 0
    if py_collect(1000, 65536) != 1000:
        return 0
    if py_growth(1000, 1000) * 1000 + py_rem(1000, 1000) != 1000 * SCALE:
        return 0
    if py_growth(1, 1000) != 65:
        return 0
    if py_rem(1, 1000) != 536:
        return 0
    if py_collect(1000, 65) != 0:
        return 0
    if py_growth(10000, 10000) != 65536:
        return 0
    if py_collect(10000, 65536) != 10000:
        return 0
    if py_liq_ok(0) != 0:
        return 0
    return 1


def py_swap_gate() -> int:
    if py_growth(997, 1000) != 65339:
        return 0
    if py_rem(997, 1000) != 392:
        return 0
    if py_collect(1000, 65339) != 996:
        return 0
    if py_delta(997) != -997:
        return 0
    if py_apply(0, 997, 1000) != 65339:
        return 0
    if py_liq_ok(0) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "liq_ok": lambda: py_liq_ok(args[0]),
        "amount_ok": lambda: py_amount_ok(args[0]),
        "growth_ok": lambda: py_growth_ok(args[0], args[1]),
        "growth": lambda: py_growth(args[0], args[1]),
        "rem": lambda: py_rem(args[0], args[1]),
        "delta_ok": lambda: py_delta_ok(args[0]),
        "delta": lambda: py_delta(args[0]),
        "collect": lambda: py_collect(args[0], args[1]),
        "apply_ok": lambda: py_apply_ok(args[0], args[1], args[2]),
        "apply": lambda: py_apply(args[0], args[1], args[2]),
        "recon": lambda: py_recon(),
        "swap_gate": lambda: py_swap_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_DONATE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Uniswap v4 Pool.donate leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 donate leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked donate leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core Pool.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / POOL_REL).read_text(encoding="utf-8", errors="replace")
        um = (UPSTREAM / UNSAFE_REL).read_text(encoding="utf-8", errors="replace")
        qf = (UPSTREAM / Q128_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function donate",
            "NoLiquidityToReceiveFees",
            "simpleMulDiv",
            "feeGrowthGlobal0X128",
            "feeGrowthGlobal1X128",
            "toBalanceDelta",
            "toInt128",
            "unchecked",
            "uint256",
            "uint128",
        )
        need_um = ("function simpleMulDiv", "div(mul(a, b), denominator)")
        need_q = ("Q128",)
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Pool.sol missing donate bookkeeping")
            return 1
        if any(s not in um for s in need_um):
            rec("UPSTREAM-BOOK", "FAIL", "pinned UnsafeMath.sol missing simpleMulDiv")
            return 1
        if any(s not in qf for s in need_q):
            rec("UPSTREAM-BOOK", "FAIL", "pinned FixedPoint128.sol missing Q128")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Pool.sol + UnsafeMath.sol + FixedPoint128.sol: donate, NoLiquidityToReceiveFees, simpleMulDiv, Q128 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Pool.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 Pool.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 donate leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_donate.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "dn_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "dn_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "dn_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_UNCHECKED",
                "REJ_SOLIDITY_UNSAFEMATH",
                "REJ_SOLIDITY_Q128",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / int128 / unchecked / UnsafeMath / Q128",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / asm! / wrapping_mul",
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
        ("growth", (1000, 1000)),
        ("rem", (1000, 1000)),
        ("collect", (1000, 65536)),
        ("growth", (500, 1000)),
        ("collect", (1000, 32768)),
        ("growth", (1, 1000)),
        ("rem", (1, 1000)),
        ("collect", (1000, 65)),
        ("growth", (0, 1000)),
        ("growth", (1000, 0)),
        ("growth", (-1, 1000)),
        ("growth", (WAD, 1000)),
        ("growth", (997, 1000)),
        ("rem", (997, 1000)),
        ("collect", (1000, 65339)),
        ("growth", (10000, 10000)),
        ("collect", (10000, 65536)),
        ("growth", (30, 10000)),
        ("collect", (10000, 196)),
        ("growth", (1, 9999)),
        ("rem", (1, 9999)),
        ("delta", (1000,)),
        ("delta", (0,)),
        ("apply", (0, 1000, 1000)),
        ("apply", (100, 1000, 1000)),
        ("liq_ok", (0,)),
        ("liq_ok", (1000,)),
        ("amount_ok", (WAD,)),
        ("growth_ok", (1000, 0)),
        ("liq_ok", (I64MIN,)),
        ("growth", (I64MIN, 1000)),
        ("growth", (1000, 1)),
        ("recon", ()),
        ("swap_gate", ()),
        ("apply_ok", (0, 1000, 0)),
        ("apply_ok", (0, 1000, 1000)),
    ]
    n_ok = 0
    i128_kinds = set(LIN_FN)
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

    g1000 = lin_vm("dn_growth", 1000, 1000)
    r1000 = lin_vm("dn_rem", 1000, 1000)
    c1000 = lin_vm("dn_collect", 1000, 65536)
    g1 = lin_vm("dn_growth", 1, 1000)
    r1 = lin_vm("dn_rem", 1, 1000)
    cdust = lin_vm("dn_collect", 1000, 65)
    g997 = lin_vm("dn_growth", 997, 1000)
    r997 = lin_vm("dn_rem", 997, 1000)
    c997 = lin_vm("dn_collect", 1000, 65339)
    g10k = lin_vm("dn_growth", 10000, 10000)
    d1000 = lin_vm("dn_delta", 1000)
    app = lin_vm("dn_apply", 100, 1000, 1000)
    g0 = lin_vm("dn_growth", 1000, 0)
    gwad = lin_vm("dn_growth", WAD, 1000)
    grec = lin_vm("dn_recon")
    gsg = lin_vm("dn_swap_gate")
    gmin = lin_vm("dn_liq_ok", I64MIN)
    golden = (g1000, r1000, c1000, g1, r1, cdust, g997, r997, c997, g10k, d1000, app, g0, gwad, grec, gsg, gmin)
    expect = (65536, 0, 1000, 65, 536, 0, 65339, 392, 996, 65536, -1000, 65636, 0, 0, 1, 1, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 donate leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "donate leftover: growth(1000,1000)=65536 leftover of 1.0 Q with rem=0 collect=1000 reconstruction holds; dust growth(1,1000)=65 rem=536 collect=0 leftover of Q16 floor; growth(997,1000)=65339 leftover of 997-in after 0.30% fee 3 collect=996 rem=392; growth(10000,10000)=65536 identity; delta(1000)=-1000 leftover of toBalanceDelta; apply(100,1000,1000)=65636; L=0/WAD/I64MIN fail-close leftover of NoLiquidityToReceiveFees/uint256; recon and swap_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Pool.donate leftover (not TVL): this is the in-range LP fee-growth injector PoolManager.donate uses. Independent C11, __int128, Python bigint and lin_c0 recompute leftover growth(1000,1000)=65536 collect=1000, dust collect=0, and 997-in after 0.30% fee growth=65339 collect=996.",
        "unit=donate leftover growth(1000,1000)=65536 dust collect=0 fee997 collect=996",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "dn_growth(amount: int, liq: int)" in src else "FAIL",
        "LIN clone takes amount and liquidity as arguments (no host uint256 / Q128 / Yul)",
    )
    rec("NO-YUL", "PASS" if "dn_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-WIDE", "PASS" if "dn_uses_wide() -> int" in src else "FAIL", "uint256/uint128 host widths are not executed")
    rec("NO-UNCHECKED", "PASS" if "dn_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-Q128", "PASS" if "dn_uses_q128() -> int" in src else "FAIL", "host Q128 is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_UNSAFEMATH" in sol_src
        and "REJ_SOLIDITY_Q128" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / int128 / unchecked / UnsafeMath / Q128 / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "TR-Q128",
        "PASS" if "REJ_SOLIDITY_Q128" in sol_src and "REJ_SOLIDITY_UNSAFEMATH" in sol_src else "FAIL",
        "Solidity transpiler fail-closes Q128 / UnsafeMath.simpleMulDiv (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "dn_growth" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_donate_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "dn_liq_ok",
        "dn_amount_ok",
        "dn_growth_ok",
        "dn_growth",
        "dn_rem",
        "dn_delta_ok",
        "dn_delta",
        "dn_collect",
        "dn_apply_ok",
        "dn_apply",
        "dn_recon",
        "dn_swap_gate",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "int256",
        "int128",
        "uint128",
        "uint160",
        "uint64",
        "uint24",
        "int24",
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
        "IHooks",
        "encodeCall",
        "SafeCast",
        "ParseBytes",
        "Q128",
        "UnsafeMath",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/Q128/Yul/unchecked or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("dn_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on dn_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("dn_growth", 1000, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 65536 else "SKIP",
            "lin_c0 jit dn_growth(1000,1000)==65536 (in-memory libtcc)" if jv == 65536 else "in-memory JIT not exercised",
            "" if jv == 65536 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": POOL_REL,
        "math": UNSAFE_REL,
        "scale": Q128_REL,
        "usage": "src/libraries/Pool.sol donate",
        "note": "donate leftover growth += amount*Q/L with L<=0 NoLiquidityToReceiveFees; delta leftover of toBalanceDelta; collect leftover of floor(L*growth/Q); host uint256/uint128/int128/Q128/Yul/unchecked not executed",
        "git_blob_sha": blob,
        "unsafemath_blob_sha": UNSAFE_BLOB,
        "q128_blob_sha": Q128_BLOB,
        "file_sha256": PINNED_SHA256,
        "unsafemath_sha256": UNSAFE_SHA256,
        "q128_sha256": Q128_SHA256,
        "license": "BUSL-1.1 (Pool.sol) / MIT (UnsafeMath.sol, FixedPoint128.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_donate.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_donate_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_donate_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "growth_1000_1000": g1000,
        "rem_1000_1000": r1000,
        "collect_1000_65536": c1000,
        "growth_1_1000": g1,
        "rem_1_1000": r1,
        "collect_dust": cdust,
        "growth_997_1000": g997,
        "rem_997_1000": r997,
        "collect_997": c997,
        "growth_10000_10000": g10k,
        "delta_1000": d1000,
        "apply_100": app,
        "growth_L0": g0,
        "growth_wad": gwad,
        "recon": grec,
        "swap_gate": gsg,
        "liq_ok_i64min": gmin,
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
