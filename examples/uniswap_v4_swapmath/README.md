# Uniswap v4 SwapMath — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`SwapMath.getSqrtPriceTarget` plus the `computeSwapStep` exact-in/out fee
split (`MAX_SWAP_FEE = 1e6`). The LIN copy itself lives in a separate public
repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-swapmath
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/SwapMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_swapmath.lin`](../../src/lin_uniswap_v4_swapmath.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_swapmath_c11.c`
- **Harness:** `make uniswap-v4-swapmath-proof`

## What is claimed

Experimental, uint64-scale reproduction of Uniswap v4 swap-step leftover:

1. `getSqrtPriceTarget(zeroForOne, next, limit)` is `max(next, limit)` when
   zeroForOne, else `min(next, limit)`.
2. Exact-in remaining-less-fee is `floor(remaining * (1e6 - feePips) / 1e6)`.
3. Exact-in fee is `mulDivRoundingUp(amountIn, feePips, 1e6 - feePips)` when
   the step reaches the target, else `remaining - amountIn`; `feePips == 1e6`
   returns `amountIn`.
4. Exact-out fee is the same rounding-up mulDiv; `feePips == 1e6` fail-closes
   (upstream cannot take a 100% fee on exact-out).

Prices / remaining / fee pips are function arguments, not hidden contract
storage. Checked add/mul that does not fit in uint64 fail-closes to 0.
`FullMath.mulDiv` is a 64x64→128 restoring-div whose quotient that does not
fit uint64 fail-closes. Remainder identity of the fee split is checked by an
independent Python bigint oracle.

## What is not claimed

- Solidity **uint256** / mainnet Uniswap v4 pool parity
- Yul `assembly` / `xor` / `lt` / `mul` / `and`
- `uint160` Q64.96 prices; `uint128` liquidity; `int256` amountRemaining
- `FullMath` 512-bit product; `SqrtPriceMath.getAmount0Delta` /
  `getNextSqrtPriceFromInput` / `getNextSqrtPriceFromOutput`
- LPFeeLibrary dynamic/override, ProtocolFeeLibrary packed 12+12, or
  ParseBytes/BeforeSwapDelta leftover (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_swapmath_evidence.json`
(produced by the harness; do not hand-edit).
