# Uniswap v4 PositionInfo — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
periphery `PositionInfoLibrary` as a specified uint64-scale leftover of packed
poolId + ticks + subscriber (23+16+16+8 bits, not 200+24+24+8).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-posinfo
- **Upstream:** [Uniswap/v4-periphery](https://github.com/Uniswap/v4-periphery) `src/libraries/PositionInfoLibrary.sol` (MIT), hash-pinned, not vendored
- **LIN clone:** `src/lin_uniswap_v4_posinfo.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_posinfo_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_posinfo_kernel.c`
- **Harness:** `make uniswap-v4-posinfo-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 PositionManager NFT packing:
`initialize(poolId, tickLower, tickUpper)` with `hasSubscriber=0`, getters, and
`setSubscribe` / `setUnsubscribe` of bit 0. Independent C11, `__int128`, Python
bigint and `lin_c0` recompute the same vectors. Pool id and ticks are function
arguments (no `PoolKey.toId()` keccak, no mapping).

## What is not claimed

- Mainnet uint256 200+24+24+8 PositionInfo packing parity
- Yul, `signextend`, int24, bytes25, PoolKey, keccak256 `toId`
- TVL, zk, or replacement of Uniswap / the EVM
- Position.update leftover (cloned separately as `clone-lin-uniswap-v4-position`)
