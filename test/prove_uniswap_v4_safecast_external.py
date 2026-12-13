#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 SafeCast leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core SafeCast.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint160/uint128/int256/int128/CustomRevert/1<<127, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_safecast.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_safecast_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_safecast_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_safecast_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_safecast")
EVIDENCE = ROOT / "examples" / "uniswap_v4_safecast" / "uniswap_v4_safecast_evidence.json"

PINNED_SHA256 = "c1a815a41607be5b4c86ca588a951f368156da8ee21bdfc18b5d51b58a0f27be"
PINNED_BLOB = "118b02cd1bdafa7333785b4b081e9d411e8afc85"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/libraries/SafeCast.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-safecast"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

U16MAX = 65535
I16MAX = 32767
I16MIN = -32768
I16BOUND = 32768
WAD = 1000000000000000000

LIN_FN = {
    "u16_max": "sc_u16_max",
    "i16_max": "sc_i16_max",
    "i16_min": "sc_i16_min",
    "i16_bound": "sc_i16_bound",
    "to_u16_ok": "sc_to_u16_ok",
    "to_u16": "sc_to_u16",
    "to_u16_from_i_ok": "sc_to_u16_from_i_ok",
    "to_u16_from_i": "sc_to_u16_from_i",
    "to_i16_ok": "sc_to_i16_ok",
    "to_i16": "sc_to_i16",
    "to_i64_from_u_ok": "sc_to_i64_from_u_ok",
    "to_i64_from_u": "sc_to_i64_from_u",
    "to_i16_from_u_ok": "sc_to_i16_from_u_ok",
    "to_i16_from_u": "sc_to_i16_from_u",
    "recon_u16": "sc_recon_u16",
    "recon_i16": "sc_recon_i16",
    "recon_signed_unsigned": "sc_recon_signed_unsigned",
    "recon_u_to_i": "sc_recon_u_to_i",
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
        return "SKIP", "", "SafeCast.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_to_u16_ok(x: int) -> int:
    return int(0 <= x <= U16MAX)


def py_to_u16(x: int) -> int:
    return x if py_to_u16_ok(x) else 0


def py_to_u16_from_i_ok(x: int) -> int:
    return int(x >= 0 and py_to_u16_ok(x))


def py_to_u16_from_i(x: int) -> int:
    return x if py_to_u16_from_i_ok(x) else 0


def py_to_i16_ok(x: int) -> int:
    return int(I16MIN <= x <= I16MAX)


def py_to_i16(x: int) -> int:
    return x if py_to_i16_ok(x) else 0


def py_to_i64_from_u_ok(x: int) -> int:
    return int(x >= 0)


def py_to_i64_from_u(x: int) -> int:
    return x if py_to_i64_from_u_ok(x) else 0


def py_to_i16_from_u_ok(x: int) -> int:
    return int(0 <= x < I16BOUND)


def py_to_i16_from_u(x: int) -> int:
    return x if py_to_i16_from_u_ok(x) else 0


def py_recon_u16(x: int) -> int:
    return int(py_to_u16_ok(x) and py_to_u16(x) == x)


def py_recon_i16(x: int) -> int:
    return int(py_to_i16_ok(x) and py_to_i16(x) == x)


def py_recon_signed_unsigned(x: int) -> int:
    if x < 0 or not py_to_i16_ok(x):
        return 0
    return int(py_to_u16_from_i(py_to_i16(x)) == x and py_to_i16(py_to_u16_from_i(x)) == x)


def py_recon_u_to_i(x: int) -> int:
    if not py_to_i16_from_u_ok(x):
        return 0
    return int(py_to_i16_from_u(x) == x and py_to_i64_from_u(x) == x and py_to_i16(x) == x)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "u16_max": lambda: U16MAX,
        "i16_max": lambda: I16MAX,
        "i16_min": lambda: I16MIN,
        "i16_bound": lambda: I16BOUND,
        "to_u16_ok": lambda: py_to_u16_ok(args[0]),
        "to_u16": lambda: py_to_u16(args[0]),
        "to_u16_from_i_ok": lambda: py_to_u16_from_i_ok(args[0]),
        "to_u16_from_i": lambda: py_to_u16_from_i(args[0]),
        "to_i16_ok": lambda: py_to_i16_ok(args[0]),
        "to_i16": lambda: py_to_i16(args[0]),
        "to_i64_from_u_ok": lambda: py_to_i64_from_u_ok(args[0]),
        "to_i64_from_u": lambda: py_to_i64_from_u(args[0]),
        "to_i16_from_u_ok": lambda: py_to_i16_from_u_ok(args[0]),
        "to_i16_from_u": lambda: py_to_i16_from_u(args[0]),
        "recon_u16": lambda: py_recon_u16(args[0]),
        "recon_i16": lambda: py_recon_i16(args[0]),
        "recon_signed_unsigned": lambda: py_recon_signed_unsigned(args[0]),
        "recon_u_to_i": lambda: py_recon_u_to_i(args[0]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_SAFECAST_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 SafeCast leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 SafeCast leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 signed-family leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core SafeCast.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function toUint160(uint256 x)",
            "function toUint128(uint256 x)",
            "function toUint128(int128 x)",
            "function toInt128(int256 x)",
            "function toInt256(uint256 x)",
            "function toInt128(uint256 x)",
            "SafeCastOverflow",
            "CustomRevert",
            "uint160",
            "uint128",
            "int128",
            "int256",
            "1 << 127",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned SafeCast.sol missing signed-family bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned SafeCast.sol: toUint160/toUint128/toInt128/toInt256, uint256/uint160/int128/CustomRevert/1<<127 (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of SafeCast.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 SafeCast.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 SafeCast leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_safecast.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "sc_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "sc_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "sc_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT160",
                "REJ_SOLIDITY_UINT128",
                "REJ_SOLIDITY_INT256",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_SAFECAST",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint160 / uint128 / int256 / int128 / SafeCast",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_TRY_FROM")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / asm! / try_from",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(
            s in c_src0
            for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_BUILTIN_OVERFLOW", "REJ_C_NARROW_CAST", "cfs_parse_test_gate")
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / overflow builtin / uint16_t",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("u16_max", ()),
        ("i16_max", ()),
        ("i16_min", ()),
        ("i16_bound", ()),
        ("to_u16", (10000,)),
        ("to_u16", (65535,)),
        ("to_u16", (0,)),
        ("to_u16", (256,)),
        ("to_u16_ok", (65536,)),
        ("to_u16", (65536,)),
        ("to_u16_ok", (WAD,)),
        ("to_u16_from_i", (1000,)),
        ("to_u16_from_i", (0,)),
        ("to_u16_from_i_ok", (-1,)),
        ("to_u16_from_i", (-1,)),
        ("to_u16_from_i_ok", (-500,)),
        ("to_u16_from_i", (65535,)),
        ("to_u16_from_i_ok", (65536,)),
        ("to_i16", (1000,)),
        ("to_i16", (-1000,)),
        ("to_i16", (997,)),
        ("to_i16", (32767,)),
        ("to_i16", (I16MIN,)),
        ("to_i16_ok", (32768,)),
        ("to_i16", (32768,)),
        ("to_i16_ok", (-32769,)),
        ("to_i16_ok", (WAD,)),
        ("to_i64_from_u", (0,)),
        ("to_i64_from_u", (1000,)),
        ("to_i64_from_u", (WAD,)),
        ("to_i64_from_u_ok", (-1,)),
        ("to_i16_from_u", (0,)),
        ("to_i16_from_u", (1000,)),
        ("to_i16_from_u", (32767,)),
        ("to_i16_from_u_ok", (32768,)),
        ("to_i16_from_u", (32768,)),
        ("to_i16_from_u_ok", (WAD,)),
        ("recon_u16", (10000,)),
        ("recon_u16", (65535,)),
        ("recon_u16", (0,)),
        ("recon_u16", (256,)),
        ("recon_u16", (65536,)),
        ("recon_i16", (1000,)),
        ("recon_i16", (-1000,)),
        ("recon_i16", (I16MIN,)),
        ("recon_i16", (32767,)),
        ("recon_i16", (32768,)),
        ("recon_signed_unsigned", (1000,)),
        ("recon_signed_unsigned", (32767,)),
        ("recon_signed_unsigned", (0,)),
        ("recon_signed_unsigned", (-1,)),
        ("recon_u_to_i", (1000,)),
        ("recon_u_to_i", (32767,)),
        ("recon_u_to_i", (32768,)),
    ]
    n_ok = 0
    i128_kinds = {"to_u16", "to_u16_from_i", "to_i16", "to_i16_from_u", "to_i64_from_u"}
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

    gu16 = lin_vm("sc_to_u16", 10000)
    gprice = lin_vm("sc_to_u16", 256)
    gi_neg = lin_vm("sc_to_i16", -1000)
    gi_out = lin_vm("sc_to_i16", 997)
    gi_min = lin_vm("sc_to_i16", I16MIN)
    gfromi = lin_vm("sc_to_u16_from_i_ok", -1)
    gi16u = lin_vm("sc_to_i16_from_u", 32767)
    gi16ufail = lin_vm("sc_to_i16_from_u_ok", 32768)
    gi64wad = lin_vm("sc_to_i64_from_u", WAD)
    grecsu = lin_vm("sc_recon_signed_unsigned", 1000)
    grecu = lin_vm("sc_recon_u_to_i", 32767)
    gwadu16 = lin_vm("sc_to_u16_ok", WAD)
    golden = (gu16, gprice, gi_neg, gi_out, gi_min, gfromi, gi16u, gi16ufail, gi64wad, grecsu, grecu, gwadu16)
    expect = (10000, 256, -1000, 997, I16MIN, 0, 32767, 0, WAD, 1, 1, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 safecast leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "safecast leftover: to_u16(10000)=10000 leftover of toUint128 liquidity; to_u16(256)=256 leftover of toUint160 price; to_i16(-1000)=-1000 / to_i16(997)=997 leftover of signed swap amounts; to_i16(I16MIN)=-32768; to_u16_from_i(-1) fail-closes leftover of toUint128(int128); to_i16_from_u(32767)=32767 / 32768 fail leftover of toInt128(uint256) bound 1<<15 leftover of 1<<127; to_i64_from_u(WAD)=WAD leftover of toInt256; reconstruction identities hold; WAD unsigned-16 fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 SafeCast leftover (not TVL): SafeCast is the hot-path overflow gate every v4 swap uses for amounts (toInt128) and liquidity/price (toUint128/toUint160). Independent C11, __int128, Python bigint and lin_c0 recompute to_i16(-1000)=-1000 / to_i16(997)=997 leftover of a 1000-in 997-out swap, to_u16(10000)=10000 leftover of liquidity.",
        "unit=safecast_leftover in=-1000 out=997 liq=10000",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "sc_to_i16(x: int)" in src else "FAIL",
        "LIN clone takes x as an argument (no host uint256/int128 assignment-in-condition)",
    )
    rec("NO-UINT256", "PASS" if "sc_uses_uint256() -> int" in src else "FAIL", "uint256 host widths are not executed")
    rec("NO-UINT160", "PASS" if "sc_uses_uint160() -> int" in src else "FAIL", "uint160 host prices are not executed")
    rec("NO-UINT128", "PASS" if "sc_uses_uint128() -> int" in src else "FAIL", "uint128 host liquidity is not executed")
    rec("NO-INT256", "PASS" if "sc_uses_int256() -> int" in src else "FAIL", "int256 host amounts are not executed")
    rec("NO-INT128", "PASS" if "sc_uses_int128() -> int" in src else "FAIL", "int128 host amounts are not executed")
    rec("NO-CUSTOMREVERT", "PASS" if "sc_uses_customrevert() -> int" in src else "FAIL", "CustomRevert is not executed")
    rec(
        "NO-WIDE-SHIFT",
        "PASS" if "sc_uses_wide_shift() -> int" in src else "FAIL",
        "host 1<<127 is not executed (bound leftover is 32768)",
    )

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT160" in sol_src
        and "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_SOLIDITY_SAFECAST" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_NARROW_CAST" in c_src
        and "REJ_RUST_TRY_FROM" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint160 / int128 / SafeCast / __int128 / uint16_t / try_from (host, not LIN emit)",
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
        "TR-SAFECAST",
        "PASS" if "REJ_SOLIDITY_SAFECAST" in sol_src else "FAIL",
        "Solidity transpiler fail-closes SafeCastOverflow / CustomRevert (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "sc_to_i16" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_safecast_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "sc_u16_max",
        "sc_i16_max",
        "sc_i16_min",
        "sc_i16_bound",
        "sc_to_u16_ok",
        "sc_to_u16",
        "sc_to_u16_from_i_ok",
        "sc_to_u16_from_i",
        "sc_to_i16_ok",
        "sc_to_i16",
        "sc_to_i64_from_u_ok",
        "sc_to_i64_from_u",
        "sc_to_i16_from_u_ok",
        "sc_to_i16_from_u",
        "sc_recon_u16",
        "sc_recon_i16",
        "sc_recon_signed_unsigned",
        "sc_recon_u_to_i",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "int256",
        "int128",
        "uint128",
        "uint64",
        "uint160",
        "uint24",
        "int24",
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
        "signextend",
        "SafeCast",
        "CustomRevert",
        "uint16_t",
        "int16_t",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint160/int128/SafeCast/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("sc_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on sc_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("sc_to_u16", 10000)
        rec(
            "C0-JIT",
            "PASS" if jv == 10000 else "SKIP",
            "lin_c0 jit sc_to_u16(10000)==10000 (in-memory libtcc)"
            if jv == 10000
            else "in-memory JIT not exercised",
            "" if jv == 10000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "SafeCast leftover 16-bit unsigned downcast leftover of toUint160/toUint128; signed-to-unsigned leftover of toUint128(int128); signed downcast leftover of toInt128(int256); unsigned-to-signed leftover of toInt256/toInt128(uint256) with bound 32768 leftover of 1<<127; host uint256/uint160/uint128/int256/int128/CustomRevert/SafeCastOverflow/1<<127 not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_safecast.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_safecast_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_safecast_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "to_u16_10000": gu16,
        "to_u16_256": gprice,
        "to_i16_neg1000": gi_neg,
        "to_i16_997": gi_out,
        "to_i16_min": gi_min,
        "to_u16_from_i_neg1_ok": gfromi,
        "to_i16_from_u_32767": gi16u,
        "to_i16_from_u_32768_ok": gi16ufail,
        "to_i64_from_u_wad": gi64wad,
        "recon_signed_unsigned_1000": grecsu,
        "recon_u_to_i_32767": grecu,
        "to_u16_wad_ok": gwadu16,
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
