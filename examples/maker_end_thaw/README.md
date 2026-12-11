# Maker End thaw/pack/cash-bag — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of MakerDAO
`End` thaw / pack / cash bag-cap math. The published LIN copy lives in a separate repository.

- **Upstream (hash-pinned, not vendored):** [makerdao/dss](https://github.com/makerdao/dss) `src/end.sol` AGPL-3.0-or-later
  commit `fa4f6630afb0624d04a003e920b0d71a00331d98`
  sha256 `40eca7c82e6794a4dabfa9b6ae41f177dd3c0bafacefc14f060b88f52667adef`
  blob `14e17b195c82bf0266db7bb78252b7b689f8b42f`
- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-maker-end-thaw
- **LIN kernel (lin-open, for recomputing proofs):** `src/lin_maker_end_thaw.lin`
- **C11 oracle:** `test/oracles/maker_end_thaw_c11.c`
- **Pointer-free kernel:** `test/oracles/maker_end_thaw_kernel.c`
- **Harness:** `python3 test/prove_maker_end_thaw_external.py` / `make maker-end-thaw-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint256. Not a production End replacement.

## What is claimed

Experimental, uint64-scale reproduction of

- `thaw` wait: now >= when + wait (requires live==0, End.debt unset, vow DAI==0)
- `thaw` debt = sub(vat.debt, cure.tell)
- `pack` bag' = add(bag, wad); rad = mul(wad, RAY')  (requires debt!=0)
- `cash` bag-cap: add(out, wad) <= bag (requires fix set)
- cash gems = rmul(wad, fix)

with `WAD'=1e6`, `RAY'=1e9`. `live` / `debt_prev` / `vow_dai` / `when` / `wait` / `now` / `sys_debt` / `cure` / `bag` / `out` / `fix` are arguments.
Wrapping add/mul fail-close to 0. `vat.dai`, `vat.debt`, `cure.tell`, `vat.move` and `vat.flux` are not executed.

Named goldens (uint64-scale):

| id | inputs | result |
|---|---|---|
| wait ready | when=1000 wait=3600 now=5000 | **1** |
| wait early | now=2000 | **0** |
| thaw debt | sys_debt=1e17 cure=0 | **1e17** |
| thaw while live | live=1 | **0** |
| thaw surplus | vow_dai=1 | **0** |
| thaw after cure | cure=2e16 | **8e16** |
| pack 100 DAI | wad=100e6 | bag **100e6**, rad **1e17** |
| pack debt=0 | debt=0 | **0** |
| cash full bag | bag=100e6 out=0 wad=100e6 | **1** |
| cash over bag | out=50e6 wad=60e6 | **0** |
| cash gems | wad=100e6 fix=500000 | **50000** |

Distinct from `End` cage/skim/flow (`clone-lin-maker-end`).

## What is not claimed

- Solidity **uint256** / mainnet WAD=1e18 / RAY=1e27 parity
- LIN replacing Maker, Sky, or the EVM
- TVL or dollar savings
- zk soundness
- Hidden `block.timestamp` / `vat.dai` / `vat.debt` / `cure.tell` / `vat.move` / `vat.flux` side effects

Machine-written evidence for a given run is in `maker_end_thaw_evidence.json`
(produced by the harness; do not hand-edit).
