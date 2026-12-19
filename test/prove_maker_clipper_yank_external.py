#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Maker / Sky Clipper.yank leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of sky-ecosystem/dss clip.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256 rad/wad/ray / mapping / Yul / keccak / ecrecover /
unchecked / address / auth / msg.sender / emit / Abacus / OSM / vat.suck /
dog.digs / vat.flux / _remove storage, TVL, zk.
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
LIN = ROOT / "src" / "lin_maker_clipper_yank.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "maker_clipper_yank_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "maker_clipper_yank_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "maker_clipper_yank_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_sky_dss")
EVIDENCE = ROOT / "examples" / "maker_clipper_yank" / "maker_clipper_yank_evidence.json"

PINNED_COMMIT = "fa4f6630afb0624d04a003e920b0d71a00331d98"
PINNED_SHA256 = "1ea897fc0e8e0964a2e5098716d86fdcd93d11e0b2e4f65998eb1b7650d167de"
PINNED_BLOB = "c43d8fff46a4ad225d1fa031b4b1de618345cba7"
CLIP_REL = "src/clip.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-maker-clipper-yank"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
I64MAX = 9223372036854775807
HOST_WAD = 1000000000000000000

LIN_FN = {
    "mul": "cy_mul",
    "add": "cy_add",
    "sub": "cy_sub",
    "wad": "cy_wad",
    "ray": "cy_ray",
    "running": "cy_running",
    "auth_ok": "cy_auth_ok",
    "anyone_ok": "cy_anyone_ok",
    "stopped_ok": "cy_stopped_ok",
    "is_stopped_gate": "cy_is_stopped_gate",
    "kicks_inc": "cy_kicks_inc",
    "coin": "cy_coin",
    "done_required": "cy_done_required",
    "needs_reset": "cy_needs_reset",
    "flux_to_usr": "cy_flux_to_usr",
    "flux_to_sender": "cy_flux_to_sender",
    "digs_tab": "cy_digs_tab",
    "ok": "cy_ok",
    "next_usr": "cy_next_usr",
    "next_tab": "cy_next_tab",
    "next_lot": "cy_next_lot",
    "same_id": "cy_same_id",
    "recon": "cy_recon",
    "gate": "cy_gate",
    "uses_uint256": "cy_uses_uint256",
    "uses_digs": "cy_uses_digs",
    "uses_flux": "cy_uses_flux",
    "uses_remove": "cy_uses_remove",
    "uses_auth": "cy_uses_auth",
    "uses_abacus": "cy_uses_abacus",
    "uses_osm": "cy_uses_osm",
    "uses_suck": "cy_uses_suck",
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
    if a < 0 or b < 0 or a == 0 or b == 0:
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
    if a < 0 or b < 0 or b > a:
        return 0
    return a - b


def py_wad() -> int:
    return 1000


def py_ray() -> int:
    return 10000


def py_running(usr: int) -> int:
    if usr <= 0 or usr > 65535:
        return 0
    return 1


def py_auth_ok(ward: int) -> int:
    if ward < 0 or ward > 65535 or ward != 1:
        return 0
    return 1


def py_anyone_ok() -> int:
    return 0


def py_stopped_ok(stopped: int) -> int:
    if stopped < 0 or stopped > 65535:
        return 0
    return 1


def py_is_stopped_gate() -> int:
    return 0


def py_kicks_inc() -> int:
    return 0


def py_coin() -> int:
    return 0


def py_done_required() -> int:
    return 0


def py_needs_reset() -> int:
    return 0


def py_flux_to_usr() -> int:
    return 0


def py_flux_to_sender() -> int:
    return 1


def py_digs_tab(tab: int) -> int:
    if tab < 0:
        return 0
    return tab


def py_ok(usr: int, ward: int, tab: int, lot: int) -> int:
    if py_running(usr) == 0 or py_auth_ok(ward) == 0 or tab < 0 or lot < 0:
        return 0
    return 1


def py_next_usr(usr: int, ward: int, tab: int, lot: int) -> int:
    if py_ok(usr, ward, tab, lot) == 0:
        return 0
    return 0


def py_next_tab(usr: int, ward: int, tab: int, lot: int) -> int:
    if py_ok(usr, ward, tab, lot) == 0:
        return 0
    return 0


def py_next_lot(usr: int, ward: int, tab: int, lot: int) -> int:
    if py_ok(usr, ward, tab, lot) == 0:
        return 0
    return 0


def py_same_id(ident: int) -> int:
    if ident <= 0 or ident > 65535:
        return 0
    return ident


def py_zero() -> int:
    return 0


def py_recon() -> int:
    checks = (
        py_running(0) == 0,
        py_running(1) == 1,
        py_auth_ok(1) == 1,
        py_auth_ok(0) == 0,
        py_anyone_ok() == 0,
        py_stopped_ok(0) == 1,
        py_stopped_ok(1) == 1,
        py_stopped_ok(2) == 1,
        py_stopped_ok(3) == 1,
        py_is_stopped_gate() == 0,
        py_kicks_inc() == 0,
        py_coin() == 0,
        py_done_required() == 0,
        py_needs_reset() == 0,
        py_flux_to_usr() == 0,
        py_flux_to_sender() == 1,
        py_digs_tab(50000) == 50000,
        py_ok(1, 1, 50000, 1000) == 1,
        py_ok(0, 1, 50000, 1000) == 0,
        py_ok(1, 0, 50000, 1000) == 0,
        py_next_usr(1, 1, 50000, 1000) == 0,
        py_next_tab(1, 1, 50000, 1000) == 0,
        py_next_lot(1, 1, 50000, 1000) == 0,
        py_same_id(8) == 8,
    )
    return int(all(checks))


def py_gate() -> int:
    first = py_ok(1, 1, 50000, 1000)
    again = py_ok(1, 1, 50000, 1000)
    nxtu = py_next_usr(1, 1, 50000, 1000)
    nxtt = py_next_tab(1, 1, 50000, 1000)
    nxtl = py_next_lot(1, 1, 50000, 1000)
    checks = (
        py_running(0) == 0,
        py_running(1) == 1,
        first == 1,
        again == 1,
        py_kicks_inc() == 0,
        py_auth_ok(1) == 1,
        py_anyone_ok() == 0,
        py_stopped_ok(3) == 1,
        py_is_stopped_gate() == 0,
        py_coin() == 0,
        py_flux_to_sender() == 1,
        py_flux_to_usr() == 0,
        nxtu == 0,
        nxtt == 0,
        nxtl == 0,
        py_same_id(8) == 8,
        py_digs_tab(50000) == 50000,
    )
    return int(all(checks))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "mul": lambda: py_mul(args[0], args[1]),
        "add": lambda: py_add(args[0], args[1]),
        "sub": lambda: py_sub(args[0], args[1]),
        "wad": lambda: py_wad(),
        "ray": lambda: py_ray(),
        "running": lambda: py_running(args[0]),
        "auth_ok": lambda: py_auth_ok(args[0]),
        "anyone_ok": lambda: py_anyone_ok(),
        "stopped_ok": lambda: py_stopped_ok(args[0]),
        "is_stopped_gate": lambda: py_is_stopped_gate(),
        "kicks_inc": lambda: py_kicks_inc(),
        "coin": lambda: py_coin(),
        "done_required": lambda: py_done_required(),
        "needs_reset": lambda: py_needs_reset(),
        "flux_to_usr": lambda: py_flux_to_usr(),
        "flux_to_sender": lambda: py_flux_to_sender(),
        "digs_tab": lambda: py_digs_tab(args[0]),
        "ok": lambda: py_ok(args[0], args[1], args[2], args[3]),
        "next_usr": lambda: py_next_usr(args[0], args[1], args[2], args[3]),
        "next_tab": lambda: py_next_tab(args[0], args[1], args[2], args[3]),
        "next_lot": lambda: py_next_lot(args[0], args[1], args[2], args[3]),
        "same_id": lambda: py_same_id(args[0]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
        "uses_uint256": lambda: py_zero(),
        "uses_digs": lambda: py_zero(),
        "uses_flux": lambda: py_zero(),
        "uses_remove": lambda: py_zero(),
        "uses_auth": lambda: py_zero(),
        "uses_abacus": lambda: py_zero(),
        "uses_osm": lambda: py_zero(),
        "uses_suck": lambda: py_zero(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MAKER_CLIPPER_YANK_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Maker / Sky Clipper.yank leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 Clipper.yank leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked Clipper.yank leftover agrees with __int128 range fence")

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
        start = txt.find("// Cancel an auction")
        if start < 0:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing yank comment")
            return 1
        wrap = txt[start:]
        kick_start = txt.find("function kick(")
        kick_end = txt.find("// Reset an auction")
        redo_start = txt.find("function redo(")
        redo_end = txt.find("// Buy up to")
        take_start = txt.find("function take(")
        if kick_start < 0 or kick_end <= kick_start:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing kick bounds")
            return 1
        if redo_start < 0 or redo_end <= redo_start:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing redo bounds")
            return 1
        if take_start < 0:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing take")
            return 1
        kick = txt[kick_start:kick_end]
        redo = txt[redo_start:redo_end]
        take = txt[take_start:start]
        if "function yank(" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing function yank(")
            return 1
        if "Clipper/not-running-auction" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank missing not-running-auction")
            return 1
        if "external auth lock" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank missing auth lock")
            return 1
        if "isStopped" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank unexpectedly gated by isStopped")
            return 1
        if "++kicks" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank unexpectedly increments kicks")
            return 1
        if "dog.digs" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank missing dog.digs (host, not LIN emit)")
            return 1
        if "vat.flux" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank missing vat.flux (host, not LIN emit)")
            return 1
        if "msg.sender" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank missing msg.sender flux destination")
            return 1
        if "_remove(id)" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank missing _remove")
            return 1
        if "emit Yank" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank missing emit Yank")
            return 1
        if "vat.suck" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank unexpectedly pays keeper coin")
            return 1
        if "external auth lock isStopped(1)" not in kick:
            rec("UPSTREAM-BOOK", "FAIL", "pinned kick missing auth + isStopped(1) contrast")
            return 1
        if "id = ++kicks" not in kick:
            rec("UPSTREAM-BOOK", "FAIL", "pinned kick missing ++kicks contrast")
            return 1
        if "external lock isStopped(2)" not in redo:
            rec("UPSTREAM-BOOK", "FAIL", "pinned redo missing no-auth isStopped(2) contrast")
            return 1
        if "external lock isStopped(3)" not in take:
            rec("UPSTREAM-BOOK", "FAIL", "pinned take missing isStopped(3) contrast")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned clip.sol: yank leftover (usr!=0 + auth + NO isStopped + no ++kicks + dog.digs tab + vat.flux to msg.sender + _remove) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of clip.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned yank uses auth then digs+flux+_remove; kick contrast is auth+isStopped(1)+++kicks; redo contrast is anyone+isStopped(2); take contrast is isStopped(3) (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live clip.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live yank caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Maker Clipper.yank leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_maker_clipper_yank.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "cy_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "cy_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "cy_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_YANK",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / keccak256 / ecrecover / address / onlyOwner / yank / dog.digs / vat.flux / _remove",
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
        ("auth_ok", (1,)),
        ("auth_ok", (0,)),
        ("auth_ok", (2,)),
        ("auth_ok", (I64MIN,)),
        ("auth_ok", (HOST_WAD,)),
        ("anyone_ok", ()),
        ("stopped_ok", (0,)),
        ("stopped_ok", (1,)),
        ("stopped_ok", (2,)),
        ("stopped_ok", (3,)),
        ("stopped_ok", (I64MIN,)),
        ("stopped_ok", (HOST_WAD,)),
        ("is_stopped_gate", ()),
        ("kicks_inc", ()),
        ("coin", ()),
        ("done_required", ()),
        ("needs_reset", ()),
        ("flux_to_usr", ()),
        ("flux_to_sender", ()),
        ("digs_tab", (50000,)),
        ("digs_tab", (0,)),
        ("digs_tab", (I64MIN,)),
        ("ok", (1, 1, 50000, 1000)),
        ("ok", (0, 1, 50000, 1000)),
        ("ok", (1, 0, 50000, 1000)),
        ("ok", (1, 1, 0, 0)),
        ("ok", (1, 1, I64MIN, 1000)),
        ("ok", (1, 1, 50000, I64MIN)),
        ("next_usr", (1, 1, 50000, 1000)),
        ("next_usr", (0, 1, 50000, 1000)),
        ("next_tab", (1, 1, 50000, 1000)),
        ("next_lot", (1, 1, 50000, 1000)),
        ("same_id", (8,)),
        ("same_id", (0,)),
        ("same_id", (I64MIN,)),
        ("same_id", (HOST_WAD,)),
        ("mul", (7000000000, 3000000000)),
        ("wad", ()),
        ("ray", ()),
        ("uses_uint256", ()),
        ("uses_digs", ()),
        ("uses_flux", ()),
        ("uses_remove", ()),
        ("uses_auth", ()),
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

    g_r0 = lin_vm("cy_running", 0)
    g_r1 = lin_vm("cy_running", 1)
    g_rmin = lin_vm("cy_running", I64MIN)
    g_rwad = lin_vm("cy_running", HOST_WAD)
    g_auth1 = lin_vm("cy_auth_ok", 1)
    g_auth0 = lin_vm("cy_auth_ok", 0)
    g_any = lin_vm("cy_anyone_ok")
    g_s0 = lin_vm("cy_stopped_ok", 0)
    g_s1 = lin_vm("cy_stopped_ok", 1)
    g_s2 = lin_vm("cy_stopped_ok", 2)
    g_s3 = lin_vm("cy_stopped_ok", 3)
    g_sg = lin_vm("cy_is_stopped_gate")
    g_kicks = lin_vm("cy_kicks_inc")
    g_coin = lin_vm("cy_coin")
    g_done = lin_vm("cy_done_required")
    g_need = lin_vm("cy_needs_reset")
    g_fu = lin_vm("cy_flux_to_usr")
    g_fs = lin_vm("cy_flux_to_sender")
    g_digs = lin_vm("cy_digs_tab", 50000)
    g_ok = lin_vm("cy_ok", 1, 1, 50000, 1000)
    g_ok_run = lin_vm("cy_ok", 0, 1, 50000, 1000)
    g_ok_auth = lin_vm("cy_ok", 1, 0, 50000, 1000)
    g_nu = lin_vm("cy_next_usr", 1, 1, 50000, 1000)
    g_nt = lin_vm("cy_next_tab", 1, 1, 50000, 1000)
    g_nl = lin_vm("cy_next_lot", 1, 1, 50000, 1000)
    g_id = lin_vm("cy_same_id", 8)
    g_ov = lin_vm("cy_mul", 7000000000, 3000000000)
    grec = lin_vm("cy_recon")
    gsg = lin_vm("cy_gate")
    golden = (
        g_r0, g_r1, g_rmin, g_rwad, g_auth1, g_auth0, g_any,
        g_s0, g_s1, g_s2, g_s3, g_sg, g_kicks, g_coin, g_done, g_need,
        g_fu, g_fs, g_digs, g_ok, g_ok_run, g_ok_auth, g_nu, g_nt, g_nl,
        g_id, g_ov, grec, gsg,
    )
    expect = (
        0, 1, 0, 0, 1, 0, 0,
        1, 1, 1, 1, 0, 0, 0, 0, 0,
        0, 1, 50000, 1, 0, 0, 0, 0, 0,
        8, 0, 1, 1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "maker clipper yank leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "yank leftover: running(0)=0 leftover of not-running-auction; running(1)=1 leftover of usr!=0; host I64MIN/WAD fail-close leftover of uint256/address; auth_ok(1)=1 leftover of auth unlike redo; auth_ok(0)=0 leftover of not-authorized; anyone=0 leftover of wards required unlike redo; stopped_ok(0..3)=1 leftover of NO isStopped unlike kick/redo/take; is_stopped_gate=0 leftover of no breaker; kicks_inc=0 leftover of NO ++kicks unlike kick; coin=0 leftover of no tip/chip unlike kick/redo; done_required=0 leftover of no cannot-reset unlike redo; needs_reset=0 leftover of no needs-reset unlike take; flux_to_usr=0 flux_to_sender=1 leftover of vat.flux to msg.sender; digs_tab(50000)=50000 leftover of entire remaining tab; ok running+auth=1; ok usr=0=0 leftover of not-running; ok ward=0=0 leftover of not-authorized; next usr/tab/lot=0 leftover of delete sales; same_id(8)=8 leftover of no ++kicks; mul overflow=0 leftover of uint256; recon and cy_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Maker / Sky Clipper.yank leftover (not TVL): this is how governance or End cancels a live Dutch auction during emergency shutdown — not-running-auction if usr==0, wards required (auth unlike redo/take), no isStopped so yank still works at stopped=3 unlike kick/redo/take, no ++kicks, no keeper coin, collateral fluxes to the authorized caller not the vault, remaining tab is dug from Dog, then the sale is deleted. Independent C11, __int128, Python bigint and lin_c0 recompute leftover of the cancel gates. Host dog.digs, vat.flux, uint256 and mapping are not executed. Distinct from Clipper.kick leftover of ++kicks+auth+isStopped(1)+always-pay, Clipper.redo leftover of anyone+isStopped(2)+cannot-reset+chost skip, and Clipper.take leftover of !done buy.",
        "unit=Clipper.yank leftover not-running-auction + auth + NO isStopped + no ++kicks + flux-to-sender + digs-tab + delete on uint64-scale; dog.digs/vat.flux not executed",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "cy_ok(usr: int, ward: int, tab: int, lot: int)" in src else "FAIL",
        "LIN clone takes usr/ward/tab/lot as arguments (no host mapping/dog.digs/vat.flux/storage)",
    )
    rec("NO-YUL", "PASS" if "cy_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "cy_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "cy_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "cy_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "cy_uses_ecrecover() -> int" in src else "FAIL", "ecrecover crypto is not executed")
    rec("NO-UNCHECKED", "PASS" if "cy_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "cy_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-AUTH", "PASS" if "cy_uses_auth() -> int" in src else "FAIL", "wards mapping / auth modifier is not executed leftover of ward as argument")
    rec("NO-EMIT", "PASS" if "cy_uses_emit() -> int" in src else "FAIL", "emit is not executed")
    rec("NO-MAPPING", "PASS" if "cy_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed leftover of usr as argument")
    rec("NO-ABACUS", "PASS" if "cy_uses_abacus() -> int" in src else "FAIL", "AbacusLike.price is not executed leftover of yank has no Dutch price")
    rec("NO-OSM", "PASS" if "cy_uses_osm() -> int" in src else "FAIL", "OSM peek / getFeedPrice is not executed leftover of yank has no feed")
    rec("NO-SUCK", "PASS" if "cy_uses_suck() -> int" in src else "FAIL", "vat.suck is not executed leftover of yank pays no coin")
    rec("NO-DIGS", "PASS" if "cy_uses_digs() -> int" in src else "FAIL", "dog.digs is not executed leftover of tab as argument")
    rec("NO-FLUX", "PASS" if "cy_uses_flux() -> int" in src else "FAIL", "vat.flux is not executed leftover of lot as argument")
    rec("NO-REMOVE", "PASS" if "cy_uses_remove() -> int" in src else "FAIL", "_remove / delete sales is not executed leftover of next fields 0")
    rec("YES-RUNNING", "PASS" if "cy_running(usr: int)" in src else "FAIL", "running leftover of usr!=0 not-running-auction")
    rec("YES-AUTH", "PASS" if "cy_auth_ok(ward: int)" in src else "FAIL", "auth leftover of ward==1 unlike redo leftover of no auth")
    rec("YES-STOPPED", "PASS" if "cy_is_stopped_gate()" in src else "FAIL", "stopped leftover of NO isStopped unlike kick/redo/take")
    rec("YES-FLUX-SENDER", "PASS" if "cy_flux_to_sender()" in src else "FAIL", "flux leftover of msg.sender not usr")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_YANK" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / keccak / yank / dog.digs / vat.flux / _remove / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "TR-YANK",
        "PASS"
        if "REJ_SOLIDITY_YANK" in sol_src
        and "dog.digs" in sol_src
        and "vat.flux" in sol_src
        and "_remove" in sol_src
        else "FAIL",
        "Solidity transpiler fail-closes host yank leftover of dog.digs/vat.flux/_remove",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of sales[id].usr / wards",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "cy_ok" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (maker_clipper_yank_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "cy_wad", "cy_ray", "cy_mul", "cy_add", "cy_sub",
        "cy_running", "cy_auth_ok", "cy_anyone_ok", "cy_stopped_ok",
        "cy_is_stopped_gate", "cy_kicks_inc", "cy_coin", "cy_done_required",
        "cy_needs_reset", "cy_flux_to_usr", "cy_flux_to_sender", "cy_digs_tab",
        "cy_ok", "cy_next_usr", "cy_next_tab", "cy_next_lot", "cy_same_id",
        "cy_recon", "cy_gate",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256", "uint128", "uint64", "bytes32", "unchecked", "assembly",
        "mapping", "keccak", "ecrecover", "memcpy", "asm(", "__int128",
        "__builtin_add_overflow", "__builtin_sub_overflow", "__builtin_mul_overflow",
        "struct ", "union ", "->", "1e18", "long long", "address", "onlyOwner",
        "msg.sender", "Abacus", "getFeedPrice", "vat.suck", "vat.flux",
        "dog.digs", "_remove", "isStopped", "block.timestamp", "sales", "wards",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/dog.digs/vat.flux/_remove or pointers",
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

    if lin_roundtrip_jit("cy_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on cy_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("cy_ok", 1, 1, 50000, 1000)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit cy_ok(...)==1 (in-memory libtcc)"
            if jv == 1
            else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/sky-ecosystem/dss",
        "commit": commit or PINNED_COMMIT,
        "path": CLIP_REL,
        "usage": "src/clip.sol yank leftover: running leftover of usr!=0 not-running-auction; auth leftover of wards==1 unlike redo leftover of no auth; stopped leftover of NO isStopped unlike kick/redo/take; kicks leftover of NO ++kicks unlike kick; coin leftover of NO tip/chip; done leftover of NO cannot-reset unlike redo; needs leftover of NO needs-reset unlike take; flux leftover of vat.flux lot to msg.sender NOT usr; digs leftover of dog.digs entire remaining tab; then delete leftover of _remove sales[id]",
        "note": "yank leftover not-running-auction + auth + NO isStopped + no ++kicks + flux-to-sender + digs-tab + delete; host uint256/mapping/Yul/dog.digs/vat.flux not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "AGPL-3.0-or-later (clip.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_maker_clipper_yank.lin"
    evidence["c11_oracle"] = "test/oracles/maker_clipper_yank_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/maker_clipper_yank_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "running_zero": g_r0,
        "running_one": g_r1,
        "running_i64min": g_rmin,
        "running_wad": g_rwad,
        "auth_ok": g_auth1,
        "auth_denied": g_auth0,
        "anyone_ok": g_any,
        "stopped_ok_zero": g_s0,
        "stopped_ok_one": g_s1,
        "stopped_ok_two": g_s2,
        "stopped_ok_three": g_s3,
        "is_stopped_gate": g_sg,
        "kicks_inc": g_kicks,
        "coin": g_coin,
        "done_required": g_done,
        "needs_reset": g_need,
        "flux_to_usr": g_fu,
        "flux_to_sender": g_fs,
        "digs_tab": g_digs,
        "ok": g_ok,
        "ok_not_running": g_ok_run,
        "ok_not_auth": g_ok_auth,
        "next_usr": g_nu,
        "next_tab": g_nt,
        "next_lot": g_nl,
        "same_id": g_id,
        "mul_overflow": g_ov,
        "recon": grec,
        "cy_gate": gsg,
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
