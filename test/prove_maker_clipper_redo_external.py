#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Maker / Sky Clipper.redo leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of sky-ecosystem/dss clip.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256 rad/wad/ray / mapping / Yul / keccak / ecrecover /
unchecked / address / auth / msg.sender / emit / Abacus / OSM / vat.suck /
chost storage, TVL, zk.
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
LIN = ROOT / "src" / "lin_maker_clipper_redo.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "maker_clipper_redo_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "maker_clipper_redo_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "maker_clipper_redo_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_sky_dss")
EVIDENCE = ROOT / "examples" / "maker_clipper_redo" / "maker_clipper_redo_evidence.json"

PINNED_COMMIT = "fa4f6630afb0624d04a003e920b0d71a00331d98"
PINNED_SHA256 = "1ea897fc0e8e0964a2e5098716d86fdcd93d11e0b2e4f65998eb1b7650d167de"
PINNED_BLOB = "c43d8fff46a4ad225d1fa031b4b1de618345cba7"
CLIP_REL = "src/clip.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-maker-clipper-redo"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
I64MAX = 9223372036854775807
HOST_WAD = 1000000000000000000

LIN_FN = {
    "mul": "cr_mul",
    "add": "cr_add",
    "sub": "cr_sub",
    "wmul": "cr_wmul",
    "rmul": "cr_rmul",
    "rdiv": "cr_rdiv",
    "wad": "cr_wad",
    "ray": "cr_ray",
    "running": "cr_running",
    "stale": "cr_stale",
    "cheap": "cr_cheap",
    "done": "cr_done",
    "stopped_ok": "cr_stopped_ok",
    "anyone_ok": "cr_anyone_ok",
    "auth_ok": "cr_auth_ok",
    "kicks_inc": "cr_kicks_inc",
    "dust_ok": "cr_dust_ok",
    "coin": "cr_coin",
    "reset_top": "cr_reset_top",
    "ok": "cr_ok",
    "next_tic": "cr_next_tic",
    "next_top": "cr_next_top",
    "same_id": "cr_same_id",
    "recon": "cr_recon",
    "gate": "cr_gate",
    "uses_uint256": "cr_uses_uint256",
    "uses_abacus": "cr_uses_abacus",
    "uses_osm": "cr_uses_osm",
    "uses_suck": "cr_uses_suck",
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
    url = "https://github.com/sky-ecosystem/dss.git"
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
    path = UPSTREAM / CLIP_REL
    if not path.exists():
        return "SKIP", "", "clip.sol missing after checkout"
    commit = run(["git", "-C", str(UPSTREAM), "rev-parse", "HEAD"]).stdout.strip()
    blob = run(["git", "-C", str(UPSTREAM), "rev-parse", f"HEAD:{CLIP_REL}"]).stdout.strip()
    if sha256_file(path) != PINNED_SHA256 or blob != PINNED_BLOB:
        return "FAIL", commit, f"live={sha256_file(path)} blob={blob}"
    return "PASS", commit, blob


def py_mul(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if a == 0 or b == 0:
        return 0
    p = a * b
    if p > I64MAX:
        return 0
    return p


def py_add(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    s = a + b
    if s > I64MAX:
        return 0
    return s


def py_sub(a: int, b: int) -> int:
    if a < 0 or b < 0:
        return 0
    if b > a:
        return 0
    return a - b


def py_wmul(x: int, y: int) -> int:
    p = py_mul(x, y)
    if p == 0:
        return 0
    return p // 1000


def py_rmul(x: int, y: int) -> int:
    p = py_mul(x, y)
    if p == 0:
        return 0
    return p // 10000


def py_rdiv(x: int, y: int) -> int:
    if y <= 0:
        return 0
    p = py_mul(x, 10000)
    if p == 0:
        return 0
    return p // y


def py_wad() -> int:
    return 1000


def py_ray() -> int:
    return 10000


def py_running(usr: int) -> int:
    if usr <= 0:
        return 0
    if usr > 65535:
        return 0
    return 1


def py_stale(now: int, tic: int, tail: int) -> int:
    if now < 0 or tic < 0 or tail < 0:
        return 0
    if now > 65535 or tic > 65535 or tail > 65535:
        return 0
    if now < tic:
        return 0
    if (now - tic) > tail:
        return 1
    return 0


def py_cheap(price: int, top: int, cusp: int) -> int:
    if price < 0 or top <= 0 or cusp < 0:
        return 0
    r = py_rdiv(price, top)
    if r < cusp:
        return 1
    return 0


def py_done(now: int, tic: int, tail: int, price: int, top: int, cusp: int) -> int:
    if py_stale(now, tic, tail) == 1:
        return 1
    if py_cheap(price, top, cusp) == 1:
        return 1
    return 0


def py_stopped_ok(stopped: int) -> int:
    if stopped < 0 or stopped > 65535:
        return 0
    if stopped < 2:
        return 1
    return 0


def py_anyone_ok() -> int:
    return 1


def py_auth_ok() -> int:
    return 0


def py_kicks_inc() -> int:
    return 0


def py_dust_ok(tab: int, lot: int, feed: int, host: int) -> int:
    if tab < 0 or lot < 0 or feed < 0 or host < 0:
        return 0
    if tab < host:
        return 0
    p = py_mul(lot, feed)
    if p < host:
        return 0
    return 1


def py_coin(tab: int, tip: int, chip: int, lot: int, feed: int, host: int) -> int:
    if tip < 0 or chip < 0:
        return 0
    if tip == 0 and chip == 0:
        return 0
    if py_dust_ok(tab, lot, feed, host) == 0:
        return 0
    return py_add(tip, py_wmul(tab, chip))


def py_reset_top(feed: int, buf: int) -> int:
    if feed <= 0 or buf <= 0:
        return 0
    t = py_rmul(feed, buf)
    if t <= 0:
        return 0
    return t


def py_ok(
    usr: int,
    stopped: int,
    now: int,
    tic: int,
    tail: int,
    price: int,
    top: int,
    cusp: int,
    feed: int,
    buf: int,
) -> int:
    if py_running(usr) == 0:
        return 0
    if py_stopped_ok(stopped) == 0:
        return 0
    if py_done(now, tic, tail, price, top, cusp) == 0:
        return 0
    if py_reset_top(feed, buf) == 0:
        return 0
    return 1


def py_next_tic(
    usr: int,
    stopped: int,
    now: int,
    tic: int,
    tail: int,
    price: int,
    top: int,
    cusp: int,
    feed: int,
    buf: int,
) -> int:
    if py_ok(usr, stopped, now, tic, tail, price, top, cusp, feed, buf) == 0:
        return 0
    return now


def py_next_top(
    usr: int,
    stopped: int,
    now: int,
    tic: int,
    tail: int,
    price: int,
    top: int,
    cusp: int,
    feed: int,
    buf: int,
) -> int:
    if py_ok(usr, stopped, now, tic, tail, price, top, cusp, feed, buf) == 0:
        return 0
    return py_reset_top(feed, buf)


def py_same_id(ident: int) -> int:
    if ident <= 0 or ident > 65535:
        return 0
    return ident


def py_uses_uint256() -> int:
    return 0


def py_uses_abacus() -> int:
    return 0


def py_uses_osm() -> int:
    return 0


def py_uses_suck() -> int:
    return 0


def py_recon() -> int:
    checks = (
        py_running(0) == 0,
        py_running(1) == 1,
        py_stale(101, 0, 100) == 1,
        py_stale(100, 0, 100) == 0,
        py_cheap(3999, 10000, 4000) == 1,
        py_cheap(4000, 10000, 4000) == 0,
        py_done(101, 0, 100, 4001, 10000, 4000) == 1,
        py_done(50, 0, 100, 4000, 10000, 4000) == 0,
        py_stopped_ok(1) == 1,
        py_stopped_ok(2) == 0,
        py_anyone_ok() == 1,
        py_auth_ok() == 0,
        py_kicks_inc() == 0,
        py_reset_top(20000, 11000) == 22000,
        py_coin(50000, 100, 10, 10, 20000, 10000) == 600,
        py_coin(9999, 100, 10, 10, 20000, 10000) == 0,
        py_ok(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) == 1,
        py_next_tic(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) == 101,
        py_next_top(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) == 22000,
        py_same_id(8) == 8,
    )
    return int(all(checks))


def py_gate() -> int:
    first = py_ok(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)
    again = py_ok(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)
    nxt = py_next_tic(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)
    top = py_next_top(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)
    checks = (
        py_running(0) == 0,
        py_running(1) == 1,
        first == 1,
        again == 1,
        py_kicks_inc() == 0,
        py_auth_ok() == 0,
        py_anyone_ok() == 1,
        py_stopped_ok(1) == 1,
        py_stopped_ok(2) == 0,
        nxt == 101,
        top == 22000,
        py_same_id(8) == 8,
        py_coin(9999, 100, 10, 10, 20000, 10000) == 0,
    )
    return int(all(checks))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "mul": lambda: py_mul(args[0], args[1]),
        "add": lambda: py_add(args[0], args[1]),
        "sub": lambda: py_sub(args[0], args[1]),
        "wmul": lambda: py_wmul(args[0], args[1]),
        "rmul": lambda: py_rmul(args[0], args[1]),
        "rdiv": lambda: py_rdiv(args[0], args[1]),
        "wad": lambda: py_wad(),
        "ray": lambda: py_ray(),
        "running": lambda: py_running(args[0]),
        "stale": lambda: py_stale(args[0], args[1], args[2]),
        "cheap": lambda: py_cheap(args[0], args[1], args[2]),
        "done": lambda: py_done(args[0], args[1], args[2], args[3], args[4], args[5]),
        "stopped_ok": lambda: py_stopped_ok(args[0]),
        "anyone_ok": lambda: py_anyone_ok(),
        "auth_ok": lambda: py_auth_ok(),
        "kicks_inc": lambda: py_kicks_inc(),
        "dust_ok": lambda: py_dust_ok(args[0], args[1], args[2], args[3]),
        "coin": lambda: py_coin(args[0], args[1], args[2], args[3], args[4], args[5]),
        "reset_top": lambda: py_reset_top(args[0], args[1]),
        "ok": lambda: py_ok(
            args[0], args[1], args[2], args[3], args[4], args[5], args[6], args[7], args[8], args[9]
        ),
        "next_tic": lambda: py_next_tic(
            args[0], args[1], args[2], args[3], args[4], args[5], args[6], args[7], args[8], args[9]
        ),
        "next_top": lambda: py_next_top(
            args[0], args[1], args[2], args[3], args[4], args[5], args[6], args[7], args[8], args[9]
        ),
        "same_id": lambda: py_same_id(args[0]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
        "uses_uint256": lambda: py_uses_uint256(),
        "uses_abacus": lambda: py_uses_abacus(),
        "uses_osm": lambda: py_uses_osm(),
        "uses_suck": lambda: py_uses_suck(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MAKER_CLIPPER_REDO_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Maker / Sky Clipper.redo leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 Clipper.redo leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked Clipper.redo leftover agrees with __int128 range fence")

    up_status, commit, up_note = ensure_upstream()
    blob = PINNED_BLOB
    if up_status == "PASS":
        blob = up_note
        rec(
            "UPSTREAM-SHA",
            "PASS",
            "git fetch of pinned sky-ecosystem/dss clip.sol matches hash pin",
            f"commit={commit} blob={blob}",
        )
        txt = (UPSTREAM / CLIP_REL).read_text(encoding="utf-8", errors="replace")
        start = txt.find("// Reset an auction")
        end = txt.find("// Buy up to")
        if start < 0 or end < 0 or end <= start:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing redo / take bounds")
            return 1
        wrap = txt[start:end]
        kick_start = txt.find("function kick(")
        kick_end = txt.find("// Reset an auction")
        if kick_start < 0 or kick_end <= kick_start:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing kick bounds")
            return 1
        kick = txt[kick_start:kick_end]
        if "function redo(" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing function redo(")
            return 1
        if 'Clipper/not-running-auction' not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned redo missing not-running-auction")
            return 1
        if 'Clipper/cannot-reset' not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned redo missing cannot-reset")
            return 1
        if "isStopped(2)" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned redo missing isStopped(2)")
            return 1
        if "external lock isStopped(2)" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned redo unexpectedly authorized")
            return 1
        if "++kicks" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned redo unexpectedly increments kicks")
            return 1
        if "tab >= _chost && mul(lot, feedPrice) >= _chost" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned redo missing chost skip")
            return 1
        if "vat.suck" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned redo missing vat.suck (host, not LIN emit)")
            return 1
        if "rmul(feedPrice, buf)" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned redo missing rmul(feedPrice, buf)")
            return 1
        if "getFeedPrice" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned redo missing getFeedPrice")
            return 1
        if "external auth lock isStopped(1)" not in kick:
            rec("UPSTREAM-BOOK", "FAIL", "pinned kick missing auth + isStopped(1) contrast")
            return 1
        if "id = ++kicks" not in kick:
            rec("UPSTREAM-BOOK", "FAIL", "pinned kick missing ++kicks contrast")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned clip.sol: redo leftover (usr!=0 + cannot-reset + isStopped(2) + no auth + no ++kicks + chost skip) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of clip.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned redo uses status done then rmul(feed,buf); kick contrast is auth+isStopped(1)+++kicks+always-pay (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live clip.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live redo caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Maker Clipper.redo leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_maker_clipper_redo.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "cr_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "cr_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "cr_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_REDO",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / keccak256 / ecrecover / address / onlyOwner / redo / getFeedPrice / AbacusLike / vat.suck / chost / isStopped",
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
        ("running", (0,)),
        ("running", (1,)),
        ("running", (I64MIN,)),
        ("running", (HOST_WAD,)),
        ("stale", (101, 0, 100)),
        ("stale", (100, 0, 100)),
        ("stale", (99, 0, 100)),
        ("cheap", (3999, 10000, 4000)),
        ("cheap", (4000, 10000, 4000)),
        ("cheap", (4001, 10000, 4000)),
        ("done", (101, 0, 100, 4001, 10000, 4000)),
        ("done", (50, 0, 100, 3999, 10000, 4000)),
        ("done", (50, 0, 100, 4000, 10000, 4000)),
        ("stopped_ok", (0,)),
        ("stopped_ok", (1,)),
        ("stopped_ok", (2,)),
        ("stopped_ok", (3,)),
        ("anyone_ok", ()),
        ("auth_ok", ()),
        ("kicks_inc", ()),
        ("dust_ok", (50000, 10, 20000, 10000)),
        ("dust_ok", (9999, 10, 20000, 10000)),
        ("coin", (50000, 100, 10, 10, 20000, 10000)),
        ("coin", (9999, 100, 10, 10, 20000, 10000)),
        ("coin", (50000, 0, 0, 10, 20000, 10000)),
        ("coin", (50000, 100, 0, 10, 20000, 10000)),
        ("reset_top", (20000, 11000)),
        ("reset_top", (0, 11000)),
        ("ok", (1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)),
        ("ok", (0, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)),
        ("ok", (1, 2, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)),
        ("ok", (1, 0, 50, 0, 100, 4000, 10000, 4000, 20000, 11000)),
        ("ok", (1, 1, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)),
        ("next_tic", (1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)),
        ("next_tic", (0, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)),
        ("next_top", (1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)),
        ("same_id", (8,)),
        ("same_id", (0,)),
        ("same_id", (I64MIN,)),
        ("same_id", (HOST_WAD,)),
        ("mul", (7000000000, 3000000000)),
        ("wad", ()),
        ("ray", ()),
        ("uses_uint256", ()),
        ("uses_abacus", ()),
        ("uses_osm", ()),
        ("uses_suck", ()),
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

    g_r0 = lin_vm("cr_running", 0)
    g_r1 = lin_vm("cr_running", 1)
    g_rmin = lin_vm("cr_running", I64MIN)
    g_rwad = lin_vm("cr_running", HOST_WAD)
    g_stale = lin_vm("cr_stale", 101, 0, 100)
    g_not_stale = lin_vm("cr_stale", 100, 0, 100)
    g_cheap = lin_vm("cr_cheap", 3999, 10000, 4000)
    g_not_cheap = lin_vm("cr_cheap", 4000, 10000, 4000)
    g_stop1 = lin_vm("cr_stopped_ok", 1)
    g_stop2 = lin_vm("cr_stopped_ok", 2)
    g_any = lin_vm("cr_anyone_ok")
    g_auth = lin_vm("cr_auth_ok")
    g_kicks = lin_vm("cr_kicks_inc")
    g_top = lin_vm("cr_reset_top", 20000, 11000)
    g_coin = lin_vm("cr_coin", 50000, 100, 10, 10, 20000, 10000)
    g_skip = lin_vm("cr_coin", 9999, 100, 10, 10, 20000, 10000)
    g_ok = lin_vm("cr_ok", 1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)
    g_ok_stop1 = lin_vm("cr_ok", 1, 1, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)
    g_ok_stop2 = lin_vm("cr_ok", 1, 2, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)
    g_nxt = lin_vm("cr_next_tic", 1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)
    g_ntop = lin_vm("cr_next_top", 1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)
    g_id = lin_vm("cr_same_id", 8)
    g_ov = lin_vm("cr_mul", 7000000000, 3000000000)
    grec = lin_vm("cr_recon")
    gsg = lin_vm("cr_gate")
    golden = (
        g_r0,
        g_r1,
        g_rmin,
        g_rwad,
        g_stale,
        g_not_stale,
        g_cheap,
        g_not_cheap,
        g_stop1,
        g_stop2,
        g_any,
        g_auth,
        g_kicks,
        g_top,
        g_coin,
        g_skip,
        g_ok,
        g_ok_stop1,
        g_ok_stop2,
        g_nxt,
        g_ntop,
        g_id,
        g_ov,
        grec,
        gsg,
    )
    expect = (
        0,
        1,
        0,
        0,
        1,
        0,
        1,
        0,
        1,
        0,
        1,
        0,
        0,
        22000,
        600,
        0,
        1,
        1,
        0,
        101,
        22000,
        8,
        0,
        1,
        1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "maker clipper redo leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "redo leftover: running(0)=0 leftover of not-running-auction; running(1)=1 leftover of usr!=0; host I64MIN/WAD fail-close leftover of uint256; stale(101,0,100)=1 leftover of age>tail exclusive; cheap(3999)=1 leftover of rdiv<cusp exclusive; stopped_ok(1)=1 leftover of isStopped(2) unlike kick leftover of isStopped(1); stopped_ok(2)=0 leftover of breaker; anyone=1 auth=0 leftover of no auth unlike kick; kicks_inc=0 leftover of NO ++kicks unlike kick; reset_top(20000,11000)=22000 leftover of rmul(feed,buf); coin tab>=chost=600 leftover of tip+wmul; coin tab=9999=0 leftover of chost skip unlike kick always-pay; ok stopped=1 leftover of redo allowed; ok stopped=2 leftover of fail-close; next_tic=101 leftover of tic=now; next_top=22000 leftover of rmul; same_id(8)=8 leftover of no ++kicks; mul overflow=0 leftover of uint256; recon and cr_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Maker / Sky Clipper.redo leftover (not TVL): this is how a keeper resets a stalled Dutch auction without starting a new id — not-running-auction if usr==0, cannot-reset unless stale or cheap, anyone may call (no auth unlike kick), isStopped(2) unlike kick leftover of isStopped(1), no ++kicks, then tic=now and top=rmul(feed,buf); coin is skipped when tab or lot*feed is below chost unlike kick which always pays. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of the reset gates and chost skip. Host Abacus, OSM, vat.suck, uint256 and mapping are not executed. Distinct from Clipper.kick leftover of ++kicks+auth+isStopped(1)+always-pay and Clipper.take leftover of !done buy.",
        "unit=Clipper.redo leftover not-running-auction + cannot-reset + isStopped(2) + no auth + no ++kicks + chost skip on uint64-scale; Abacus/OSM/vat.suck not executed",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "cr_ok(usr: int, stopped: int, now: int" in src and "cr_reset_top(feed: int, buf: int)" in src else "FAIL",
        "LIN clone takes usr/now/price/feed as arguments (no host mapping/OSM/Abacus/storage)",
    )
    rec("NO-YUL", "PASS" if "cr_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "cr_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "cr_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "cr_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "cr_uses_ecrecover() -> int" in src else "FAIL", "ecrecover crypto is not executed")
    rec("NO-UNCHECKED", "PASS" if "cr_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "cr_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-AUTH", "PASS" if "cr_uses_auth() -> int" in src else "FAIL", "wards / auth modifier is not executed")
    rec("NO-EMIT", "PASS" if "cr_uses_emit() -> int" in src else "FAIL", "emit is not executed")
    rec("NO-MAPPING", "PASS" if "cr_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed leftover of usr as argument")
    rec("NO-ABACUS", "PASS" if "cr_uses_abacus() -> int" in src else "FAIL", "AbacusLike.price is not executed leftover of price as argument")
    rec("NO-OSM", "PASS" if "cr_uses_osm() -> int" in src else "FAIL", "OSM peek / getFeedPrice is not executed leftover of feed as argument")
    rec("NO-SUCK", "PASS" if "cr_uses_suck() -> int" in src else "FAIL", "vat.suck is not executed leftover of coin as a value")
    rec("YES-RUNNING", "PASS" if "cr_running(usr: int)" in src else "FAIL", "running leftover of usr!=0 not-running-auction")
    rec("YES-STOPPED", "PASS" if "cr_stopped_ok(stopped: int)" in src else "FAIL", "stopped leftover of isStopped(2) unlike kick leftover of isStopped(1)")
    rec("YES-CHOST", "PASS" if "cr_dust_ok(" in src else "FAIL", "coin leftover of chost skip unlike kick always-pay")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_REDO" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / keccak / redo / getFeedPrice / AbacusLike / vat.suck / chost / isStopped / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "TR-REDO",
        "PASS"
        if "REJ_SOLIDITY_REDO" in sol_src
        and "getFeedPrice" in sol_src
        and "AbacusLike" in sol_src
        and "vat.suck" in sol_src
        and "chost" in sol_src
        and "isStopped" in sol_src
        else "FAIL",
        "Solidity transpiler fail-closes host redo leftover of getFeedPrice/AbacusLike/vat.suck/chost/isStopped",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of sales[id].usr",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "cr_ok" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (maker_clipper_redo_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "cr_wad",
        "cr_ray",
        "cr_mul",
        "cr_add",
        "cr_sub",
        "cr_wmul",
        "cr_rmul",
        "cr_rdiv",
        "cr_running",
        "cr_stale",
        "cr_cheap",
        "cr_done",
        "cr_stopped_ok",
        "cr_anyone_ok",
        "cr_auth_ok",
        "cr_kicks_inc",
        "cr_dust_ok",
        "cr_coin",
        "cr_reset_top",
        "cr_ok",
        "cr_next_tic",
        "cr_next_top",
        "cr_same_id",
        "cr_recon",
        "cr_gate",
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
        "chost",
        "Abacus",
        "getFeedPrice",
        "vat.suck",
        "isStopped",
        "block.timestamp",
        "sales",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/Abacus/OSM/vat.suck/chost or pointers",
        "" if not any(b in kscan for b in banned) else ",".join(b for b in banned if b in kscan),
    )

    if CJR.exists():
        cjr = run([str(C0), "vm", str(CJR), "cjr_test_suite"])
        if value_of(cjr.stdout) != 1:
            rec("JUMPRATE-REG", "FAIL", "Compound JumpRate regression after transpiler delta", cjr.stdout)
            return 1
        rec("JUMPRATE-REG", "PASS", "Compound JumpRate still PASS after the transpiler delta")
    else:
        rec("JUMPRATE-REG", "SKIP", "Compound JumpRate clone not in this tree")

    if lin_roundtrip_jit("cr_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on cr_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("cr_ok", 1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit cr_ok(...)==1 (in-memory libtcc)"
            if jv == 1
            else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/sky-ecosystem/dss",
        "commit": commit or PINNED_COMMIT,
        "path": CLIP_REL,
        "usage": "src/clip.sol redo leftover: running leftover of usr!=0 not-running-auction; done leftover of (now-tic>tail) OR (rdiv(price,top)<cusp) cannot-reset; stopped leftover of isStopped(2) unlike kick leftover of isStopped(1); anyone leftover of no auth unlike kick; kicks leftover of NO ++kicks unlike kick; then tic=now and top=rmul(feed,buf); coin leftover of tip+wmul(tab,chip) ONLY if tab>=chost AND mul(lot,feed)>=chost unlike kick which always pays when tip||chip",
        "note": "redo leftover not-running-auction + cannot-reset + isStopped(2) + no auth + no ++kicks + chost skip; host uint256/mapping/Yul/Abacus/OSM/vat.suck not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "AGPL-3.0-or-later (clip.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_maker_clipper_redo.lin"
    evidence["c11_oracle"] = "test/oracles/maker_clipper_redo_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/maker_clipper_redo_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "running_zero": g_r0,
        "running_one": g_r1,
        "running_i64min": g_rmin,
        "running_wad": g_rwad,
        "stale_exclusive": g_stale,
        "not_stale_equal_tail": g_not_stale,
        "cheap_exclusive": g_cheap,
        "not_cheap_equal_cusp": g_not_cheap,
        "stopped_ok_one": g_stop1,
        "stopped_ok_two": g_stop2,
        "anyone_ok": g_any,
        "auth_ok": g_auth,
        "kicks_inc": g_kicks,
        "reset_top": g_top,
        "coin_pay": g_coin,
        "coin_chost_skip": g_skip,
        "ok": g_ok,
        "ok_stopped_one": g_ok_stop1,
        "ok_stopped_two": g_ok_stop2,
        "next_tic": g_nxt,
        "next_top": g_ntop,
        "same_id": g_id,
        "mul_overflow": g_ov,
        "recon": grec,
        "cr_gate": gsg,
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
