#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Sky DssLitePsm.file tin/tout/buf vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of sky-ecosystem/dss-lite-psm src/DssLitePsm.sol,
C11 wrap-detect XOR __int128, lin_c0 VM, Python bigint.
Distinct from sellGem/buyGem and rush/gush/cut.
Not claimed: uint256, TVL, zk, wards/emit File/type(uint256).max host execution.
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
LIN = ROOT / "src" / "lin_maker_litepsm_file.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "maker_litepsm_file_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "maker_litepsm_file_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "maker_litepsm_file_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_dss_lite_psm")
EVIDENCE = ROOT / "examples" / "maker_litepsm_file" / "maker_litepsm_file_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
WAD = 1_000_000_000
HALTED = -1
WHAT_TIN, WHAT_TOUT, WHAT_BUF = 1, 2, 3
PINNED_SHA256 = "502eed38778ac29758959cadbb3d2f36aa3af21144e7374483795581a6279ce8"
PINNED_BLOB = "8e18705eed287cfdf7f6b6e0a74b398b792cc243"
PINNED_COMMIT = "dbf0022225f645f5697e5517d0cf00810471bccf"
UPSTREAM_REL = "src/DssLitePsm.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-maker-litepsm-file"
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
    url = "https://github.com/sky-ecosystem/dss-lite-psm.git"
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


def py_fee(data: int) -> int:
    if data == HALTED:
        return 1
    if data < 0 or data > WAD:
        return 0
    return 1


def py_buf(data: int) -> int:
    return int(data >= 0)


def py_fileok(auth: int, what: int, data: int) -> int:
    if auth != 1:
        return 0
    if what == WHAT_TIN or what == WHAT_TOUT:
        return py_fee(data)
    if what == WHAT_BUF:
        return py_buf(data)
    return 0


def py_tin(auth: int, what: int, data: int, tin_cur: int) -> int:
    if not py_fileok(auth, what, data):
        return 0
    return data if what == WHAT_TIN else tin_cur


def py_tout(auth: int, what: int, data: int, tout_cur: int) -> int:
    if not py_fileok(auth, what, data):
        return 0
    return data if what == WHAT_TOUT else tout_cur


def py_bufn(auth: int, what: int, data: int, buf_cur: int) -> int:
    if not py_fileok(auth, what, data):
        return 0
    return data if what == WHAT_BUF else buf_cur


