# Uniswap v4 CurrencyDelta leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`CurrencyDelta` as a specified uint64-scale leftover of packed
account+currency slot keys and checked signed apply (`_computeSlot` /
`getDelta` / `applyDelta`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-currencydelta
- **Upstream:** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/CurrencyDelta.sol` (BUSL-1.1), hash-pinned, not vendored. Host Yul, `tload`/`tstore`, `keccak256`, `int256`, `int128`, `address`, and `Currency` are fail-closed.
- **LIN clone:** `src/lin_uniswap_v4_currencydelta.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_currencydelta_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_currencydelta_kernel.c`
- **Harness:** `make uniswap-v4-currencydelta-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 unlock deltas:
16+16 pack leftover of `keccak256(target||currency)`, checked signed add
leftover of `previous + int128` that **may go negative** (debt), two-currency
get leftover of `tload`, `next==0` settled leftover of unlock. Independent
C11, `__int128`, Python bigint and `lin_c0` recompute the same vectors.
Operands are function arguments.

## What is not claimed

- Mainnet int256 / int128 / keccak256 / transient-storage parity
- TVL, zk, or replacement of Uniswap / the EVM
- LiquidityMath.addDelta leftover (unsigned liquidity; cloned separately)
- PositionInfo leftover (23+16+16+8 pack; cloned separately)
