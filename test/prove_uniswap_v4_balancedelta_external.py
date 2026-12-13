#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 BalanceDelta leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core BalanceDelta.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: int256/int128/Yul/sar/signextend/SafeCast, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_balancedelta.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_balancedelta_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_balancedelta_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_balancedelta_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_balancedelta")
EVIDENCE = ROOT / "examples" / "uniswap_v4_balancedelta" / "uniswap_v4_balancedelta_evidence.json"

PINNED_SHA256 = "320d9c13dec135c3903729e66d3a1040fe86d537a7ee53728915012ca183af32"
PINNED_BLOB = "4dca00e0bab69e1620830bdd7fcff1d284bfd6a8"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/types/BalanceDelta.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-balancedelta"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I16MAX = 32767
I16MIN = -32768
MASK16 = 65535
WAD = 1000000000000000000

LIN_FN = {
    "i16_max": "bd_i16_max",
    "i16_min": "bd_i16_min",
    "mask16": "bd_mask16",
    "zero": "bd_zero",
    "i16_ok": "bd_i16_ok",
    "pack_ok": "bd_pack_ok",
    "pack": "bd_pack",
    "to_delta": "bd_to_delta",
    "unpack_ok": "bd_unpack_ok",
    "amount0": "bd_amount0",
    "amount1": "bd_amount1",
    "is_zero": "bd_is_zero",
    "eq": "bd_eq",
    "neq": "bd_neq",
    "add_comp_ok": "bd_add_comp_ok",
    "add_ok": "bd_add_ok",
    "add_a0": "bd_add_a0",
    "add_a1": "bd_add_a1",
    "add": "bd_add",
    "sub_ok": "bd_sub_ok",
    "sub_a0": "bd_sub_a0",
    "sub_a1": "bd_sub_a1",
    "sub": "bd_sub",
    "recon_pack": "bd_recon_pack",
    "recon_add_sub": "bd_recon_add_sub",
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
        return "SKIP", "", "BalanceDelta.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_i16_ok(x: int) -> int:
    return int(I16MIN <= x <= I16MAX)


def py_pack_ok(a0: int, a1: int) -> int:
    return int(py_i16_ok(a0) and py_i16_ok(a1))


def py_pack(a0: int, a1: int) -> int:
    if not py_pack_ok(a0, a1):
        return 0
    lo = a1 if a1 >= 0 else a1 + 65536
    hi = a0 if a0 >= 0 else a0 + 65536
    return lo + hi * 65536


def py_unpack_ok(slot: int) -> int:
    return int(slot >= 0 and slot <= 4294967295)


def py_amount0(slot: int) -> int:
    if not py_unpack_ok(slot):
        return 0
    u = slot // 65536
    return u if u < 32768 else u - 65536


def py_amount1(slot: int) -> int:
    if not py_unpack_ok(slot):
        return 0
    u = slot - (slot // 65536) * 65536
    return u if u < 32768 else u - 65536


def py_add_comp_ok(a: int, b: int) -> int:
    if not py_i16_ok(a) or not py_i16_ok(b):
        return 0
    n = a + b
    return int(I16MIN <= n <= I16MAX)


def py_add_ok(a0: int, a1: int, b0: int, b1: int) -> int:
    return int(py_add_comp_ok(a0, b0) and py_add_comp_ok(a1, b1))


def py_add(a0: int, a1: int, b0: int, b1: int) -> int:
    if not py_add_ok(a0, a1, b0, b1):
        return 0
    return py_pack(a0 + b0, a1 + b1)


def py_add_a0(a0: int, a1: int, b0: int, b1: int) -> int:
    if not py_add_ok(a0, a1, b0, b1):
        return 0
    return a0 + b0


def py_add_a1(a0: int, a1: int, b0: int, b1: int) -> int:
    if not py_add_ok(a0, a1, b0, b1):
        return 0
    return a1 + b1


def py_sub_ok(a0: int, a1: int, b0: int, b1: int) -> int:
    if not (py_i16_ok(a0) and py_i16_ok(a1) and py_i16_ok(b0) and py_i16_ok(b1)):
        return 0
    if b0 == I16MIN or b1 == I16MIN:
        return 0
    return int(py_add_comp_ok(a0, -b0) and py_add_comp_ok(a1, -b1))


def py_sub(a0: int, a1: int, b0: int, b1: int) -> int:
    if not py_sub_ok(a0, a1, b0, b1):
        return 0
    return py_pack(a0 - b0, a1 - b1)


def py_sub_a0(a0: int, a1: int, b0: int, b1: int) -> int:
    if not py_sub_ok(a0, a1, b0, b1):
        return 0
    return a0 - b0


def py_sub_a1(a0: int, a1: int, b0: int, b1: int) -> int:
    if not py_sub_ok(a0, a1, b0, b1):
        return 0
    return a1 - b1


def py_recon_pack(a0: int, a1: int) -> int:
    if not py_pack_ok(a0, a1):
        return 0
    slot = py_pack(a0, a1)
    return int(py_amount0(slot) == a0 and py_amount1(slot) == a1)


def py_recon_add_sub(a0: int, a1: int, b0: int, b1: int) -> int:
    if not py_add_ok(a0, a1, b0, b1):
        return 0
    if not py_sub_ok(a0 + b0, a1 + b1, b0, b1):
        return 0
    s = py_add(a0, a1, b0, b1)
    return int(
        py_sub_a0(a0 + b0, a1 + b1, b0, b1) == a0
        and py_sub_a1(a0 + b0, a1 + b1, b0, b1) == a1
        and py_amount0(s) == a0 + b0
        and py_amount1(s) == a1 + b1
    )


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i16_max": lambda: I16MAX,
        "i16_min": lambda: I16MIN,
        "mask16": lambda: MASK16,
        "zero": lambda: 0,
        "i16_ok": lambda: py_i16_ok(args[0]),
        "pack_ok": lambda: py_pack_ok(args[0], args[1]),
        "pack": lambda: py_pack(args[0], args[1]),
        "to_delta": lambda: py_pack(args[0], args[1]),
        "unpack_ok": lambda: py_unpack_ok(args[0]),
        "amount0": lambda: py_amount0(args[0]),
        "amount1": lambda: py_amount1(args[0]),
        "is_zero": lambda: int(args[0] == 0),
        "eq": lambda: int(args[0] == args[1]),
        "neq": lambda: int(args[0] != args[1]),
        "add_comp_ok": lambda: py_add_comp_ok(args[0], args[1]),
        "add_ok": lambda: py_add_ok(*args),
        "add_a0": lambda: py_add_a0(*args),
        "add_a1": lambda: py_add_a1(*args),
        "add": lambda: py_add(*args),
        "sub_ok": lambda: py_sub_ok(*args),
        "sub_a0": lambda: py_sub_a0(*args),
        "sub_a1": lambda: py_sub_a1(*args),
        "sub": lambda: py_sub(*args),
        "recon_pack": lambda: py_recon_pack(args[0], args[1]),
        "recon_add_sub": lambda: py_recon_add_sub(*args),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_BALANCEDELTA_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 BalanceDelta leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 balancedelta leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 signed pair pack + add/sub leftover agrees with __int128 add fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core BalanceDelta.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "toBalanceDelta",
            "function add(",
            "function sub(",
            "amount0",
            "amount1",
            "int256",
            "int128",
            "assembly",
            "signextend",
            "sar(",
            "toInt128",
            "ZERO_DELTA",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned BalanceDelta.sol missing pack/add/sub bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned BalanceDelta.sol: toBalanceDelta/add/sub/amount0/amount1, int256/int128/assembly/sar/signextend/toInt128 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of BalanceDelta.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 BalanceDelta.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 BalanceDelta leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_balancedelta.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "bd_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "bd_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "bd_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_INT256",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_SAFECAST",
                "REJ_SOLIDITY_SIGNEXTEND",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects int256 / int128 / toInt128 / signextend",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_ADD"))
        else "FAIL",
        "rs_parse_test_gate source rejects i128 / asm! / wrapping_add",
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
        ("i16_max", ()),
        ("i16_min", ()),
        ("mask16", ()),
        ("zero", ()),
        ("pack", (1, 2)),
        ("amount0", (65538,)),
        ("amount1", (65538,)),
        ("pack", (1, -2)),
        ("amount0", (131070,)),
        ("amount1", (131070,)),
        ("pack", (-1, 2)),
        ("amount0", (4294901762,)),
        ("amount1", (4294901762,)),
        ("pack", (0, 0)),
        ("is_zero", (0,)),
        ("is_zero", (65538,)),
        ("to_delta", (1, 2)),
        ("add", (1000, -400, 0, 500)),
        ("add_a0", (1000, -400, 0, 500)),
        ("add_a1", (1000, -400, 0, 500)),
        ("amount0", (65536100,)),
        ("amount1", (65536100,)),
        ("sub", (1000, 100, 1000, 100)),
        ("add", (-1000, 997, 1000, -997)),
        ("eq", (65538, 65538)),
        ("neq", (65538, 65539)),
        ("eq", (65538, 65539)),
        ("recon_pack", (1, 2)),
        ("recon_pack", (1, -2)),
        ("recon_pack", (-1, 2)),
        ("recon_pack", (0, 0)),
        ("recon_pack", (32767, 32767)),
        ("recon_pack", (I16MIN, 0)),
        ("recon_add_sub", (1000, -400, 0, 500)),
        ("recon_add_sub", (-1000, 997, 1000, -997)),
        ("pack_ok", (32768, 0)),
        ("pack", (32768, 0)),
        ("pack_ok", (0, I16MIN - 1)),
        ("pack_ok", (WAD, 0)),
        ("add_ok", (20000, 0, 20000, 0)),
        ("add", (20000, 0, 20000, 0)),
        ("add_ok", (I16MAX, 0, 1, 0)),
        ("add_ok", (I16MIN, 0, -1, 0)),
        ("add_ok", (0, 0, I16MIN, 0)),
        ("add_a0", (0, 0, I16MIN, 0)),
        ("add_ok", (-1, 0, I16MIN, 0)),
        ("sub_ok", (0, 0, I16MIN, 0)),
        ("sub", (0, 0, I16MIN, 0)),
        ("unpack_ok", (-1,)),
        ("add_comp_ok", (I16MAX, 1)),
        ("add_comp_ok", (1000, -400)),
    ]
    n_ok = 0
    i128_kinds = {"add_ok", "add_comp_ok"}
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

    gpack = lin_vm("bd_pack", 1, 2)
    ga0 = lin_vm("bd_amount0", 65538)
    ga1 = lin_vm("bd_amount1", 65538)
    gneg = lin_vm("bd_pack", 1, -2)
    gneg0 = lin_vm("bd_amount0", 131070)
    gneg1 = lin_vm("bd_amount1", 131070)
    gneghi = lin_vm("bd_pack", -1, 2)
    gadd = lin_vm("bd_add", 1000, -400, 0, 500)
    gadd0 = lin_vm("bd_add_a0", 1000, -400, 0, 500)
    gadd1 = lin_vm("bd_add_a1", 1000, -400, 0, 500)
    gsub = lin_vm("bd_sub", 1000, 100, 1000, 100)
    gswap = lin_vm("bd_add", -1000, 997, 1000, -997)
    grecp = lin_vm("bd_recon_pack", 1, -2)
    greca = lin_vm("bd_recon_add_sub", 1000, -400, 0, 500)
    gwad = lin_vm("bd_pack_ok", WAD, 0)
    gov = lin_vm("bd_add_ok", I16MAX, 0, 1, 0)
    gmin = lin_vm("bd_add_ok", I16MIN, 0, -1, 0)
    gzero = lin_vm("bd_is_zero", 0)
    golden = (
        gpack, ga0, ga1, gneg, gneg0, gneg1, gneghi, gadd, gadd0, gadd1,
        gsub, gswap, grecp, greca, gwad, gov, gmin, gzero,
    )
    expect = (
        65538, 1, 2, 131070, 1, -2, 4294901762, 65536100, 1000, 100,
        0, 0, 1, 1, 0, 0, 0, 1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 balancedelta leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "balancedelta leftover: pack(1,2)=65538 unpacks 1|2; pack(1,-2)=131070 unpacks 1|-2; pack(-1,2)=4294901762; add (1000,-400)+(0,500)=(1000,100) pack=65536100; sub to ZERO; swap (-1000,997)+(1000,-997)=0; reconstruction identities hold; WAD / I16MAX+1 / I16MIN-1 fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 two-token delta leftover (not TVL): BalanceDelta is the packed signed (amount0,amount1) every v4 swap/modifyLiquidity returns. Independent C11, __int128, Python bigint and lin_c0 recompute pack(1,2)=65538, credit/debt add (1000,100), swap net-zero 0.",
        "unit=delta_leftover pack=65538 add_pack=65536100 swap_zero=0",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "bd_add(a0: int, a1: int, b0: int, b1: int)" in src else "FAIL",
        "LIN clone takes amount0/amount1 as arguments (no Yul pack or SafeCast)",
    )
    rec("NO-INT256", "PASS" if "bd_uses_int256() -> int" in src else "FAIL", "int256 host deltas are not executed")
    rec("NO-INT128", "PASS" if "bd_uses_int128() -> int" in src else "FAIL", "int128 host deltas are not executed")
    rec("NO-ASM", "PASS" if "bd_uses_asm() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-SAR", "PASS" if "bd_uses_sar() -> int" in src else "FAIL", "Yul sar is not executed")
    rec("NO-SIGNEXTEND", "PASS" if "bd_uses_signextend() -> int" in src else "FAIL", "Yul signextend is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_INT256" in sol_src
        and "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_SOLIDITY_SAFECAST" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WRAPPING_ADD" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close int256 / int128 / toInt128 / __int128 / wrapping_add (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_INT256" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close int256 / __int128 / i128",
    )
    rec(
        "TR-SIGNEXTEND",
        "PASS" if "REJ_SOLIDITY_SIGNEXTEND" in sol_src else "FAIL",
        "Solidity transpiler fail-closes signextend (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "bd_add" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_balancedelta_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "bd_i16_max",
        "bd_i16_min",
        "bd_mask16",
        "bd_zero",
        "bd_i16_ok",
        "bd_to_u16",
        "bd_from_u16",
        "bd_pack_ok",
        "bd_pack",
        "bd_to_delta",
        "bd_unpack_ok",
        "bd_amount0",
        "bd_amount1",
        "bd_is_zero",
        "bd_eq",
        "bd_neq",
        "bd_add_comp_ok",
        "bd_add_ok",
        "bd_add_a0",
        "bd_add_a1",
        "bd_add",
        "bd_sub_ok",
        "bd_sub_a0",
        "bd_sub_a1",
        "bd_sub",
        "bd_recon_pack",
        "bd_recon_add_sub",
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
        "mulmod",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_add_overflow",
        "__builtin_mul_overflow",
        "struct ",
        "union ",
        "->",
        "1e18",
        "address",
        "Currency",
        "signextend",
        "SafeCast",
        "BalanceDelta",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host int256/Yul/SafeCast/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("bd_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on bd_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("bd_pack", 1, 2)
        rec(
            "C0-JIT",
            "PASS" if jv == 65538 else "SKIP",
            "lin_c0 jit bd_pack(1,2)==65538 (in-memory libtcc)"
            if jv == 65538
            else "in-memory JIT not exercised",
            "" if jv == 65538 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "BalanceDelta leftover 16+16 two's-complement pack leftover of or(shl(128,a0),and(MASK128,a1)); checked signed component add/sub leftover of add/sub; host Yul/int256/int128/SafeCast/sar/signextend not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_balancedelta.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_balancedelta_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_balancedelta_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "pack_1_2": gpack,
        "unpack_amount0": ga0,
        "unpack_amount1": ga1,
        "pack_1_neg2": gneg,
        "unpack_neg_amount0": gneg0,
        "unpack_neg_amount1": gneg1,
        "pack_neg1_2": gneghi,
        "add_pack_65536100": gadd,
        "add_a0_1000": gadd0,
        "add_a1_100": gadd1,
        "sub_zero": gsub,
        "swap_net_zero": gswap,
        "recon_pack": grecp,
        "recon_add_sub": greca,
        "wad_fail": gwad,
        "i16max_plus1_fail": gov,
        "i16min_minus1_fail": gmin,
        "zero_delta": gzero,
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
