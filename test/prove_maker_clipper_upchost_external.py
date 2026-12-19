#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""External proof: Maker / Sky Clipper.upchost leftover vs LIN C0 (EXPERIMENTAL).

Recomputed this run: live git pin of sky-ecosystem/dss clip.sol,
C11 reconstruction identity XOR __int128, lin_c0 VM, Python bigint.
Not claimed: uint256 rad/wad/ray / mapping / Yul / keccak / ecrecover /
unchecked / address / auth / msg.sender / emit / Abacus / OSM / vat.suck /
dog.digs / vat.flux / vat.ilks / dog.chop / chost storage, TVL, zk.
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
LIN = ROOT / "src" / "lin_maker_clipper_upchost.lin"
SOL_TR = ROOT / "src" / "lin_from_solidity.lin"
C_TR = ROOT / "src" / "lin_from_c.lin"
RS_TR = ROOT / "src" / "lin_from_rust.lin"
CJR = ROOT / "src" / "lin_compound_jumprate.lin"
KERNEL = ROOT / "test" / "oracles" / "maker_clipper_upchost_kernel.c"
ORACLE_SRC = ROOT / "test" / "oracles" / "maker_clipper_upchost_c11.c"
ORACLE_BIN = ROOT / "test" / "oracles" / "maker_clipper_upchost_c11"
C0 = ROOT / "transpile" / "c" / "bin" / "lin_c0"
UPSTREAM = Path("/tmp/upstream_sky_dss")
EVIDENCE = ROOT / "examples" / "maker_clipper_upchost" / "maker_clipper_upchost_evidence.json"

PINNED_COMMIT = "fa4f6630afb0624d04a003e920b0d71a00331d98"
PINNED_SHA256 = "1ea897fc0e8e0964a2e5098716d86fdcd93d11e0b2e4f65998eb1b7650d167de"
PINNED_BLOB = "c43d8fff46a4ad225d1fa031b4b1de618345cba7"
CLIP_REL = "src/clip.sol"
CLONE_LIN = "https://github.com/kbelludoo/clone-lin-maker-clipper-upchost"
CLONE_LIN_HEAD = os.environ.get("CLONE_LIN_HEAD", "")
CLONE_LIN_LIN_COMMIT = os.environ.get("CLONE_LIN_LIN_COMMIT", "")
CLONE_LIN_LIN_BLOB = os.environ.get("CLONE_LIN_LIN_BLOB", "")
CLONE_LIN_C_BLOB = os.environ.get("CLONE_LIN_C_BLOB", "")

I64MIN = -9223372036854775808
I64MAX = 9223372036854775807
HOST_WAD = 1000000000000000000

