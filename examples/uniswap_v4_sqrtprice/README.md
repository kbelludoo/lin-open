# Uniswap v4 SqrtPriceMath Q16 leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`SqrtPriceMath.getAmount1Delta` / `getNextSqrtPriceFromAmount1RoundingDown`.
The LIN copy itself lives in a separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-sqrtprice
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/SqrtPriceMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_sqrtprice.lin`](../../src/lin_uniswap_v4_sqrtprice.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_sqrtprice_c11.c`
- **Harness:** `make uniswap-v4-sqrtprice-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 SqrtPriceMath:

1. `getAmount1Delta` is specified `floor(L*|sb-sa|/Q16)` with int64 product overflow fail-close.
2. Rounding-up is specified `ceil = floor + 1` when remainder `L*|sb-sa| - floor*Q16 > 0`.
3. `getNextSqrtPriceFromAmount1RoundingDown` add is `sqrtP + floor(amount*Q16/L)`; remove is `sqrtP - ceil(amount*Q16/L)` and fail-closes when `sqrtP <= ceil` (NotEnoughLiquidity).
4. Named goldens: amount1 between Q16 prices 1.0 and 4.0 at `L=1000` is `1000`; dust `delta=1` floors to `0` vs ceils to `1`; swapping 1000 token1 moves `65536→131072` and the reverse restores it; exact drain fail-closes; `1` token1 at `L=1000` floors to `65` and ceils to `66`.

Independent Python bigint, C11 remainder-identity, and `__int128` oracles recompute the same vectors on Compiler 0 (`lin_c0`).

## What is not claimed

- Solidity **uint160** Q64.96 `FixedPoint96` / `mulmod` / FullMath / UnsafeMath / mainnet Uniswap v4 SqrtPriceMath parity
- `getAmount0Delta` (needs FullMath + UnsafeMath + Q96)
- FullMath floor/ceil muldiv, UnsafeMath ceil-div, TickMath, TickBitmap, BitMath, LPFeeLibrary, ProtocolFeeLibrary, ParseBytes, SwapMath, or LiquidityMath (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_sqrtprice_evidence.json`
(produced by the harness; do not hand-edit).
