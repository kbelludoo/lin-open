# Uniswap v4 UnsafeMath ceil-div / muldiv — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`UnsafeMath.divRoundingUp` / `simpleMulDiv`. The LIN copy itself lives in a
separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-unsafemath
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/UnsafeMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_unsafemath.lin`](../../src/lin_uniswap_v4_unsafemath.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_unsafemath_c11.c`
- **Harness:** `make uniswap-v4-unsafemath-proof`

## What is claimed

Experimental, uint64-scale leftover of Uniswap v4 UnsafeMath:

1. `divRoundingUp(x, y)` is specified `ceil(x/y) = x/y + 1` when remainder `x - (x/y)*y > 0`.
2. `y <= 0` and `x < 0` fail-close (Yul division by 0 returning 0 is **not** executed).
3. `simpleMulDiv(a, b, d)` is specified `floor(a*b/d)` with int64 product overflow fail-close (Yul wrapping `mul` is **not** executed).
4. Named goldens: `ceil(1_000_000/3)=333334` vs floor `333333`; 0.30% of `1_000_000` is `3000`; milli-ETH `1e15*997/1000=997e12`; WAD `1e18*997/1000` fail-closes.

Independent Python bigint, C11 remainder-identity, and `__int128` oracles recompute the same vectors on Compiler 0 (`lin_c0`).

## What is not claimed

- Solidity **uint256** wrapping Yul `div`/`mod`/`gt`/`mul` / mainnet Uniswap v4 UnsafeMath parity
- FullMath 512-bit CRT `mulDiv` / SqrtPriceMath `getAmount0Delta`
- TickMath, TickBitmap, BitMath, LPFeeLibrary, ProtocolFeeLibrary, ParseBytes, SwapMath, or LiquidityMath (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_unsafemath_evidence.json`
(produced by the harness; do not hand-edit).
