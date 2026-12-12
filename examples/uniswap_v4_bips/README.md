# Uniswap v4 BipsLibrary — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
periphery `BipsLibrary.calculatePortion` as a specified uint64-scale leftover of
`floor(amount * bips / 10000)` with `bips <= 10000`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-bips
- **Upstream:** [Uniswap/v4-periphery](https://github.com/Uniswap/v4-periphery) `src/libraries/BipsLibrary.sol` (MIT), hash-pinned, not vendored
- **LIN clone:** `src/lin_uniswap_v4_bips.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_bips_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_bips_kernel.c`
- **Harness:** `make uniswap-v4-bips-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 periphery bips cut:
`calculatePortion(amount, bips)` is floor-muldiv by 10000 when `0 <= bips <= 10000`
and the product fits in i64. Independent C11, `__int128`, Python bigint and
`lin_c0` recompute the same vectors. Amount and bips are function arguments.

## What is not claimed

- Mainnet uint256 BipsLibrary / wrapping-mul / custom-error parity
- Yul, `InvalidBips` revert, `10_000` underscore host literals
- TVL, zk, or replacement of Uniswap / the EVM
- LPFeeLibrary, ProtocolFeeLibrary, PositionInfo (cloned separately)
