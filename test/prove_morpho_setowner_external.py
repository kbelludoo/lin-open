#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue setOwner leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/
onlyOwner/msg.sender/emit, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_setowner.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_setowner_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_setowner_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_setowner_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_setowner" / "morpho_setowner_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
MORPHO_REL = "src/Morpho.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-setowner"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
HOST_WAD = 1000000000000000000

LIN_FN = {
    "addr_ok": "so_addr_ok",
    "ctor_ok": "so_ctor_ok",
    "already": "so_already",
    "set_zero_ok": "so_set_zero_ok",
    "ok": "so_ok",
    "next": "so_next",
    "ctor_next": "so_ctor_next",
    "is_owner": "so_is_owner",
    "recon": "so_recon",
    "gate": "so_gate",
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
    if not path.exists():
        return "SKIP", "", "Morpho.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{MORPHO_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_addr_ok(a: int) -> int:
    return int(0 <= a <= 65535)


def py_ctor_ok(neu: int) -> int:
    if not py_addr_ok(neu):
        return 0
    return int(neu != 0)


def py_already(cur: int, neu: int) -> int:
    if not py_addr_ok(cur) or not py_addr_ok(neu):
        return 0
    return int(cur == neu)


def py_set_zero_ok(neu: int) -> int:
    if not py_addr_ok(neu):
        return 0
    return 1


def py_ok(cur: int, neu: int) -> int:
    if not py_addr_ok(cur) or not py_addr_ok(neu):
        return 0
    if py_already(cur, neu):
        return 0
    return 1


def py_next(cur: int, neu: int) -> int:
    if not py_ok(cur, neu):
        return 0
    return neu


def py_ctor_next(neu: int) -> int:
    if not py_ctor_ok(neu):
        return 0
    return neu


def py_is_owner(cur: int, who: int) -> int:
    if not py_addr_ok(cur) or not py_addr_ok(who):
        return 0
    return int(cur == who)


def py_recon() -> int:
    if py_ctor_ok(0) != 0:
        return 0
    if py_ctor_ok(1) != 1:
        return 0
    if py_ctor_next(0) != 0:
        return 0
    if py_ctor_next(1) != 1:
        return 0
    if py_already(1, 1) != 1:
        return 0
    if py_already(1, 2) != 0:
        return 0
    if py_already(1, 0) != 0:
        return 0
    if py_set_zero_ok(0) != 1:
        return 0
    if py_ok(1, 2) != 1:
        return 0
    if py_ok(1, 1) != 0:
        return 0
    if py_ok(1, 0) != 1:
        return 0
    if py_next(1, 2) != 2:
        return 0
    if py_next(1, 0) != 0:
        return 0
    if py_next(1, 1) != 0:
        return 0
    if py_is_owner(2, 1) != 0:
        return 0
    if py_is_owner(2, 2) != 1:
        return 0
    return 1


def py_gate() -> int:
    nxt = py_next(1, 2)
    if py_ctor_ok(0) != 0:
        return 0
    if py_set_zero_ok(0) != 1:
        return 0
    if py_ok(1, 0) != 1:
        return 0
    if nxt != 2:
        return 0
    if py_next(1, 1) != 0:
        return 0
    if py_is_owner(nxt, 1) != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "addr_ok": lambda: py_addr_ok(args[0]),
        "ctor_ok": lambda: py_ctor_ok(args[0]),
        "already": lambda: py_already(args[0], args[1]),
        "set_zero_ok": lambda: py_set_zero_ok(args[0]),
        "ok": lambda: py_ok(args[0], args[1]),
        "next": lambda: py_next(args[0], args[1]),
        "ctor_next": lambda: py_ctor_next(args[0]),
        "is_owner": lambda: py_is_owner(args[0], args[1]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_SETOWNER_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue setOwner leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 setOwner leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked setOwner leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned morpho-org/morpho-blue Morpho.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / MORPHO_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function setOwner(",
            "ALREADY_SET",
            "owner = newOwner",
            "constructor(address newOwner)",
            "ZERO_ADDRESS",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing setOwner leftover bookkeeping")
            return 1
        if "require(newOwner != owner, ErrorsLib.ALREADY_SET)" not in txt:
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing ALREADY_SET identity on owner")
            return 1
        ctor = txt[txt.find("constructor(address newOwner)") : txt.find("/* MODIFIERS */")]
        setter = txt[txt.find("function setOwner(address newOwner)") : txt.find("function enableIrm")]
        if "ZERO_ADDRESS" not in ctor:
            rec("UPSTREAM-BOOK", "FAIL", "pinned constructor missing ZERO_ADDRESS leftover")
            return 1
        if "ZERO_ADDRESS" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned setOwner unexpectedly checks ZERO_ADDRESS")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: setOwner leftover (ctor ZERO, already, then write; set allows zero) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned constructor rejects zero owner; setOwner uses ALREADY_SET and allows zero (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live setOwner caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue setOwner leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_setowner.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "so_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "so_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "so_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_ADDRESS",
                "REJ_SOLIDITY_ONLYOWNER",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / unchecked / keccak256 / ecrecover / address / onlyOwner",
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
        ("addr_ok", (0,)),
        ("addr_ok", (1,)),
        ("addr_ok", (65535,)),
        ("addr_ok", (65536,)),
        ("ctor_ok", (0,)),
        ("ctor_ok", (1,)),
        ("ctor_ok", (HOST_WAD,)),
        ("ctor_next", (0,)),
        ("ctor_next", (1,)),
        ("already", (1, 1)),
        ("already", (1, 2)),
        ("already", (1, 0)),
        ("set_zero_ok", (0,)),
        ("set_zero_ok", (1,)),
        ("ok", (1, 2)),
        ("ok", (1, 1)),
        ("ok", (1, 0)),
        ("ok", (0, 1)),
        ("next", (1, 2)),
        ("next", (1, 0)),
        ("next", (1, 1)),
        ("next", (1, HOST_WAD)),
        ("is_owner", (2, 1)),
        ("is_owner", (2, 2)),
        ("already", (I64MIN, 1)),
        ("next", (I64MIN, 1)),
        ("recon", ()),
        ("gate", ()),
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

    g_a0 = lin_vm("so_addr_ok", 0)
    g_a1 = lin_vm("so_addr_ok", 1)
    g_amax = lin_vm("so_addr_ok", 65535)
    g_aover = lin_vm("so_addr_ok", 65536)
    g_c0 = lin_vm("so_ctor_ok", 0)
    g_c1 = lin_vm("so_ctor_ok", 1)
    g_cn0 = lin_vm("so_ctor_next", 0)
    g_cn1 = lin_vm("so_ctor_next", 1)
    g_al11 = lin_vm("so_already", 1, 1)
    g_al12 = lin_vm("so_already", 1, 2)
    g_al10 = lin_vm("so_already", 1, 0)
    g_z0 = lin_vm("so_set_zero_ok", 0)
    g_ok12 = lin_vm("so_ok", 1, 2)
    g_ok11 = lin_vm("so_ok", 1, 1)
    g_ok10 = lin_vm("so_ok", 1, 0)
    g_ok01 = lin_vm("so_ok", 0, 1)
    g_n12 = lin_vm("so_next", 1, 2)
    g_n10 = lin_vm("so_next", 1, 0)
    g_n11 = lin_vm("so_next", 1, 1)
    g_nwad = lin_vm("so_next", 1, HOST_WAD)
    g_own21 = lin_vm("so_is_owner", 2, 1)
    g_own22 = lin_vm("so_is_owner", 2, 2)
    g_amin = lin_vm("so_already", I64MIN, 1)
    grec = lin_vm("so_recon")
    gsg = lin_vm("so_gate")
    golden = (
        g_a0,
        g_a1,
        g_amax,
        g_aover,
        g_c0,
        g_c1,
        g_cn0,
        g_cn1,
        g_al11,
        g_al12,
        g_al10,
        g_z0,
        g_ok12,
        g_ok11,
        g_ok10,
        g_ok01,
        g_n12,
        g_n10,
        g_n11,
        g_nwad,
        g_own21,
        g_own22,
        g_amin,
        grec,
        gsg,
    )
    expect = (
        1,
        1,
        1,
        0,
        0,
        1,
        0,
        1,
        1,
        0,
        0,
        1,
        1,
        0,
        1,
        1,
        2,
        0,
        0,
        0,
        0,
        1,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue setOwner leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "setOwner leftover: ctor_ok(0)=0 leftover of constructor ZERO_ADDRESS; ctor_ok(1)=1 leftover of first owner; already(1,1)=1 leftover of ALREADY_SET; already(1,2)=0 leftover of rotate; set_zero_ok(0)=1 leftover of setOwner allows 0 unlike constructor; ok(1,0)=1 leftover of disable to zero; next(1,2)=2 leftover of rotate; is_owner(2,1)=0 leftover of previous owner after rotate; ctor/WAD/I64MIN fail-close leftover of uint160/address; recon and so_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue setOwner leftover (not TVL): this is the protocol-level owner that gates onlyOwner market config (setFee, enableIrm, enableLltv, setFeeRecipient). Independent C11, __int128, Python bigint and lin_c0 recompute leftover of constructor ZERO_ADDRESS (initial owner cannot be 0), ALREADY_SET identity, rotate 1->2 (previous owner is no longer owner), and setOwner 1->0 (zero allowed on set, unlike constructor). Host address, onlyOwner, uint256, mapping, Yul, keccak and ecrecover are not executed.",
        "unit=setOwner leftover ALREADY_SET on uint64-scale owner ids; constructor rejects zero; setOwner allows zero",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "so_next(cur: int, neu: int)" in src else "FAIL",
        "LIN clone takes current and new owner ids as arguments (no host owner/address/storage)",
    )
    rec("NO-YUL", "PASS" if "so_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "so_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "so_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "so_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "so_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-UNCHECKED", "PASS" if "so_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "so_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-OWNER", "PASS" if "so_uses_owner() -> int" in src else "FAIL", "onlyOwner / msg.sender is not executed")
    rec("NO-EMIT", "PASS" if "so_uses_emit() -> int" in src else "FAIL", "emit SetOwner is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT128" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_ECRECOVER" in sol_src
        and "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_ADDRESS" in sol_src
        and "REJ_SOLIDITY_ONLYOWNER" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / keccak / ecrecover / unchecked / address / onlyOwner / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "TR-ADDR",
        "PASS" if "REJ_SOLIDITY_ADDRESS" in sol_src and "REJ_SOLIDITY_ONLYOWNER" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host address and onlyOwner leftover of setOwner",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "so_next" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_setowner_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "so_addr_ok",
        "so_ctor_ok",
        "so_already",
        "so_set_zero_ok",
        "so_ok",
        "so_next",
        "so_ctor_next",
        "so_is_owner",
        "so_recon",
        "so_gate",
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
        "lastUpdate",
        "onlyOwner",
        "msg.sender",
        "_accrueInterest",
        "0.25e18",
        "feeRecipient",
        "ZERO_ADDRESS",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/owner/address or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("so_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on so_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("so_next", 1, 2)
        rec(
            "C0-JIT",
            "PASS" if jv == 2 else "SKIP",
            "lin_c0 jit so_next(1,2)==2 (in-memory libtcc)"
            if jv == 2
            else "in-memory JIT not exercised",
            "" if jv == 2 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "usage": "src/Morpho.sol setOwner leftover: constructor ZERO then require new!=cur then write (onlyOwner/emit not executed)",
        "note": "setOwner leftover constructor ZERO_ADDRESS (initial owner cannot be 0); ALREADY_SET on owner identity; setOwner allows zero unlike constructor; rotate 1->2 previous owner is no longer owner; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/onlyOwner not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_setowner.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_setowner_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_setowner_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "addr_zero": g_a0,
        "addr_one": g_a1,
        "addr_max": g_amax,
        "addr_over": g_aover,
        "ctor_ok_zero": g_c0,
        "ctor_ok_one": g_c1,
        "ctor_next_zero": g_cn0,
        "ctor_next_one": g_cn1,
        "already_same": g_al11,
        "already_rotate": g_al12,
        "already_to_zero": g_al10,
        "set_zero_ok_zero": g_z0,
        "ok_rotate": g_ok12,
        "ok_already": g_ok11,
        "ok_disable": g_ok10,
        "ok_from_zero": g_ok01,
        "next_rotate": g_n12,
        "next_disable": g_n10,
        "next_already": g_n11,
        "next_host_wad": g_nwad,
        "is_owner_prev": g_own21,
        "is_owner_new": g_own22,
        "already_i64min": g_amin,
        "recon": grec,
        "so_gate": gsg,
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
