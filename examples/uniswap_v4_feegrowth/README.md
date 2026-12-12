# Uniswap v4 Pool.getFeeGrowthInside — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`Pool.getFeeGrowthInside` as a specified uint64-scale leftover of the
three-region fee-growth-inside formula (checked subtraction, not wrapping).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-feegrowth
- **Upstream:** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/Pool.sol` (BUSL-1.1), hash-pinned, not vendored
- **LIN clone:** `src/lin_uniswap_v4_feegrowth.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_feegrowth_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_feegrowth_kernel.c`
- **Harness:** `make uniswap-v4-feegrowth-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 in-range fee-growth
accounting: below-range `inside = lo - uo`, above-range `inside = uo - lo`,
in-range `inside = glo - lo - uo`. Reconstruction identity holds when the
subtraction does not wrap. Independent C11, `__int128`, Python bigint and
`lin_c0` recompute the same vectors. Tick, tick bounds and growth values are
function arguments (no SLOAD / Slot0).

## What is not claimed

- Mainnet uint256 Q128 getFeeGrowthInside wrapping-sub parity
- Yul, mapping/storage ticks, Slot0 packed tick, `unchecked` wrapping subtraction, CustomRevert, int24
- TVL, zk, or replacement of Uniswap / the EVM
- Position.update leftover (cloned separately as `clone-lin-uniswap-v4-position`)
