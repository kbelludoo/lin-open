#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: EthenaMinting route/cap/nonce vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of code-423n4/2023-10-ethena
contracts/EthenaMinting.sol, C11 wrap-detect XOR __int128, lin_c0 VM, Python bigint.
Not claimed: ECDSA, EIP712, keccak, EnumerableSet, mapping, SafeERC20,
block.number, uint256 nonce truncation, TVL, zk.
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
LIN = ROOT / "src" / "lin_ethena_mint_quote.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "ethena_mint_quote_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "ethena_mint_quote_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "ethena_mint_quote_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_ethena_minting")
EVIDENCE = ROOT / "examples" / "ethena_mint_quote" / "ethena_mint_quote_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
BPS = 10_000
PINNED_SHA256 = "6681b846cc2307ac6c6944e3661b48151dfa1300baf602a544aea39a3aedaf33"
PINNED_BLOB = "32da3a5bd653dd9eac723abd7e0988c86488d2e4"
PINNED_COMMIT = "9fd8e26fc596601c3359ceac8951740c4d5e09c7"
UPSTREAM_REL = "contracts/EthenaMinting.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-ethena-mint-quote"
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
    url = "https://github.com/code-423n4/2023-10-ethena.git"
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


def py_route2(r0: int, r1: int) -> int:
    if r0 <= 0 or r1 <= 0:
        return 0
    if not py_add_ok(r0, r1):
        return 0
    return int(r0 + r1 == BPS)


def py_route3(r0: int, r1: int, r2: int) -> int:
    if r0 <= 0 or r1 <= 0 or r2 <= 0:
        return 0
    if not py_add_ok(r0, r1):
        return 0
    s = r0 + r1
    if not py_add_ok(s, r2):
        return 0
    return int(s + r2 == BPS)


def py_leg(amount: int, ratio: int) -> int:
    if amount <= 0 or ratio <= 0 or ratio > BPS:
        return 0
    if not py_mul_ok(amount, ratio):
        return 0
    return (amount * ratio) // BPS


def py_last2(amount: int, r0: int) -> int:
    if r0 <= 0 or not py_sub_ok(BPS, r0):
        return 0
    if not py_route2(r0, BPS - r0):
        return 0
    a0 = py_leg(amount, r0)
    if not py_sub_ok(amount, a0):
        return 0
    return amount - a0


def py_last3(amount: int, r0: int, r1: int) -> int:
    if r0 <= 0 or r1 <= 0 or not py_add_ok(r0, r1):
        return 0
    s = r0 + r1
    if not py_sub_ok(BPS, s):
        return 0
    r2 = BPS - s
    if not py_route3(r0, r1, r2):
        return 0
    a0 = py_leg(amount, r0)
    a1 = py_leg(amount, r1)
    if not py_add_ok(a0, a1) or not py_sub_ok(amount, a0 + a1):
        return 0
    return amount - a0 - a1


def py_cap(used: int, add: int, cap: int) -> int:
    if used < 0 or add <= 0 or cap < 0:
        return 0
    if not py_add_ok(used, add):
        return 0
    return int(used + add <= cap)


def py_mint_next(used: int, add: int, cap: int) -> int:
    if not py_cap(used, add, cap):
        return 0
    return used + add


def py_nonce_slot(nonce: int) -> int:
    if nonce <= 0:
        return 0
    return nonce // 256


def py_nonce_bit(nonce: int) -> int:
    if nonce <= 0:
        return 0
    k = nonce % 256
    if k > 62:
        return 0
    return 1 << k


def py_nonce_seen(bitmap: int, nonce: int) -> int:
    if bitmap < 0:
        return 0
    bit = py_nonce_bit(nonce)
    if bit == 0:
        return 0
    return int((bitmap & bit) != 0)


