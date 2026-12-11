# Maker End snip/skip — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of MakerDAO
`End` snip / skip auction-cancel math. The published LIN copy lives in a separate repository.

- **Upstream (hash-pinned, not vendored):** [makerdao/dss](https://github.com/makerdao/dss) `src/end.sol` AGPL-3.0-or-later
  commit `fa4f6630afb0624d04a003e920b0d71a00331d98`
  sha256 `40eca7c82e6794a4dabfa9b6ae41f177dd3c0bafacefc14f060b88f52667adef`
  blob `14e17b195c82bf0266db7bb78252b7b689f8b42f`
- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-maker-end-snip
- **LIN kernel (lin-open, for recomputing proofs):** `src/lin_maker_end_snip.lin`
- **C11 oracle:** `test/oracles/maker_end_snip_c11.c`
- **Pointer-free kernel:** `test/oracles/maker_end_snip_kernel.c`
- **Harness:** `python3 test/prove_maker_end_snip_external.py` / `make maker-end-snip-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint256. Not a production End replacement.

## What is claimed

Experimental, uint64-scale reproduction of

- `snip` art = tab / rate (requires tag set, rate != 0)
- `snip` Art' = add(Art, art) (lot and art must be non-negative)
- `skip` same art / Art' plus bid refund amount (requires bid >= 0)

with `WAD'=1e6`, `RAY'=1e9`. `tag` / `rate` / `tab` / `lot` / `Art` / `bid` are arguments.
Wrapping add/mul fail-close to 0. `vat.suck`, `clip.yank`, `flip.yank`, `vat.hope` and `vat.grab` are not executed.

Named goldens (uint64-scale):

| id | inputs | result |
|---|---|---|
| snip art | tab=1.1e17 rate=1e9 | **110e6** |
| snip rate kink | rate=1.1e9 | **100e6** |
| floor remainder | tab=1e17+1 rate=1e9 | **100e6** |
| snip tag unset | tag=0 | **0** |
| snip Art' | Art=1000e6 | **1110e6** |
| skip ok | bid=8e16 | **1** |
| skip bid | bid=8e16 | **8e16** |
| skip tab | tab=1.1e17 | **1.1e17** |
| Art wrap | Art=7e18 art=3e18 | **0** |

Distinct from `End` cage/skim/flow (`clone-lin-maker-end`) and thaw/pack/cash (`clone-lin-maker-end-thaw`).

## What is not claimed

- Solidity **uint256** / mainnet WAD=1e18 / RAY=1e27 parity
- LIN replacing Maker, Sky, or the EVM
- TVL or dollar savings
- zk soundness
- Hidden `vat.suck` / `clip.yank` / `flip.yank` / `vat.hope` / `vat.grab` / `dog.ilks` / `cat.ilks` side effects

Machine-written evidence for a given run is in `maker_end_snip_evidence.json`
(produced by the harness; do not hand-edit).
