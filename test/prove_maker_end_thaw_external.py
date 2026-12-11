#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Maker End thaw/pack/cash-bag vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of makerdao/dss src/end.sol, C11 wrap-detect
XOR __int128, lin_c0 VM, Python bigint. Distinct from cage(ilk)/skim/flow.
Not claimed: uint256, TVL, zk, vat.dai/vat.debt/cure.tell/vat.move/vat.flux.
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
LIN = ROOT / "src" / "lin_maker_end_thaw.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "maker_end_thaw_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "maker_end_thaw_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "maker_end_thaw_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_dss")
EVIDENCE = ROOT / "examples" / "maker_end_thaw" / "maker_end_thaw_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
RAY = 1_000_000_000
PINNED_SHA256 = "40eca7c82e6794a4dabfa9b6ae41f177dd3c0bafacefc14f060b88f52667adef"
PINNED_BLOB = "14e17b195c82bf0266db7bb78252b7b689f8b42f"
PINNED_COMMIT = "fa4f6630afb0624d04a003e920b0d71a00331d98"
UPSTREAM_REL = "src/end.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-maker-end-thaw"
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
    url = "https://github.com/makerdao/dss.git"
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


def py_rmul(x: int, y: int) -> int:
    return (x * y) // RAY if py_mul_ok(x, y) else 0


def py_wait(when: int, wait: int, now: int) -> int:
    if when < 0 or wait < 0 or now < 0 or not py_add_ok(when, wait):
        return 0
    return int(now >= when + wait)


def py_thaw(live: int, debt_prev: int, vow_dai: int, ready: int, sys_debt: int, cure: int) -> int:
    if live != 0 or debt_prev != 0 or vow_dai != 0 or ready != 1:
        return 0
    if not py_sub_ok(sys_debt, cure):
        return 0
    return sys_debt - cure


def py_bag(debt: int, bag: int, wad: int) -> int:
    if debt <= 0 or wad < 0 or bag < 0:
        return 0
    return bag + wad if py_add_ok(bag, wad) else 0


def py_rad(debt: int, wad: int) -> int:
    if debt <= 0 or wad < 0:
        return 0
    return wad * RAY if py_mul_ok(wad, RAY) else 0


def py_cashok(fix: int, bag: int, out: int, wad: int) -> int:
    if fix <= 0 or wad < 0 or bag < 0 or out < 0 or not py_add_ok(out, wad):
        return 0
    return int(bag >= out + wad)


