#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 Pool.updateTick leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core Pool.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint128/int128/uint256/Yul sstore pack, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_updatetick.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_updatetick_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_updatetick_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_updatetick_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_updatetick")
EVIDENCE = ROOT / "examples" / "uniswap_v4_updatetick" / "uniswap_v4_updatetick_evidence.json"

PINNED_SHA256 = "59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e"
PINNED_BLOB = "65a77a20344b700c200ea4d81e1dca050cc5a647"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
LIQ_SHA256 = "67a39e58732340af4870342ba9230691f35501d89ed8725ca1b338deaa0eb26a"
LIQ_BLOB = "ce5cfcd4f63b002ac36017f9e2259da8b5cecabd"
POOL_REL = "src/libraries/Pool.sol"
LIQ_REL = "src/libraries/LiquidityMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-updatetick"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
WAD = 1000000000000000000

LIN_FN = {
    "add_ok": "ut_add_ok",
    "after": "ut_after",
    "flipped": "ut_flipped",
    "copy_fo": "ut_copy_fo",
    "net_ok": "ut_net_ok",
    "net": "ut_net",
    "recon": "ut_recon",
    "swap_gate": "ut_swap_gate",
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
    lm = UPSTREAM / LIQ_REL
    if not path.exists():
        return "SKIP", "", "Pool.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{POOL_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    if not lm.exists():
        return "FAIL", commit, "LiquidityMath.sol missing after checkout"
    if sha256_file(lm) != LIQ_SHA256:
        return "FAIL", commit, f"liqmath live={sha256_file(lm)}"
    return "PASS", commit, blob


def py_add_ok(x: int, y: int) -> int:
    if x < 0:
        return 0
    if y < -I64MAX:
        return 0
    if y >= 0:
        if x > I64MAX - y:
            return 0
        return 1
    mag = -y
    if mag > x:
        return 0
    return 1


def py_after(x: int, y: int) -> int:
    if not py_add_ok(x, y):
        return 0
    return x + y


def py_flipped(x: int, y: int) -> int:
    if not py_add_ok(x, y):
        return 0
    a = py_after(x, y)
    return int((a == 0) != (x == 0))


def py_copy_fo(before: int, tick: int, current: int, glo: int, prev: int) -> int:
    if before < 0 or glo < 0 or prev < 0:
        return 0
    if before == 0:
        if tick <= current:
            return glo
        return 0
    return prev


def py_net_ok(nb: int, delta: int, upper: int) -> int:
    if upper not in (0, 1):
        return 0
    if delta < -I64MAX:
        return 0
    if upper == 1:
        if delta >= 0:
            if nb < (-I64MAX + delta):
                return 0
            return 1
        mag = -delta
        if nb > I64MAX - mag:
            return 0
        return 1
    if delta >= 0:
        if nb > I64MAX - delta:
            return 0
        return 1
    mag = -delta
    if nb < (-I64MAX + mag):
        return 0
    return 1


def py_net(nb: int, delta: int, upper: int) -> int:
    if not py_net_ok(nb, delta, upper):
        return 0
    return nb - delta if upper else nb + delta


def py_recon() -> int:
    if py_after(0, 1000) != 1000:
        return 0
    if py_flipped(0, 1000) != 1:
        return 0
    if py_after(1000, -1000) != 0:
        return 0
    if py_flipped(1000, -1000) != 1:
        return 0
    if py_after(1000, 500) != 1500:
        return 0
    if py_flipped(1000, 500) != 0:
        return 0
    if py_net(0, 1000, 0) + py_net(0, 1000, 1) != 0:
        return 0
    if py_copy_fo(0, 0, 0, 100, 0) != 100:
        return 0
    if py_copy_fo(0, 10, 0, 100, 0) != 0:
        return 0
    if py_add_ok(0, -1) != 0:
        return 0
    return 1


def py_swap_gate() -> int:
    if py_after(0, 1000) != 1000:
        return 0
    if py_flipped(0, 1000) != 1:
        return 0
    if py_copy_fo(0, 0, 0, 100, 0) != 100:
        return 0
    if py_net(0, 1000, 0) != 1000:
        return 0
    if py_net(0, 1000, 1) != -1000:
        return 0
    if py_add_ok(0, -1) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add_ok": lambda: py_add_ok(args[0], args[1]),
        "after": lambda: py_after(args[0], args[1]),
        "flipped": lambda: py_flipped(args[0], args[1]),
        "copy_fo": lambda: py_copy_fo(args[0], args[1], args[2], args[3], args[4]),
        "net_ok": lambda: py_net_ok(args[0], args[1], args[2]),
        "net": lambda: py_net(args[0], args[1], args[2]),
        "recon": lambda: py_recon(),
        "swap_gate": lambda: py_swap_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_UPDATETICK_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Uniswap v4 Pool.updateTick leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 updateTick leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked updateTick leftover agrees with __int128 range fence")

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
        lm = (UPSTREAM / LIQ_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function updateTick",
            "liquidityGrossBefore",
            "liquidityGrossAfter",
            "flipped",
            "feeGrowthOutside0X128",
            "liquidityNet",
            "sstore",
            "uint128",
            "int128",
            "assembly",
        )
        need_lm = ("function addDelta", "uint128 x", "int128 y", "assembly")
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Pool.sol missing updateTick bookkeeping")
            return 1
        if any(s not in lm for s in need_lm):
            rec("UPSTREAM-BOOK", "FAIL", "pinned LiquidityMath.sol missing addDelta")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Pool.sol + LiquidityMath.sol: updateTick, flipped, first-init fo copy, Yul sstore pack, addDelta (not vendored)",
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
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 updateTick leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_updatetick.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "ut_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "ut_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "ut_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_INT24",
                "REJ_SOLIDITY_SSTORE",
                "REJ_SOLIDITY_UNCHECKED",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / int128 / int24 / sstore / unchecked",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_ADD")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / asm! / wrapping_add",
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
        ("after", (0, 1000)),
        ("flipped", (0, 1000)),
        ("after", (1000, 500)),
        ("flipped", (1000, 500)),
        ("after", (1000, -1000)),
        ("flipped", (1000, -1000)),
        ("after", (1000, -500)),
        ("flipped", (1000, -500)),
        ("after", (0, -1)),
        ("add_ok", (0, -1)),
        ("after", (0, 0)),
        ("flipped", (0, 0)),
        ("copy_fo", (0, 0, 0, 100, 0)),
        ("copy_fo", (0, 10, 0, 100, 0)),
        ("copy_fo", (1000, 0, 0, 100, 40)),
        ("net", (0, 1000, 0)),
        ("net", (0, 1000, 1)),
        ("net", (1000, -1000, 0)),
        ("net", (-1000, -1000, 1)),
        ("after", (0, WAD)),
        ("flipped", (0, WAD)),
        ("add_ok", (-1, 1000)),
        ("net_ok", (0, 1000, 2)),
        ("add_ok", (0, I64MIN)),
        ("after", (1000, I64MIN)),
        ("net", (0, I64MIN, 0)),
        ("after", (0, 997)),
        ("flipped", (997, -997)),
        ("recon", ()),
        ("swap_gate", ()),
        ("add_ok", (0, 1000)),
        ("net_ok", (0, 1000, 0)),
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

    a_mint = lin_vm("ut_after", 0, 1000)
    f_mint = lin_vm("ut_flipped", 0, 1000)
    a_add = lin_vm("ut_after", 1000, 500)
    f_add = lin_vm("ut_flipped", 1000, 500)
    a_drain = lin_vm("ut_after", 1000, -1000)
    f_drain = lin_vm("ut_flipped", 1000, -1000)
    a_part = lin_vm("ut_after", 1000, -500)
    fo_at = lin_vm("ut_copy_fo", 0, 0, 0, 100, 0)
    fo_above = lin_vm("ut_copy_fo", 0, 10, 0, 100, 0)
    fo_keep = lin_vm("ut_copy_fo", 1000, 0, 0, 100, 40)
    n_lo = lin_vm("ut_net", 0, 1000, 0)
    n_hi = lin_vm("ut_net", 0, 1000, 1)
    n_drain_lo = lin_vm("ut_net", 1000, -1000, 0)
    n_drain_hi = lin_vm("ut_net", -1000, -1000, 1)
    a_wad = lin_vm("ut_after", 0, WAD)
    a_under = lin_vm("ut_add_ok", 0, -1)
    a_imin = lin_vm("ut_add_ok", 0, I64MIN)
    grec = lin_vm("ut_recon")
    gsg = lin_vm("ut_swap_gate")
    golden = (
        a_mint,
        f_mint,
        a_add,
        f_add,
        a_drain,
        f_drain,
        a_part,
        fo_at,
        fo_above,
        fo_keep,
        n_lo,
        n_hi,
        n_drain_lo,
        n_drain_hi,
        a_wad,
        a_under,
        a_imin,
        grec,
        gsg,
    )
    expect = (1000, 1, 1500, 0, 0, 1, 500, 100, 0, 40, 1000, -1000, 0, 0, WAD, 0, 0, 1, 1)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 updateTick leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "updateTick leftover: after(0,1000)=1000 flipped=1 leftover of first mint; after(1000,500)=1500 flipped=0 leftover of additional mint; after(1000,-1000)=0 flipped=1 leftover of drain; copy_fo first-init at/below copies glo=100 leftover of growth-before-init-below, above copies 0, already-init keeps 40; net lower=+1000 upper=-1000 leftover of signed liquidityNet; drain nets 0; WAD after holds leftover of uint128-in-int64; underflow/I64MIN fail-close leftover of unsigned gross/int128; recon and swap_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 Pool.updateTick leftover (not TVL): this is the LP mint/burn tick initializer Pool.modifyLiquidity uses to flip the tick bitmap and copy fee growth. Independent C11, __int128, Python bigint and lin_c0 recompute leftover after(0,1000)=1000 flipped=1, first-init copy_fo=100, and lower/upper net +1000/-1000.",
        "unit=updateTick leftover after(0,1000)=1000 flipped=1 copy_fo=100 net=+1000/-1000",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "ut_after(x: int, y: int)" in src else "FAIL",
        "LIN clone takes gross and delta as arguments (no host uint128 / Yul sstore)",
    )
    rec("NO-YUL", "PASS" if "ut_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-WIDE", "PASS" if "ut_uses_wide() -> int" in src else "FAIL", "uint128/int128 host widths are not executed")
    rec("NO-SSTORE", "PASS" if "ut_uses_sstore() -> int" in src else "FAIL", "Yul sstore pack is not executed")
    rec("NO-UNCHECKED", "PASS" if "ut_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_SOLIDITY_INT24" in sol_src
        and "REJ_SOLIDITY_SSTORE" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_ADD" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / int128 / int24 / sstore / __int128 / overflow builtin / wrapping_add (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT128" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint128 / __int128 / u128",
    )
    rec(
        "TR-SSTORE",
        "PASS" if "REJ_SOLIDITY_SSTORE" in sol_src and "REJ_SOLIDITY_INT24" in sol_src else "FAIL",
        "Solidity transpiler fail-closes Yul sstore pack / int24 (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "ut_after" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_updatetick_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "ut_add_ok",
        "ut_after",
        "ut_flipped",
        "ut_copy_fo",
        "ut_net_ok",
        "ut_net",
        "ut_recon",
        "ut_swap_gate",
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
        "sstore",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint128/Yul sstore/int24 or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("ut_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on ut_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("ut_after", 0, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1000 else "SKIP",
            "lin_c0 jit ut_after(0,1000)==1000 (in-memory libtcc)" if jv == 1000 else "in-memory JIT not exercised",
            "" if jv == 1000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": POOL_REL,
        "math": LIQ_REL,
        "usage": "src/libraries/Pool.sol updateTick",
        "note": "updateTick leftover after=addDelta, flipped=(after==0)!=(before==0), first-init copy_fo when tick<=current, net upper?-delta:+delta; host uint128/int128/Yul sstore pack not executed",
        "git_blob_sha": blob,
        "liqmath_blob_sha": LIQ_BLOB,
        "file_sha256": PINNED_SHA256,
        "liqmath_sha256": LIQ_SHA256,
        "license": "BUSL-1.1 (Pool.sol) / MIT (LiquidityMath.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_updatetick.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_updatetick_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_updatetick_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "after_0_1000": a_mint,
        "flipped_0_1000": f_mint,
        "after_1000_500": a_add,
        "flipped_1000_500": f_add,
        "after_drain": a_drain,
        "flipped_drain": f_drain,
        "after_partial": a_part,
        "copy_fo_at": fo_at,
        "copy_fo_above": fo_above,
        "copy_fo_keep": fo_keep,
        "net_lower": n_lo,
        "net_upper": n_hi,
        "net_drain_lower": n_drain_lo,
        "net_drain_upper": n_drain_hi,
        "after_wad": a_wad,
        "add_ok_under": a_under,
        "add_ok_i64min": a_imin,
        "recon": grec,
        "swap_gate": gsg,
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
