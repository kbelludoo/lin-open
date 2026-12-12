# Uniswap v4 LiquidityMath.addDelta — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`LiquidityMath.addDelta` (uint64-scale). The LIN copy itself lives in a
separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-liqmath
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/LiquidityMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_liqmath.lin`](../../src/lin_uniswap_v4_liqmath.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_liqmath_c11.c`
- **Harness:** `make uniswap-v4-liqmath-proof`

## What is claimed

Experimental, uint64-scale reproduction of Uniswap v4 LP leftover:

1. `addDelta(x, y)` for `y >= 0` is checked `x + y` and fail-closes on overflow.
2. `addDelta(x, y)` for `y < 0` is checked `x - |y|` and fail-closes on underflow.
3. Exact drain (`y = -x`) is specified: `add_delta_ok = 1` and `z = 0`.
4. `INT64_MIN` delta cannot be negated in two's-complement i64 and fail-closes.

Liquidity `x` and signed delta `y` are function arguments, not hidden contract
storage. Checked add that does not fit in uint64 fail-closes to 0. Independent
Python bigint and C11 `__int128` oracles recompute the same vectors.

## What is not claimed

- Solidity **uint128** / **int128** / mainnet Uniswap v4 pool parity
- Yul `assembly` / `add` / `and` / `signextend` / `shr`
- `SafeCastOverflow` custom error selector `0x93dafdf1`
- LPFeeLibrary, ProtocolFeeLibrary, ParseBytes/BeforeSwapDelta, or SwapMath
  (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_liqmath_evidence.json`
(produced by the harness; do not hand-edit).
