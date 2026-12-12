# Uniswap v4 SqrtPriceMath next-from-input/output leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`SqrtPriceMath.getNextSqrtPriceFromInput` / `getNextSqrtPriceFromOutput`.
The LIN copy itself lives in a separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-nextprice
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/SqrtPriceMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_nextprice.lin`](../../src/lin_uniswap_v4_nextprice.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_nextprice_c11.c`
- **Harness:** `make uniswap-v4-nextprice-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 SqrtPriceMath next-price wrappers:

1. `getNextSqrtPriceFromInput` / `getNextSqrtPriceFromOutput` fail-close on `InvalidPriceOrLiquidity` (`sqrtP<=0` or `L<=0`) before any amount math.
2. `zeroForOne` is a 0/1 argument: input add is amount0 ceil vs amount1 floor; output remove is amount1 ceil-sub vs amount0 ceil-remove.
3. Named goldens: exact-in 500 token0 at Q16 price 4.0, `L=1000` moves `131072→65536`; exact-in 1000 token1 at price 1.0 moves `65536→131072`; the reverse exact-out restores the start; dust token1 add floors +65 vs remove ceils −66; exact drain fail-closes like PriceOverflow / NotEnoughLiquidity.

Independent Python bigint, C11 remainder-identity, and `__int128` oracles recompute the same vectors on Compiler 0 (`lin_c0`).

## What is not claimed

- Solidity **uint160** Q64.96 `FixedPoint96` / `mulmod` / FullMath / UnsafeMath / `unchecked` / SafeCast / `int128` / mainnet Uniswap v4 SqrtPriceMath parity
- `getAmount0Delta` / `getAmount1Delta` Q16 leftovers (cloned separately as `clone-lin-uniswap-v4-amount0` and `clone-lin-uniswap-v4-sqrtprice`)
- FullMath floor/ceil muldiv, UnsafeMath ceil-div, TickMath, TickBitmap, BitMath, LPFeeLibrary, ProtocolFeeLibrary, ParseBytes, SwapMath, or LiquidityMath (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_nextprice_evidence.json`
(produced by the harness; do not hand-edit).
