# Uniswap v4 SwapMath.computeSwapStep leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`SwapMath.computeSwapStep`. The LIN copy itself lives in a separate public
repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-swapstep
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/SwapMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_swapstep.lin`](../../src/lin_uniswap_v4_swapstep.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_swapstep_c11.c`
- **Harness:** `make uniswap-v4-swapstep-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 SwapMath.computeSwapStep:

1. Direction is inferred from `sa >= sb` (zeroForOne). `remaining < 0` is exact-in; `remaining >= 0` is exact-out. Fee pips are `0..1e6`.
2. Exact-in 500 token0 at Q16 price 4.0, `L=1000`, fee 0 reaches the price-1 target: next `65536`, in `500`, out `1000`. Exact-in 1000 token1 at price 1.0 reaches price 4: next `131072`, in `1000`, out `500`. The matching exact-out restores those amounts.
3. A 0.30% (`3000` pips) exact-in of 1000 token1 takes fee `3`, swaps `997`, pays out `499` and stops at next `130875` (does not reach the target). Dust exact-in 1 token1 floors out `0`; dust exact-out 1 token0 ceils in `2`. Exact-out at `fee==1e6` fail-closes.

Independent Python bigint, C11 remainder-identity, and `__int128` oracles recompute the same vectors on Compiler 0 (`lin_c0`).

## What is not claimed

- Solidity **uint160** Q64.96 `FixedPoint96` / `mulmod` / FullMath / SqrtPriceMath / `unchecked` / `int256` / `uint256` / mainnet Uniswap v4 SwapMath.computeSwapStep parity
- `getSqrtPriceTarget` + fee-split leftover (cloned separately as `clone-lin-uniswap-v4-swapmath`)
- Q16 amount0, Q16 amount1, next-from-input/output wrappers, FullMath, UnsafeMath, TickMath, TickBitmap, BitMath, LPFeeLibrary, ProtocolFeeLibrary, ParseBytes, or LiquidityMath (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_swapstep_evidence.json`
(produced by the harness; do not hand-edit).
