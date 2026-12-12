# LFJ Encoded — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `Encoded` as a specified uint64-scale leftover of generic
byte-aligned `set`/`decode` of leftover masks `1/255/4095/16383/65535` at
offsets `0/8/16/24/32/40/48`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-encoded
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/math/Encoded.sol` (MIT), hash-pinned, not vendored
- **LIN clone:** `src/lin_lfj_encoded.lin`
- **C11 oracle:** `test/oracles/lfj_encoded_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_encoded_kernel.c`
- **Harness:** `make lfj-encoded-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book generic packing:
`set` replaces a leftover field without Yul `shl`/`not`/`or`; `decode` is
schoolbook `(encoded / 2^offset) % (mask+1)`; value that does not fit the
mask fail-closes instead of silent `and(value, mask)` truncation. Independent
C11, `__int128`, Python bigint and `lin_c0` recompute the same vectors. Packed
word, value, mask and offset are function arguments.

## What is not claimed

- Mainnet bytes32 / uint256 / uint128 / uint64 / uint40 Encoded parity
- Yul `shl`/`shr`/`and`/`or`/`not`, `MASK_UINT40`/`MASK_UINT64`/`MASK_UINT128`
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- SampleMath leftover or PackedUint128Math leftover (cloned separately)
