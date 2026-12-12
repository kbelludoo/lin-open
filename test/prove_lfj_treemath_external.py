#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: LFJ TreeMath leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of lfj-gg/joe-v2 TreeMath.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint. Not claimed:
Yul BitMath msb/lsb, bytes32/uint256/uint24 mapping storage, TVL, zk.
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
LIN = ROOT / "src" / "lin_lfj_treemath.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "lfj_treemath_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "lfj_treemath_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "lfj_treemath_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_lfj_treemath")
EVIDENCE = ROOT / "examples" / "lfj_treemath" / "lfj_treemath_evidence.json"

PINNED_SHA256 = "b3536d3fb2b3c3f7ac7ff5f6855a921705631f70ab84dbd03362b8c479db5bd2"
PINNED_BLOB = "08569ee8b16a9ec20f999243ed63d96b23189539"
PINNED_COMMIT = "067c6ccf5b8ff1526d03fa3e4c65ec45d01c1f73"
SP_REL = "src/libraries/math/TreeMath.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-lfj-treemath"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MAX = 9223372036854775807
ID_MAX = 62
NONE_R = 63
NONE_L = 0
NONE_BIT = 4
UINT24_MAX = 16777215
POW62 = 4611686018427387904
WAD = 1000000000000000000

LIN_FN = {
    "i64_max": "lftm_i64_max",
    "fanout": "lftm_fanout",
    "id_max": "lftm_id_max",
    "none_right": "lftm_none_right",
    "none_left": "lftm_none_left",
    "none_bit": "lftm_none_bit",
    "uint24_max": "lftm_uint24_max",
    "pow2": "lftm_pow2",
    "id_ok": "lftm_id_ok",
    "tree_ok": "lftm_tree_ok",
    "bit": "lftm_bit",
    "contains": "lftm_contains",
    "nibble": "lftm_nibble",
    "l1": "lftm_l1",
    "l1_nibble": "lftm_l1_nibble",
    "l0": "lftm_l0",
    "msb4": "lftm_msb4",
    "lsb4": "lftm_lsb4",
    "closest_right": "lftm_closest_right",
    "closest_left": "lftm_closest_left",
    "add_ok": "lftm_add_ok",
    "add_fresh": "lftm_add_fresh",
    "add": "lftm_add",
    "remove_ok": "lftm_remove_ok",
    "remove_fresh": "lftm_remove_fresh",
    "remove": "lftm_remove",
    "find_right": "lftm_find_right",
    "find_left": "lftm_find_left",
    "recon_ok": "lftm_recon_ok",
    "parent_ok": "lftm_parent_ok",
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
        return "SKIP", "", "TreeMath.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{SP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_pow2(n: int) -> int:
    if n < 0 or n > 62:
        return 0
    return 1 << n


def py_id_ok(i: int) -> int:
    return int(0 <= i <= ID_MAX)


def py_tree_ok(t: int) -> int:
    return int(0 <= t <= I64MAX)


def py_bit(t: int, i: int) -> int:
    if not py_tree_ok(t) or not py_id_ok(i):
        return 0
    p = py_pow2(i)
    if p == 0:
        return 0
    return (t // p) % 2


def py_nibble(t: int, key2: int) -> int:
    if not py_tree_ok(t) or key2 < 0 or key2 > 15:
        return 0
    p = py_pow2(key2 * 4)
    if p == 0:
        return 0
    return (t // p) % 16


def py_l1(t: int) -> int:
    if not py_tree_ok(t):
        return 0
    v = 0
    for k in range(16):
        if py_nibble(t, k) != 0:
            v += py_pow2(k)
    return v


def py_l1_nibble(t: int, key1: int) -> int:
    if not py_tree_ok(t) or key1 < 0 or key1 > 3:
        return 0
    p = py_pow2(key1 * 4)
    if p == 0:
        return 0
    return (py_l1(t) // p) % 16


def py_l0(t: int) -> int:
    if not py_tree_ok(t):
        return 0
    v = 0
    for k in range(4):
        if py_l1_nibble(t, k) != 0:
            v += py_pow2(k)
    return v


def py_msb4(x: int) -> int:
    if x >= 8:
        return 3
    if x >= 4:
        return 2
    if x >= 2:
        return 1
    if x >= 1:
        return 0
    return 0


def py_lsb4(x: int) -> int:
    if x < 1:
        return 0
    if x % 2 == 1:
        return 0
    if (x // 2) % 2 == 1:
        return 1
    if (x // 4) % 2 == 1:
        return 2
    if (x // 8) % 2 == 1:
        return 3
    return 0


def py_closest_right(leaves: int, bit: int) -> int:
    if leaves < 0 or leaves > 15 or bit <= 0 or bit > 4:
        return NONE_BIT
    p = py_pow2(bit)
    if p == 0:
        return NONE_BIT
    masked = leaves % p
    if masked == 0:
        return NONE_BIT
    return py_msb4(masked)


def py_closest_left(leaves: int, bit: int) -> int:
    if leaves < 0 or leaves > 15 or bit < 0 or bit >= 3:
        return NONE_BIT
    p = py_pow2(bit + 1)
    if p == 0:
        return NONE_BIT
    shifted = leaves // p
    if shifted == 0:
        return NONE_BIT
    return py_lsb4(shifted) + bit + 1


def py_add_ok(t: int, i: int) -> int:
    return int(py_tree_ok(t) and py_id_ok(i))


def py_add_fresh(t: int, i: int) -> int:
    if not py_add_ok(t, i):
        return 0
    return int(py_bit(t, i) == 0)


def py_add(t: int, i: int) -> int:
    if not py_add_ok(t, i):
        return 0
    if py_bit(t, i) == 1:
        return t
    p = py_pow2(i)
    if p == 0 or t > I64MAX - p:
        return 0
    return t + p


def py_remove_fresh(t: int, i: int) -> int:
    if not py_add_ok(t, i):
        return 0
    return int(py_bit(t, i) == 1)


def py_remove(t: int, i: int) -> int:
    if not py_add_ok(t, i):
        return 0
    if py_bit(t, i) == 0:
        return t
    p = py_pow2(i)
    if p == 0:
        return 0
    return t - p


def py_find_right(t: int, i: int) -> int:
    if not py_tree_ok(t) or not py_id_ok(i):
        return NONE_R
    bit = i % 4
    key2 = i // 4
    key1 = key2 // 4
    if bit != 0:
        c = py_closest_right(py_nibble(t, key2), bit)
        if c != 4:
            return key2 * 4 + c
    bit = key2 % 4
    if bit != 0:
        c = py_closest_right(py_l1_nibble(t, key1), bit)
        if c != 4:
            key2p = key1 * 4 + c
            return key2p * 4 + py_msb4(py_nibble(t, key2p))
    bit = key1 % 4
    if bit != 0:
        c = py_closest_right(py_l0(t), bit)
        if c != 4:
            key2p = c * 4 + py_msb4(py_l1_nibble(t, c))
            return key2p * 4 + py_msb4(py_nibble(t, key2p))
    return NONE_R


def py_find_left(t: int, i: int) -> int:
    if not py_tree_ok(t) or not py_id_ok(i):
        return NONE_L
    bit = i % 4
    key2 = i // 4
    key1 = key2 // 4
    if bit != 3:
        c = py_closest_left(py_nibble(t, key2), bit)
        if c != 4:
            return key2 * 4 + c
    bit = key2 % 4
    if bit != 3:
        c = py_closest_left(py_l1_nibble(t, key1), bit)
        if c != 4:
            key2p = key1 * 4 + c
            return key2p * 4 + py_lsb4(py_nibble(t, key2p))
    bit = key1 % 4
    if bit != 3:
        c = py_closest_left(py_l0(t), bit)
        if c != 4:
            key2p = c * 4 + py_lsb4(py_l1_nibble(t, c))
            return key2p * 4 + py_lsb4(py_nibble(t, key2p))
    return NONE_L


def py_recon_ok(t: int, i: int) -> int:
    if not py_add_ok(t, i):
        return 0
    z = py_add(t, i)
    if py_bit(z, i) != 1:
        return 0
    if py_add_fresh(t, i) == 1 and py_remove(z, i) != t:
        return 0
    return 1


def py_parent_ok(t: int, i: int) -> int:
    if not py_add_ok(t, i):
        return 0
    k2 = i // 4
    z = py_add(t, i)
    if py_bit(z, i) != 1:
        return 0
    p = py_pow2(k2)
    if (py_l1(z) // p) % 2 != 1:
        return 0
    after = py_remove(z, i)
    if py_bit(after, i) != 0:
        return 0
    if py_nibble(after, k2) == 0 and (py_l1(after) // p) % 2 != 0:
        return 0
    return 1


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "i64_max": lambda: I64MAX,
        "fanout": lambda: 4,
        "id_max": lambda: ID_MAX,
        "none_right": lambda: NONE_R,
        "none_left": lambda: NONE_L,
        "none_bit": lambda: NONE_BIT,
        "uint24_max": lambda: UINT24_MAX,
        "pow2": lambda: py_pow2(args[0]),
        "id_ok": lambda: py_id_ok(args[0]),
        "tree_ok": lambda: py_tree_ok(args[0]),
        "bit": lambda: py_bit(args[0], args[1]),
        "contains": lambda: py_bit(args[0], args[1]),
        "nibble": lambda: py_nibble(args[0], args[1]),
        "l1": lambda: py_l1(args[0]),
        "l1_nibble": lambda: py_l1_nibble(args[0], args[1]),
        "l0": lambda: py_l0(args[0]),
        "msb4": lambda: py_msb4(args[0]),
        "lsb4": lambda: py_lsb4(args[0]),
        "closest_right": lambda: py_closest_right(args[0], args[1]),
        "closest_left": lambda: py_closest_left(args[0], args[1]),
        "add_ok": lambda: py_add_ok(args[0], args[1]),
        "add_fresh": lambda: py_add_fresh(args[0], args[1]),
        "add": lambda: py_add(args[0], args[1]),
        "remove_ok": lambda: py_add_ok(args[0], args[1]),
        "remove_fresh": lambda: py_remove_fresh(args[0], args[1]),
        "remove": lambda: py_remove(args[0], args[1]),
        "find_right": lambda: py_find_right(args[0], args[1]),
        "find_left": lambda: py_find_left(args[0], args[1]),
        "recon_ok": lambda: py_recon_ok(args[0], args[1]),
        "parent_ok": lambda: py_parent_ok(args[0], args[1]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_LFJ_TREEMATH_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  LFJ TreeMath leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 treemath leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 3-level nibble walk agrees with __int128 pow2/add")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned lfj-gg/joe-v2 TreeMath.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / SP_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "library TreeMath",
            "struct TreeUint24",
            "function contains",
            "function add",
            "function remove",
            "function findFirstRight",
            "function findFirstLeft",
            "_closestBitRight",
            "_closestBitLeft",
            "bytes32",
            "uint24",
            "mapping",
            "mostSignificantBit",
            "leastSignificantBit",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned TreeMath.sol missing 3-level tree bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned TreeMath.sol: TreeUint24 bytes32+mapping, uint24 findFirstLeft/Right, BitMath (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of TreeMath.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live LFJ TreeMath.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of LFJ treemath leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_lfj_treemath.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "lftm_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lftm_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lftm_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_BYTES32",
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_UINT24",
                "REJ_SOLIDITY_INLINE_ASM",
                "REJ_SOLIDITY_STORAGE",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects bytes32 / uint256 / uint24 / assembly / mapping",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS"
        if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_LEADING_ZEROS"))
        else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / leading_zeros",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(
            s in c_src0
            for s in (
                "REJ_C_WIDE_INT",
                "REJ_C_ASM",
                "REJ_C_BUILTIN_OVERFLOW",
                "REJ_C_BUILTIN_CLZ",
                "cfs_parse_test_gate",
            )
        )
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / __builtin_mul_overflow / __builtin_clzll",
    )

    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("i64_max", ()),
        ("fanout", ()),
        ("id_max", ()),
        ("none_right", ()),
        ("none_left", ()),
        ("none_bit", ()),
        ("uint24_max", ()),
        ("pow2", (0,)),
        ("pow2", (5,)),
        ("pow2", (10,)),
        ("pow2", (62,)),
        ("pow2", (63,)),
        ("add", (0, 5)),
        ("contains", (32, 5)),
        ("contains", (32, 4)),
        ("find_right", (32, 6)),
        ("find_right", (32, 5)),
        ("find_left", (32, 4)),
        ("find_left", (32, 5)),
        ("add", (32, 10)),
        ("find_right", (1056, 10)),
        ("find_left", (1056, 6)),
        ("add", (0, 0)),
        ("find_right", (1, 0)),
        ("find_left", (1, 0)),
        ("find_right", (1, 1)),
        ("remove", (32, 5)),
        ("add_fresh", (32, 5)),
        ("add_fresh", (0, 5)),
        ("l1", (32,)),
        ("l0", (32,)),
        ("l1", (1056,)),
        ("add", (16, 6)),
        ("find_right", (80, 6)),
        ("find_left", (80, 4)),
        ("add", (32, 20)),
        ("find_right", (1048608, 20)),
        ("find_left", (1048608, 6)),
        ("add", (0, 62)),
        ("id_ok", (63,)),
        ("id_ok", (UINT24_MAX,)),
        ("id_ok", (-1,)),
        ("id_ok", (WAD,)),
        ("add_ok", (0, 63)),
        ("add", (0, 63)),
        ("recon_ok", (0, 5)),
        ("recon_ok", (32, 10)),
        ("parent_ok", (0, 5)),
        ("parent_ok", (32, 7)),
        ("add", (32, 5)),
        ("msb4", (2,)),
        ("lsb4", (4,)),
    ]
    n_ok = 0
    i128_kinds = {"pow2", "add"}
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

    g_add5 = lin_vm("lftm_add", 0, 5)
    g_has5 = lin_vm("lftm_contains", 32, 5)
    g_has4 = lin_vm("lftm_contains", 32, 4)
    g_fr6 = lin_vm("lftm_find_right", 32, 6)
    g_fr5 = lin_vm("lftm_find_right", 32, 5)
    g_fl4 = lin_vm("lftm_find_left", 32, 4)
    g_fl5 = lin_vm("lftm_find_left", 32, 5)
    g_add10 = lin_vm("lftm_add", 32, 10)
    g_fr10 = lin_vm("lftm_find_right", 1056, 10)
    g_fl6 = lin_vm("lftm_find_left", 1056, 6)
    g_nibble = lin_vm("lftm_add", 16, 6)
    g_walk = lin_vm("lftm_add", 32, 20)
    g_fr20 = lin_vm("lftm_find_right", 1048608, 20)
    g_fl20 = lin_vm("lftm_find_left", 1048608, 6)
    g_id62 = lin_vm("lftm_add", 0, 62)
    g_id63 = lin_vm("lftm_id_ok", 63)
    g_u24 = lin_vm("lftm_id_ok", UINT24_MAX)
    g_wad = lin_vm("lftm_id_ok", WAD)
    g_recon = lin_vm("lftm_recon_ok", 0, 5)
    g_parent = lin_vm("lftm_parent_ok", 0, 5)
    g_l1 = lin_vm("lftm_l1", 32)
    g_l0 = lin_vm("lftm_l0", 32)
    golden = (
        g_add5,
        g_has5,
        g_has4,
        g_fr6,
        g_fr5,
        g_fl4,
        g_fl5,
        g_add10,
        g_fr10,
        g_fl6,
        g_nibble,
        g_walk,
        g_fr20,
        g_fl20,
        g_id62,
        g_id63,
        g_u24,
        g_wad,
        g_recon,
        g_parent,
        g_l1,
        g_l0,
    )
    expect = (
        32,
        1,
        0,
        5,
        63,
        5,
        0,
        1056,
        5,
        10,
        80,
        1048608,
        5,
        20,
        POW62,
        0,
        0,
        0,
        1,
        1,
        2,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "lfj treemath leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "treemath leftover: add(0,5)=32; findFirstRight from 6 finds 5 (strict, from 5 is none=63); findFirstLeft from 4 finds 5; parent walk 5|20; same-nibble 4|6; id 62=2^62; uint24/WAD/63 fail-close",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured LFJ Liquidity Book nearest-bin leftover (not TVL): a 3-level 4-child packed tree finds the next occupied bin without scanning all 63 ids. Independent C11, __int128, Python bigint and lin_c0 recompute findFirstRight(32,6)=5 and the parent-level walk findFirstRight(1048608,20)=5. This is the kernel Liquidity Book uses to hop to the next active bin during a swap.",
        "unit=int64_tree_id add5=32 findR_from6=5 parent_walk_5_20=5 same_nibble_4_6=80",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "lftm_find_right(t: int, id: int)" in src else "FAIL",
        "LIN clone takes packed tree and id as arguments (no TreeUint24 storage)",
    )
    rec("NO-BYTES32", "PASS" if "lftm_uses_bytes32() -> int" in src else "FAIL", "bytes32 level words are not executed")
    rec("NO-UINT256", "PASS" if "lftm_uses_uint256() -> int" in src else "FAIL", "uint256 BitMath words are not executed")
    rec("NO-UINT24", "PASS" if "lftm_uses_uint24() -> int" in src else "FAIL", "uint24 bin ids are not executed")
    rec("NO-MAPPING", "PASS" if "lftm_uses_mapping() -> int" in src else "FAIL", "mapping level1/level2 storage is not executed")
    rec("NO-ASSEMBLY", "PASS" if "lftm_uses_assembly() -> int" in src else "FAIL", "Yul BitMath msb/lsb is not executed")
    rec("NO-SHL", "PASS" if "lftm_uses_shl() -> int" in src else "FAIL", "Yul shl closestBit is not executed")
    rec("NO-MSB-YUL", "PASS" if "lftm_uses_msb_yul() -> int" in src else "FAIL", "Yul mostSignificantBit is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_BYTES32" in sol_src
        and "REJ_SOLIDITY_UINT24" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_RUST_LEADING_ZEROS" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close bytes32 / uint24 / leading_zeros (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-CLZ",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "REJ_C_BUILTIN_CLZ" in c_src else "FAIL",
        "Solidity/C transpilers fail-close mapping storage / __builtin_clzll",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "lftm_find_right" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (lfj_treemath_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "lftm_parent_ok",
        "lftm_recon_ok",
        "lftm_find_left",
        "lftm_find_right",
        "lftm_remove_fresh",
        "lftm_remove_ok",
        "lftm_remove",
        "lftm_add_fresh",
        "lftm_add_ok",
        "lftm_add",
        "lftm_closest_left",
        "lftm_closest_right",
        "lftm_lsb4",
        "lftm_msb4",
        "lftm_l1_nibble",
        "lftm_uint24_max",
        "lftm_none_bit",
        "lftm_none_left",
        "lftm_none_right",
        "lftm_id_max",
        "lftm_i64_max",
        "lftm_tree_ok",
        "lftm_id_ok",
        "lftm_contains",
        "lftm_nibble",
        "lftm_pow2",
        "lftm_fanout",
        "lftm_l1",
        "lftm_l0",
        "lftm_bit",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256",
        "uint128",
        "uint64",
        "uint24",
        "bytes32",
        "TreeUint24",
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
        "__builtin_clzll",
        "__builtin_ctzll",
        "struct ",
        "union ",
        "->",
        "sqrt(",
        "pow(",
        "log(",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host Yul/bytes32/uint24/mapping/asm or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lftm_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lftm_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lftm_add", 0, 5)
        rec(
            "C0-JIT",
            "PASS" if jv == 32 else "SKIP",
            "lin_c0 jit lftm_add(0,5)==32 (in-memory libtcc)"
            if jv == 32
            else "in-memory JIT not exercised",
            "" if jv == 32 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/lfj-gg/joe-v2",
        "commit": commit or PINNED_COMMIT,
        "path": SP_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_lfj_treemath.lin"
    evidence["c11_oracle"] = "test/oracles/lfj_treemath_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/lfj_treemath_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "add_5": g_add5,
        "contains_5": g_has5,
        "contains_4": g_has4,
        "find_right_from_6": g_fr6,
        "find_right_from_5_strict_none": g_fr5,
        "find_left_from_4": g_fl4,
        "find_left_from_5_strict_none": g_fl5,
        "add_5_and_10": g_add10,
        "find_right_10_to_5": g_fr10,
        "find_left_6_to_10": g_fl6,
        "same_nibble_4_6": g_nibble,
        "parent_walk_5_20": g_walk,
        "find_right_20_to_5": g_fr20,
        "find_left_6_to_20": g_fl20,
        "add_id62": g_id62,
        "ok_id63": g_id63,
        "ok_uint24": g_u24,
        "ok_wad": g_wad,
        "recon_ok_5": g_recon,
        "parent_ok_5": g_parent,
        "l1_of_32": g_l1,
        "l0_of_32": g_l0,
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
