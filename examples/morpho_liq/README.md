# Morpho Blue liquidate leftover — LIN clone (results only)

This directory holds **results and proofs** for the experimental uint64-scale LIN
clone of Morpho Blue's `liquidate` leftover. The LIN clone itself is
`src/lin_morpho_liq.lin` in lin-open. The full LIN copy lives in a separate
public repo:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-liq HEAD `89ba68874e880b39ad619a78591e9bb71b51b5e8`
- **Upstream:** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `src/Morpho.sol` (GPL-2.0-or-later) + `src/libraries/ConstantsLib.sol` / `MathLib.sol` (MIT)
- **Pinned commit:** `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **C11 oracle:** `test/oracles/morpho_liq_c11.c`
- **Pointer-free kernel:** `test/oracles/morpho_liq_kernel.c`
- **Harness:** `make morpho-liq-proof`

## What is claimed (EXPERIMENTAL)

At WAD'=10000 leftover of 1e18, CURSOR leftover of 3000 leftover of 0.3e18,
MAX_LIF leftover of 11500 leftover of 1.15e18:

- `lif(8600)=10438` leftover of `min(1.15, 1/(1-0.3*(1-0.86)))`
- `maxBorrow` of 1000 collateral at price 1.0 and 86% LLTV is 860
- 861 borrowed is the `HEALTHY_POSITION` invert
- 1000 repaid seizes 1043 collateral leftover of a 4.38% incentive

Independent C11 schoolbook, `__int128`, Python bigint, and `lin_c0` recompute
those leftovers. Upstream Solidity is **not vendored**.

## What is not claimed

- Solidity uint256 / uint128 / mapping / Yul / keccak256 / ecrecover parity
- SharesMathLib virtual shares or oracle `1e36` scale
- TVL, zk, or replacing Morpho Blue