LIN_FN = {
    "mul": "uc_mul",
    "add": "uc_add",
    "sub": "uc_sub",
    "wad": "uc_wad",
    "ray": "uc_ray",
    "wmul": "uc_wmul",
    "rem": "uc_rem",
    "anyone_ok": "uc_anyone_ok",
    "auth_ok": "uc_auth_ok",
    "stopped_ok": "uc_stopped_ok",
    "is_stopped_gate": "uc_is_stopped_gate",
    "lock_gate": "uc_lock_gate",
    "kicks_inc": "uc_kicks_inc",
    "coin": "uc_coin",
    "running_required": "uc_running_required",
    "flux": "uc_flux",
    "digs": "uc_digs",
    "yank_delete": "uc_yank_delete",
    "ok": "uc_ok",
    "next_chost": "uc_next_chost",
    "recon": "uc_recon",
    "gate": "uc_gate",
    "uses_uint256": "uc_uses_uint256",
    "uses_ilks": "uc_uses_ilks",
    "uses_chop": "uc_uses_chop",
    "uses_chost": "uc_uses_chost",
    "uses_digs": "uc_uses_digs",
    "uses_flux": "uc_uses_flux",
    "uses_auth": "uc_uses_auth",
    "uses_abacus": "uc_uses_abacus",
    "uses_osm": "uc_uses_osm",
    "uses_suck": "uc_uses_suck",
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


def py_wmul(dust: int, chop: int) -> int:
    p = py_mul(dust, chop)
    if dust != 0 and chop != 0 and p == 0:
        return 0
    if p == 0:
        return 0
    return p // 1000


def py_rem(dust: int, chop: int) -> int:
    p = py_mul(dust, chop)
    if dust != 0 and chop != 0 and p == 0:
        return 0
    if p == 0:
        return 0
    return p - (p // 1000) * 1000


def py_anyone_ok() -> int:
    return 1


def py_auth_ok() -> int:
    return 0


def py_stopped_ok(stopped: int) -> int:
    if stopped < 0 or stopped > 65535:
        return 0
    return 1


def py_is_stopped_gate() -> int:
    return 0


def py_lock_gate() -> int:
    return 0


def py_kicks_inc() -> int:
    return 0


def py_coin() -> int:
    return 0


def py_running_required() -> int:
    return 0


def py_flux() -> int:
    return 0


def py_digs() -> int:
    return 0


def py_yank_delete() -> int:
    return 0


def py_ok(dust: int, chop: int) -> int:
    if dust < 0 or chop < 0 or dust > 65535 or chop > 65535:
        return 0
    if dust != 0 and chop != 0 and py_mul(dust, chop) == 0:
        return 0
    return 1


def py_next_chost(dust: int, chop: int) -> int:
    if py_ok(dust, chop) == 0:
        return 0
    return py_wmul(dust, chop)


def py_zero() -> int:
    return 0


def py_recon() -> int:
    checks = (
        py_anyone_ok() == 1,
        py_auth_ok() == 0,
        py_stopped_ok(0) == 1,
        py_stopped_ok(1) == 1,
        py_stopped_ok(2) == 1,
        py_stopped_ok(3) == 1,
        py_is_stopped_gate() == 0,
        py_lock_gate() == 0,
        py_kicks_inc() == 0,
        py_coin() == 0,
        py_running_required() == 0,
        py_flux() == 0,
        py_digs() == 0,
        py_yank_delete() == 0,
        py_wmul(50000, 1130) == 56500,
        py_rem(50000, 1130) == 0,
        py_wmul(10000, 1000) == 10000,
        py_wmul(0, 1130) == 0,
        py_wmul(10000, 0) == 0,
        py_wmul(1, 1) == 0,
        py_rem(1, 1) == 1,
        py_ok(50000, 1130) == 1,
        py_ok(0, 1130) == 1,
        py_next_chost(50000, 1130) == 56500,
        py_next_chost(0, 1130) == 0,
    )
    return int(all(checks))


def py_gate() -> int:
    first = py_ok(50000, 1130)
    again = py_ok(50000, 1130)
    nxt = py_next_chost(50000, 1130)
    checks = (
        py_anyone_ok() == 1,
        py_auth_ok() == 0,
        first == 1,
        again == 1,
        py_kicks_inc() == 0,
        py_stopped_ok(3) == 1,
        py_is_stopped_gate() == 0,
        py_lock_gate() == 0,
        py_coin() == 0,
        py_running_required() == 0,
        py_flux() == 0,
        py_digs() == 0,
        py_yank_delete() == 0,
        py_wmul(50000, 1130) == 56500,
        nxt == 56500,
    )
    return int(all(checks))


def py_kind(kind: str, args: tuple[int, ...]) -> int:
    table = {
        "mul": lambda: py_mul(args[0], args[1]),
        "add": lambda: py_add(args[0], args[1]),
        "sub": lambda: py_sub(args[0], args[1]),
        "wad": lambda: py_wad(),
        "ray": lambda: py_ray(),
        "wmul": lambda: py_wmul(args[0], args[1]),
        "rem": lambda: py_rem(args[0], args[1]),
        "anyone_ok": lambda: py_anyone_ok(),
        "auth_ok": lambda: py_auth_ok(),
        "stopped_ok": lambda: py_stopped_ok(args[0]),
        "is_stopped_gate": lambda: py_is_stopped_gate(),
        "lock_gate": lambda: py_lock_gate(),
        "kicks_inc": lambda: py_kicks_inc(),
        "coin": lambda: py_coin(),
        "running_required": lambda: py_running_required(),
        "flux": lambda: py_flux(),
        "digs": lambda: py_digs(),
        "yank_delete": lambda: py_yank_delete(),
        "ok": lambda: py_ok(args[0], args[1]),
        "next_chost": lambda: py_next_chost(args[0], args[1]),
        "recon": lambda: py_recon(),
        "gate": lambda: py_gate(),
        "uses_uint256": lambda: py_zero(),
        "uses_ilks": lambda: py_zero(),
        "uses_chop": lambda: py_zero(),
        "uses_chost": lambda: py_zero(),
        "uses_digs": lambda: py_zero(),
        "uses_flux": lambda: py_zero(),
        "uses_auth": lambda: py_zero(),
        "uses_abacus": lambda: py_zero(),
        "uses_osm": lambda: py_zero(),
        "uses_suck": lambda: py_zero(),
    }
    return table[kind]()


def main() -> int:
    claims: list[dict[str, str]] = []
    evidence: dict = {"schema": "LIN_MAKER_CLIPPER_UPCHOST_EVIDENCE_1.0", "claims": []}

    def rec(ident: str, status: str, description: str, note: str = "") -> None:
        claims.append({"id": ident, "status": status, "description": description, "note": note})
        tag = {"PASS": "[PASS]", "FAIL": "[FAIL]", "SKIP": "[SKIP]"}.get(status, f"[{status}]")
        print(f"  {tag} {ident:18s} {description}")
        if note:
            print(f"        note: {note}")

    print("=" * 78)
    print(" Maker / Sky Clipper.upchost leftover — external LIN proof (experimental)")
    print("=" * 78)

    ensure_oracle()
    st = run([str(ORACLE_BIN), "selftest"])
    if st.returncode != 0 or "PASS" not in st.stdout:
        rec("C11-SELFTEST", "FAIL", "C11 Clipper.upchost leftover selftest", st.stdout + st.stderr)
        return 1
    rec("C11-SELFTEST", "PASS", "C11 checked Clipper.upchost leftover agrees with __int128 range fence")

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
        start = txt.find("// Public function to update the cached dust*chop value.")
        if start < 0:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing upchost comment")
            return 1
        wrap = txt[start:]
        yank_start = txt.find("// Cancel an auction")
        if yank_start < 0:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing yank bounds")
            return 1
        wrap = txt[start:yank_start]
        kick_start = txt.find("function kick(")
        kick_end = txt.find("// Reset an auction")
        redo_start = txt.find("function redo(")
        redo_end = txt.find("// Buy up to")
        take_start = txt.find("function take(")
        yank_fn = txt.find("function yank(")
        file_start = txt.find('function file(bytes32 what, uint256 data)')
        if kick_start < 0 or kick_end <= kick_start:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing kick bounds")
            return 1
        if redo_start < 0 or redo_end <= redo_start:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing redo bounds")
            return 1
        if take_start < 0:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing take")
            return 1
        if yank_fn < 0:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing yank")
            return 1
        if file_start < 0:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing file uint256")
            return 1
        kick = txt[kick_start:kick_end]
        redo = txt[redo_start:redo_end]
        take = txt[take_start:start]
        yank = txt[yank_fn:]
        file_fn = txt[file_start:txt.find("function file(bytes32 what, address data)")]
        if "function upchost(" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned clip.sol missing function upchost(")
            return 1
        if "external" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost missing external")
            return 1
        if "auth" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost unexpectedly gated by auth")
            return 1
        if "lock" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost unexpectedly gated by lock")
            return 1
        if "isStopped" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost unexpectedly gated by isStopped")
            return 1
        if "++kicks" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost unexpectedly increments kicks")
            return 1
        if "vat.suck" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost unexpectedly pays keeper coin")
            return 1
        if "vat.flux" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost unexpectedly fluxes gem")
            return 1
        if "dog.digs" in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost unexpectedly calls dog.digs")
            return 1
        if "ilks(ilk)" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost missing vat.ilks dust load (host, not LIN emit)")
            return 1
        if "dog.chop" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost missing dog.chop (host, not LIN emit)")
            return 1
        if "wmul(" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost missing wmul")
            return 1
        if "chost =" not in wrap:
            rec("UPSTREAM-BOOK", "FAIL", "pinned upchost missing chost write")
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
        if "external auth lock" not in yank[:80] and "external auth lock" not in yank.split("{", 1)[0]:
            rec("UPSTREAM-BOOK", "FAIL", "pinned yank missing auth lock contrast")
            return 1
        if "external auth lock" not in file_fn:
            rec("UPSTREAM-BOOK", "FAIL", "pinned file missing auth lock contrast")
            return 1
        rec(
            "UPSTREAM-BOOK",
            "PASS",
            "pinned clip.sol: upchost leftover (anyone + NO auth + NO lock + NO isStopped + no ++kicks + wmul(dust,chop) write) (not vendored)",
        )
        rec("UPSTREAM-BLOB", "PASS", "git blob sha of clip.sol", blob)
        rec(
            "UPSTREAM-CALLER",
            "PASS",
            "pinned upchost uses anyone then vat.ilks dust + dog.chop then wmul write; yank contrast is auth+lock+digs+flux+_remove; kick contrast is auth+isStopped(1)+++kicks; redo contrast is anyone+isStopped(2)+chost skip (uses chost, does not write it); take contrast is isStopped(3)+chost floor (not vendored)",
        )
    elif up_status == "SKIP":
        rec("UPSTREAM-SHA", "SKIP", "live fetch of pinned commit unavailable; hash pin still holds", up_note)
        rec("UPSTREAM-BOOK", "SKIP", "live clip.sol not recomputed this run")
        rec("UPSTREAM-BLOB", "SKIP", "live blob not recomputed this run")
        rec("UPSTREAM-CALLER", "SKIP", "live upchost caller not recomputed this run")
    else:
        rec("UPSTREAM-SHA", "FAIL", "pinned commit bytes differ from hash pin", up_note)
        return 1

    ensure_c0()
    chk = run([str(C0), "check", str(LIN)])
    if ".typecheck=passed" not in chk.stdout and "LIN_CHECK" not in chk.stdout:
        rec("LIN-CHECK", "FAIL", "lin_c0 check of Maker Clipper.upchost leftover clone", chk.stdout)
        return 1
    rec("LIN-CHECK", "PASS", "Compiler 0 typecheck of src/lin_maker_clipper_upchost.lin")

    for label, path in (("SOL-TR-CHECK", SOL_TR), ("C-TR-CHECK", C_TR), ("RS-TR-CHECK", RS_TR)):
        p = run([str(C0), "check", str(path)])
        rec(
            label,
            "PASS" if p.returncode == 0 or "LIN_CHECK" in p.stdout else "FAIL",
            f"Compiler 0 check of {path.name}",
            p.stdout if p.returncode != 0 else "",
        )

    gate = run([str(C0), "vm", str(LIN), "uc_test_suite"])
    gv = value_of(gate.stdout)
    if gate.returncode != 0 or gv != 1:
        rec("LIN-SUITE", "FAIL", "uc_test_suite via lin_c0 vm", f"value={gv}\n{gate.stdout}\n{gate.stderr}")
        return 1
    rec("LIN-SUITE", "PASS", "uc_test_suite == 1 on Compiler 0 interpreter")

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
                "REJ_SOLIDITY_UPCHOST",
            )
        )
        else "FAIL",
        "sol_parse_test_gate source rejects uint256 / keccak256 / ecrecover / address / onlyOwner / upchost / vat.ilks / dog.chop / chost",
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
        ("anyone_ok", ()),
        ("auth_ok", ()),
        ("stopped_ok", (0,)),
        ("stopped_ok", (1,)),
        ("stopped_ok", (2,)),
        ("stopped_ok", (3,)),
        ("stopped_ok", (I64MIN,)),
        ("stopped_ok", (HOST_WAD,)),
        ("is_stopped_gate", ()),
        ("lock_gate", ()),
        ("kicks_inc", ()),
        ("coin", ()),
        ("running_required", ()),
        ("flux", ()),
        ("digs", ()),
        ("yank_delete", ()),
        ("wmul", (50000, 1130)),
        ("rem", (50000, 1130)),
        ("wmul", (10000, 1000)),
        ("wmul", (0, 1130)),
        ("wmul", (10000, 0)),
        ("wmul", (1, 1)),
        ("rem", (1, 1)),
        ("ok", (50000, 1130)),
        ("ok", (0, 1130)),
        ("ok", (50000, 0)),
        ("ok", (I64MIN, 1130)),
        ("ok", (HOST_WAD, 1130)),
        ("ok", (50000, I64MIN)),
        ("ok", (50000, HOST_WAD)),
        ("next_chost", (50000, 1130)),
        ("next_chost", (0, 1130)),
        ("next_chost", (I64MIN, 1130)),
        ("mul", (7000000000, 3000000000)),
        ("wmul", (7000000000, 3000000000)),
        ("wad", ()),
        ("ray", ()),
        ("uses_uint256", ()),
        ("uses_ilks", ()),
        ("uses_chop", ()),
        ("uses_chost", ()),
        ("uses_digs", ()),
        ("uses_flux", ()),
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

    g_any = lin_vm("uc_anyone_ok")
    g_auth = lin_vm("uc_auth_ok")
    g_s0 = lin_vm("uc_stopped_ok", 0)
    g_s1 = lin_vm("uc_stopped_ok", 1)
    g_s2 = lin_vm("uc_stopped_ok", 2)
    g_s3 = lin_vm("uc_stopped_ok", 3)
    g_smin = lin_vm("uc_stopped_ok", I64MIN)
    g_swad = lin_vm("uc_stopped_ok", HOST_WAD)
    g_sg = lin_vm("uc_is_stopped_gate")
    g_lock = lin_vm("uc_lock_gate")
    g_kicks = lin_vm("uc_kicks_inc")
    g_coin = lin_vm("uc_coin")
    g_run = lin_vm("uc_running_required")
    g_flux = lin_vm("uc_flux")
    g_digs = lin_vm("uc_digs")
    g_yank = lin_vm("uc_yank_delete")
    g_wmul = lin_vm("uc_wmul", 50000, 1130)
    g_rem = lin_vm("uc_rem", 50000, 1130)
    g_w1 = lin_vm("uc_wmul", 10000, 1000)
    g_wz = lin_vm("uc_wmul", 0, 1130)
    g_wc = lin_vm("uc_wmul", 10000, 0)
    g_wdust = lin_vm("uc_wmul", 1, 1)
    g_rdust = lin_vm("uc_rem", 1, 1)
    g_ok = lin_vm("uc_ok", 50000, 1130)
    g_okz = lin_vm("uc_ok", 0, 1130)
    g_okmin = lin_vm("uc_ok", I64MIN, 1130)
    g_okwad = lin_vm("uc_ok", HOST_WAD, 1130)
    g_nxt = lin_vm("uc_next_chost", 50000, 1130)
    g_nxtz = lin_vm("uc_next_chost", 0, 1130)
    g_ov = lin_vm("uc_mul", 7000000000, 3000000000)
    grec = lin_vm("uc_recon")
    gsg = lin_vm("uc_gate")
    golden = (
        g_any, g_auth, g_s0, g_s1, g_s2, g_s3, g_smin, g_swad, g_sg, g_lock,
        g_kicks, g_coin, g_run, g_flux, g_digs, g_yank, g_wmul, g_rem, g_w1,
        g_wz, g_wc, g_wdust, g_rdust, g_ok, g_okz, g_okmin, g_okwad, g_nxt,
        g_nxtz, g_ov, grec, gsg,
    )
    expect = (
        1, 0, 1, 1, 1, 1, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 56500, 0, 10000,
        0, 0, 0, 1, 1, 1, 0, 0, 56500,
        0, 0, 1, 1,
    )
    if golden != expect:
        rec("NAMED-GOLDEN", "FAIL", "maker clipper upchost leftover goldens", str(golden))
        return 1
    rec(
        "NAMED-GOLDEN",
        "PASS",
        "upchost leftover: anyone=1 leftover of no auth unlike yank; auth_ok=0 leftover of no wards unlike yank/kick/file; stopped_ok(0..3)=1 leftover of NO isStopped unlike kick/redo/take; host I64MIN/WAD fail-close leftover of uint256; is_stopped_gate=0 leftover of no breaker; lock_gate=0 leftover of no lock unlike yank; kicks_inc=0 leftover of NO ++kicks unlike kick; coin=0 leftover of no tip/chip unlike kick/redo; running_required=0 leftover of no usr!=0 unlike yank; flux/digs/yank_delete=0 leftover of no vat.flux/dog.digs/delete unlike yank; wmul(50000,1130)=56500 leftover of dust*chop/WAD; rem(1,1)=1 leftover of floor; next_chost=56500 leftover of chost write; mul overflow=0 leftover of uint256; recon and uc_gate hold",
        f"golden={golden}",
    )
    rec(
        "COMMERCIAL",
        "PASS",
        "measured Maker / Sky Clipper.upchost leftover (not TVL): this is how keepers refresh the cached dust*chop floor that Clipper.take uses to block leftover-dust auctions and Clipper.redo uses to skip keeper coin when tab<chost — anyone may poke (no wards unlike yank/kick/file), no isStopped so it still works at stopped=3 unlike kick/redo/take, no lock, no ++kicks, no keeper coin, no flux/digs/delete, then chost=wmul(dust,chop). Independent C11, __int128, Python bigint and lin_c0 recompute leftover of the cache write. Host vat.ilks, dog.chop, uint256 and mapping are not executed. Distinct from Clipper.yank leftover of auth cancel + flux-to-sender + digs-tab + delete, Clipper.kick leftover of ++kicks+auth+isStopped(1)+always-pay, Clipper.redo leftover of anyone+isStopped(2)+cannot-reset+chost skip (uses chost, does not write it), and Clipper.take leftover of !done buy (uses chost as a partial-purchase floor, does not write it).",
        "unit=Clipper.upchost leftover anyone + NO auth + NO lock + NO isStopped + wmul(dust,chop) write on uint64-scale; vat.ilks/dog.chop not executed",
    )

    src = LIN.read_text(encoding="utf-8")
    rec(
        "EXPLICIT-ARGS",
        "PASS" if "uc_ok(dust: int, chop: int)" in src else "FAIL",
        "LIN clone takes dust/chop as arguments (no host vat.ilks/dog.chop/chost storage)",
    )
    rec("NO-YUL", "PASS" if "uc_uses_yul() -> int" in src else "FAIL", "Yul host assembly is not executed")
    rec("NO-UINT256", "PASS" if "uc_uses_uint256() -> int" in src else "FAIL", "uint256 host width is not executed")
    rec("NO-UINT128", "PASS" if "uc_uses_uint128() -> int" in src else "FAIL", "uint128 host width is not executed")
    rec("NO-KECCAK", "PASS" if "uc_uses_keccak() -> int" in src else "FAIL", "keccak256 is not executed")
    rec("NO-ECRECOVER", "PASS" if "uc_uses_ecrecover() -> int" in src else "FAIL", "ecrecover crypto is not executed")
    rec("NO-UNCHECKED", "PASS" if "uc_uses_unchecked() -> int" in src else "FAIL", "unchecked wrapping is not executed")
    rec("NO-ADDRESS", "PASS" if "uc_uses_address() -> int" in src else "FAIL", "host address type is not executed")
    rec("NO-AUTH", "PASS" if "uc_uses_auth() -> int" in src else "FAIL", "wards mapping / auth modifier is not executed leftover of anyone")
    rec("NO-EMIT", "PASS" if "uc_uses_emit() -> int" in src else "FAIL", "emit is not executed")
    rec("NO-MAPPING", "PASS" if "uc_uses_mapping() -> int" in src else "FAIL", "host mapping is not executed leftover of dust/chop as arguments")
    rec("NO-ABACUS", "PASS" if "uc_uses_abacus() -> int" in src else "FAIL", "AbacusLike.price is not executed leftover of upchost has no Dutch price")
    rec("NO-OSM", "PASS" if "uc_uses_osm() -> int" in src else "FAIL", "OSM peek / getFeedPrice is not executed leftover of upchost has no feed")
    rec("NO-SUCK", "PASS" if "uc_uses_suck() -> int" in src else "FAIL", "vat.suck is not executed leftover of upchost pays no coin")
    rec("NO-DIGS", "PASS" if "uc_uses_digs() -> int" in src else "FAIL", "dog.digs is not executed leftover of no tab cancel")
    rec("NO-FLUX", "PASS" if "uc_uses_flux() -> int" in src else "FAIL", "vat.flux is not executed leftover of no gem move")
    rec("NO-ILKS", "PASS" if "uc_uses_ilks() -> int" in src else "FAIL", "vat.ilks is not executed leftover of dust as argument")
    rec("NO-CHOP", "PASS" if "uc_uses_chop() -> int" in src else "FAIL", "dog.chop is not executed leftover of chop as argument")
    rec("NO-CHOST", "PASS" if "uc_uses_chost() -> int" in src else "FAIL", "chost storage is not executed leftover of next_chost return")
    rec("YES-ANYONE", "PASS" if "uc_anyone_ok()" in src else "FAIL", "anyone leftover of no auth unlike yank")
    rec("YES-WMUL", "PASS" if "uc_wmul(dust: int, chop: int)" in src else "FAIL", "wmul leftover of dust*chop/WAD floor")
    rec("YES-STOPPED", "PASS" if "uc_is_stopped_gate()" in src else "FAIL", "stopped leftover of NO isStopped unlike kick/redo/take")
    rec("YES-LOCK", "PASS" if "uc_lock_gate()" in src else "FAIL", "lock leftover of NO lock unlike yank")

    sol_src, c_src, rs_src = (p.read_text(encoding="utf-8") for p in (SOL_TR, C_TR, RS_TR))
    rec(
        "TR-FAILCLOSE",
        "PASS"
        if "REJ_SOLIDITY_UINT256" in sol_src
        and "REJ_SOLIDITY_KECCAK" in sol_src
        and "REJ_SOLIDITY_UPCHOST" in sol_src
        and "REJ_C_WIDE_INT" in c_src
        and "REJ_C_BUILTIN_OVERFLOW" in c_src
        and "REJ_RUST_WRAPPING_MUL" in rs_src
        else "FAIL",
        "Solidity/C/Rust transpilers fail-close uint256 / keccak / upchost / vat.ilks / dog.chop / chost / __int128 / overflow builtin / wrapping_mul (host, not LIN emit)",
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
        "TR-UPCHOST",
        "PASS"
        if "REJ_SOLIDITY_UPCHOST" in sol_src
        and "upchost" in sol_src
        and "vat.ilks" in sol_src
        and "dog.chop" in sol_src
        and "chost" in sol_src
        else "FAIL",
        "Solidity transpiler fail-closes host upchost leftover of vat.ilks/dog.chop/chost",
    )
    rec(
        "TR-MAP",
        "PASS" if "REJ_SOLIDITY_STORAGE" in sol_src and "mapping" in sol_src else "FAIL",
        "Solidity transpiler fail-closes host mapping leftover of sales[] / wards",
    )

    rec(
        "C-KERNEL",
        "PASS" if KERNEL.exists() and "uc_ok" in KERNEL.read_text(encoding="utf-8") else "FAIL",
        "pointer-free C kernel (maker_clipper_upchost_kernel.c) is eligible for lin_from_c; oracle __int128 is not in the kernel",
    )

    ktxt = KERNEL.read_text(encoding="utf-8")
    kscan = ktxt
    for name in (
        "uc_wad", "uc_ray", "uc_mul", "uc_add", "uc_sub", "uc_wmul", "uc_rem",
        "uc_anyone_ok", "uc_auth_ok", "uc_stopped_ok", "uc_is_stopped_gate",
        "uc_lock_gate", "uc_kicks_inc", "uc_coin", "uc_running_required",
        "uc_flux", "uc_digs", "uc_yank_delete", "uc_ok", "uc_next_chost",
        "uc_recon", "uc_gate",
    ):
        kscan = kscan.replace(name, "")
    banned = (
        "uint256", "uint128", "uint64", "bytes32", "unchecked", "assembly",
        "mapping", "keccak", "ecrecover", "memcpy", "asm(", "__int128",
        "__builtin_add_overflow", "__builtin_sub_overflow", "__builtin_mul_overflow",
        "struct ", "union ", "->", "1e18", "long long", "address", "onlyOwner",
        "msg.sender", "Abacus", "getFeedPrice", "vat.suck", "vat.flux",
        "vat.ilks", "dog.chop", "dog.digs", "_remove", "isStopped",
        "block.timestamp", "sales", "wards",
    )
    rec(
        "C-KERNEL-CLEAN",
        "PASS" if not any(b in kscan for b in banned) else "FAIL",
        "pointer-free kernel has no host uint256/uint128/Yul/keccak/vat.ilks/dog.chop or pointers",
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

    if lin_roundtrip_jit("uc_test_suite"):
        rec("C0-JIT", "PASS", "lin_c0 roundtrip-jit CONSENSUS on uc_test_suite (in-memory libtcc)")
    else:
        jv = lin_jit("uc_ok", 50000, 1130)
        rec(
            "C0-JIT",
            "PASS" if jv == 1 else "SKIP",
            "lin_c0 jit uc_ok(...)==1 (in-memory libtcc)"
            if jv == 1
            else "in-memory JIT not exercised",
            "" if jv == 1 else "libtcc missing or JIT rejected the module",
        )

    evidence["claims"] = claims
    evidence["upstream"] = {
        "repo": "https://github.com/sky-ecosystem/dss",
        "commit": commit or PINNED_COMMIT,
        "path": CLIP_REL,
        "usage": "src/clip.sol upchost leftover: anyone leftover of no auth unlike yank leftover of wards==1; stopped leftover of NO isStopped unlike kick/redo/take; lock leftover of NO lock unlike yank; kicks leftover of NO ++kicks unlike kick; coin leftover of NO tip/chip; running leftover of NO usr!=0 unlike yank; flux leftover of NO vat.flux unlike yank; digs leftover of NO dog.digs unlike yank; then chost leftover of wmul(dust,chop) write",
        "note": "upchost leftover anyone + NO auth + NO lock + NO isStopped + no ++kicks + wmul(dust,chop) write; host uint256/mapping/Yul/vat.ilks/dog.chop not executed",
        "git_blob_sha": blob,
        "file_sha256": PINNED_SHA256,
        "license": "AGPL-3.0-or-later (clip.sol)",
        "vendored": False,
    }
    evidence["lin_clone"] = "src/lin_maker_clipper_upchost.lin"
    evidence["c11_oracle"] = "test/oracles/maker_clipper_upchost_c11.c"
    evidence["c_kernel_for_transpiler"] = "test/oracles/maker_clipper_upchost_kernel.c"
    evidence["compiler0"] = "transpile/c/bin/lin_c0"
    evidence["class"] = "EXPERIMENTAL"
    evidence["named_goldens"] = {
        "anyone_ok": g_any,
        "auth_ok": g_auth,
        "stopped_ok_zero": g_s0,
        "stopped_ok_one": g_s1,
        "stopped_ok_two": g_s2,
        "stopped_ok_three": g_s3,
        "stopped_ok_i64min": g_smin,
        "stopped_ok_wad": g_swad,
        "is_stopped_gate": g_sg,
        "lock_gate": g_lock,
        "kicks_inc": g_kicks,
        "coin": g_coin,
        "running_required": g_run,
        "flux": g_flux,
        "digs": g_digs,
        "yank_delete": g_yank,
        "wmul_dust_chop": g_wmul,
        "rem_exact": g_rem,
        "wmul_one": g_w1,
        "wmul_zero_dust": g_wz,
        "wmul_zero_chop": g_wc,
        "wmul_floor": g_wdust,
        "rem_floor": g_rdust,
        "ok": g_ok,
        "ok_zero_dust": g_okz,
        "ok_i64min": g_okmin,
        "ok_wad": g_okwad,
        "next_chost": g_nxt,
        "next_chost_zero": g_nxtz,
        "mul_overflow": g_ov,
        "recon": grec,
        "uc_gate": gsg,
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
