# LFJ SafeCast leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `SafeCast` as a specified uint64-scale leftover of
`safeN(uint256 x)` (`if ((y = uintN(x)) != x) revert`) for
`n in {8,16,24,32,40,48,56}`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-safecast
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/math/SafeCast.sol` (MIT), hash-pinned, not vendored. Host `uint256`/`uint248`/`uint64`/`uint128`/uintN assignment-in-condition are fail-closed.
- **LIN clone:** `src/lin_lfj_safecast.lin`
- **C11 oracle:** `test/oracles/lfj_safecast_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_safecast_kernel.c`
- **Harness:** `make lfj-safecast-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book's packing overflow fence:
checked downcast into 8/16/24/32/40/48/56 bits. Independent C11, `__int128`,
Python bigint and `lin_c0` recompute the same vectors. Operands are function
arguments.

## What is not claimed

- Mainnet uint256 / uint248 / uint64 / uint128 / host uintN assignment-in-condition parity
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- LiquidityMath.addDelta leftover, PackedUint128Math leftover, Encoded leftover, LiquidityConfigurations leftover, or PositionInfo leftover (cloned separately)
