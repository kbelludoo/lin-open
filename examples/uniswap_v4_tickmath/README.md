# Uniswap v4 TickMath usable ticks — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`TickMath.maxUsableTick` / `minUsableTick` plus a specified Q16 leftover of
`getSqrtPriceAtTick` / `getTickAtSqrtPrice` (`|tick|<=16`). The LIN copy
itself lives in a separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-tickmath
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/TickMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_tickmath.lin`](../../src/lin_uniswap_v4_tickmath.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_tickmath_c11.c`
- **Harness:** `make uniswap-v4-tickmath-proof`

## What is claimed

Experimental, uint64-scale reproduction of Uniswap v4 usable-tick bounds:

1. `MIN_TICK = -887272`, `MAX_TICK = 887272`, spacing in `[1, 32767]`.
2. `maxUsableTick(spacing) = (MAX_TICK / spacing) * spacing` with Solidity toward-zero int division.
3. `minUsableTick(60) = -887220`. Python floor `//` would yield `-887280`; the clone matches Solidity.
4. Specified Q16 leftover: `getSqrtPriceAtTick` for `|tick|<=16` as a bit-product of `round(2^16 / 1.0001^(2^(i-1)))`, invert rounding up. Not Q64.96.
5. `getTickAtSqrtPrice` leftover walks that table; `price >= sqrt_price(16)` fail-closes like Uniswap `MAX_SQRT_PRICE`.
6. `spacing <= 0`, `spacing > 32767`, `|tick| > 887272`, and `|tick| > 16` on the leftover fail-close.

Independent Python trunc-div and C11 `a/b` remainder-identity oracles recompute the same indices.

## What is not claimed

- Solidity **uint160** / **uint256** / **int24** / mainnet Uniswap v4 TickMath Q64.96 parity
- Yul `assembly` / `signextend` / `sar` / `sgt` / `CustomRevert`
- TickBitmap, BitMath, LPFeeLibrary, ProtocolFeeLibrary, ParseBytes, SwapMath, or LiquidityMath (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_tickmath_evidence.json`
(produced by the harness; do not hand-edit).
