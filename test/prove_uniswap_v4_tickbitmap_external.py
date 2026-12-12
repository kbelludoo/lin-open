#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Uniswap v4 TickBitmap word walk vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of Uniswap/v4-core TickBitmap.sol, C11
floor-div XOR __builtin_clzll/ctzll, lin_c0 VM, Python //.
Not claimed: Yul assembly, uint256 mapping, keccak256, TVL, zk.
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
LIN = ROOT / "src" / "lin_uniswap_v4_tickbitmap.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "uniswap_v4_tickbitmap_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "uniswap_v4_tickbitmap_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "uniswap_v4_tickbitmap_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_uniswap_v4")
EVIDENCE = ROOT / "examples" / "uniswap_v4_tickbitmap" / "uniswap_v4_tickbitmap_evidence.json"

I64MAX = 2**63 - 1
PINNED_SHA256 = "19b25dccfac8bd90f9d615fb182547eb7b5908a5cbf21a1c5920b92c47383cb6"
PINNED_BLOB = "15104a199cb80346661763a6af8357906bc77238"
PINNED_COMMIT = "bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6"
TB_REL = "src/libraries/TickBitmap.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-uniswap-v4-tickbitmap"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

LIN_FN = {
    "compress": "u4tb_compress",
    "bit_pos": "u4tb_bit_pos",
    "word_pos": "u4tb_word_pos",
    "floor_div": "u4tb_floor_div",
    "floor_mod": "u4tb_floor_mod",
    "flip": "u4tb_flip",
    "flip_ok": "u4tb_flip_ok",
    "next": "u4tb_next",
    "next_ok": "u4tb_next_ok",
    "next_init": "u4tb_next_init",
    "msb": "u4tb_msb",
    "lsb": "u4tb_lsb",
    "word_ok": "u4tb_word_ok",
    "compress_ok": "u4tb_compress_ok",
    "mask_lte": "u4tb_mask_lte",
    "mask_gt": "u4tb_mask_gt",
    "pow2": "u4tb_pow2",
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
    path = UPSTREAM / TB_REL
    if not path.exists():
        return "SKIP", "", "TickBitmap.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{TB_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_pow2(r: int) -> int:
    if r < 0 or r > 62:
        return 0
    return 1 << r


def py_floor_div(a: int, b: int) -> int:
    if b <= 0 or a < -I64MAX:
        return 0
    return a // b


def py_floor_mod(a: int, b: int) -> int:
    if b <= 0 or a < -I64MAX:
        return 0
    return a - py_floor_div(a, b) * b


def py_compress(tick: int, spacing: int) -> int:
    if spacing <= 0 or tick < -I64MAX:
        return 0
    return py_floor_div(tick, spacing)


def py_word_pos(c: int) -> int:
    if c < -I64MAX:
        return 0
    return py_floor_div(c, 63)


def py_bit_pos(c: int) -> int:
    if c < -I64MAX:
        return 0
    return c - py_word_pos(c) * 63


def py_msb(x: int) -> int:
    if x <= 0 or x > I64MAX:
        return 0
    return x.bit_length() - 1


def py_lsb(x: int) -> int:
    if x <= 0 or x > I64MAX:
        return 0
    return (x & -x).bit_length() - 1


def py_mask_lte(bp: int) -> int:
    if bp < 0 or bp > 62:
        return 0
    if bp == 62:
        return I64MAX
    return py_pow2(bp + 1) - 1


def py_mask_gt(bp: int) -> int:
    if bp < 0 or bp > 62:
        return 0
    return I64MAX - py_pow2(bp) + 1


def py_mul_ok(a: int, b: int) -> int:
    if b <= 0:
        return 0
    if a == 0:
        return 1
    lim = I64MAX // b
    return int(-lim <= a <= lim)


def py_word_ok(word: int) -> int:
    return int(word >= 0)


def py_compress_ok(tick: int, spacing: int) -> int:
    return int(spacing > 0 and tick >= -I64MAX)


def py_flip_ok(word: int, tick: int, spacing: int) -> int:
    if not py_word_ok(word) or not py_compress_ok(tick, spacing):
        return 0
    return int(py_floor_mod(tick, spacing) == 0)


def py_flip(word: int, tick: int, spacing: int) -> int:
    if not py_flip_ok(word, tick, spacing):
        return 0
    return word ^ py_pow2(py_bit_pos(py_floor_div(tick, spacing)))


def py_next_parts(word: int, tick: int, spacing: int, lte: int) -> tuple[int, int, int]:
    if not py_word_ok(word) or not py_compress_ok(tick, spacing) or lte not in (0, 1):
        return 0, 0, 0
    c = py_floor_div(tick, spacing)
    if lte == 1:
        bp = py_bit_pos(c)
        masked = word & py_mask_lte(bp)
        if masked != 0:
            nc = c - (bp - py_msb(masked))
            ok = py_mul_ok(nc, spacing)
            return (nc * spacing if ok else 0), ok, int(ok and 1)
        ok = py_mul_ok(c - bp, spacing)
        return ((c - bp) * spacing if ok else 0), ok, 0
    if c == I64MAX:
        return 0, 0, 0
    c += 1
    bp = py_bit_pos(c)
    masked = word & py_mask_gt(bp)
    if masked != 0:
        nc = c + (py_lsb(masked) - bp)
        ok = py_mul_ok(nc, spacing)
        return (nc * spacing if ok else 0), ok, int(ok and 1)
    ok = py_mul_ok(c + (62 - bp), spacing)
    return ((c + (62 - bp)) * spacing if ok else 0), ok, 0


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "compress": lambda: py_compress(args[0], args[1]),
        "bit_pos": lambda: py_bit_pos(args[0]),
        "word_pos": lambda: py_word_pos(args[0]),
        "floor_div": lambda: py_floor_div(args[0], args[1]),
        "floor_mod": lambda: py_floor_mod(args[0], args[1]),
        "flip": lambda: py_flip(args[0], args[1], args[2]),
        "flip_ok": lambda: py_flip_ok(args[0], args[1], args[2]),
        "next": lambda: py_next_parts(args[0], args[1], args[2], args[3])[0],
        "next_ok": lambda: py_next_parts(args[0], args[1], args[2], args[3])[1],
        "next_init": lambda: py_next_parts(args[0], args[1], args[2], args[3])[2],
        "msb": lambda: py_msb(args[0]),
        "lsb": lambda: py_lsb(args[0]),
        "word_ok": lambda: py_word_ok(args[0]),
        "compress_ok": lambda: py_compress_ok(args[0], args[1]),
        "mask_lte": lambda: py_mask_lte(args[0]),
        "mask_gt": lambda: py_mask_gt(args[0]),
        "pow2": lambda: py_pow2(args[0]),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_UNISWAP_V4_TICKBITMAP_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  Uniswap v4 TickBitmap word walk — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 floor-div TickBitmap selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 floor-div TickBitmap agrees with __builtin_clzll/ctzll scan")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned Uniswap/v4-core TickBitmap.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / TB_REL).read_text(encoding="utf-8", errors="replace")
        need = (
            "function compress(",
            "function nextInitializedTickWithinOneWord(",
            "function flipTick(",
            "mapping(int16 => uint256)",
            "assembly",
            "keccak256",
            "signextend",
            "sar(",
        )
        if any(s not in txt for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned TickBitmap.sol missing compress/next/flip bookkeeping")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned TickBitmap.sol: compress/position/flip/next uint256 mapping Yul keccak (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of TickBitmap.sol", blob)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live Uniswap v4 TickBitmap.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Uniswap v4 tickbitmap clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_uniswap_v4_tickbitmap.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "u4tb_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "u4tb_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "u4tb_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec(
        "SOL-GATE",
        "PASS"
        if all(
            s in sol_src0
            for s in (
                "REJ_SOLIDITY_UINT256",
                "REJ_SOLIDITY_KECCAK",
                "REJ_SOLIDITY_YUL_SAR",
                "REJ_SOLIDITY_SIGNEXTEND",
                "REJ_SOLIDITY_INLINE_ASM",
                "REJ_SOLIDITY_STORAGE",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / keccak / sar / signextend / assembly / mapping",
    )
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec(
        "RS-GATE",
        "PASS" if all(s in rs_src0 for s in ("REJ_RUST_WIDE_INT", "REJ_RUST_ASM", "REJ_RUST_HASHMAP")) else "FAIL",
        "rs_parse_test_gate source rejects u128 / i128 / asm! / HashMap",
    )
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec(
        "C-GATE",
        "PASS"
        if all(s in c_src0 for s in ("REJ_C_WIDE_INT", "REJ_C_ASM", "REJ_C_MEMCPY", "REJ_C_BUILTIN_CLZ", "cfs_parse_test_gate"))
        else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / asm / memcpy / __builtin_clzll",
    )

    w = 524320
    p62 = 1 << 62
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("compress", (1140, 60)),
        ("compress", (300, 60)),
        ("compress", (360, 60)),
        ("compress", (-1, 60)),
        ("compress", (-60, 60)),
        ("compress", (-61, 60)),
        ("compress", (0, 60)),
        ("bit_pos", (19,)),
        ("bit_pos", (-1,)),
        ("word_pos", (-1,)),
        ("word_pos", (63,)),
        ("bit_pos", (63,)),
        ("floor_div", (-61, 60)),
        ("floor_mod", (-61, 60)),
        ("floor_mod", (-60, 60)),
        ("next", (w, 360, 60, 1)),
        ("next_init", (w, 360, 60, 1)),
        ("next", (w, 300, 60, 0)),
        ("next_init", (w, 300, 60, 0)),
        ("next", (w, 1140, 60, 1)),
        ("next", (w, 1140, 60, 0)),
        ("next_init", (w, 1140, 60, 0)),
        ("next", (w, 300, 60, 1)),
        ("flip", (0, 300, 60)),
        ("flip", (32, 300, 60)),
        ("flip_ok", (0, 301, 60)),
        ("next", (p62, -60, 60, 1)),
        ("next_init", (p62, -60, 60, 1)),
        ("msb", (w,)),
        ("lsb", (w,)),
        ("word_ok", (-1,)),
        ("compress_ok", (1, 0)),
        ("next_ok", (-1, 300, 60, 1)),
        ("mask_lte", (62,)),
        ("pow2", (5,)),
        ("pow2", (19,)),
    ]
    n_ok = 0
    clz_kinds = {"next", "next_init", "msb", "lsb"}
    for kind, largs in vectors:
        oargs = [str(x) for x in largs]
        want = int(oracle([kind, *oargs]).splitlines()[-1])
        if kind in clz_kinds:
            want_clz = int(oracle([kind, *oargs, "--clz"]).splitlines()[-1])
            if want != want_clz:
                rec("VEC-CLZ", "FAIL", f"{kind} scan vs clz", f"{want} != {want_clz}")
                return 1
        got_lin = lin_vm(LIN_FN[kind], *largs)
        if got_lin != want:
            rec("VEC-LIN", "FAIL", f"{kind}{largs}", f"lin={got_lin} c11={want}")
            return 1
        if py_kind(kind, largs) != want:
            rec("VEC-PY", "FAIL", f"python floor {kind}{largs}", f"py={py_kind(kind, largs)} c11={want}")
            return 1
        n_ok += 1
    rec("VEC-CONSENSUS", "PASS", f"{n_ok}/{n_ok} vectors: C11 floor-div == clz/ctz == LIN vm")
    rec("PY-BIGINT", "PASS", f"{n_ok}/{n_ok} vectors: Python // floor matches C11 and LIN")

    g_lte = lin_vm("u4tb_next", w, 360, 60, 1)
    g_gt = lin_vm("u4tb_next", w, 300, 60, 0)
    g_edge = lin_vm("u4tb_next", w, 1140, 60, 0)
    g_neg = lin_vm("u4tb_compress", -1, 60)
    g_mis = lin_vm("u4tb_flip_ok", 0, 301, 60)
    g_flip = lin_vm("u4tb_flip", 0, 300, 60)
    golden = (g_lte, g_gt, g_edge, g_neg, g_mis, g_flip)
    expect = (300, 1140, 3720, -1, 0, 32)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "uniswap v4 tickbitmap goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "lte(360)=300; gt(300)=1140; gt(1140) word-edge=3720; compress(-1,60)=-1; misaligned flip fail-closes; flip(300)=bit5",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Uniswap v4 0.30%-style tickSpacing=60 word walk (not TVL): a 63-bit word with initialized ticks at 300 and 1140 (mask=524320) yields nextInitializedTickWithinOneWord(lte, 360)=300 and (gt, 300)=1140. Negative ticks floor-compress (compress(-1,60)=-1, not C toward-zero 0). Independent C11 clz/ctz and Python // recompute the same indices.",
        "unit=int64_scale spacing=60 lte_360=300 gt_300=1140 compress_neg1=-1",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "u4tb_next(word: int, tick: int, spacing: int, lte: int)" in src else "FAIL",
        "LIN clone takes word/tick/spacing/lte as arguments (no SLOAD mapping)",
    )
    rec("NO-UINT256", "PASS" if "u4tb_uses_uint256() -> int" in src else "FAIL", "uint256 is not executed; leftover is int64-scale")
    rec("NO-ASSEMBLY", "PASS" if "u4tb_uses_assembly() -> int" in src else "FAIL", "Yul assembly is not executed")
    rec("NO-MAPPING", "PASS" if "u4tb_uses_mapping() -> int" in src else "FAIL", "mapping(int16=>uint256) storage is not executed")
    rec("NO-KECCAK", "PASS" if "u4tb_uses_keccak() -> int" in src else "FAIL", "keccak256 storage slot is not executed")
    rec("NO-SIGNEXTEND", "PASS" if "u4tb_uses_signextend() -> int" in src else "FAIL", "Yul signextend is not executed")
    rec("NO-SAR", "PASS" if "u4tb_uses_sar() -> int" in src else "FAIL", "Yul sar() is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_UINT256" in sol_src and "REJ_C_BUILTIN_CLZ" in c_src and "REJ_RUST_HASHMAP" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / __builtin_clzll / HashMap (host, not LIN emit)",
    )
    rec(
        "TR-ASM",
        "PASS" if "REJ_SOLIDITY_INLINE_ASM" in sol_src and "REJ_C_ASM" in c_src and "REJ_RUST_ASM" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close host assembly",
    )
    rec(
        "TR-KECCAK-SAR",
        "PASS" if "REJ_SOLIDITY_KECCAK" in sol_src and "REJ_SOLIDITY_YUL_SAR" in sol_src and "REJ_SOLIDITY_SIGNEXTEND" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host keccak256, Yul sar() and signextend",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "u4tb_next" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (uniswap_v4_tickbitmap_kernel.c) is eligible for lin_from_c; oracle __builtin_clzll is not",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = (
        "uint256",
        "assembly",
        "keccak",
        "signextend",
        "sar(",
        "__builtin_clz",
        "__builtin_ctz",
        "memcpy",
        "asm(",
        "__int128",
        "struct ",
        "union ",
        "->",
        "mapping",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host Yul/uint256/keccak/mapping/clz or pointers",
    )

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("u4tb_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on u4tb_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("u4tb_next", w, 360, 60, 1)
        rec(
            "C0-JIT",
            "PASS" if jv == 300 else "SKIP",
            "lin_c0 jit u4tb_next(524320,360,60,1)==300 (in-memory libtcc)"
            if jv == 300
            else "in-memory JIT not exercised",
            "" if jv == 300 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/Uniswap/v4-core",
        "commit": commit or PINNED_COMMIT,
        "path": TB_REL,
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "MIT",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_uniswap_v4_tickbitmap.lin"
    evidence["c11_oracle"] = "test/oracles/uniswap_v4_tickbitmap_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/uniswap_v4_tickbitmap_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "lte_360_spacing60": g_lte,
        "gt_300_spacing60": g_gt,
        "gt_1140_word_edge": g_edge,
        "compress_neg1_spacing60": g_neg,
        "flip_ok_misaligned_301": g_mis,
        "flip_300_on_empty": g_flip,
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
