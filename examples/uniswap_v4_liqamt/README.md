# Uniswap v4 LiquidityAmounts — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`LiquidityAmounts.getLiquidityForAmount0` / `getLiquidityForAmount1` /
`getLiquidityForAmounts` as a specified uint64-scale Q16 leftover.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-liqamt
- **Upstream:** [Uniswap/v4-periphery](https://github.com/Uniswap/v4-periphery) `src/libraries/LiquidityAmounts.sol` (MIT), hash-pinned, not vendored
- **LIN clone:** `src/lin_uniswap_v4_liqamt.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_liqamt_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_liqamt_kernel.c`
- **Harness:** `make uniswap-v4-liqamt-proof`

## What is claimed

Experimental, uint64-scale inverse of Uniswap v4 SqrtPriceMath amount leftovers:
token amounts in, liquidity out. Adding 500 token0 into the 1.0→4.0 Q16 range
mints L=1000; adding 1000 token1 mints L=1000; in-range at price 2.25 the same
bag is token1-constrained at L=2000. Dust 1-tick amount0=1 mints L=65537.
Independent C11 remainder identity, `__int128`, Python bigint and `lin_c0`
recompute the same vectors.

## What is not claimed

- Mainnet uint160 Q64.96 LiquidityAmounts / FullMath.mulDiv parity
- Yul, `uint128`, `uint256`, `unchecked`, SafeCast.toUint128, FixedPoint96.Q96
- TVL, zk, or replacement of Uniswap / the EVM
