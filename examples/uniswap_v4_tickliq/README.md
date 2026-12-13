# Uniswap v4 tickSpacingToMaxLiquidityPerTick leftover — LIN clone (results only)

This directory holds **results and proofs** for the experimental LIN leftover of
Uniswap v4-core `Pool.tickSpacingToMaxLiquidityPerTick` (per-tick liquidity cap).
The LIN copy lives in a separate public repo.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-tickliq
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
  - `src/libraries/Pool.sol` sha256 `59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e` blob `65a77a20344b700c200ea4d81e1dca050cc5a647` (BUSL-1.1)
  - `src/libraries/TickMath.sol` sha256 `272d4f6d3ff9ae33596ebcdb84a71a3c2d4542ae8fb5c88ddf1aca8043f5d06b` blob `e5dc4adca2983dae7cd159dcd321477973656104` (MIT)
- **LIN kernel (this tree):** `src/lin_uniswap_v4_tickliq.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_tickliq_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_tickliq_kernel.c`
- **Harness:** `make uniswap-v4-tickliq-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint128/int24/Yul.

## What is claimed

A leftover of Uniswap v4's per-tick liquidity cap: `max_liq` leftover of
`tickSpacingToMaxLiquidityPerTick` (`type(uint128).max / numTicks` with Yul floor
of negative `MIN_TICK/spacing`), `check_ticks` leftover of `TicksMisordered` /
bounds, `overflow` leftover of `TickLiquidityOverflow`. Distinct from TickMath
leftover (usable ticks toward-zero) and LiquidityMath.addDelta leftover.

## What is not claimed

uint128 / int24 / Yul `signextend` / `sdiv` / `smod` / `shl(128)`. LIN replacing
Uniswap or the EVM. TVL or dollar savings. zk soundness. TickMath leftover and
LiquidityMath.addDelta leftover (cloned separately).

Machine-written evidence for a given run is in `uniswap_v4_tickliq_evidence.json`
(produced by the harness; do not hand-edit).
