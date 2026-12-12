# Uniswap v4 Position.update — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`Position.update` as a specified uint64-scale Q16 leftover of
`feesOwed = FullMath.mulDiv(feeGrowthInside - last, liquidity, Q128)` on the
**old** liquidity, plus `LiquidityMath.addDelta` for the new liquidity.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-position
- **Upstream:** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/Position.sol` (BUSL-1.1), hash-pinned, not vendored
- **LIN clone:** `src/lin_uniswap_v4_position.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_position_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_position_kernel.c`
- **Harness:** `make uniswap-v4-position-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 position fee accounting:
token fees out from fee-growth delta × liquidity. L=1000 with one Q16 unit of
growth yields 1000 fees; adding +500 liquidity still credits 1000 (old L);
draining to zero still credits 1000 then newL=0. Empty poke (L=0, y=0)
fail-closes. Independent C11 remainder identity, `__int128`, Python bigint and
`lin_c0` recompute the same vectors.

## What is not claimed

- Mainnet uint128/uint256 Q128 Position.update / FullMath.mulDiv parity
- Yul, `keccak256`, mapping/storage keys, `unchecked` wrapping subtraction, CustomRevert
- TVL, zk, or replacement of Uniswap / the EVM
