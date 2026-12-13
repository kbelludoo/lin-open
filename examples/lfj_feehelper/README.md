# LFJ FeeHelper getFeeAmount — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `FeeHelper` as a specified uint64-scale leftover of
`getFeeAmount` / `getFeeAmountFrom` / `getCompositionFee` / `getProtocolFeeAmount`
(PRECISION=10000 bps, MAX_FEE=1000 = 10%).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-feehelper
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/FeeHelper.sol` (MIT), hash-pinned, not vendored. Host `uint128`/`uint256`/`unchecked` and `Constants.PRECISION = 1e18` are fail-closed.
- **LIN clone:** `src/lin_lfj_feehelper.lin`
- **C11 oracle:** `test/oracles/lfj_feehelper_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_feehelper_kernel.c`
- **Harness:** `make lfj-feehelper-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book fee math: ceil from
amount-with-fees, ceil charged on amount-without-fees, floor composition fee,
floor protocol share. Independent C11, `__int128`, Python bigint and `lin_c0`
recompute the same vectors. Amount, fee and protocol share are function arguments.

## What is not claimed

- Mainnet uint128 / uint256 / unchecked 1e18 PRECISION parity
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- BinHelper leftover, TreeMath leftover, Encoded leftover, SampleMath leftover, PackedUint128Math leftover, or Uniswap v4 BipsLibrary leftover (cloned separately)
