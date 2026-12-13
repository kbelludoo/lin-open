# Uniswap v4 SafeCast leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`SafeCast` as a specified uint64-scale leftover of the signed-family casts
(`toUint160` / `toUint128` / `toInt128` / `toInt256`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-safecast
- **Upstream:** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/SafeCast.sol` (MIT), hash-pinned, not vendored. Host `uint256`, `uint160`, `uint128`, `int256`, `int128`, `CustomRevert`, `SafeCastOverflow`, and `1 << 127` are fail-closed.
- **LIN clone:** `src/lin_uniswap_v4_safecast.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_safecast_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_safecast_kernel.c`
- **Harness:** `make uniswap-v4-safecast-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 SafeCast: 16-bit unsigned
downcast leftover of `toUint160`/`toUint128`, signed-to-unsigned leftover of
`toUint128(int128)` that rejects `x<0`, signed downcast leftover of
`toInt128(int256)`, unsigned-to-signed same-width leftover of `toInt256(uint256)`,
unsigned-to-signed downcast leftover of `toInt128(uint256)` with bound 32768
leftover of `1 << 127`. Independent C11, `__int128`, Python bigint and `lin_c0`
recompute the same vectors. Operand `x` is a function argument.

## What is not claimed

- Mainnet uint256 / uint160 / uint128 / int256 / int128 / CustomRevert / `1 << 127` parity
- TVL, zk, or replacement of Uniswap / the EVM
- LFJ SafeCast leftover (unsigned-only `n in {8,16,24,32,40,48,56}`; cloned separately)
