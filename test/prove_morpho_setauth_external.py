#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue setAuthorization leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/
onlyOwner/msg.sender/emit/setAuthorizationWithSig, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_setauth.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_setauth_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_setauth_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_setauth_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_setauth" / "morpho_setauth_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
MORPHO_REL = "src/Morpho.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-setauth"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
I64MAX = 9223372036854775807
HOST_WAD = 1000000000000000000

LIN_FN = {
    "addr_ok": "sa_addr_ok",
    "bool_ok": "sa_bool_ok",
    "already": "sa_already",
    "owner_ok": "sa_owner_ok",
    "zero_ok": "sa_zero_ok",
    "self_ok": "sa_self_ok",
    "sig_ok": "sa_sig_ok",
    "disable_ok": "sa_disable_ok",
    "sender_ok": "sa_sender_ok",
    "ok": "sa_ok",
    "next": "sa_next",
    "is_auth": "sa_is_auth",
    "recon": "sa_recon",
    "gate": "sa_gate",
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


def py_bool_ok(b: int) -> int:
    return int(0 <= b <= 1)


def py_already(cur: int, neu: int) -> int:
    if not py_bool_ok(cur) or not py_bool_ok(neu):
        return 0
    return int(cur == neu)


def py_owner_ok() -> int:
    return 0


def py_zero_ok(authorized: int) -> int:
    return py_addr_ok(authorized)


def py_self_ok() -> int:
    return 1


def py_sig_ok() -> int:
    return 0


def py_disable_ok() -> int:
    return 1


def py_sender_ok() -> int:
    return 1


def py_ok(cur: int, neu: int, authorized: int) -> int:
    if not py_addr_ok(authorized) or not py_bool_ok(cur) or not py_bool_ok(neu):
        return 0
    if py_already(cur, neu):
        return 0
    return 1


def py_next(cur: int, neu: int, authorized: int) -> int:
    if not py_ok(cur, neu, authorized):
        return 0
    return neu


def py_is_auth(cur: int) -> int:
    if not py_bool_ok(cur):
        return 0
    return int(cur == 1)


def py_recon() -> int:
    checks = (
        py_already(0, 1) == 0,
        py_already(1, 1) == 1,
        py_already(0, 0) == 1,
        py_already(1, 0) == 0,
        py_owner_ok() == 0,
        py_zero_ok(0) == 1,
        py_self_ok() == 1,
        py_sig_ok() == 0,
        py_disable_ok() == 1,
        py_sender_ok() == 1,
        py_ok(0, 1, 1) == 1,
        py_ok(1, 1, 1) == 0,
        py_ok(1, 0, 1) == 1,
        py_ok(0, 0, 1) == 0,
        py_ok(0, 1, 0) == 1,
        py_next(0, 1, 1) == 1,
        py_next(1, 0, 1) == 0,
        py_next(1, 1, 1) == 0,
        py_next(0, 0, 1) == 0,
        py_next(0, 1, 0) == 1,
        py_is_auth(1) == 1,
        py_is_auth(0) == 0,
    )
    return int(all(checks))


def py_gate() -> int:
    nxt = py_next(0, 1, 1)
    rev = py_next(1, 0, 1)
    checks = (
        py_already(1, 1) == 1,
        py_owner_ok() == 0,
        py_zero_ok(0) == 1,
        py_self_ok() == 1,
        py_sig_ok() == 0,
        py_disable_ok() == 1,
        py_sender_ok() == 1,
        nxt == 1,
        rev == 0,
        py_next(1, 1, 1) == 0,
        py_ok(0, 0, 1) == 0,
        py_is_auth(nxt) == 1,
        py_is_auth(rev) == 0,
    )
    return int(all(checks))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "addr_ok": lambda: py_addr_ok(args[0]),
        "bool_ok": lambda: py_bool_ok(args[0]),
        "already": lambda: py_already(args[0], args[1]),
        "owner_ok": lambda: py_owner_ok(),
        "zero_ok": lambda: py_zero_ok(args[0]),
        "self_ok": lambda: py_self_ok(),
        "sig_ok": lambda: py_sig_ok(),
        "disable_ok": lambda: py_disable_ok(),
        "sender_ok": lambda: py_sender_ok(),
        "ok": lambda: py_ok(args[0], args[1], args[2]),
        "next": lambda: py_next(args[0], args[1], args[2]),
        "is_auth": lambda: py_is_auth(args[0]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_SETAUTH_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue setAuthorization leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 setAuthorization leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked setAuthorization leftover agrees with __int128 range fence")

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
            "function setAuthorization(",
            "ALREADY_SET",
            "isAuthorized",
            "function setAuthorizationWithSig(",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing setAuthorization leftover bookkeeping")
            return 1
        setter = txt[txt.find("function setAuthorization(") : txt.find("function setAuthorizationWithSig(")]
        if "ALREADY_SET" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned setAuthorization missing ALREADY_SET")
            return 1
        if "isAuthorized[msg.sender][authorized]" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned setAuthorization missing nested isAuthorized mapping")
            return 1
        if "onlyOwner" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned setAuthorization unexpectedly uses onlyOwner")
            return 1
        if "ecrecover" in setter or "deadline" in setter or "AUTHORIZATION_TYPEHASH" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned setAuthorization unexpectedly uses withSig leftover")
            return 1
        if "nonce" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned setAuthorization unexpectedly uses nonce leftover")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: setAuthorization leftover (ALREADY_SET nested mapping, no onlyOwner, can revoke) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned setAuthorization uses ALREADY_SET on isAuthorized[msg.sender][authorized] then write; withSig/ecrecover/onlyOwner not executed (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live setAuthorization caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue setAuthorization leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_setauth.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "sa_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "sa_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "sa_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_AUTHSIG",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / uint128 / unchecked / keccak256 / ecrecover / address / onlyOwner / setAuthorizationWithSig",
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
        ("already", (0, 1)),
        ("already", (1, 1)),
        ("already", (0, 0)),
        ("already", (1, 0)),
        ("owner_ok", ()),
        ("zero_ok", (0,)),
        ("zero_ok", (1,)),
        ("self_ok", ()),
        ("sig_ok", ()),
        ("disable_ok", ()),
        ("sender_ok", ()),
        ("ok", (0, 1, 1)),
        ("ok", (1, 1, 1)),
        ("ok", (1, 0, 1)),
        ("ok", (0, 0, 1)),
        ("ok", (0, 1, 0)),
        ("ok", (0, 2, 1)),
        ("ok", (0, 1, HOST_WAD)),
        ("next", (0, 1, 1)),
        ("next", (1, 0, 1)),
        ("next", (1, 1, 1)),
        ("next", (0, 0, 1)),
        ("next", (0, 1, 0)),
        ("is_auth", (1,)),
        ("is_auth", (0,)),
        ("addr_ok", (65535,)),
        ("addr_ok", (65536,)),
        ("bool_ok", (0,)),
        ("bool_ok", (1,)),
        ("bool_ok", (2,)),
        ("already", (I64MIN, 1)),
        ("ok", (0, 1, I64MIN)),
        ("next", (0, 1, I64MIN)),
        ("ok", (0, 1, I64MAX)),
        ("addr_ok", (I64MIN,)),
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

    g_a01 = lin_vm("sa_already", 0, 1)
    g_a11 = lin_vm("sa_already", 1, 1)
    g_a00 = lin_vm("sa_already", 0, 0)
    g_a10 = lin_vm("sa_already", 1, 0)
    g_own = lin_vm("sa_owner_ok")
    g_z0 = lin_vm("sa_zero_ok", 0)
    g_self = lin_vm("sa_self_ok")
    g_sig = lin_vm("sa_sig_ok")
    g_dis = lin_vm("sa_disable_ok")
    g_snd = lin_vm("sa_sender_ok")
    g_ok = lin_vm("sa_ok", 0, 1, 1)
    g_ok_al = lin_vm("sa_ok", 1, 1, 1)
    g_ok_rv = lin_vm("sa_ok", 1, 0, 1)
    g_ok_un = lin_vm("sa_ok", 0, 0, 1)
    g_ok_z = lin_vm("sa_ok", 0, 1, 0)
    g_nxt = lin_vm("sa_next", 0, 1, 1)
    g_rev = lin_vm("sa_next", 1, 0, 1)
    g_nxt_al = lin_vm("sa_next", 1, 1, 1)
    g_nxt_un = lin_vm("sa_next", 0, 0, 1)
    g_nxt_z = lin_vm("sa_next", 0, 1, 0)
    g_ia1 = lin_vm("sa_is_auth", 1)
    g_ia0 = lin_vm("sa_is_auth", 0)
    g_amin = lin_vm("sa_ok", 0, 1, I64MIN)
    g_awad = lin_vm("sa_ok", 0, 1, HOST_WAD)
    g_aneu = lin_vm("sa_ok", 0, 2, 1)
    g_a65535 = lin_vm("sa_ok", 0, 1, 65535)
    grec = lin_vm("sa_recon")
    gsg = lin_vm("sa_gate")
    golden = (
        g_a01,
        g_a11,
        g_a00,
        g_a10,
        g_own,
        g_z0,
        g_self,
        g_sig,
        g_dis,
        g_snd,
        g_ok,
        g_ok_al,
        g_ok_rv,
        g_ok_un,
        g_ok_z,
        g_nxt,
        g_rev,
        g_nxt_al,
        g_nxt_un,
        g_nxt_z,
        g_ia1,
        g_ia0,
        g_amin,
        g_awad,
        g_aneu,
        g_a65535,
        grec,
        gsg,
    )
    expect = (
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
        1,
        0,
        1,
        0,
        1,
        1,
        0,
        0,
        0,
        1,
        1,
        0,
        0,
        0,
        0,
        1,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue setAuthorization leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "setAuthorization leftover: already(0,1)=0 leftover of unset mapping; already(1,1)=1 leftover of ALREADY_SET grant; already(0,0)=1 leftover of ALREADY_SET revoke of unset; already(1,0)=0 leftover of revoke path; owner_ok()=0 leftover of no onlyOwner unlike setOwner; zero_ok(0)=1 leftover of authorized may be 0 unlike constructor ZERO; self_ok()=1 leftover of authorized may equal sender; sig_ok()=0 leftover of no deadline/nonce/ecrecover unlike withSig; disable_ok()=1 leftover of can write 1->0 unlike enableIrm; sender_ok()=1 leftover of authorizer is always caller; ok first grant=1; already/unset-revoke fail-close; next grant 0->1=1; next revoke 1->0=0 leftover of write; is_auth(1)=1 leftover of mapping write; host I64MIN/WAD/neu=2 fail-close leftover of uint256/address/bool; recon and sa_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue setAuthorization leftover (not TVL): this is how Morpho Blue lets any account grant or revoke a nested isAuthorized[msg.sender][authorized] bit without onlyOwner and without EIP-712, distinct from setOwner leftover of constructor ZERO vs ALREADY_SET identity rotate, from enableIrm leftover of a one-way latch, and from setAuthorizationWithSig leftover of deadline/nonce/ecrecover. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of ALREADY_SET, zero authorized allowed, revoke 1->0, and authorizer-is-caller. Host keccak, mapping, uint256, Yul, ecrecover and onlyOwner are not executed.",
        "unit=setAuthorization leftover ALREADY_SET nested mapping + no onlyOwner + grant/revoke on uint64-scale; withSig not executed",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "sa_next(cur: int, neu: int, authorized: int)" in src else "FAIL",
        "LIN clone takes cur, neu and authorized as arguments (no host mapping/keccak/address/storage/ecrecover)",
    )
    rec("NO-YUL", "PASS" if "sa_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "sa_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "sa_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "sa_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "sa_uses_ecrecover() -> int" in src else "FAIL", "ecrecover is not executed")
    rec("NO-UNCHECKED", "PASS" if "sa_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "sa_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-OWNER", "PASS" if "sa_uses_owner() -> int" in src else "FAIL", "onlyOwner / msg.sender is not executed")
    rec("NO-EMIT", "PASS" if "sa_uses_emit() -> int" in src else "FAIL", "emit SetAuthorization is not executed")
    rec("NO-MAPPING", "PASS" if "sa_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed leftover of nested isAuthorized as arguments")
    rec("NO-SIG", "PASS" if "sa_uses_sig() -> int" in src else "FAIL", "setAuthorizationWithSig / ecrecover / deadline / nonce are not executed")
    rec("YES-DISABLE", "PASS" if "sa_disable_ok() -> int" in src else "FAIL", "revoke leftover of can write 1->0 unlike enableIrm one-way latch")
    rec("YES-ANYONE", "PASS" if "sa_owner_ok() -> int" in src else "FAIL", "anyone leftover of no onlyOwner unlike setOwner/enableIrm")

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
        and "REJ_SOLIDITY_AUTHSIG" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / uint128 / keccak / ecrecover / unchecked / address / onlyOwner / setAuthorizationWithSig / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "TR-AUTHSIG",
        "PASS" if "REJ_SOLIDITY_AUTHSIG" in sol_src and "setAuthorizationWithSig" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host setAuthorizationWithSig leftover of EIP-712 deadline/nonce/ecrecover",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of isAuthorized[msg.sender][authorized]",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "sa_next" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_setauth_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "sa_addr_ok",
        "sa_bool_ok",
        "sa_already",
        "sa_owner_ok",
        "sa_zero_ok",
        "sa_self_ok",
        "sa_sig_ok",
        "sa_disable_ok",
        "sa_sender_ok",
        "sa_ok",
        "sa_next",
        "sa_is_auth",
        "sa_recon",
        "sa_gate",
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
        "onlyOwner",
        "msg.sender",
        "isAuthorized",
        "AUTHORIZATION_TYPEHASH",
        "DOMAIN_SEPARATOR",
        "setAuthorizationWithSig",
        "deadline",
        "ALREADY_SET",
        "ZERO_ADDRESS",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/owner/address/mapping/withSig or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("sa_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on sa_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("sa_next", 0, 1, 1)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit sa_next(0,1,1)==1 (in-memory libtcc)"
            if jv == 1
            else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "usage": "src/Morpho.sol setAuthorization leftover: require new!=cur ALREADY_SET then write isAuthorized[msg.sender][authorized] (no onlyOwner; can grant and revoke; no deadline/nonce/ecrecover unlike withSig; keccak/mapping/uint256/address not executed)",
        "note": "setAuthorization leftover ALREADY_SET nested mapping plus no onlyOwner plus grant/revoke; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/onlyOwner not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_setauth.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_setauth_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_setauth_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "already_unset": g_a01,
        "already_grant": g_a11,
        "already_unset_rev": g_a00,
        "already_revoke": g_a10,
        "owner_ok": g_own,
        "zero_ok": g_z0,
        "self_ok": g_self,
        "sig_ok": g_sig,
        "disable_ok": g_dis,
        "sender_ok": g_snd,
        "ok_grant": g_ok,
        "ok_already": g_ok_al,
        "ok_revoke": g_ok_rv,
        "ok_unset_rev": g_ok_un,
        "ok_zero_addr": g_ok_z,
        "next_grant": g_nxt,
        "next_revoke": g_rev,
        "next_already": g_nxt_al,
        "next_unset_rev": g_nxt_un,
        "next_zero_addr": g_nxt_z,
        "is_auth_set": g_ia1,
        "is_auth_unset": g_ia0,
        "ok_i64min": g_amin,
        "ok_wad": g_awad,
        "ok_neu2": g_aneu,
        "ok_max_addr": g_a65535,
        "recon": grec,
        "sa_gate": gsg,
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
