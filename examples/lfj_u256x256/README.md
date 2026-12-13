# LFJ Uint256x256Math leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `Uint256x256Math` as a specified uint64-scale leftover of
`mulShiftRoundDown`/`mulShiftRoundUp` (`floor`/`ceil` of `x*y/2^16`),
`shiftDivRoundDown`/`shiftDivRoundUp` (`floor`/`ceil` of `x*2^16/d`), and
integer `sqrt`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-u256x256
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/math/Uint256x256Math.sol` (MIT), hash-pinned, not vendored. Host `uint256`/`unchecked`/Yul `assembly`/`mulmod`/`not(0)`/512-bit CRT/`BitMath.mostSignificantBit`/offset `128` are fail-closed.
- **LIN clone:** `src/lin_lfj_u256x256.lin`
- **C11 oracle:** `test/oracles/lfj_u256x256_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_u256x256_kernel.c`
- **Harness:** `make lfj-u256x256-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book full-precision shift
arithmetic: Q16 `mulShift` / `shiftDiv` plus integer sqrt. Independent C11,
`__int128`, Python bigint and `lin_c0` recompute the same vectors. Operands are
function arguments.

## What is not claimed

- Mainnet uint256 / unchecked / Yul / mulmod / 512-bit CRT / BitMath / offset 128 / Q128.128 parity
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- Uniswap v4 FullMath leftover, UnsafeMath leftover, Uint128x128Math leftover, or PriceHelper leftover (cloned separately)