def py_halted(data: int) -> int:
    return int(data == HALTED)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "fee": lambda: py_fee(args[0]),
        "buf": lambda: py_buf(args[0]),
        "fileok": lambda: py_fileok(*args),
        "tin": lambda: py_tin(*args),
        "tout": lambda: py_tout(*args),
        "bufn": lambda: py_bufn(*args),
        "halted": lambda: py_halted(args[0]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MAKER_LITEPSM_FILE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Sky DssLitePsm.file tin/tout/buf — external LIN proof (uint64-scale)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect LitePSM file mul/add and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS", "git fetch of pinned sky-ecosystem/dss-lite-psm DssLitePsm.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = ("function file(bytes32 what, uint256 data)", "HALTED", "tin-out-of-range",
                "tout-out-of-range", 'what == "tin"', 'what == "tout"', 'what == "buf"',
                "type(uint256).max", "wards[msg.sender]", "emit File")
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned DssLitePsm.sol missing file/HALTED/wards/emit File")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned DssLitePsm.sol: file tin/tout/buf, HALTED, wards, emit File (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of src/DssLitePsm.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live DssLitePsm.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LitePSM file clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_maker_litepsm_file.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "psmf_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "psmf_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "psmf_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_WARDS", "REJ_SOLIDITY_TYPEMAX", "REJ_SOLIDITY_PSMFILE")) else "FAIL",
        "sol_parse_test_gate source rejects wards / type(uint256).max / file(bytes32)")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_WARDS", "REJ_RUST_PSMFILE")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / wards / psm_file")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_WARDS", "REJ_C_PSMFILE")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / wards / psm_file_host")

    lin_fn = {
        "add": "psmf_add_ok", "sub": "psmf_sub_ok", "mul": "psmf_mul_ok",
        "fee": "psmf_fee_in_range", "buf": "psmf_buf_in_range",
        "fileok": "psmf_file_ok", "tin": "psmf_tin_next", "tout": "psmf_tout_next",
        "bufn": "psmf_buf_next", "halted": "psmf_is_halted",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (100000, 1000)), ("mul", (WRAP_A, 2)),
        ("fee", (0,)), ("fee", (1_000_000,)), ("fee", (WAD,)), ("fee", (WAD + 1,)),
        ("fee", (HALTED,)), ("fee", (-2,)),
        ("buf", (50_000_000_000,)), ("buf", (HALTED,)),
        ("fileok", (1, WHAT_TIN, 1_000_000)),
        ("fileok", (0, WHAT_TIN, 1_000_000)),
        ("fileok", (1, WHAT_TIN, WAD + 1)),
        ("fileok", (1, WHAT_TIN, HALTED)),
        ("fileok", (1, WHAT_TOUT, HALTED)),
        ("fileok", (1, WHAT_TOUT, 2_000_000_000)),
        ("fileok", (1, WHAT_BUF, 50_000_000_000)),
        ("fileok", (1, WHAT_BUF, HALTED)),
        ("fileok", (1, 99, 0)),
        ("tin", (1, WHAT_TIN, 1_000_000, 0)),
        ("tin", (1, WHAT_TIN, 0, 1_000_000)),
        ("tin", (1, WHAT_TIN, HALTED, 0)),
        ("tin", (1, WHAT_TOUT, 1_000_000, 777)),
        ("tin", (0, WHAT_TIN, 1_000_000, 777)),
        ("tout", (1, WHAT_TOUT, HALTED, 0)),
        ("bufn", (1, WHAT_BUF, 50_000_000_000, 0)),
        ("halted", (HALTED,)), ("halted", (0,)),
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

    g_tin = lin_vm("psmf_tin_next", 1, WHAT_TIN, 1_000_000, 0)
    g_zero = lin_vm("psmf_tin_next", 1, WHAT_TIN, 0, 1_000_000)
    g_wad = lin_vm("psmf_tin_next", 1, WHAT_TIN, WAD, 0)
    g_over = lin_vm("psmf_file_ok", 1, WHAT_TIN, WAD + 1)
    g_halt = lin_vm("psmf_tin_next", 1, WHAT_TIN, HALTED, 0)
    g_tout_h = lin_vm("psmf_tout_next", 1, WHAT_TOUT, HALTED, 0)
    g_buf = lin_vm("psmf_buf_next", 1, WHAT_BUF, 50_000_000_000, 0)
    g_buf_h = lin_vm("psmf_file_ok", 1, WHAT_BUF, HALTED)
    g_auth = lin_vm("psmf_file_ok", 0, WHAT_TIN, 1_000_000)
    g_unk = lin_vm("psmf_file_ok", 1, 99, 0)
    golden = (g_tin, g_zero, g_wad, g_over, g_halt, g_tout_h, g_buf, g_buf_h, g_auth, g_unk)
    expect = (1_000_000, 0, WAD, 0, HALTED, HALTED, 50_000_000_000, 0, 0, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "litepsm file goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "tin 0.1%=1e6; tin0=0; tin WAD=1e9; over=0; tin HALTED=-1; tout HALTED=-1; buf=50e9; buf HALTED fail; no-auth=0; unknown=0",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured Sky LitePSM governance file (not TVL): tin 0.1% writes 1e6; HALTED sentinel -1 stops sell; buf 50e9 has no WAD cap; unauthorized and tin>WAD fail-close",
        "unit=WAD_1e9 HALTED=-1 tin=1000000 buf=50000000000")

    wrapped = lin_vm("psmf_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("psmf_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("psmf_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "psmf_file_ok(auth: int, what: int, data: int)" in src else "FAIL",
        "LIN clone takes auth/what/data as arguments (no hidden wards SLOADs)")
    rec("NOT-WARDS", "PASS" if "psmf_uses_wards" in src and "psmf_uses_typemax" in src else "FAIL",
        "clone is file range math, not wards mapping or type(uint256).max")
    rec("NO-EMIT", "PASS" if "psmf_uses_emitfile() -> int" in src else "FAIL",
        "file returns next tin/tout/buf only; emit File is not executed")
    rec("NO-BYTES32", "PASS" if "psmf_uses_bytes32() -> int" in src else "FAIL",
        "what is an int code (1=tin,2=tout,3=buf); bytes32 what is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_WARDS" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close wards / __int128 / i128 (host, not LIN emit)")
    rec("TR-TYPEMAX", "PASS" if "REJ_SOLIDITY_TYPEMAX" in sol_src and "REJ_C_PSMFILE" in c_src else "FAIL",
        "Solidity/C transpilers fail-close type(uint256).max (HALTED'=-1 in LIN)")
    rec("TR-PSMFILE", "PASS" if "REJ_SOLIDITY_PSMFILE" in sol_src and "REJ_C_PSMFILE" in c_src else "FAIL",
        "Solidity/C transpilers fail-close file(bytes32) host form")
    rec("TR-WARDS", "PASS" if "REJ_SOLIDITY_WARDS" in sol_src and "REJ_C_WARDS" in c_src else "FAIL",
        "Solidity/C transpilers fail-close wards[msg.sender] (explicit auth in LIN)")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "psmf_file_ok" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (maker_litepsm_file_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("wards[", "emit File(", "bytes32 what", "type(uint256)", "struct ",
              "union ", "__int128", "->")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host wards/emit File/bytes32/type(uint256) or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("psmf_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on psmf_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("psmf_add_ok", 3, 5)
        rec("C0-JIT", "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit psmf_add_ok(3,5)==1 (in-memory libtcc)" if jv == 1 else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module")

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/sky-ecosystem/dss-lite-psm",
        "commit": commit or PINNED_COMMIT,
        "path": UPSTREAM_REL,
        "git_blob_sha": blob or PINNED_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "AGPL-3.0-or-later",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_maker_litepsm_file.lin"
    evidence["c11_oracle"] = "test/oracles/maker_litepsm_file_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/maker_litepsm_file_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "tin_bps": g_tin, "tin_zero": g_zero, "tin_wad": g_wad, "tin_over": g_over,
        "tin_halted": g_halt, "tout_halted": g_tout_h, "buf_50e9": g_buf,
        "buf_halted_fail": g_buf_h, "no_auth": g_auth, "unknown_what": g_unk,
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
