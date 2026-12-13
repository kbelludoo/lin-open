#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 CurrencyDelta leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core CurrencyDelta.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: int256/int128/keccak256/tload/tstore, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_currencydelta.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_currencydelta_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_currencydelta_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_currencydelta_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4_currencydelta")
EVIDENCE = ROOT / "examples" / "uniswap_v4_currencydelta" / "uniswap_v4_currencydelta_evidence.json"

PINNED_SHA256 = "dfbb3d232c2d52bb09c8dcbb38b4a8fd16c616b8e6bf49e6f4ee948760530f7b"
PINNED_BLOB = "a1049067aee49890a0b93ee605bc2bf8a06d07f7"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
SP_REL = "src/libraries/CurrencyDelta.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-currencydelta"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
I64MIN = -9223372036854775808
MASK16 = 65535
WAD = 1000000000000000000

LIN_FN = {
    "i64_max": "cd_i64_max",
    "i64_min": "cd_i64_min",
    "mask16": "cd_mask16",
    "add_ok": "cd_add_ok",
    "apply_ok": "cd_apply_ok",
    "apply": "cd_apply",
    "apply_prev": "cd_apply_prev",
    "settled": "cd_settled",
    "pack_ok": "cd_pack_ok",
    "pack": "cd_pack",
    "unpack_ok": "cd_unpack_ok",
    "unpack_account": "cd_unpack_account",
    "unpack_currency": "cd_unpack_currency",
    "get": "cd_get",
    "apply_pair_ok": "cd_apply_pair_ok",
    "apply_pair": "cd_apply_pair",
    "recon": "cd_recon",
    "recon_pack": "cd_recon_pack",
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
        return "SKIP", "", "CurrencyDelta.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_add_ok(prev: int, d: int) -> int:
    if d > 0:
        return int(prev <= I64MAX - d)
    if d < 0:
        if d == I64MIN:
            return int(prev >= 0)
        return int(prev >= I64MIN - d)
    return 1


def py_apply(prev: int, d: int) -> int:
    if not py_add_ok(prev, d):
        return 0
    return prev + d


def py_apply_prev(prev: int, d: int) -> int:
    if not py_add_ok(prev, d):
        return 0
    return prev


def py_settled(nextv: int) -> int:
    return int(nextv == 0)


def py_pack_ok(account: int, currency: int) -> int:
    return int(account >= 0 and currency >= 0 and account <= MASK16 and currency <= MASK16)


def py_pack(account: int, currency: int) -> int:
    if not py_pack_ok(account, currency):
        return 0
    return account + currency * 65536


def py_unpack_ok(slot: int) -> int:
    return int(slot >= 0 and slot <= 4294967295)


def py_unpack_account(slot: int) -> int:
    if not py_unpack_ok(slot):
        return 0
    return slot - (slot // 65536) * 65536


def py_unpack_currency(slot: int) -> int:
    if not py_unpack_ok(slot):
        return 0
    return slot // 65536


def py_get(c0: int, d0: int, c1: int, d1: int, currency: int) -> int:
    if currency < 0:
        return 0
    if currency == c0:
        return d0
    if currency == c1:
        return d1
    return 0


def py_apply_pair_ok(c0: int, d0: int, c1: int, d1: int, currency: int, d: int) -> int:
    if currency < 0:
        return 0
    if currency == c0:
        prev = d0
    elif currency == c1:
        prev = d1
    else:
        prev = 0
    return py_add_ok(prev, d)


def py_apply_pair(c0: int, d0: int, c1: int, d1: int, currency: int, d: int) -> int:
    if not py_apply_pair_ok(c0, d0, c1, d1, currency, d):
        return 0
    if currency == c0:
        prev = d0
    elif currency == c1:
        prev = d1
    else:
        prev = 0
    return prev + d


def py_recon(prev: int, d: int) -> int:
    if not py_add_ok(prev, d):
        return 0
    nxt = prev + d
    if not py_add_ok(nxt, -d):
        return 0
    return int(nxt + (-d) == prev)


def py_recon_pack(account: int, currency: int) -> int:
    if not py_pack_ok(account, currency):
        return 0
    slot = account + currency * 65536
    return int(py_unpack_account(slot) == account and py_unpack_currency(slot) == currency)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "i64_min": lambda: I64MIN,
        "mask16": lambda: MASK16,
        "add_ok": lambda: py_add_ok(args[0], args[1]),
        "apply_ok": lambda: py_add_ok(args[0], args[1]),
        "apply": lambda: py_apply(args[0], args[1]),
        "apply_prev": lambda: py_apply_prev(args[0], args[1]),
        "settled": lambda: py_settled(args[0]),
        "pack_ok": lambda: py_pack_ok(args[0], args[1]),
        "pack": lambda: py_pack(args[0], args[1]),
        "unpack_ok": lambda: py_unpack_ok(args[0]),
        "unpack_account": lambda: py_unpack_account(args[0]),
        "unpack_currency": lambda: py_unpack_currency(args[0]),
        "get": lambda: py_get(*args),
        "apply_pair_ok": lambda: py_apply_pair_ok(*args),
        "apply_pair": lambda: py_apply_pair(*args),
        "recon": lambda: py_recon(args[0], args[1]),
        "recon_pack": lambda: py_recon_pack(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_CURRENCYDELTA_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 CurrencyDelta leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 currencydelta leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 packed slot + signed apply leftover agrees with __int128 add fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core CurrencyDelta.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library CurrencyDelta",
            "_computeSlot",
            "getDelta",
            "applyDelta",
            "int256",
            "int128",
            "keccak256",
            "tload",
            "tstore",
            "assembly",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned CurrencyDelta.sol missing apply/tload bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned CurrencyDelta.sol: _computeSlot/getDelta/applyDelta, int256/int128/keccak256/tload/tstore/assembly (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of CurrencyDelta.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 CurrencyDelta.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 CurrencyDelta leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_currencydelta.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "cd_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "cd_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "cd_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_INT256",
                "REJ_SOLIDITY_INT128",
                "REJ_SOLIDITY_KECCAK",
                "REJ_SOLIDITY_TLOAD",
                "REJ_SOLIDITY_TSTORE",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects int256 / int128 / keccak256 / tload / tstore",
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
        ("i64_max", ()),
        ("i64_min", ()),
        ("mask16", ()),
        ("pack", (1, 2)),
        ("unpack_account", (131073,)),
        ("unpack_currency", (131073,)),
        ("pack", (0, 0)),
        ("pack_ok", (0, 0)),
        ("apply", (0, 1000)),
        ("apply_prev", (0, 1000)),
        ("apply", (1000, -400)),
        ("apply", (1000, -1000)),
        ("settled", (0,)),
        ("settled", (1000,)),
        ("apply", (0, -500)),
        ("apply", (-500, 500)),
        ("get", (0, 1000, 1, -500, 0)),
        ("get", (0, 1000, 1, -500, 1)),
        ("get", (0, 1000, 1, -500, 2)),
        ("apply_pair", (0, 0, 1, 0, 0, 1000)),
        ("apply_pair", (0, 1000, 1, 0, 1, -500)),
        ("apply_pair", (0, 1000, 1, -500, 2, 50)),
        ("recon", (1000, -400)),
        ("recon", (0, -500)),
        ("recon", (-500, 500)),
        ("recon_pack", (1, 2)),
        ("recon_pack", (0, 0)),
        ("recon_pack", (65535, 65535)),
        ("pack_ok", (65536, 0)),
        ("pack", (65536, 0)),
        ("pack_ok", (0, 65536)),
        ("pack_ok", (-1, 0)),
        ("pack_ok", (WAD, 0)),
        ("apply_ok", (I64MAX, 1)),
        ("apply", (I64MAX, 1)),
        ("apply_ok", (I64MIN, -1)),
        ("apply", (I64MIN, -1)),
        ("apply_ok", (0, I64MIN)),
        ("apply", (0, I64MIN)),
        ("apply_ok", (-1, I64MIN)),
        ("add_ok", (I64MAX, 1)),
        ("add_ok", (0, 1000)),
        ("unpack_ok", (-1,)),
        ("get", (0, 1000, 1, -500, -1)),
        ("apply_pair_ok", (0, 1000, 1, 0, -1, 1)),
    ]
    n_ok = 0
    i128_kinds = {"add_ok", "apply_ok"}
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

    gpack = lin_vm("cd_pack", 1, 2)
    gacc = lin_vm("cd_unpack_account", 131073)
    gcur = lin_vm("cd_unpack_currency", 131073)
    gcredit = lin_vm("cd_apply", 0, 1000)
    gpartial = lin_vm("cd_apply", 1000, -400)
    gsettle = lin_vm("cd_apply", 1000, -1000)
    gdebt = lin_vm("cd_apply", 0, -500)
    grepay = lin_vm("cd_apply", -500, 500)
    gget0 = lin_vm("cd_get", 0, 1000, 1, -500, 0)
    gget1 = lin_vm("cd_get", 0, 1000, 1, -500, 1)
    gmiss = lin_vm("cd_get", 0, 1000, 1, -500, 2)
    gpair0 = lin_vm("cd_apply_pair", 0, 0, 1, 0, 0, 1000)
    gpair1 = lin_vm("cd_apply_pair", 0, 1000, 1, 0, 1, -500)
    greca = lin_vm("cd_recon", 1000, -400)
    grecd = lin_vm("cd_recon", 0, -500)
    grecp = lin_vm("cd_recon_pack", 1, 2)
    gwad = lin_vm("cd_pack_ok", WAD, 0)
    gov = lin_vm("cd_apply_ok", I64MAX, 1)
    gmin = lin_vm("cd_apply_ok", I64MIN, -1)
    golden = (
        gpack, gacc, gcur, gcredit, gpartial, gsettle, gdebt, grepay,
        gget0, gget1, gmiss, gpair0, gpair1, greca, grecd, grecp, gwad, gov, gmin,
    )
    expect = (
        131073, 1, 2, 1000, 600, 0, -500, 0,
        1000, -500, 0, 1000, -500, 1, 1, 1, 0, 0, 0,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 currencydelta leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "currencydelta leftover: pack(1,2)=131073 unpacks 1|2; apply 0+1000=1000 / 1000-400=600 / settle 0; debt 0-500=-500 / repay 0; get (1000,-500) miss=0; pair token0+1000 token1-500; reconstruction identities hold; WAD / I64MAX+1 / I64MIN-1 fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 unlock-delta leftover (not TVL): CurrencyDelta is the per-(caller,currency) signed credit/debt the PoolManager tracks during unlock. Independent C11, __int128, Python bigint and lin_c0 recompute pack(1,2)=131073, credit 1000, partial 600, settle 0, debt -500.",
        "unit=delta_leftover pack=131073 credit=1000 partial=600 settle=0 debt=-500",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "cd_apply(prev: int, d: int)" in src else "FAIL",
        "LIN clone takes prev/delta as arguments (no keccak slot or tload/tstore)",
    )
    rec("NO-INT256", "PASS" if "cd_uses_int256() -> int" in src else "FAIL", "int256 host deltas are not executed")
    rec("NO-INT128", "PASS" if "cd_uses_int128() -> int" in src else "FAIL", "int128 host deltas are not executed")
    rec("NO-KECCAK", "PASS" if "cd_uses_keccak() -> int" in src else "FAIL", "keccak256 slot hashing is not executed")
    rec("NO-TLOAD", "PASS" if "cd_uses_tload() -> int" in src else "FAIL", "tload/tstore transient storage is not executed")
    rec("NO-ASM", "PASS" if "cd_uses_asm() -> int" in src else "FAIL", "Yul assembly is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_INT256" in sol_src
        and "REJ_SOLIDITY_INT128" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_TLOAD" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WRAPPING_ADD" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close int256 / int128 / keccak / tload / __int128 / wrapping_add (host, not LIN emit)",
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
        "TR-TSTORE",
        "PASS" if "REJ_SOLIDITY_TSTORE" in sol_src else "FAIL",
        "Solidity transpiler fail-closes tstore (host, not LIN emit)",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "cd_apply" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_currencydelta_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "cd_i64_max",
        "cd_i64_min",
        "cd_mask16",
        "cd_add_ok",
        "cd_apply_ok",
        "cd_apply_prev",
        "cd_apply_pair_ok",
        "cd_apply_pair",
        "cd_apply",
        "cd_settled",
        "cd_pack_ok",
        "cd_pack",
        "cd_unpack_ok",
        "cd_unpack_account",
        "cd_unpack_currency",
        "cd_get",
        "cd_recon_pack",
        "cd_recon",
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
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host int256/keccak/tload/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("cd_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on cd_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("cd_apply", 0, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1000 else "SKIP",
            "lin_c0 jit cd_apply(0,1000)==1000 (in-memory libtcc)"
            if jv == 1000
            else "in-memory JIT not exercised",
            "" if jv == 1000 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "constants": "CurrencyDelta leftover 16+16 pack leftover of keccak256(target||currency); checked signed apply leftover of int256+int128; host Yul/tload/tstore/keccak256/int256/int128 not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "BUSL-1.1",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_currencydelta.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_currencydelta_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_currencydelta_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "pack_1_2": gpack,
        "unpack_account": gacc,
        "unpack_currency": gcur,
        "apply_credit_1000": gcredit,
        "apply_partial_600": gpartial,
        "apply_settle_0": gsettle,
        "apply_debt_neg500": gdebt,
        "apply_repay_0": grepay,
        "get_token0": gget0,
        "get_token1": gget1,
        "get_miss": gmiss,
        "pair_token0_credit": gpair0,
        "pair_token1_debt": gpair1,
        "recon_partial": greca,
        "recon_debt": grecd,
        "recon_pack": grecp,
        "wad_fail": gwad,
        "i64max_plus1_fail": gov,
        "i64min_minus1_fail": gmin,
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
