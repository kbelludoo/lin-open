# Uniswap v4 Pool.crossTick — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`Pool.crossTick` as a specified uint64-scale leftover of the fee-growth-outside
flip plus signed `addDelta` (checked subtraction, not wrapping).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-crosstick
- **Upstream:** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/Pool.sol` (BUSL-1.1), hash-pinned, not vendored
- **LIN clone:** `src/lin_uniswap_v4_crosstick.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_crosstick_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_crosstick_kernel.c`
- **Harness:** `make uniswap-v4-crosstick-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 tick crossing: `fo' = glo - fo`
(checked), double-flip identity `fo'' = fo`, then `liquidityNet` applied with
checked `addDelta` (negated iff `zeroForOne`). Independent C11, `__int128`,
Python bigint and `lin_c0` recompute the same vectors. Growth, liquidity and net
are function arguments (no SLOAD / mapping).

## What is not claimed

- Mainnet uint256 Q128 crossTick wrapping-sub parity
- Yul, mapping/storage ticks, `unchecked` wrapping subtraction, CustomRevert, int24, int128
- TVL, zk, or replacement of Uniswap / the EVM
- getFeeGrowthInside leftover (cloned separately as `clone-lin-uniswap-v4-feegrowth`)
