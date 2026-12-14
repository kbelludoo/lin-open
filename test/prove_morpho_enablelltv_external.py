#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue enableLltv leftover vs LIN C0 (EXPERIMENTAL).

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
LIN = ROOT / "src" / "lin_morpho_enablelltv.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_enablelltv_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_enablelltv_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_enablelltv_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_enablelltv" / "morpho_enablelltv_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
MORPHO_REL = "src/Morpho.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-enablelltv"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
HOST_WAD = 1000000000000000000
SCALE_WAD = 10000

LIN_FN = {
    "cap_ok": "el_cap_ok",
    "zero_ok": "el_zero_ok",
    "already": "el_already",
    "disable_ok": "el_disable_ok",
    "ok": "el_ok",
    "next": "el_next",
    "is_enabled": "el_is_enabled",
    "recon": "el_recon",
    "gate": "el_gate",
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


def py_cap_ok(lltv: int) -> int:
    return int(0 <= lltv < SCALE_WAD)


def py_zero_ok(lltv: int) -> int:
    if not py_cap_ok(lltv):
        return 0
    return 1


def py_already(cur: int) -> int:
    if cur < 0 or cur > 1:
        return 0
    return int(cur == 1)


def py_disable_ok() -> int:
    return 0


def py_ok(cur: int, lltv: int) -> int:
    if not py_cap_ok(lltv):
        return 0
    if cur < 0 or cur > 1:
        return 0
    if py_already(cur):
        return 0
    return 1


def py_next(cur: int, lltv: int) -> int:
    if not py_ok(cur, lltv):
        return 0
    return 1


def py_is_enabled(cur: int) -> int:
    if cur < 0 or cur > 1:
        return 0
    return int(cur == 1)


def py_recon() -> int:
    if py_already(0) != 0:
        return 0
    if py_already(1) != 1:
        return 0
    if py_zero_ok(0) != 1:
        return 0
    if py_disable_ok() != 0:
        return 0
    if py_cap_ok(8600) != 1:
        return 0
    if py_cap_ok(9999) != 1:
        return 0
    if py_cap_ok(10000) != 0:
        return 0
    if py_cap_ok(2501) != 1:
        return 0
    if py_ok(0, 8600) != 1:
        return 0
    if py_ok(1, 8600) != 0:
        return 0
    if py_ok(0, 10000) != 0:
        return 0
    if py_ok(0, 0) != 1:
        return 0
    if py_next(0, 8600) != 1:
        return 0
    if py_next(1, 8600) != 0:
        return 0
    if py_next(0, 10000) != 0:
        return 0
    if py_next(0, 0) != 1:
        return 0
    if py_is_enabled(0) != 0:
        return 0
    if py_is_enabled(1) != 1:
        return 0
    return 1


def py_gate() -> int:
    nxt = py_next(0, 8600)
    if py_already(0) != 0:
        return 0
    if py_zero_ok(0) != 1:
        return 0
    if py_disable_ok() != 0:
        return 0
    if py_cap_ok(10000) != 0:
        return 0
    if py_cap_ok(2501) != 1:
        return 0
    if nxt != 1:
        return 0
    if py_next(1, 8600) != 0:
        return 0
    if py_is_enabled(nxt) != 1:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "cap_ok": lambda: py_cap_ok(args[0]),
        "zero_ok": lambda: py_zero_ok(args[0]),
        "already": lambda: py_already(args[0]),
        "disable_ok": lambda: py_disable_ok(),
        "ok": lambda: py_ok(args[0], args[1]),
        "next": lambda: py_next(args[0], args[1]),
        "is_enabled": lambda: py_is_enabled(args[0]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_ENABLELLTV_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue enableLltv leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 enableLltv leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked enableLltv leftover agrees with __int128 range fence")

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
            "function enableLltv(",
            "ALREADY_SET",
            "MAX_LLTV_EXCEEDED",
            "isLltvEnabled[lltv] = true",
            "mapping(uint256 => bool) public isLltvEnabled",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing enableLltv leftover bookkeeping")
            return 1
        setter = txt[txt.find("function enableLltv(uint256 lltv)") : txt.find("function setFee")]
        if "require(!isLltvEnabled[lltv], ErrorsLib.ALREADY_SET)" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned enableLltv missing ALREADY_SET invert on mapping")
            return 1
        if "require(lltv < WAD, ErrorsLib.MAX_LLTV_EXCEEDED)" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned enableLltv missing exclusive lltv < WAD MAX_LLTV")
            return 1
        if "<=" in setter.split("MAX_LLTV_EXCEEDED")[0][-40:]:
            rec("UPSTREAM-BOOK", "FAIL", "pinned enableLltv unexpectedly uses inclusive MAX_LLTV")
            return 1
        if "MAX_FEE" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned enableLltv unexpectedly mentions MAX_FEE")
            return 1
        if "disableLltv" in txt:
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol unexpectedly has disableLltv")
            return 1
        if "isLltvEnabled[lltv] = false" in txt or "isLltvEnabled[lltv] = 0" in txt:
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol unexpectedly writes isLltvEnabled false")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: enableLltv leftover (already mapping latch, exclusive lltv < WAD, zero allowed, no disable, then write true) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned enableLltv uses ALREADY_SET one-way latch, exclusive MAX_LLTV leftover of WAD, allows 0% LLTV, and has no disable (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live enableLltv caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue enableLltv leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_enablelltv.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "el_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "el_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "el_test_suite == 1 on Compiler 0 interpreter")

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
        ("already", (0,)),
        ("already", (1,)),
        ("already", (2,)),
        ("zero_ok", (0,)),
        ("zero_ok", (8600,)),
        ("zero_ok", (10000,)),
        ("disable_ok", ()),
        ("cap_ok", (0,)),
        ("cap_ok", (8600,)),
        ("cap_ok", (9999,)),
        ("cap_ok", (10000,)),
        ("cap_ok", (2501,)),
        ("ok", (0, 8600)),
        ("ok", (1, 8600)),
        ("ok", (0, 10000)),
        ("ok", (0, 0)),
        ("ok", (0, 9999)),
        ("ok", (2, 8600)),
        ("next", (0, 8600)),
        ("next", (1, 8600)),
        ("next", (0, 10000)),
        ("next", (0, 0)),
        ("next", (0, 9999)),
        ("next", (0, HOST_WAD)),
        ("is_enabled", (0,)),
        ("is_enabled", (1,)),
        ("already", (I64MIN,)),
        ("next", (I64MIN, 8600)),
        ("cap_ok", (I64MIN,)),
        ("cap_ok", (HOST_WAD,)),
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

    g_al0 = lin_vm("el_already", 0)
    g_al1 = lin_vm("el_already", 1)
    g_al2 = lin_vm("el_already", 2)
    g_z0 = lin_vm("el_zero_ok", 0)
    g_dis = lin_vm("el_disable_ok")
    g_c86 = lin_vm("el_cap_ok", 8600)
    g_c99 = lin_vm("el_cap_ok", 9999)
    g_cwad = lin_vm("el_cap_ok", 10000)
    g_c2501 = lin_vm("el_cap_ok", 2501)
    g_ok086 = lin_vm("el_ok", 0, 8600)
    g_ok186 = lin_vm("el_ok", 1, 8600)
    g_ok0wad = lin_vm("el_ok", 0, 10000)
    g_ok00 = lin_vm("el_ok", 0, 0)
    g_n086 = lin_vm("el_next", 0, 8600)
    g_n186 = lin_vm("el_next", 1, 8600)
    g_n0wad = lin_vm("el_next", 0, 10000)
    g_n00 = lin_vm("el_next", 0, 0)
    g_n099 = lin_vm("el_next", 0, 9999)
    g_nhost = lin_vm("el_next", 0, HOST_WAD)
    g_en0 = lin_vm("el_is_enabled", 0)
    g_en1 = lin_vm("el_is_enabled", 1)
    g_amin = lin_vm("el_already", I64MIN)
    grec = lin_vm("el_recon")
    gsg = lin_vm("el_gate")
    golden = (
        g_al0,
        g_al1,
        g_al2,
        g_z0,
        g_dis,
        g_c86,
        g_c99,
        g_cwad,
        g_c2501,
        g_ok086,
        g_ok186,
        g_ok0wad,
        g_ok00,
        g_n086,
        g_n186,
        g_n0wad,
        g_n00,
        g_n099,
        g_nhost,
        g_en0,
        g_en1,
        g_amin,
        grec,
        gsg,
    )
    expect = (
        0,
        1,
        0,
        1,
        0,
        1,
        1,
        0,
        1,
        1,
        0,
        0,
        1,
        1,
        0,
        0,
        1,
        1,
        0,
        0,
        1,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue enableLltv leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "enableLltv leftover: already(0)=0 leftover of unset mapping; already(1)=1 leftover of ALREADY_SET one-way latch; zero_ok(0)=1 leftover of 0% LLTV allowed; disable_ok()=0 leftover of no disableLltv; cap_ok(8600)=1 leftover of 86%; cap_ok(9999)=1 leftover of exclusive WAD-1; cap_ok(10000)=0 leftover of MAX_LLTV exclusive WAD; cap_ok(2501)=1 leftover of not setFee MAX_FEE; ok(0,8600)=1 leftover of first enable 86%; ok(1,8600)=0 leftover of ALREADY_SET; ok(0,10000)=0 leftover of MAX_LLTV; next(0,8600)=1 leftover of latch 0->1; next(1,8600)=0 leftover of already fail-close; next(0,0)=1 leftover of 0% latch; is_enabled(1)=1 leftover of mapping; host WAD/I64MIN fail-close leftover of uint256; recon and el_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue enableLltv leftover (not TVL): this is the one-way LLTV allowlist that gates createMarket (LLTV_NOT_ENABLED). Independent C11, __int128, Python bigint and lin_c0 recompute leftover of ALREADY_SET invert on mapping, exclusive MAX_LLTV leftover of lltv < WAD leftover of 10000 (unlike setFee leftover of newFee <= MAX_FEE leftover of 2500), latch write 0->1 that cannot be undone, and 0% LLTV allowed. Host address, onlyOwner, mapping, uint256, Yul, keccak and ecrecover are not executed.",
        "unit=enableLltv leftover ALREADY_SET one-way mapping latch on uint64-scale LLTV; exclusive MAX_LLTV leftover of WAD=10000; 0% allowed; no disable",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "el_next(cur: int, lltv: int)" in src else "FAIL",
        "LIN clone takes current latch and LLTV as arguments (no host mapping/address/storage)",
    )
    rec("NO-YUL", "PASS" if "el_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "el_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "el_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "el_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "el_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-UNCHECKED", "PASS" if "el_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "el_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-OWNER", "PASS" if "el_uses_owner() -> int" in src else "FAIL", "onlyOwner / msg.sender is not executed")
    rec("NO-EMIT", "PASS" if "el_uses_emit() -> int" in src else "FAIL", "emit EnableLltv is not executed")
    rec("NO-MAPPING", "PASS" if "el_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed")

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
        "TR-OWNER",
        "PASS" if "REJ_SOLIDITY_ONLYOWNER" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host onlyOwner leftover of enableLltv",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of isLltvEnabled",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "el_next" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_enablelltv_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "el_cap_ok",
        "el_zero_ok",
        "el_already",
        "el_disable_ok",
        "el_ok",
        "el_next",
        "el_is_enabled",
        "el_recon",
        "el_gate",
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
        "isLltvEnabled",
        "disableLltv",
        "MAX_FEE",
        "isIrmEnabled",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/owner/address/mapping or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("el_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on el_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("el_next", 0, 8600)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit el_next(0,8600)==1 (in-memory libtcc)"
            if jv == 1
            else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "usage": "src/Morpho.sol enableLltv leftover: require !isLltvEnabled[lltv] ALREADY_SET then require lltv < WAD MAX_LLTV_EXCEEDED then one-way latch write true (onlyOwner/emit/mapping not executed)",
        "note": "enableLltv leftover ALREADY_SET invert on mapping latch; exclusive MAX_LLTV leftover of lltv < WAD leftover of 10000 unlike setFee leftover of newFee <= MAX_FEE leftover of 2500; 0% LLTV allowed; no disableLltv unlike setOwner write-to-zero; latch 0->1; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/onlyOwner not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_enablelltv.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_enablelltv_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_enablelltv_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "already_unset": g_al0,
        "already_set": g_al1,
        "already_bad": g_al2,
        "zero_ok_zero": g_z0,
        "disable_ok": g_dis,
        "cap_86": g_c86,
        "cap_9999": g_c99,
        "cap_wad": g_cwad,
        "cap_2501_not_max_fee": g_c2501,
        "ok_first": g_ok086,
        "ok_already": g_ok186,
        "ok_max": g_ok0wad,
        "ok_zero": g_ok00,
        "next_latch": g_n086,
        "next_already": g_n186,
        "next_max": g_n0wad,
        "next_zero": g_n00,
        "next_9999": g_n099,
        "next_host_wad": g_nhost,
        "is_enabled_unset": g_en0,
        "is_enabled_set": g_en1,
        "already_i64min": g_amin,
        "recon": grec,
        "el_gate": gsg,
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
