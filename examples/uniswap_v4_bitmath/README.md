# Uniswap v4 BitMath msb/lsb — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`BitMath.mostSignificantBit` / `leastSignificantBit` (uint64-scale). The LIN
copy itself lives in a separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-bitmath
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/BitMath.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_bitmath.lin`](../../src/lin_uniswap_v4_bitmath.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_bitmath_c11.c`
- **Harness:** `make uniswap-v4-bitmath-proof`

## What is claimed

Experimental, uint64-scale reproduction of Uniswap v4 tick-bitmap bit index:

1. `mostSignificantBit(x)` for `x > 0` is the largest `r` with `2^r <= x`.
2. `leastSignificantBit(x)` for `x > 0` is the smallest `r` with bit `r` set.
3. `x <= 0` fail-closes (`ok=0`, result `0`). Result `0` for `x=1` is specified (`ok=1`).

Word `x` is a function argument, not hidden contract storage. Independent
Python `bit_length` and C11 `__builtin_clzll` / `__builtin_ctzll` oracles
recompute the same vectors.

## What is not claimed

- Solidity **uint256** / **uint8** / mainnet Uniswap v4 TickBitmap parity
- Yul `assembly` / De Bruijn tables / `byte()` lookup
- LPFeeLibrary, ProtocolFeeLibrary, ParseBytes/BeforeSwapDelta, SwapMath, or
  LiquidityMath (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_bitmath_evidence.json`
(produced by the harness; do not hand-edit).
