# MakerDAO End.free leftover ink — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of MakerDAO
`End.free` leftover-collateral exit after `art == 0`. The published LIN copy
lives in a separate repository.

- **Upstream (hash-pinned, not vendored):** [makerdao/dss](https://github.com/makerdao/dss) `src/end.sol` AGPL-3.0-or-later
  commit `fa4f6630afb0624d04a003e920b0d71a00331d98`
  sha256 `40eca7c82e6794a4dabfa9b6ae41f177dd3c0bafacefc14f060b88f52667adef`
  blob `14e17b195c82bf0266db7bb78252b7b689f8b42f`
- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-maker-end-free
- **LIN kernel (lin-open, for recomputing proofs):** `src/lin_maker_end_free.lin`
- **C11 oracle:** `test/oracles/maker_end_free_c11.c`
- **Pointer-free kernel:** `test/oracles/maker_end_free_kernel.c`
- **Harness:** `python3 test/prove_maker_end_free_external.py` / `make maker-end-free-proof`
- **Class:** EXPERIMENTAL uint64-scale (`WAD'=1e6`). Not mainnet uint256. Not a production End replacement.

## What is claimed

Experimental reproduction of

- `free`: `live == 0` (still-live fail-closes)
- `art == 0` (remaining debt fail-closes)
- leftover `ink` returned to the owner; signed grab `dink = -ink`; `dart = 0`
- negative `ink` fail-closes (i64 analogue of `ink <= 2**255`)

`live` / `ink` / `art` are arguments. `vat.urns` / `vat.grab` / `emit Free` / `2**255` are not executed.
Wrapping add/mul fail-close to 0.

Named goldens (`WAD'=1e6`):

| id | inputs | result |
|---|---|---|
| leftover 50 | live=0 art=0 ink=50e6 | **50000000** |
| leftover 100 | live=0 art=0 ink=100e6 | **100000000** |
| still live | live=1 | **ok=0** |
| art remaining | art=1 | **ok=0** |
| empty urn | ink=0 art=0 live=0 | **ok=1 ink=0** |
| signed dink | leftover 50 | **-50000000** |
| neg ink | ink=-1 | **ok=0** |

Distinct from cage/skim/flow (`clone-lin-maker-end`), thaw/pack/cash
(`clone-lin-maker-end-thaw`), and snip/skip (`clone-lin-maker-end-snip`).

## What is not claimed

- `vat.urns` / `vat.grab` / `emit Free` / `2**255` execution
- LIN replacing Maker, Sky, or the EVM
- TVL or dollar savings
- zk soundness
- mainnet uint256 / WAD=1e18
- cage/skim/flow, thaw/pack/cash, or snip/skip

Machine-written evidence for a given run is in `maker_end_free_evidence.json`
(produced by the harness; do not hand-edit).
