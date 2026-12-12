# Uniswap v4 SqrtPriceMath Q16 amount0 leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`SqrtPriceMath.getAmount0Delta` / `getNextSqrtPriceFromAmount0RoundingUp`.
The LIN copy itself lives in a separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-amount0
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/SqrtPriceMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_amount0.lin`](../../src/lin_uniswap_v4_amount0.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_amount0_c11.c`
- **Harness:** `make uniswap-v4-amount0-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 SqrtPriceMath amount0:

1. `getAmount0Delta` is specified nested `floor((L*Q16*|sb-sa|/hi)/lo)` with int64 product overflow fail-close.
2. Rounding-up is specified nested `ceil(ceil(L*Q*|sb-sa|/hi)/lo)` when inner/outer remainder > 0.
3. `getNextSqrtPriceFromAmount0RoundingUp` add is `ceil((L*Q)*sqrtP/(L*Q+amount*sqrtP))`; remove is `ceil((L*Q)*sqrtP/(L*Q-amount*sqrtP))` and fail-closes when `L*Q <= amount*sqrtP` (PriceOverflow).
4. Named goldens: amount0 between Q16 prices 1.0 and 4.0 at `L=1000` is `500`; dust `delta=1` floors to `0` vs ceils to `1`; adding 500 token0 moves `131072→65536` and removing 500 token0 restores it; exact drain fail-closes; `1→2.25` at `L=2000` floors to `666` vs ceils to `667`.

Independent Python bigint, C11 remainder-identity, and `__int128` oracles recompute the same vectors on Compiler 0 (`lin_c0`).

## What is not claimed

- Solidity **uint160** Q64.96 `FixedPoint96` / `mulmod` / FullMath / UnsafeMath / `unchecked` / SafeCast / mainnet Uniswap v4 SqrtPriceMath parity
- `getAmount1Delta` Q16 leftover (cloned separately as `clone-lin-uniswap-v4-sqrtprice`)
- FullMath floor/ceil muldiv, UnsafeMath ceil-div, TickMath, TickBitmap, BitMath, LPFeeLibrary, ProtocolFeeLibrary, ParseBytes, SwapMath, or LiquidityMath (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_amount0_evidence.json`
(produced by the harness; do not hand-edit).
