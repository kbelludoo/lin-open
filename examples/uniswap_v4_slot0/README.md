# Uniswap v4 Slot0 leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`Slot0` as a specified uint64-scale leftover of packed sqrtPrice+tick+
protocolFee+lpFee (`sqrtPriceX96` / `tick` / `protocolFee` / `lpFee` /
`setSqrtPriceX96` / `setTick` / `setProtocolFee` / `setLpFee`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-slot0
- **Upstream:** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/types/Slot0.sol` (MIT), hash-pinned, not vendored. Host Yul, `uint160`, `uint24`, `int24`, `bytes32`, `signextend`, and `shl` 160/184/208 are fail-closed.
- **LIN clone:** `src/lin_uniswap_v4_slot0.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_slot0_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_slot0_kernel.c`
- **Harness:** `make uniswap-v4-slot0-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 packed pool state:
16+16+16+15 pack leftover of 160+24+24+24 Slot0 (lpFee is 15-bit because
16-bit at offset 48 overflows i64), getters leftover of `sqrtPriceX96`/
`tick`/`protocolFee`/`lpFee`, setters leftover of the four `set*` helpers,
signed tick leftover of `signextend`. Independent C11, `__int128`, Python
bigint and `lin_c0` recompute the same vectors. Operands are function
arguments.

## What is not claimed

- Mainnet uint160 / uint24 / int24 / Yul / signextend parity
- TVL, zk, or replacement of Uniswap / the EVM
- BalanceDelta leftover (signed pair pack; cloned separately)
- ProtocolFeeLibrary leftover (12+12 split + compose; cloned separately)
- LPFeeLibrary leftover (dynamic-flag + override; cloned separately)
