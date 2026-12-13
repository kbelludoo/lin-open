# LFJ Uint128x128Math leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `Uint128x128Math` as a specified uint64-scale leftover of
`pow` (Q16 binary-exponent raise, `|y|<=8`) and `log2` (exact power-of-two
binary log).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-u128x128
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/math/Uint128x128Math.sol` (MIT), hash-pinned, not vendored. Host `uint256`/`uint128`/`int256`/`unchecked`/Yul `assembly`/`pow`/`log2`/`BitMath.mostSignificantBit`/`LOG_SCALE=2^127`/`type(uint256).max` invert/`absY<0x100000` are fail-closed.
- **LIN clone:** `src/lin_lfj_u128x128.lin`
- **C11 oracle:** `test/oracles/lfj_u128x128_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_u128x128_kernel.c`
- **Harness:** `make lfj-u128x128-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book Q128.128 arithmetic:
binary-exponent `raise` of a Q16 base and exact-power-of-two `blog`. Independent
C11, `__int128`, Python bigint and `lin_c0` recompute the same vectors. Bases and
exponents are function arguments.

## What is not claimed

- Mainnet uint256 / uint128 / int256 / unchecked / Yul / Q128.128 / libm `pow` / `log2` / `2^127` / `0x100000` parity
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- PriceHelper leftover, BinHelper leftover, OracleHelper leftover, PairParameterHelper leftover, FeeHelper leftover, TreeMath leftover, Encoded leftover, SampleMath leftover, or PackedUint128Math leftover (cloned separately)
