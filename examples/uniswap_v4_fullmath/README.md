# Uniswap v4 FullMath floor/ceil muldiv — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`FullMath.mulDiv` / `mulDivRoundingUp`. The LIN copy itself lives in a
separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-fullmath
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/FullMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_fullmath.lin`](../../src/lin_uniswap_v4_fullmath.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_fullmath_c11.c`
- **Harness:** `make uniswap-v4-fullmath-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 FullMath:

1. `mulDiv(a, b, d)` is specified `floor(a*b/d)` with int64 product overflow fail-close.
2. `mulDivRoundingUp(a, b, d)` is specified `ceil(a*b/d) = floor + 1` when remainder `(a*b) - floor*d > 0`.
3. `d <= 0`, negative factors, and phantom overflow (`2^32 * 2^32 / 2^32`) fail-close (512-bit CRT is **not** executed).
4. Named goldens: `floor(10*3/4)=7` vs `ceil=8`; `ceil(1*1/3)=1` vs floor `0`; 0.30% of `1_000_000` is `3000`; 1-pip on 1 unit ceils to `1`; milli-ETH `1e15*997/1000=997e12`; WAD `1e18*997/1000` fail-closes.

Independent Python bigint, C11 remainder-identity, and `__int128` oracles recompute the same vectors on Compiler 0 (`lin_c0`).

## What is not claimed

- Solidity **uint256** 512-bit CRT `mulmod`/`not(0)` / Newton inverse / mainnet Uniswap v4 FullMath parity
- UnsafeMath wrapping `simpleMulDiv` / SqrtPriceMath `getAmount0Delta`
- TickMath, TickBitmap, BitMath, LPFeeLibrary, ProtocolFeeLibrary, ParseBytes, SwapMath, or LiquidityMath (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_fullmath_evidence.json`
(produced by the harness; do not hand-edit).
