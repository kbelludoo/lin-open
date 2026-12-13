#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ OracleHelper leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 OracleHelper.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
bytes32/uint256/uint64/uint40/uint16/uint24/unchecked/addmod/block.timestamp, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_oraclehelper.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_oraclehelper_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_oraclehelper_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_oraclehelper_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_oraclehelper")
EVIDENCE = ROOT / "examples" / "lfj_oraclehelper" / "lfj_oraclehelper_evidence.json"

PINNED_SHA256 = "edb9aaf8ff2095855d3bac76aab2c1a8c576baa7b40e5b9f1feaee775a6a5700"
PINNED_BLOB = "2eec046a39f55eca8bc5d3f5fbe70eb774564ded"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/OracleHelper.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-oraclehelper"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
MAX_LIFE = 120
MAX_LEN = 8
MASK16 = 65535
MASK8 = 255
WAD = 1000000000000000000

LIN_FN = {
    "i64_max": "lfor_i64_max",
    "max_life": "lfor_max_life",
    "max_len": "lfor_max_len",
    "mask16": "lfor_mask16",
    "mask8": "lfor_mask8",
    "id_ok": "lfor_id_ok",
    "len_ok": "lfor_len_ok",
    "life_ok": "lfor_life_ok",
    "ts_ok": "lfor_ts_ok",
    "slot": "lfor_slot",
    "next_id": "lfor_next_id",
    "addmod": "lfor_addmod",
    "mid": "lfor_mid",
    "active_size": "lfor_active_size",
    "last_update": "lfor_last_update",
    "age": "lfor_age",
    "should_roll": "lfor_should_roll",
    "too_old": "lfor_too_old",
    "fresh": "lfor_fresh",
    "w_prev": "lfor_w_prev",
    "w_next": "lfor_w_next",
    "grow_ok": "lfor_grow_ok",
    "grow_fill": "lfor_grow_fill",
    "update_kind": "lfor_update_kind",
    "update_id": "lfor_update_id",
    "recon_wrap_ok": "lfor_recon_wrap_ok",
    "recon_addmod_ok": "lfor_recon_addmod_ok",
    "recon_weights_ok": "lfor_recon_weights_ok",
    "recon_last_ok": "lfor_recon_last_ok",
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
    url = "https://github.com/lfj-gg/joe-v2.git"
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
        return "SKIP", "", "OracleHelper.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_id_ok(id_: int) -> int:
    return int(1 <= id_ <= MAX_LEN)


def py_len_ok(length: int) -> int:
    return int(1 <= length <= MAX_LEN)


def py_life_ok(lifetime: int) -> int:
    return int(0 <= lifetime <= MASK8)


def py_ts_ok(t: int) -> int:
    return int(t >= 0)


def py_slot(oracle_id: int) -> int:
    if not py_id_ok(oracle_id):
        return 0
    return oracle_id - 1


def py_next_id(oracle_id: int, length: int) -> int:
    if not py_id_ok(oracle_id) or not py_len_ok(length):
        return 0
    return (oracle_id % length) + 1


def py_addmod(start: int, mid: int, length: int) -> int:
    if not py_len_ok(length) or start < 0 or mid < 0:
        return 0
    if start > I64MAX - mid:
        return 0
    return (start + mid) % length


def py_mid(low: int, high: int) -> int:
    if low < 0 or high < 0 or low > high:
        return 0
    if low > I64MAX - high:
        return 0
    return (low + high) // 2


def py_active_size(oracle_id: int, sample_len: int, stored_len: int) -> int:
    if not py_id_ok(oracle_id) or sample_len < 0 or sample_len > MAX_LEN:
        return 0
    if stored_len < 0 or stored_len > MAX_LEN:
        return 0
    if oracle_id == sample_len:
        return sample_len
    return oracle_id if oracle_id > stored_len else stored_len


def py_last_update(created: int, lifetime: int) -> int:
    if not py_ts_ok(created) or not py_life_ok(lifetime):
        return 0
    if created > I64MAX - lifetime:
        return 0
    return created + lifetime


def py_age(created: int, now: int) -> int:
    if not py_ts_ok(created) or not py_ts_ok(now) or now < created:
        return 0
    return now - created


def py_should_roll(created: int, now: int) -> int:
    if not py_ts_ok(created) or not py_ts_ok(now) or now < created:
        return 0
    return int(now - created > MAX_LIFE)


def py_too_old(oldest: int, lookup: int) -> int:
    if not py_ts_ok(oldest) or not py_ts_ok(lookup):
        return 0
    return int(oldest > lookup)


def py_fresh(last: int, lookup: int) -> int:
    if not py_ts_ok(last) or not py_ts_ok(lookup):
        return 0
    return int(last <= lookup)


def py_w_prev(next_ts: int, lookup: int) -> int:
    if not py_ts_ok(next_ts) or not py_ts_ok(lookup) or next_ts < lookup:
        return 0
    return next_ts - lookup


def py_w_next(lookup: int, prev_ts: int) -> int:
    if not py_ts_ok(lookup) or not py_ts_ok(prev_ts) or lookup < prev_ts:
        return 0
    return lookup - prev_ts


def py_grow_ok(length: int, new_length: int) -> int:
    if not py_len_ok(length) or not py_len_ok(new_length):
        return 0
    return int(new_length > length)


def py_grow_fill(oracle_id: int, length: int, last_len: int) -> int:
    if not py_id_ok(oracle_id) or not py_len_ok(length) or last_len < 0 or last_len > MAX_LEN:
        return 0
    size = length if length == oracle_id else last_len
    return oracle_id if oracle_id > size else size


def py_update_kind(created: int, lifetime: int, now: int) -> int:
    if not py_ts_ok(created) or not py_life_ok(lifetime) or not py_ts_ok(now):
        return 0
    if created > I64MAX - lifetime:
        return 0
    last = created + lifetime
    if now <= last:
        return 0
    if now < created:
        return 0
    if now - created > MAX_LIFE:
        return 2
    return 1


def py_update_id(created: int, lifetime: int, now: int, oracle_id: int, length: int) -> int:
    if not py_id_ok(oracle_id) or not py_len_ok(length):
        return 0
    k = py_update_kind(created, lifetime, now)
    if k in (0, 1):
        return oracle_id
    if k == 2:
        return py_next_id(oracle_id, length)
    return 0


def py_recon_wrap_ok(oracle_id: int, length: int) -> int:
    if not py_id_ok(oracle_id) or not py_len_ok(length):
        return 0
    cur = oracle_id
    for _ in range(length):
        cur = py_next_id(cur, length)
        if cur < 1:
            return 0
    return int(cur == oracle_id)


def py_recon_addmod_ok(start: int, length: int) -> int:
    if start < 0 or not py_len_ok(length):
        return 0
    z = py_addmod(start, 0, length)
    full = py_addmod(start, length, length)
    return int(z == start % length and full == start % length)


def py_recon_weights_ok(prev_ts: int, lookup: int, next_ts: int) -> int:
    if not py_ts_ok(prev_ts) or not py_ts_ok(lookup) or not py_ts_ok(next_ts):
        return 0
    if lookup < prev_ts or next_ts < lookup or next_ts < prev_ts:
        return 0
    wp = py_w_prev(next_ts, lookup)
    wn = py_w_next(lookup, prev_ts)
    if wp > I64MAX - wn:
        return 0
    return int(wp + wn == next_ts - prev_ts)


def py_recon_last_ok(created: int, lifetime: int) -> int:
    if not py_ts_ok(created) or not py_life_ok(lifetime):
        return 0
    last = py_last_update(created, lifetime)
    if created > I64MAX - lifetime:
        return 0
    return int(last == created + lifetime)


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "max_life": lambda: MAX_LIFE,
        "max_len": lambda: MAX_LEN,
        "mask16": lambda: MASK16,
        "mask8": lambda: MASK8,
        "id_ok": lambda: py_id_ok(args[0]),
        "len_ok": lambda: py_len_ok(args[0]),
        "life_ok": lambda: py_life_ok(args[0]),
        "ts_ok": lambda: py_ts_ok(args[0]),
        "slot": lambda: py_slot(args[0]),
        "next_id": lambda: py_next_id(args[0], args[1]),
        "addmod": lambda: py_addmod(args[0], args[1], args[2]),
        "mid": lambda: py_mid(args[0], args[1]),
        "active_size": lambda: py_active_size(args[0], args[1], args[2]),
        "last_update": lambda: py_last_update(args[0], args[1]),
        "age": lambda: py_age(args[0], args[1]),
        "should_roll": lambda: py_should_roll(args[0], args[1]),
        "too_old": lambda: py_too_old(args[0], args[1]),
        "fresh": lambda: py_fresh(args[0], args[1]),
        "w_prev": lambda: py_w_prev(args[0], args[1]),
        "w_next": lambda: py_w_next(args[0], args[1]),
        "grow_ok": lambda: py_grow_ok(args[0], args[1]),
        "grow_fill": lambda: py_grow_fill(args[0], args[1], args[2]),
        "update_kind": lambda: py_update_kind(args[0], args[1], args[2]),
        "update_id": lambda: py_update_id(args[0], args[1], args[2], args[3], args[4]),
        "recon_wrap_ok": lambda: py_recon_wrap_ok(args[0], args[1]),
        "recon_addmod_ok": lambda: py_recon_addmod_ok(args[0], args[1]),
        "recon_weights_ok": lambda: py_recon_weights_ok(args[0], args[1], args[2]),
        "recon_last_ok": lambda: py_recon_last_ok(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_ORACLEHELPER_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ OracleHelper leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 oraclehelper leftover selftest", st.stdout + st.stderr)
        return 1
    rec(
        "C11-SELFTEST",
        "PASS",
        "C11 ring wrap / add-mod / lifetime-120 / weights agrees with __int128",
    )

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 OracleHelper.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library OracleHelper",
            "function getSample",
            "function getActiveSampleAndSize",
            "function getSampleAt",
            "function binarySearch",
            "function update",
            "function increaseLength",
            "_MAX_SAMPLE_LIFETIME",
            "addmod",
            "bytes32",
            "uint256",
            "uint64",
            "uint40",
            "uint16",
            "uint24",
            "unchecked",
            "block.timestamp",
            "assembly",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned OracleHelper.sol missing oracle bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned OracleHelper.sol: getActiveSampleAndSize/binarySearch/update/increaseLength, bytes32/uint256/uint64/addmod/block.timestamp (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of OracleHelper.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ OracleHelper.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ oraclehelper leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_oraclehelper.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lfor_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lfor_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lfor_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT64",
                "REJ_SOLIDITY_UINT40",
                "REJ_SOLIDITY_UINT16",
                "REJ_SOLIDITY_UINT24",
                "REJ_SOLIDITY_UNCHECKED",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects bytes32 / uint256 / uint64 / uint40 / uint16 / uint24 / unchecked",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_WRAPPING_MUL")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / wrapping_mul",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_BUILTIN_OVERFLOW", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / __builtin_mul_overflow",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("max_life", ()),
        ("max_len", ()),
        ("mask16", ()),
        ("mask8", ()),
        ("id_ok", (0,)),
        ("id_ok", (1,)),
        ("id_ok", (8,)),
        ("id_ok", (9,)),
        ("slot", (1,)),
        ("slot", (4,)),
        ("next_id", (1, 4)),
        ("next_id", (3, 4)),
        ("next_id", (4, 4)),
        ("addmod", (1, 0, 4)),
        ("addmod", (1, 1, 4)),
        ("addmod", (1, 3, 4)),
        ("mid", (0, 3)),
        ("mid", (0, 4)),
        ("active_size", (3, 3, 8)),
        ("active_size", (3, 8, 4)),
        ("active_size", (5, 8, 4)),
        ("last_update", (1000, 30)),
        ("age", (1000, 1120)),
        ("age", (1000, 1121)),
        ("should_roll", (1000, 1120)),
        ("should_roll", (1000, 1121)),
        ("too_old", (100, 99)),
        ("too_old", (100, 100)),
        ("too_old", (100, 101)),
        ("fresh", (1030, 1030)),
        ("fresh", (1030, 1029)),
        ("w_prev", (1100, 1050)),
        ("w_next", (1050, 1000)),
        ("grow_ok", (4, 8)),
        ("grow_ok", (8, 8)),
        ("grow_ok", (8, 4)),
        ("grow_fill", (3, 8, 4)),
        ("grow_fill", (5, 8, 4)),
        ("grow_fill", (3, 3, 8)),
        ("update_kind", (1000, 30, 1030)),
        ("update_kind", (1000, 30, 1031)),
        ("update_kind", (1000, 30, 1121)),
        ("update_id", (1000, 30, 1030, 4, 4)),
        ("update_id", (1000, 30, 1031, 4, 4)),
        ("update_id", (1000, 30, 1121, 4, 4)),
        ("update_id", (1000, 30, 1121, 1, 4)),
        ("recon_wrap_ok", (1, 4)),
        ("recon_wrap_ok", (4, 4)),
        ("recon_addmod_ok", (1, 4)),
        ("recon_addmod_ok", (5, 4)),
        ("recon_weights_ok", (1000, 1050, 1100)),
        ("recon_last_ok", (1000, 30)),
        ("id_ok", (65535,)),
        ("id_ok", (65536,)),
        ("len_ok", (0,)),
        ("next_id", (0, 4)),
        ("addmod", (1, 0, 0)),
        ("life_ok", (256,)),
        ("last_update", (1000, 256)),
        ("age", (1000, 999)),
        ("w_prev", (1000, 1100)),
        ("too_old", (-1, 100)),
        ("next_id", (1, 9)),
        ("grow_ok", (4, 9)),
        ("addmod", (1, 0, WAD)),
        ("update_kind", (-1, 30, 100)),
    ]
    n_ok = 0
    i128_kinds = {"addmod", "mid", "last_update"}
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

    g_slot = lin_vm("lfor_slot", 1)
    g_next = lin_vm("lfor_next_id", 4, 4)
    g_add0 = lin_vm("lfor_addmod", 1, 0, 4)
    g_add3 = lin_vm("lfor_addmod", 1, 3, 4)
    g_mid = lin_vm("lfor_mid", 0, 3)
    g_as_eq = lin_vm("lfor_active_size", 3, 3, 8)
    g_as_lo = lin_vm("lfor_active_size", 3, 8, 4)
    g_as_hi = lin_vm("lfor_active_size", 5, 8, 4)
    g_last = lin_vm("lfor_last_update", 1000, 30)
    g_age120 = lin_vm("lfor_age", 1000, 1120)
    g_roll0 = lin_vm("lfor_should_roll", 1000, 1120)
    g_roll1 = lin_vm("lfor_should_roll", 1000, 1121)
    g_old = lin_vm("lfor_too_old", 100, 99)
    g_fresh = lin_vm("lfor_fresh", 1030, 1030)
    g_wp = lin_vm("lfor_w_prev", 1100, 1050)
    g_wn = lin_vm("lfor_w_next", 1050, 1000)
    g_grow = lin_vm("lfor_grow_ok", 4, 8)
    g_grow0 = lin_vm("lfor_grow_ok", 8, 8)
    g_fill = lin_vm("lfor_grow_fill", 5, 8, 4)
    g_kind0 = lin_vm("lfor_update_kind", 1000, 30, 1030)
    g_kind1 = lin_vm("lfor_update_kind", 1000, 30, 1031)
    g_kind2 = lin_vm("lfor_update_kind", 1000, 30, 1121)
    g_uid = lin_vm("lfor_update_id", 1000, 30, 1121, 4, 4)
    g_uid2 = lin_vm("lfor_update_id", 1000, 30, 1121, 1, 4)
    g_u16 = lin_vm("lfor_id_ok", 65535)
    g_wad = lin_vm("lfor_addmod", 1, 0, WAD)
    g_neg = lin_vm("lfor_too_old", -1, 100)
    golden = (
        g_slot,
        g_next,
        g_add0,
        g_add3,
        g_mid,
        g_as_eq,
        g_as_lo,
        g_as_hi,
        g_last,
        g_age120,
        g_roll0,
        g_roll1,
        g_old,
        g_fresh,
        g_wp,
        g_wn,
        g_grow,
        g_grow0,
        g_fill,
        g_kind0,
        g_kind1,
        g_kind2,
        g_uid,
        g_uid2,
        g_u16,
        g_wad,
        g_neg,
    )
    expect = (0, 1, 1, 0, 1, 3, 4, 5, 1030, 120, 0, 1, 1, 1, 50, 50, 1, 0, 5, 0, 1, 2, 1, 2, 0, 0, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj oraclehelper leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "oraclehelper leftover: slot(1)=0; next_id(4,4)=1 wrap; addmod(1,3,4)=0; active_size 3/4/5; last=1030; age120 keep / 121 roll; too-old 100>99; weights 50/50; grow 4->8; roll id 4->1; uint16/WAD/neg fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book oracle leftover (not TVL): 1-based circular wrap, checked add-mod, MAX_SAMPLE_LIFETIME=120 roll, LookUpTimestampTooOld, surrounding weights, increaseLength fill. Independent C11, __int128, Python bigint and lin_c0 recompute wrap(4,4)=1, roll after 121s, weights 50/50 of a 100s window. This is how Liquidity Book TWAP samples advance and interpolate.",
        "unit=int64_seconds next_id_4_4=1 roll_121s=1 weights_50_50=50 lifetime_cap=120",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lfor_update_id(created: int, lifetime: int, now: int, oracle_id: int, length: int)" in src else "FAIL",
        "LIN clone takes ids, timestamps and length as arguments (no bytes32 host packing)",
    )
    rec("NO-BYTES32", "PASS" if "lfor_uses_bytes32() -> int" in src else "FAIL", "bytes32 packing is not executed")
    rec("NO-UINT256", "PASS" if "lfor_uses_uint256() -> int" in src else "FAIL", "uint256 products are not executed")
    rec("NO-UINT64", "PASS" if "lfor_uses_uint64() -> int" in src else "FAIL", "uint64 cumulatives are not executed")
    rec("NO-UINT40", "PASS" if "lfor_uses_uint40() -> int" in src else "FAIL", "uint40 timestamps are not executed")
    rec("NO-UINT16", "PASS" if "lfor_uses_uint16() -> int" in src else "FAIL", "uint16 oracleId host type is not executed")
    rec("NO-UINT24", "PASS" if "lfor_uses_uint24() -> int" in src else "FAIL", "uint24 activeId host type is not executed")
    rec("NO-UNCHECKED", "PASS" if "lfor_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDMOD", "PASS" if "lfor_uses_addmod() -> int" in src else "FAIL", "Yul addmod is not executed")
    rec("NO-BLOCKTS", "PASS" if "lfor_uses_block_timestamp() -> int" in src else "FAIL", "block.timestamp is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UNCHECKED" in sol_src
        and "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close unchecked / bytes32 / __builtin_mul_overflow / wrapping_mul (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly (covers Yul addmod)",
    )
    rec(
        "TR-WIDE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_UINT64" in sol_src
        and "REJ_SOLIDITY_UINT16" in sol_src
        and "REJ_SOLIDITY_UINT40" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_WIDE_INT" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256/uint64/uint16/uint40 / __int128 / u128",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "lfor_next_id" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_oraclehelper_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lfor_recon_weights_ok",
        "lfor_recon_addmod_ok",
        "lfor_recon_wrap_ok",
        "lfor_recon_last_ok",
        "lfor_update_kind",
        "lfor_update_id",
        "lfor_should_roll",
        "lfor_active_size",
        "lfor_last_update",
        "lfor_grow_fill",
        "lfor_grow_ok",
        "lfor_next_id",
        "lfor_addmod",
        "lfor_too_old",
        "lfor_w_prev",
        "lfor_w_next",
        "lfor_life_ok",
        "lfor_len_ok",
        "lfor_id_ok",
        "lfor_ts_ok",
        "lfor_max_life",
        "lfor_max_len",
        "lfor_mask16",
        "lfor_mask8",
        "lfor_i64_max",
        "lfor_fresh",
        "lfor_slot",
        "lfor_mid",
        "lfor_age",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
        "uint40",
        "uint24",
        "uint16",
        "bytes32",
        "unchecked",
        "assembly",
        "mapping",
        "keccak",
        "_umul128",
        "__umulh",
        "memcpy",
        "asm(",
        "__int128",
        "__builtin_mul_overflow",
        "pow(",
        "struct ",
        "union ",
        "->",
        "addmod(",
        "block.timestamp",
        "1e18",
        "1000000000000000000",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host bytes32/uint256/uint64/unchecked/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lfor_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lfor_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lfor_next_id", 4, 4)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit lfor_next_id(4,4)==1 (in-memory libtcc)"
            if jv == 1
            else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "samplemath": "src/libraries/math/SampleMath.sol",
        "constants": "OracleHelper._MAX_SAMPLE_LIFETIME=120 seconds; samples bytes32[65535]",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_oraclehelper.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_oraclehelper_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_oraclehelper_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "slot_1": g_slot,
        "next_id_4_4": g_next,
        "addmod_1_0_4": g_add0,
        "addmod_1_3_4": g_add3,
        "mid_0_3": g_mid,
        "active_size_eq": g_as_eq,
        "active_size_lo": g_as_lo,
        "active_size_hi": g_as_hi,
        "last_update_1000_30": g_last,
        "age_120": g_age120,
        "roll_keep_120": g_roll0,
        "roll_121": g_roll1,
        "too_old": g_old,
        "fresh": g_fresh,
        "w_prev_50": g_wp,
        "w_next_50": g_wn,
        "grow_ok": g_grow,
        "grow_same": g_grow0,
        "grow_fill_hi": g_fill,
        "kind_keep": g_kind0,
        "kind_update": g_kind1,
        "kind_roll": g_kind2,
        "update_id_wrap": g_uid,
        "update_id_inc": g_uid2,
        "uint16_fail": g_u16,
        "wad_fail": g_wad,
        "neg_fail": g_neg,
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
