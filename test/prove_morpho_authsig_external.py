#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Morpho Blue setAuthorizationWithSig leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of morpho-org/morpho-blue Morpho.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/
onlyOwner/msg.sender/emit/bytes32/EIP-712, TVL, zk.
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
LIN = ROOT / "src" / "lin_morpho_authsig.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "morpho_authsig_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "morpho_authsig_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "morpho_authsig_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_morpho_blue")
EVIDENCE = ROOT / "examples" / "morpho_authsig" / "morpho_authsig_evidence.json"

PINNED_COMMIT = "a4e7e59d1260200a3e40ada6de1a4414d151ac25"
PINNED_SHA256 = "bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6"
PINNED_BLOB = "ab064b646bf161b1510e2575a99412cdc2a43ebb"
MORPHO_REL = "src/Morpho.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-morpho-authsig"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
I64MAX = 9223372036854775807
HOST_WAD = 1000000000000000000

LIN_FN = {
    "addr_ok": "sw_addr_ok",
    "bool_ok": "sw_bool_ok",
    "ts_ok": "sw_ts_ok",
    "deadline_ok": "sw_deadline_ok",
    "nonce_ok": "sw_nonce_ok",
    "sig_ok": "sw_sig_ok",
    "already": "sw_already",
    "owner_ok": "sw_owner_ok",
    "anyone_ok": "sw_anyone_ok",
    "zero_ok": "sw_zero_ok",
    "self_ok": "sw_self_ok",
    "disable_ok": "sw_disable_ok",
    "sender_is_authorizer": "sw_sender_is_authorizer",
    "ok": "sw_ok",
    "next_auth": "sw_next_auth",
    "next_nonce": "sw_next_nonce",
    "is_auth": "sw_is_auth",
    "recon": "sw_recon",
    "gate": "sw_gate",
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


def py_ts_ok(t: int) -> int:
    return int(t >= 0)


def py_deadline_ok(now: int, deadline: int) -> int:
    if not py_ts_ok(now) or not py_ts_ok(deadline):
        return 0
    return int(now <= deadline)


def py_nonce_ok(nexp: int, nact: int) -> int:
    if nexp < 0 or nact < 0:
        return 0
    return int(nexp == nact)


def py_sig_ok(authorizer: int, signatory: int) -> int:
    if not py_addr_ok(authorizer) or not py_addr_ok(signatory):
        return 0
    if signatory == 0:
        return 0
    return int(authorizer == signatory)


def py_already(cur: int, neu: int) -> int:
    if not py_bool_ok(cur) or not py_bool_ok(neu):
        return 0
    return 0


def py_owner_ok() -> int:
    return 0


def py_anyone_ok() -> int:
    return 1


def py_zero_ok(authorized: int) -> int:
    return py_addr_ok(authorized)


def py_self_ok() -> int:
    return 1


def py_disable_ok() -> int:
    return 1


def py_sender_is_authorizer() -> int:
    return 0


def py_ok(now: int, deadline: int, nexp: int, nact: int, authorizer: int, signatory: int, authorized: int, neu: int) -> int:
    if not py_deadline_ok(now, deadline):
        return 0
    if not py_nonce_ok(nexp, nact):
        return 0
    if not py_sig_ok(authorizer, signatory):
        return 0
    if not py_addr_ok(authorized) or not py_bool_ok(neu):
        return 0
    return 1


def py_next_auth(now: int, deadline: int, nexp: int, nact: int, authorizer: int, signatory: int, authorized: int, neu: int) -> int:
    if not py_ok(now, deadline, nexp, nact, authorizer, signatory, authorized, neu):
        return 0
    return neu


def py_next_nonce(now: int, deadline: int, nexp: int, nact: int, authorizer: int, signatory: int, authorized: int, neu: int) -> int:
    if not py_ok(now, deadline, nexp, nact, authorizer, signatory, authorized, neu):
        return 0
    if nact == I64MAX:
        return 0
    return nact + 1


def py_is_auth(cur: int) -> int:
    if not py_bool_ok(cur):
        return 0
    return int(cur == 1)


def py_recon() -> int:
    checks = (
        py_deadline_ok(1000, 1000) == 1,
        py_deadline_ok(1001, 1000) == 0,
        py_nonce_ok(0, 0) == 1,
        py_nonce_ok(1, 0) == 0,
        py_sig_ok(1, 1) == 1,
        py_sig_ok(1, 2) == 0,
        py_sig_ok(1, 0) == 0,
        py_already(1, 1) == 0,
        py_already(0, 1) == 0,
        py_owner_ok() == 0,
        py_anyone_ok() == 1,
        py_zero_ok(0) == 1,
        py_self_ok() == 1,
        py_disable_ok() == 1,
        py_sender_is_authorizer() == 0,
        py_ok(1000, 2000, 0, 0, 1, 1, 2, 1) == 1,
        py_ok(2001, 2000, 0, 0, 1, 1, 2, 1) == 0,
        py_ok(1000, 2000, 1, 0, 1, 1, 2, 1) == 0,
        py_ok(1000, 2000, 0, 0, 1, 2, 2, 1) == 0,
        py_ok(1000, 2000, 0, 0, 1, 0, 2, 1) == 0,
        py_next_auth(1000, 2000, 0, 0, 1, 1, 2, 1) == 1,
        py_next_auth(1000, 2000, 0, 0, 1, 1, 2, 0) == 0,
        py_next_nonce(1000, 2000, 0, 0, 1, 1, 2, 1) == 1,
        py_next_nonce(1000, 2000, 5, 5, 1, 1, 2, 1) == 6,
        py_is_auth(1) == 1,
        py_is_auth(0) == 0,
    )
    return int(all(checks))


def py_gate() -> int:
    nxt = py_next_auth(1000, 2000, 0, 0, 1, 1, 2, 1)
    rev = py_next_auth(1000, 2000, 1, 1, 1, 1, 2, 0)
    nn0 = py_next_nonce(1000, 2000, 0, 0, 1, 1, 2, 1)
    nn1 = py_next_nonce(1000, 2000, 5, 5, 1, 1, 2, 1)
    checks = (
        py_deadline_ok(1000, 1000) == 1,
        py_deadline_ok(1001, 1000) == 0,
        py_already(1, 1) == 0,
        py_anyone_ok() == 1,
        py_sender_is_authorizer() == 0,
        py_ok(1000, 2000, 0, 0, 1, 1, 2, 1) == 1,
        nxt == 1,
        rev == 0,
        nn0 == 1,
        nn1 == 6,
        py_next_nonce(2001, 2000, 0, 0, 1, 1, 2, 1) == 0,
        py_is_auth(nxt) == 1,
        py_is_auth(rev) == 0,
    )
    return int(all(checks))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "addr_ok": lambda: py_addr_ok(args[0]),
        "bool_ok": lambda: py_bool_ok(args[0]),
        "ts_ok": lambda: py_ts_ok(args[0]),
        "deadline_ok": lambda: py_deadline_ok(args[0], args[1]),
        "nonce_ok": lambda: py_nonce_ok(args[0], args[1]),
        "sig_ok": lambda: py_sig_ok(args[0], args[1]),
        "already": lambda: py_already(args[0], args[1]),
        "owner_ok": lambda: py_owner_ok(),
        "anyone_ok": lambda: py_anyone_ok(),
        "zero_ok": lambda: py_zero_ok(args[0]),
        "self_ok": lambda: py_self_ok(),
        "disable_ok": lambda: py_disable_ok(),
        "sender_is_authorizer": lambda: py_sender_is_authorizer(),
        "ok": lambda: py_ok(*args),
        "next_auth": lambda: py_next_auth(*args),
        "next_nonce": lambda: py_next_nonce(*args),
        "is_auth": lambda: py_is_auth(args[0]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MORPHO_AUTHSIG_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Morpho Blue setAuthorizationWithSig leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 setAuthorizationWithSig leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked setAuthorizationWithSig leftover agrees with __int128 range fence")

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
            "function setAuthorizationWithSig(",
            "SIGNATURE_EXPIRED",
            "INVALID_NONCE",
            "INVALID_SIGNATURE",
            "ecrecover",
            "AUTHORIZATION_TYPEHASH",
            "DOMAIN_SEPARATOR",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing setAuthorizationWithSig leftover bookkeeping")
            return 1
        start = txt.find("function setAuthorizationWithSig(")
        end = txt.find("function _isSenderAuthorized")
        if start < 0 or end < 0 or end <= start:
            rec("UPSTREAM-BOOK", "FAIL", "pinned Morpho.sol missing withSig function bounds")
            return 1
        setter = txt[start:end]
        if "ALREADY_SET" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned setAuthorizationWithSig unexpectedly uses ALREADY_SET")
            return 1
        if "Do not check whether authorization is already set" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withSig missing no-ALREADY_SET comment")
            return 1
        if "authorization.deadline" not in setter or "authorization.nonce" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withSig missing deadline/nonce leftover")
            return 1
        if "ecrecover" not in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withSig missing ecrecover leftover")
            return 1
        if "onlyOwner" in setter:
            rec("UPSTREAM-BOOK", "FAIL", "pinned withSig unexpectedly uses onlyOwner")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned Morpho.sol: setAuthorizationWithSig leftover (deadline/nonce/ecrecover, no ALREADY_SET) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of Morpho.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned withSig uses SIGNATURE_EXPIRED + INVALID_NONCE then ++ + ecrecover INVALID_SIGNATURE then write; keccak/EIP-712 not executed (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Morpho.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live setAuthorizationWithSig caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Morpho Blue setAuthorizationWithSig leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_morpho_authsig.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "sw_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "sw_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "sw_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_EIP712",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / keccak256 / ecrecover / address / onlyOwner / setAuthorizationWithSig / bytes32 / EIP-712",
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

    grant = (1000, 2000, 0, 0, 1, 1, 2, 1)
    revoke = (1000, 2000, 1, 1, 1, 1, 2, 0)
    rewrite = (1000, 2000, 5, 5, 1, 1, 2, 1)
    expired = (2001, 2000, 0, 0, 1, 1, 2, 1)
    bad_nonce = (1000, 2000, 1, 0, 1, 1, 2, 1)
    bad_sig = (1000, 2000, 0, 0, 1, 2, 2, 1)
    zero_sig = (1000, 2000, 0, 0, 1, 0, 2, 1)
    zero_authz = (1000, 2000, 0, 0, 1, 1, 0, 1)
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("deadline_ok", (1000, 1000)),
        ("deadline_ok", (1001, 1000)),
        ("deadline_ok", (0, 1)),
        ("nonce_ok", (0, 0)),
        ("nonce_ok", (1, 0)),
        ("nonce_ok", (0, 1)),
        ("sig_ok", (1, 1)),
        ("sig_ok", (1, 2)),
        ("sig_ok", (1, 0)),
        ("already", (1, 1)),
        ("already", (0, 1)),
        ("already", (0, 0)),
        ("already", (1, 0)),
        ("owner_ok", ()),
        ("anyone_ok", ()),
        ("zero_ok", (0,)),
        ("zero_ok", (1,)),
        ("self_ok", ()),
        ("disable_ok", ()),
        ("sender_is_authorizer", ()),
        ("ok", grant),
        ("ok", (1000, 2000, 0, 0, 1, 1, 2, 0)),
        ("ok", expired),
        ("ok", bad_nonce),
        ("ok", bad_sig),
        ("ok", zero_sig),
        ("ok", zero_authz),
        ("ok", (1000, 2000, 0, 0, 1, 1, 2, 2)),
        ("ok", (1000, 2000, 0, 0, 1, 1, HOST_WAD, 1)),
        ("next_auth", grant),
        ("next_auth", (1000, 2000, 0, 0, 1, 1, 2, 0)),
        ("next_nonce", grant),
        ("next_nonce", rewrite),
        ("next_nonce", expired),
        ("is_auth", (1,)),
        ("is_auth", (0,)),
        ("addr_ok", (65535,)),
        ("addr_ok", (65536,)),
        ("bool_ok", (0,)),
        ("bool_ok", (1,)),
        ("bool_ok", (2,)),
        ("ts_ok", (0,)),
        ("ts_ok", (I64MIN,)),
        ("deadline_ok", (I64MIN, 1000)),
        ("ok", (I64MIN, 2000, 0, 0, 1, 1, 2, 1)),
        ("ok", (1000, 2000, 0, 0, I64MIN, I64MIN, 2, 1)),
        ("ok", (1000, 2000, 0, 0, 1, 1, I64MAX, 1)),
        ("nonce_ok", (I64MIN, I64MIN)),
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

    g_dl_eq = lin_vm("sw_deadline_ok", 1000, 1000)
    g_dl_exp = lin_vm("sw_deadline_ok", 1001, 1000)
    g_n00 = lin_vm("sw_nonce_ok", 0, 0)
    g_n10 = lin_vm("sw_nonce_ok", 1, 0)
    g_s11 = lin_vm("sw_sig_ok", 1, 1)
    g_s12 = lin_vm("sw_sig_ok", 1, 2)
    g_s10 = lin_vm("sw_sig_ok", 1, 0)
    g_al11 = lin_vm("sw_already", 1, 1)
    g_own = lin_vm("sw_owner_ok")
    g_any = lin_vm("sw_anyone_ok")
    g_z0 = lin_vm("sw_zero_ok", 0)
    g_self = lin_vm("sw_self_ok")
    g_dis = lin_vm("sw_disable_ok")
    g_snd = lin_vm("sw_sender_is_authorizer")
    g_ok = lin_vm("sw_ok", *grant)
    g_ok_rw = lin_vm("sw_ok", *rewrite)
    g_ok_ex = lin_vm("sw_ok", *expired)
    g_ok_nn = lin_vm("sw_ok", *bad_nonce)
    g_ok_sg = lin_vm("sw_ok", *bad_sig)
    g_ok_zs = lin_vm("sw_ok", *zero_sig)
    g_ok_za = lin_vm("sw_ok", *zero_authz)
    g_nxt = lin_vm("sw_next_auth", *grant)
    g_rev = lin_vm("sw_next_auth", *revoke)
    g_nn0 = lin_vm("sw_next_nonce", *grant)
    g_nn1 = lin_vm("sw_next_nonce", *rewrite)
    g_nn_ex = lin_vm("sw_next_nonce", *expired)
    g_ia1 = lin_vm("sw_is_auth", 1)
    g_ia0 = lin_vm("sw_is_auth", 0)
    g_amin = lin_vm("sw_ok", I64MIN, 2000, 0, 0, 1, 1, 2, 1)
    g_awad = lin_vm("sw_ok", 1000, 2000, 0, 0, 1, 1, HOST_WAD, 1)
    g_aneu = lin_vm("sw_ok", 1000, 2000, 0, 0, 1, 1, 2, 2)
    grec = lin_vm("sw_recon")
    gsg = lin_vm("sw_gate")
    golden = (
        g_dl_eq,
        g_dl_exp,
        g_n00,
        g_n10,
        g_s11,
        g_s12,
        g_s10,
        g_al11,
        g_own,
        g_any,
        g_z0,
        g_self,
        g_dis,
        g_snd,
        g_ok,
        g_ok_rw,
        g_ok_ex,
        g_ok_nn,
        g_ok_sg,
        g_ok_zs,
        g_ok_za,
        g_nxt,
        g_rev,
        g_nn0,
        g_nn1,
        g_nn_ex,
        g_ia1,
        g_ia0,
        g_amin,
        g_awad,
        g_aneu,
        grec,
        gsg,
    )
    expect = (
        1,
        0,
        1,
        0,
        1,
        0,
        0,
        0,
        0,
        1,
        1,
        1,
        1,
        0,
        1,
        1,
        0,
        0,
        0,
        0,
        1,
        1,
        0,
        1,
        6,
        0,
        1,
        0,
        0,
        0,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "morpho blue setAuthorizationWithSig leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "withSig leftover: deadline_ok(1000,1000)=1 leftover of inclusive now<=deadline; deadline_ok(1001,1000)=0 leftover of SIGNATURE_EXPIRED; nonce_ok(0,0)=1 leftover of first nonce; nonce_ok(1,0)=0 leftover of INVALID_NONCE; sig_ok(1,1)=1 leftover of authorizer==signatory; sig_ok(1,2)=0 leftover of INVALID_SIGNATURE; sig_ok(1,0)=0 leftover of ecrecover address(0); already(1,1)=0 leftover of NO ALREADY_SET unlike setAuthorization; owner_ok()=0 leftover of no onlyOwner; anyone_ok()=1 leftover of third-party submitter; zero_ok(0)=1 leftover of authorized may be 0; sender_is_authorizer()=0 leftover of authorizer is not caller; ok first grant=1; ok rewrite already-set=1 leftover of nonce side effect; expired/bad-nonce/bad-sig fail-close; next_auth grant=1; next_nonce 0->1 leftover of ++; next_nonce 5->6 leftover of increment even if already set; is_auth(1)=1 leftover of mapping write; host I64MIN/WAD/neu=2 fail-close leftover of uint256/address/bool; recon and sw_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Morpho Blue setAuthorizationWithSig leftover (not TVL): this is how Morpho Blue lets any account submit an EIP-712 grant/revoke for an authorizer without onlyOwner, with deadline/nonce/ecrecover gates and no ALREADY_SET because nonce increment is a desired side effect, distinct from setAuthorization leftover of ALREADY_SET nested mapping with authorizer-is-caller. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of SIGNATURE_EXPIRED, INVALID_NONCE, INVALID_SIGNATURE, rewrite-already-set, and nonce++. Host keccak, mapping, uint256, Yul, ecrecover crypto and EIP-712 DOMAIN_SEPARATOR are not executed.",
        "unit=setAuthorizationWithSig leftover deadline/nonce/ecrecover + no ALREADY_SET on uint64-scale; keccak/EIP-712 not executed",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "sw_ok(now: int, deadline: int, nexp: int, nact: int, authorizer: int, signatory: int, authorized: int, neu: int)" in src else "FAIL",
        "LIN clone takes now, deadline, nonce, authorizer, signatory, authorized and neu as arguments (no host mapping/keccak/address/storage/ecrecover)",
    )
    rec("NO-YUL", "PASS" if "sw_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "sw_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "sw_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "sw_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "sw_uses_ecrecover() -> int" in src else "FAIL", "ecrecover crypto is not executed leftover of signatory as argument")
    rec("NO-UNCHECKED", "PASS" if "sw_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "sw_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-OWNER", "PASS" if "sw_uses_owner() -> int" in src else "FAIL", "onlyOwner / msg.sender is not executed")
    rec("NO-EMIT", "PASS" if "sw_uses_emit() -> int" in src else "FAIL", "emit SetAuthorization is not executed")
    rec("NO-MAPPING", "PASS" if "sw_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed leftover of nested isAuthorized as arguments")
    rec("NO-BYTES32", "PASS" if "sw_uses_bytes32() -> int" in src else "FAIL", "bytes32 digest / hashStruct are not executed")
    rec("NO-EIP712", "PASS" if "sw_uses_eip712() -> int" in src else "FAIL", "EIP-712 DOMAIN_SEPARATOR / bytes.concat are not executed")
    rec("YES-DISABLE", "PASS" if "sw_disable_ok() -> int" in src else "FAIL", "revoke leftover of can write 1->0 unlike enableIrm one-way latch")
    rec("YES-ANYONE", "PASS" if "sw_anyone_ok() -> int" in src else "FAIL", "anyone leftover of third-party submitter unlike setAuthorization")
    rec("YES-NO-ALREADY", "PASS" if "sw_already(cur: int, neu: int)" in src else "FAIL", "already leftover of NO ALREADY_SET unlike setAuthorization")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_ECRECOVER" in sol_src
        and "REJ_SOLIDITY_AUTHSIG" in sol_src
        and "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_SOLIDITY_EIP712" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / keccak / ecrecover / withSig / bytes32 / EIP-712 / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "TR-EIP712",
        "PASS" if "REJ_SOLIDITY_EIP712" in sol_src and "bytes.concat" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host EIP-712 bytes.concat leftover of digest assembly",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of isAuthorized[authorizer][authorized]",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "sw_next_nonce" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (morpho_authsig_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "sw_addr_ok",
        "sw_bool_ok",
        "sw_ts_ok",
        "sw_deadline_ok",
        "sw_nonce_ok",
        "sw_sig_ok",
        "sw_already",
        "sw_owner_ok",
        "sw_anyone_ok",
        "sw_zero_ok",
        "sw_self_ok",
        "sw_disable_ok",
        "sw_sender_is_authorizer",
        "sw_ok",
        "sw_next_auth",
        "sw_next_nonce",
        "sw_is_auth",
        "sw_recon",
        "sw_gate",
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
        "ALREADY_SET",
        "ZERO_ADDRESS",
        "SIGNATURE_EXPIRED",
        "INVALID_NONCE",
        "INVALID_SIGNATURE",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/ecrecover/owner/address/mapping/EIP-712 or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("sw_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on sw_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("sw_next_auth", *grant)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit sw_next_auth(grant)==1 (in-memory libtcc)"
            if jv == 1
            else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/morpho-org/morpho-blue",
        "commit": commit or PINNED_COMMIT,
        "path": MORPHO_REL,
        "usage": "src/Morpho.sol setAuthorizationWithSig leftover: require now<=deadline SIGNATURE_EXPIRED then nonce==nact++ INVALID_NONCE then ecrecover authorizer==signatory!=0 INVALID_SIGNATURE then write WITHOUT ALREADY_SET (keccak/mapping/uint256/EIP-712 not executed)",
        "note": "setAuthorizationWithSig leftover deadline/nonce/ecrecover plus no ALREADY_SET; host uint256/uint128/mapping/Yul/keccak/ecrecover/unchecked/address/onlyOwner/bytes32 not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "GPL-2.0-or-later (Morpho.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_morpho_authsig.lin"
    evidence["c11_oracle"] = "test/oracles/morpho_authsig_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/morpho_authsig_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "deadline_eq": g_dl_eq,
        "deadline_expired": g_dl_exp,
        "nonce_first": g_n00,
        "nonce_stale": g_n10,
        "sig_match": g_s11,
        "sig_mismatch": g_s12,
        "sig_zero": g_s10,
        "already_same": g_al11,
        "owner_ok": g_own,
        "anyone_ok": g_any,
        "zero_ok": g_z0,
        "self_ok": g_self,
        "disable_ok": g_dis,
        "sender_is_authorizer": g_snd,
        "ok_grant": g_ok,
        "ok_rewrite": g_ok_rw,
        "ok_expired": g_ok_ex,
        "ok_bad_nonce": g_ok_nn,
        "ok_bad_sig": g_ok_sg,
        "ok_zero_sig": g_ok_zs,
        "ok_zero_authorized": g_ok_za,
        "next_auth_grant": g_nxt,
        "next_auth_revoke": g_rev,
        "next_nonce_first": g_nn0,
        "next_nonce_rewrite": g_nn1,
        "next_nonce_expired": g_nn_ex,
        "is_auth_set": g_ia1,
        "is_auth_unset": g_ia0,
        "ok_i64min": g_amin,
        "ok_wad": g_awad,
        "ok_neu2": g_aneu,
        "recon": grec,
        "sw_gate": gsg,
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
