# Uniswap v4 signed getAmount0Delta / getAmount1Delta leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`SqrtPriceMath.getAmount0Delta` / `getAmount1Delta` with signed liquidity.
The LIN copy itself lives in a separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-signedamt
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/SqrtPriceMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_signedamt.lin`](../../src/lin_uniswap_v4_signedamt.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_signedamt_c11.c`
- **Harness:** `make uniswap-v4-signedamt-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 signed amount deltas:

1. `L>0` (add liquidity) returns `-ceil(unsigned Q16 amount)`. `L<0` (remove) returns `+floor(unsigned Q16 amount)`.
2. Exact range 1.0→4.0 at `L=1000`: adder pays 500 token0 / 1000 token1; remover receives the matching floors.
3. Dust 1-tick at `L=1000`: adder pays 1 of each token; remover receives 0 (protocol-favoring rounding). Exact range 1.0→2.25 at `L=2000`: adder pays 667 token0; remover receives 666. `INT64_MIN` and `L==0` fail-close.

Independent Python bigint, C11 remainder-identity, and `__int128` oracles recompute the same vectors on Compiler 0 (`lin_c0`).

## What is not claimed

- Solidity **uint160** Q64.96 `FixedPoint96` / `mulmod` / FullMath / `unchecked` / `int128` / `int256` / `toInt256` / mainnet Uniswap v4 signed amount parity
- Unsigned getAmount0Delta leftover (`clone-lin-uniswap-v4-amount0`) or unsigned getAmount1Delta leftover (`clone-lin-uniswap-v4-sqrtprice`)
- next-from-input/output wrappers, FullMath, UnsafeMath, TickMath, TickBitmap, BitMath, LPFeeLibrary, ProtocolFeeLibrary, ParseBytes, SwapMath, or LiquidityMath (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_signedamt_evidence.json`
(produced by the harness; do not hand-edit).
