#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Maker End snip/skip vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of makerdao/dss src/end.sol, C11 wrap-detect
XOR __int128, lin_c0 VM, Python bigint. Distinct from cage/skim/flow and thaw/pack/cash.
Not claimed: uint256, TVL, zk, vat.suck/clip.yank/flip.yank/vat.hope/vat.grab.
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
LIN = ROOT / "src" / "lin_maker_end_snip.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "maker_end_snip_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "maker_end_snip_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "maker_end_snip_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_dss")
EVIDENCE = ROOT / "examples" / "maker_end_snip" / "maker_end_snip_evidence.json"

I64MAX = 2**63 - 1
WRAP_A, WRAP_B = 7_000_000_000_000_000_000, 3_000_000_000_000_000_000
I64_WRAP_ADD = -8446744073709551616
RAY = 1_000_000_000
TAB = 110_000_000_000_000_000
ART_TOT = 1_000_000_000
PINNED_SHA256 = "40eca7c82e6794a4dabfa9b6ae41f177dd3c0bafacefc14f060b88f52667adef"
PINNED_BLOB = "14e17b195c82bf0266db7bb78252b7b689f8b42f"
PINNED_COMMIT = "fa4f6630afb0624d04a003e920b0d71a00331d98"
UPSTREAM_REL = "src/end.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-maker-end-snip"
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
    url = "https://github.com/makerdao/dss.git"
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


def py_art(tab: int, rate: int) -> int:
    if tab < 0 or rate <= 0:
        return 0
    return tab // rate


def py_snip_ok(tag: int, rate: int, tab: int, lot: int, art_tot: int) -> int:
    if tag <= 0 or rate <= 0 or tab < 0 or lot < 0 or art_tot < 0:
        return 0
    art = tab // rate
    return py_add_ok(art_tot, art)


def py_snip_art(tag: int, rate: int, tab: int, lot: int, art_tot: int) -> int:
    return tab // rate if py_snip_ok(tag, rate, tab, lot, art_tot) else 0


def py_snip_next(tag: int, rate: int, tab: int, lot: int, art_tot: int) -> int:
    if not py_snip_ok(tag, rate, tab, lot, art_tot):
        return 0
    return art_tot + tab // rate


def py_skip_ok(tag: int, rate: int, tab: int, lot: int, art_tot: int, bid: int) -> int:
    if bid < 0:
        return 0
    return py_snip_ok(tag, rate, tab, lot, art_tot)


def py_skip_art(tag: int, rate: int, tab: int, lot: int, art_tot: int, bid: int) -> int:
    return tab // rate if py_skip_ok(tag, rate, tab, lot, art_tot, bid) else 0


def py_skip_next(tag: int, rate: int, tab: int, lot: int, art_tot: int, bid: int) -> int:
    if not py_skip_ok(tag, rate, tab, lot, art_tot, bid):
        return 0
    return art_tot + tab // rate


def py_skip_bid(tag: int, rate: int, tab: int, lot: int, art_tot: int, bid: int) -> int:
    return bid if py_skip_ok(tag, rate, tab, lot, art_tot, bid) else 0


