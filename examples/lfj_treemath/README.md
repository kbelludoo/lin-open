# LFJ TreeMath — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `TreeMath` as a specified uint64-scale leftover of a
3-level 4-child packed tree of bin ids `0..62`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-treemath
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/math/TreeMath.sol` (MIT), hash-pinned, not vendored
- **LIN clone:** `src/lin_lfj_treemath.lin`
- **C11 oracle:** `test/oracles/lfj_treemath_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_treemath_kernel.c`
- **Harness:** `make lfj-treemath-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book nearest-bin search:
`add`/`remove`/`contains` on a packed i64 bitmap; `findFirstRight`/`findFirstLeft`
walk reconstructed level-2 nibbles, then level-1, then level-0, matching
TreeMath's strict closest-bit (the search id itself is skipped). Independent
C11, `__int128`, Python bigint and `lin_c0` recompute the same vectors. Packed
tree and id are function arguments.

## What is not claimed

- Mainnet bytes32 / uint256 / uint24 `TreeUint24` parity
- Yul `BitMath.mostSignificantBit`/`leastSignificantBit`, `closestBitRight`/`Left`
- mapping `level1`/`level2` storage, `type(uint24).max` sentinel
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- Encoded leftover, SampleMath leftover, PackedUint128Math leftover, or Uniswap v4 TickBitmap (cloned separately)