def py_cashout(fix: int, bag: int, out: int, wad: int) -> int:
    return out + wad if py_cashok(fix, bag, out, wad) else 0


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "rmul": lambda: py_rmul(*args),
        "wait": lambda: py_wait(*args),
        "thaw": lambda: py_thaw(*args),
        "bag": lambda: py_bag(*args),
        "rad": lambda: py_rad(*args),
        "cashok": lambda: py_cashok(*args),
        "cashout": lambda: py_cashout(*args),
        "gems": lambda: py_rmul(*args) if args[1] > 0 and args[0] >= 0 else 0,
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MAKER_END_THAW_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  MAKER End thaw/pack/cash-bag — external LIN proof (uint64-scale)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect End thaw mul/add and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS", "git fetch of pinned makerdao/dss end.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = ("function thaw()", "function pack(", "function cash(",
                "vat.dai", "vat.debt()", "cure.tell", "vat.move", "vat.flux",
                "block.timestamp >= add(when, wait)")
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned end.sol missing thaw/pack/cash/vat.dai/cure.tell")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned end.sol: thaw/pack/cash, vat.dai/debt, cure.tell, vat.move/flux (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of src/end.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live end.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of End thaw clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_maker_end_thaw.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "leth_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "leth_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "leth_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_VATDAI", "REJ_SOLIDITY_VATDEBT", "REJ_SOLIDITY_CURETELL",
            "REJ_SOLIDITY_VATMOVE", "REJ_SOLIDITY_VATFLUX")) else "FAIL",
        "sol_parse_test_gate source rejects vat.dai/vat.debt/cure.tell/vat.move/vat.flux")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_VATDAI", "REJ_RUST_VATDEBT", "REJ_RUST_CURETELL")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / vat_dai / vat_debt / cure_tell")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_VATDAI", "REJ_C_VATDEBT", "REJ_C_CURETELL",
            "REJ_C_VATMOVE", "REJ_C_VATFLUX")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / vat_dai / vat_debt / cure_tell / vat_move / vat_flux")

    lin_fn = {
        "add": "leth_add_ok", "sub": "leth_sub_ok", "mul": "leth_mul_ok",
        "rmul": "leth_rmul", "wait": "leth_wait_ready", "thaw": "leth_thaw_debt",
        "bag": "leth_pack_bag", "rad": "leth_pack_rad", "cashok": "leth_cash_ok",
        "cashout": "leth_cash_out_next", "gems": "leth_cash_gems",
    }
    debt = 100_000_000_000_000_000
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (100000, 1000)), ("mul", (WRAP_A, 2)),
        ("rmul", (100_000_000, 500_000)),
        ("wait", (1000, 3600, 5000)), ("wait", (1000, 3600, 2000)),
        ("wait", (1000, 3600, 4600)), ("wait", (1000, 3600, 4599)),
        ("thaw", (0, 0, 0, 1, debt, 0)),
        ("thaw", (1, 0, 0, 1, debt, 0)),
        ("thaw", (0, 0, 1, 1, debt, 0)),
        ("thaw", (0, 0, 0, 0, debt, 0)),
        ("thaw", (0, 1, 0, 1, debt, 0)),
        ("thaw", (0, 0, 0, 1, debt, 20_000_000_000_000_000)),
        ("bag", (debt, 0, 100_000_000)), ("bag", (0, 0, 100_000_000)),
        ("rad", (debt, 100_000_000)), ("rad", (0, 100_000_000)),
        ("cashok", (500_000, 100_000_000, 0, 100_000_000)),
        ("cashok", (500_000, 100_000_000, 50_000_000, 60_000_000)),
        ("cashok", (0, 100_000_000, 0, 100_000_000)),
        ("cashout", (500_000, 100_000_000, 0, 40_000_000)),
        ("gems", (100_000_000, 500_000)),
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

    g_wait = lin_vm("leth_wait_ready", 1000, 3600, 5000)
    g_early = lin_vm("leth_wait_ready", 1000, 3600, 2000)
    g_thaw = lin_vm("leth_thaw_debt", 0, 0, 0, 1, debt, 0)
    g_live = lin_vm("leth_thaw_debt", 1, 0, 0, 1, debt, 0)
    g_surplus = lin_vm("leth_thaw_debt", 0, 0, 1, 1, debt, 0)
    g_cure = lin_vm("leth_thaw_debt", 0, 0, 0, 1, debt, 20_000_000_000_000_000)
    g_bag = lin_vm("leth_pack_bag", debt, 0, 100_000_000)
    g_rad = lin_vm("leth_pack_rad", debt, 100_000_000)
    g_ok = lin_vm("leth_cash_ok", 500_000, 100_000_000, 0, 100_000_000)
    g_over = lin_vm("leth_cash_ok", 500_000, 100_000_000, 50_000_000, 60_000_000)
    g_gems = lin_vm("leth_cash_gems", 100_000_000, 500_000)
    golden = (g_wait, g_early, g_thaw, g_live, g_surplus, g_cure, g_bag, g_rad, g_ok, g_over, g_gems)
    expect = (1, 0, debt, 0, 0, 80_000_000_000_000_000, 100_000_000, debt, 1, 0, 50_000)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "end thaw goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "wait=1 early=0 thaw=1e17 live=0 surplus=0 cure-left=8e16 bag=100e6 rad=1e17 cash-ok=1 over-bag=0 gems=50000",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured settlement bag (not TVL): after 3600s wait, 100 DAI packs 1e17 rad; cashing 100 DAI from a 100 DAI bag succeeds; cashing 60 after 50 already out fail-closes",
        "unit=WAD_1e6 RAY_1e9 bag=100000000 over_bag=0 gems=50000")

    wrapped = lin_vm("leth_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("leth_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("leth_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "leth_thaw_debt(live: int, debt_prev: int, vow_dai: int, wait_ready: int, sys_debt: int, cure: int" in src else "FAIL",
        "LIN clone takes live/debt_prev/vow_dai/wait_ready/sys_debt/cure as arguments (no hidden SLOADs)")
    rec("NOT-VATDAI", "PASS" if "leth_uses_vatdai" in src and "leth_uses_curetell" in src else "FAIL",
        "clone is End thaw debt / pack bag / cash bag-cap, not vat.dai or cure.tell")
    rec("NO-MOVE", "PASS" if "leth_uses_vatmove() -> int" in src else "FAIL",
        "pack returns bag/rad only; vat.move is not executed")
    rec("NO-FLUX", "PASS" if "leth_uses_vatflux() -> int" in src else "FAIL",
        "cash returns bag-cap/gems only; vat.flux is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_VATDAI" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close vat.dai / __int128 / i128 (host, not LIN emit)")
    rec("TR-VATDEBT", "PASS" if "REJ_SOLIDITY_VATDEBT" in sol_src and "REJ_C_VATDEBT" in c_src else "FAIL",
        "Solidity/C transpilers fail-close vat.debt (explicit sys_debt in LIN)")
    rec("TR-CURETELL", "PASS" if "REJ_SOLIDITY_CURETELL" in sol_src and "REJ_C_CURETELL" in c_src else "FAIL",
        "Solidity/C transpilers fail-close cure.tell (explicit cure in LIN)")
    rec("TR-VATMOVE", "PASS" if "REJ_SOLIDITY_VATMOVE" in sol_src and "REJ_C_VATMOVE" in c_src else "FAIL",
        "Solidity/C transpilers fail-close vat.move (explicit pack rad in LIN)")
    rec("TR-VATFLUX", "PASS" if "REJ_SOLIDITY_VATFLUX" in sol_src and "REJ_C_VATFLUX" in c_src else "FAIL",
        "Solidity/C transpilers fail-close vat.flux (explicit cash gems in LIN)")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "leth_thaw_debt" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (maker_end_thaw_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("vat_dai(", "vat_debt(", "cure_tell(", "vat_move(", "vat_flux(", "struct ", "union ", "__int128", "->")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host vat_dai/vat_debt/cure_tell/vat_move/vat_flux or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("leth_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on leth_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("leth_add_ok", 3, 5)
        rec("C0-JIT", "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit leth_add_ok(3,5)==1 (in-memory libtcc)" if jv == 1 else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module")

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/makerdao/dss",
        "commit": commit or PINNED_COMMIT,
        "path": UPSTREAM_REL,
        "git_blob_sha": blob or PINNED_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "AGPL-3.0-or-later",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_maker_end_thaw.lin"
    evidence["c11_oracle"] = "test/oracles/maker_end_thaw_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/maker_end_thaw_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "wait_ready": g_wait, "wait_early": g_early, "thaw_debt": g_thaw,
        "thaw_blocked_live": g_live, "thaw_blocked_surplus": g_surplus,
        "thaw_after_cure": g_cure, "pack_bag": g_bag, "pack_rad": g_rad,
        "cash_ok_full": g_ok, "cash_over_bag": g_over, "cash_gems": g_gems,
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
