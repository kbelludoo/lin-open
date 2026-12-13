# Uniswap v4 BalanceDelta leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`BalanceDelta` as a specified uint64-scale leftover of packed signed
amount0+amount1 and checked component add/sub (`toBalanceDelta` / `add` /
`sub` / `amount0` / `amount1`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-balancedelta
- **Upstream:** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/types/BalanceDelta.sol` (MIT), hash-pinned, not vendored. Host Yul, `int256`, `int128`, `SafeCast.toInt128`, `sar`, `signextend`, and `shl` are fail-closed.
- **LIN clone:** `src/lin_uniswap_v4_balancedelta.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_balancedelta_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_balancedelta_kernel.c`
- **Harness:** `make uniswap-v4-balancedelta-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 two-token deltas:
16+16 two's-complement pack leftover of `or(shl(128,a0),and(MASK128,a1))`,
checked signed add leftover of `add()` that **may go negative**, checked
signed sub leftover of `sub()`, unpack leftover of `amount0`/`amount1`,
`ZERO_DELTA` leftover of `wrap(0)`. Independent C11, `__int128`, Python
bigint and `lin_c0` recompute the same vectors. Operands are function
arguments.

## What is not claimed

- Mainnet int256 / int128 / Yul / SafeCast parity
- TVL, zk, or replacement of Uniswap / the EVM
- CurrencyDelta leftover (unsigned account|currency pack; cloned separately)
- PackedUint128Math leftover (unsigned uint16 halves; cloned separately)
- LiquidityMath.addDelta leftover (unsigned liquidity; cloned separately)