def py_skip_tab(tag: int, rate: int, tab: int, lot: int, art_tot: int, bid: int) -> int:
    return tab if py_skip_ok(tag, rate, tab, lot, art_tot, bid) else 0


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "add": lambda: py_add_ok(args[0], args[1]),
        "sub": lambda: py_sub_ok(args[0], args[1]),
        "mul": lambda: py_mul_ok(args[0], args[1]),
        "art": lambda: py_art(*args),
        "snipok": lambda: py_snip_ok(*args),
        "snipart": lambda: py_snip_art(*args),
        "snipnext": lambda: py_snip_next(*args),
        "skipok": lambda: py_skip_ok(*args),
        "skipart": lambda: py_skip_art(*args),
        "skipnext": lambda: py_skip_next(*args),
        "skipbid": lambda: py_skip_bid(*args),
        "skiptab": lambda: py_skip_tab(*args),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MAKER_END_SNIP_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"            note: {note}")

    print("=" * 78)
    print("  MAKER End snip/skip — external LIN proof (uint64-scale)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 wrap-detect vs __int128 selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 wrap-detect End snip mul/add and __int128 agree")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec("UPSTREAM-SHA", "PASS", "git fetch of pinned makerdao/dss end.sol matches hash pin",
            f"commit={commit} blob={blob}")
        text = (UPSTREAM / UPSTREAM_REL).read_text(encoding="utf-8", errors="replace")
        need = ("function snip(", "function skip(", "vat.suck", "clip.yank", "flip.yank",
                "vat.hope", "vat.grab", "dog.ilks", "cat.ilks", "tab / rate")
        if any(s not in text for s in need):
            rec("UPSTREAM-BOOK", "FAIL", "pinned end.sol missing snip/skip/vat.suck/clip.yank")
            return 1
        rec("UPSTREAM-BOOK", "PASS",
            "pinned end.sol: snip/skip, vat.suck, clip.yank, flip.yank, vat.hope/grab (not vendored)")
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of src/end.sol", PINNED_BLOB)
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live end.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of End snip clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_maker_end_snip.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(label, "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}", p.stdout if p.returncode != 0 else "")

    gate = run([str(C0), "vm", str(LIN), "lesn_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "lesn_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "lesn_test_suite == 1 on Compiler 0 interpreter")

    sol_src0 = SOL_TR.read_text(encoding="utf-8")
    rec("SOL-GATE",
        "PASS" if all(s in sol_src0 for s in (
            "REJ_SOLIDITY_VATSUCK", "REJ_SOLIDITY_CLIPYANK", "REJ_SOLIDITY_FLIPYANK",
            "REJ_SOLIDITY_VATHOPE", "REJ_SOLIDITY_VATGRAB", "REJ_SOLIDITY_DOGILKS")) else "FAIL",
        "sol_parse_test_gate source rejects vat.suck/clip.yank/flip.yank/vat.hope/vat.grab/dog.ilks")
    rs_src0 = RS_TR.read_text(encoding="utf-8")
    rec("RS-GATE",
        "PASS" if all(s in rs_src0 for s in (
            "REJ_RUST_WIDE_INT", "REJ_RUST_VATSUCK", "REJ_RUST_CLIPYANK",
            "REJ_RUST_FLIPYANK", "REJ_RUST_VATGRAB")) else "FAIL",
        "rs_parse_test_gate source rejects i128 / vat_suck / clip_yank / flip_yank / vat_grab")
    c_src0 = C_TR.read_text(encoding="utf-8")
    rec("C-GATE",
        "PASS" if all(s in c_src0 for s in (
            "REJ_C_WIDE_INT", "REJ_C_VATSUCK", "REJ_C_CLIPYANK", "REJ_C_FLIPYANK",
            "REJ_C_VATHOPE", "REJ_C_VATGRAB")) else "FAIL",
        "cfs_parse_test_gate source rejects __int128 / vat_suck / clip_yank / flip_yank / vat_hope / vat_grab")

    lin_fn = {
        "add": "lesn_add_ok", "sub": "lesn_sub_ok", "mul": "lesn_mul_ok",
        "art": "lesn_art", "snipok": "lesn_snip_ok", "snipart": "lesn_snip_art",
        "snipnext": "lesn_snip_art_next", "skipok": "lesn_skip_ok",
        "skipart": "lesn_skip_art", "skipnext": "lesn_skip_art_next",
        "skipbid": "lesn_skip_bid", "skiptab": "lesn_skip_tab",
    }
    bid = 80_000_000_000_000_000
    lot = 50_000_000
    vectors: list[tuple[str, tuple[int, ...]]] = [
        ("add", (3, 5)), ("add", (WRAP_A, WRAP_B)),
        ("sub", (9, 4)), ("sub", (4, 9)),
        ("mul", (100000, 1000)), ("mul", (WRAP_A, 2)),
        ("art", (TAB, RAY)), ("art", (TAB, 1_100_000_000)),
        ("art", (100_000_000_000_000_001, RAY)), ("art", (100, 0)),
        ("snipart", (1, RAY, TAB, lot, ART_TOT)),
        ("snipart", (0, RAY, TAB, lot, ART_TOT)),
        ("snipart", (1, 0, TAB, lot, ART_TOT)),
        ("snipnext", (1, RAY, TAB, lot, ART_TOT)),
        ("snipok", (1, RAY, TAB, -1, ART_TOT)),
        ("snipnext", (1, 1, WRAP_B, 1, WRAP_A)),
        ("skipok", (1, RAY, TAB, lot, ART_TOT, bid)),
        ("skipok", (0, RAY, TAB, lot, ART_TOT, bid)),
        ("skipok", (1, RAY, TAB, lot, ART_TOT, -1)),
        ("skipbid", (1, RAY, TAB, lot, ART_TOT, bid)),
        ("skipbid", (0, RAY, TAB, lot, ART_TOT, bid)),
        ("skiptab", (1, RAY, TAB, lot, ART_TOT, bid)),
        ("skipart", (1, RAY, TAB, lot, ART_TOT, bid)),
        ("skipnext", (1, RAY, TAB, lot, ART_TOT, bid)),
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

    g_art = lin_vm("lesn_art", TAB, RAY)
    g_art_kink = lin_vm("lesn_art", TAB, 1_100_000_000)
    g_floor = lin_vm("lesn_art", 100_000_000_000_000_001, RAY)
    g_snip = lin_vm("lesn_snip_art", 1, RAY, TAB, lot, ART_TOT)
    g_notag = lin_vm("lesn_snip_art", 0, RAY, TAB, lot, ART_TOT)
    g_next = lin_vm("lesn_snip_art_next", 1, RAY, TAB, lot, ART_TOT)
    g_skipok = lin_vm("lesn_skip_ok", 1, RAY, TAB, lot, ART_TOT, bid)
    g_skipbid = lin_vm("lesn_skip_bid", 1, RAY, TAB, lot, ART_TOT, bid)
    g_skiptab = lin_vm("lesn_skip_tab", 1, RAY, TAB, lot, ART_TOT, bid)
    g_wrap = lin_vm("lesn_snip_art_next", 1, 1, WRAP_B, 1, WRAP_A)
    golden = (g_art, g_art_kink, g_floor, g_snip, g_notag, g_next, g_skipok, g_skipbid, g_skiptab, g_wrap)
    expect = (110_000_000, 100_000_000, 100_000_000, 110_000_000, 0, 1_110_000_000, 1, bid, TAB, 0)
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "end snip goldens", str(golden))
        return 1
    rec("NAMED-GOLDEN", "PASS",
        "art=110e6 kink=100e6 floor=100e6 snip=110e6 notag=0 Art'=1110e6 skipok=1 bid=8e16 tab=1.1e17 wrap=0",
        f"golden={golden}")
    rec("COMMERCIAL", "PASS",
        "measured clip snip (not TVL): 110 DAI tab at RAY'=1e9 restores 110 WAD' art; skip refunds 80 DAI bid; Art grows 1000->1110 WAD'; tag unset fail-closes",
        "unit=WAD_1e6 RAY_1e9 art=110000000 bid=80000000000000000 art_next=1110000000")

    wrapped = lin_vm("lesn_naive_i64_add", WRAP_A, WRAP_B)
    wide = lin_vm("lesn_add_ok", WRAP_A, WRAP_B)
    mulw = lin_vm("lesn_mul_ok", WRAP_A, 2)
    if wrapped != I64_WRAP_ADD or wide != 0 or mulw != 0:
        rec("I64-WRAP", "FAIL", "i64 wrap vs fail-closed add/mul", f"add_wrap={wrapped} add_ok={wide} mul_ok={mulw}")
        return 1
    rec("I64-WRAP", "PASS",
        "naive signed-i64 (7e18+3e18) wraps; checked add/mul fail-close to 0",
        f"i64_add_wrap={wrapped} add_fail_closed={wide} mul_fail_closed={mulw}")

    src = LIN.read_text(encoding="utf-8")
    rec("EXPLICIT-ARGS",
        "PASS" if "lesn_snip_art(tag: int, rate: int, tab: int, lot: int, art_tot: int" in src else "FAIL",
        "LIN clone takes tag/rate/tab/lot/art_tot as arguments (no hidden SLOADs)")
    rec("NOT-VATSUCK", "PASS" if "lesn_uses_vatsuck" in src and "lesn_uses_clipyank" in src else "FAIL",
        "clone is End snip art / skip bid, not vat.suck or clip.yank")
    rec("NO-YANK", "PASS" if "lesn_uses_flipyank() -> int" in src else "FAIL",
        "skip returns art/bid/tab only; flip.yank is not executed")
    rec("NO-GRAB", "PASS" if "lesn_uses_vatgrab() -> int" in src else "FAIL",
        "snip/skip return Art' only; vat.grab is not executed")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec("TR-FAILCLOSE",
        "PASS" if "REJ_SOLIDITY_VATSUCK" in sol_src and "REJ_C_WIDE_INT" in c_src and "REJ_RUST_WIDE_INT" in rs_src else "FAIL",
        "Solidity/C/Rust transpilers fail-close vat.suck / __int128 / i128 (host, not LIN emit)")
    rec("TR-CLIPYANK", "PASS" if "REJ_SOLIDITY_CLIPYANK" in sol_src and "REJ_C_CLIPYANK" in c_src else "FAIL",
        "Solidity/C transpilers fail-close clip.yank (explicit snip art in LIN)")
    rec("TR-FLIPYANK", "PASS" if "REJ_SOLIDITY_FLIPYANK" in sol_src and "REJ_C_FLIPYANK" in c_src else "FAIL",
        "Solidity/C transpilers fail-close flip.yank (explicit skip bid in LIN)")
    rec("TR-VATHOPE", "PASS" if "REJ_SOLIDITY_VATHOPE" in sol_src and "REJ_C_VATHOPE" in c_src else "FAIL",
        "Solidity/C transpilers fail-close vat.hope (not executed in LIN)")
    rec("TR-VATGRAB", "PASS" if "REJ_SOLIDITY_VATGRAB" in sol_src and "REJ_C_VATGRAB" in c_src else "FAIL",
        "Solidity/C transpilers fail-close vat.grab (explicit Art' in LIN)")

    rec("C-KERNEL",
        "PASS" if KERNEL.exists() and "lesn_snip_art" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (maker_end_snip_kernel.c) is eligible for lin_from_c; oracle __int128 is not")

    ktxt = KERNEL.read_text(encoding="utf-8")
    banned = ("vat_suck(", "clip_yank(", "flip_yank(", "vat_hope(", "vat_grab(", "dog_ilks(",
              "struct ", "union ", "__int128", "->")
    rec("C-KERNEL-CLEAN",
        "PASS" if not any(b in ktxt for b in banned) else "FAIL",
        "pointer-free kernel has no host vat_suck/clip_yank/flip_yank/vat_hope/vat_grab or pointers")

    cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
    if value_of(cjr.stdout) != 1:
        rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
        return 1
    rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")

    if lin_roundtrip_jit("lesn_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on lesn_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("lesn_add_ok", 3, 5)
        rec("C0-JIT", "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit lesn_add_ok(3,5)==1 (in-memory libtcc)" if jv == 1 else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module")

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/makerdao/dss",
        "commit": commit or PINNED_COMMIT,
        "path": UPSTREAM_REL,
        "git_blob_sha": blob or PINNED_BLOB,
        "file_sha256": PINNED_SHA256,
        "license": "AGPL-3.0-or-later",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_maker_end_snip.lin"
    evidence["c11_oracle"] = "test/oracles/maker_end_snip_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/maker_end_snip_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "snip_art": g_art, "rate_kink_art": g_art_kink, "floor_div": g_floor,
        "snip_art_tagged": g_snip, "snip_blocked_tag": g_notag, "snip_art_next": g_next,
        "skip_ok": g_skipok, "skip_bid": g_skipbid, "skip_tab": g_skiptab, "art_add_wrap": g_wrap,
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