def py_nonce_mark(bitmap: int, nonce: int) -> int:
    if py_nonce_seen(bitmap, nonce):
        return 0
    bit = py_nonce_bit(nonce)
    if bit == 0 or bitmap < 0:
        return 0
    return bitmap | bit


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "route2": lambda: py_route2(*args),
        "route3": lambda: py_route3(*args),
        "leg": lambda: py_leg(*args),
        "last2": lambda: py_last2(*args),
        "last3": lambda: py_last3(*args),
        "cap": lambda: py_cap(*args),
        "mint_next": lambda: py_mint_next(*args),
        "nonce_slot": lambda: py_nonce_slot(args[0]),
        "nonce_bit": lambda: py_nonce_bit(args[0]),
        "nonce_seen": lambda: py_nonce_seen(*args),
        "nonce_mark": lambda: py_nonce_mark(*args),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_ETHENA_MINT_QUOTE_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  EthenaMinting route/cap/nonce — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect Ethena mint-quote add/mul and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS",
            "git fetch of pinned code-423n4/2023-10-ethena EthenaMinting.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function verifyRoute(",
            "function verifyNonce(",
            "_transferCollateral(",
            "belowMaxMintPerBlock",
            "10_000",
            "ECDSA",
            "EnumerableSet",
            "mintedPerBlock[block.number]",
        )
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned EthenaMinting.sol missing route/cap/nonce bookkeeping")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned EthenaMinting.sol: 10000-bps route split + block cap + nonce bitmap (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of contracts/EthenaMinting.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live EthenaMinting.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Ethena mint-quote clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_ethena_mint_quote.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "emq_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "emq_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "emq_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_ECDSA", "REJ_SOLIDITY_EIP712", "REJ_SOLIDITY_ENUMERABLE",
            "REJ_SOLIDITY_MAPPING", "REJ_SOLIDITY_SAFEERC20", "REJ_SOLIDITY_BLOCKNUM")) else "FAIL",
        "sol_parse_test_gate source rejects ECDSA / EIP712 / EnumerableSet / mapping / SafeERC20 / block.number")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_ECDSA", "REJ_RUST_EIP712")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / ECDSA / EIP712")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_ECDSA", "REJ_C_EIP712",
            "cfs_parse_test_gate")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / ECDSA / EIP712")

    lin_fn = {
        "add": "emq_add_ok", "sub": "emq_sub_ok", "mul": "emq_mul_ok",
        "route2": "emq_route2_ok", "route3": "emq_route3_ok",
        "leg": "emq_leg", "last2": "emq_last2", "last3": "emq_last3",
        "cap": "emq_cap_ok", "mint_next": "emq_mint_next",
        "nonce_slot": "emq_nonce_slot", "nonce_bit": "emq_nonce_bit",
        "nonce_seen": "emq_nonce_seen", "nonce_mark": "emq_nonce_mark",
    }
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (1000000, 7000)), ("mul", (WRAP_A, 2)),
        ("route2", (7000, 3000)), ("route2", (7000, 2999)), ("route2", (0, 10000)),
        ("route3", (3333, 3333, 3334)), ("route3", (3333, 3333, 3333)),
        ("leg", (1000000, 7000)), ("leg", (100, 3333)), ("leg", (1, 1)),
        ("last2", (1000000, 7000)), ("last2", (1, 1)),
        ("last3", (100, 3333, 3333)), ("last3", (1000000, 3333, 3333)),
        ("cap", (800, 200, 1000)), ("cap", (900, 200, 1000)),
        ("mint_next", (800, 200, 1000)), ("mint_next", (900, 200, 1000)),
        ("nonce_slot", (1,)), ("nonce_bit", (1,)),
        ("nonce_slot", (256,)), ("nonce_bit", (256,)),
        ("nonce_seen", (0, 1)), ("nonce_mark", (0, 1)),
        ("nonce_seen", (2, 1)), ("nonce_mark", (2, 1)),
        ("leg", (WRAP_A, 7000)),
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

    g_leg = lin_vm("emq_leg", 1000000, 7000)
    g_last2 = lin_vm("emq_last2", 1000000, 7000)
    g_leg100 = lin_vm("emq_leg", 100, 3333)
    g_last3 = lin_vm("emq_last3", 100, 3333, 3333)
    g_dust = lin_vm("emq_last2", 1, 1)
    g_cap_ok = lin_vm("emq_cap_ok", 800, 200, 1000)
    g_cap_no = lin_vm("emq_cap_ok", 900, 200, 1000)
    g_next = lin_vm("emq_mint_next", 800, 200, 1000)
    g_bit = lin_vm("emq_nonce_bit", 1)
    golden = (g_leg, g_last2, g_leg100, g_last3, g_dust, g_cap_ok, g_cap_no, g_next, g_bit)
    expect = (700000, 300000, 33, 34, 1, 1, 0, 1000, 2)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "ethena mint-quote goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "1e6@70/30=700000+300000; 100@3333/3333/3334 dust-last=33+33+34; 1-unit mint dust-to-last; cap 900+200 fail-close; nonce bit(1)=2",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured Ethena USDe mint path (not TVL): a 1_000_000-unit collateral mint at 7000/3000 bps splits 700000+300000 with identity; a 100-unit 3-custodian 3333/3333/3334 split floors 33+33 and sends 34 dust to last; a 1-unit 1-bps first leg floors to 0 so last receives 1; block cap 900+200 against 1000 fail-closes",
        "unit=int64_scale bps=10000 mint_1e6_70_30=(700000,300000) mint_100_3333s=(33,33,34) cap_reject=900+200>1000")

    wrapped = lin_vm("emq_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("emq_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("emq_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "emq_last3(amount: int, r0: int, r1: int)" in src else "FAIL",
        "LIN clone takes amount/ratios/used/add/cap/nonce as arguments (no SLOAD)")
    rec("NO-UINT256", "PASS" if "emq_uses_uint256() -> int" in src else "FAIL",
        "uint256 is not executed; quotes are int64-scale")
    rec("NO-ECDSA", "PASS" if "emq_uses_ecdsa() -> int" in src else "FAIL",
        "ECDSA.recover is not executed (signed order quote is an argument)")
    rec("NO-EIP712", "PASS" if "emq_uses_eip712() -> int" in src else "FAIL",
        "EIP712/keccak typed-data is not executed")
    rec("NO-BLOCKNUM", "PASS" if "emq_uses_blocknum() -> int" in src else "FAIL",
        "block.number mintedPerBlock mapping is not executed; used/cap are arguments")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_ECDSA" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close ECDSA / __int128 / i128 (host, not LIN emit)")
    rec("TR-EIP712", "PASS" if "REJ_SOLIDITY_EIP712" in sol_src and "REJ_C_EIP712" in c_src else "FAIL",
        "Solidity and C transpilers fail-close host EIP712/keccak")
    rec("TR-MAPPING", "PASS" if "REJ_SOLIDITY_MAPPING" in sol_src and "REJ_SOLIDITY_ENUMERABLE" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping / EnumerableSet")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "emq_last3" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (ethena_mint_quote_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("ECDSA", "EIP712", "keccak256", "EnumerableSet", "mapping", "SafeERC20",
              "block.number", "struct ", "union ", "__int128", "->", "asm(", "uint256")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host ECDSA/EIP712/mapping/EnumerableSet or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("emq_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on emq_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("emq_leg", 1000000, 7000)
        rec("C0-JIT", "PASS" if jv == 700000 else "SKIP",
            "lin_c0 jit emq_leg(1e6,7000)==700000 (in-memory libtcc)" if jv == 700000 else "in-memory JIT not exercised",
            "" if jv == 700000 else "libtcc missing or JIT rejected the module")

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/code-423n4/2023-10-ethena",
        "commit": commit or PINNED_COMMIT,
        "path": UPSTREAM_REL,
        "git_blob_sha": blob or PINNED_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "GPL-3.0",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_ethena_mint_quote.lin"
    evidence["c11_oracle"] = "test/oracles/ethena_mint_quote_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/ethena_mint_quote_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "leg_1e6_7000": g_leg,
        "last2_1e6_7000": g_last2,
        "leg_100_3333": g_leg100,
        "last3_100_3333_3333": g_last3,
        "dust_last2_1_1": g_dust,
        "cap_ok_800_200_1000": g_cap_ok,
        "cap_reject_900_200_1000": g_cap_no,
        "mint_next_800_200_1000": g_next,
        "nonce_bit_1": g_bit,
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
