# Uniswap v4 TickBitmap word walk — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`TickBitmap.compress` / `position` / `flipTick` /
`nextInitializedTickWithinOneWord` (uint64-scale, 63-bit words). The LIN copy
itself lives in a separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-tickbitmap
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/TickBitmap.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_tickbitmap.lin`](../../src/lin_uniswap_v4_tickbitmap.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_tickbitmap_c11.c`
- **Harness:** `make uniswap-v4-tickbitmap-proof`

## What is claimed

Experimental, uint64-scale reproduction of Uniswap v4 one-word tick walk:

1. `compress(tick, spacing)` is floor division toward −∞ (`compress(-1, 60) = -1`).
2. Each word holds 63 usable bits (signed int64). `bitPos = compressed mod 63`.
3. `nextInitializedTickWithinOneWord` on a word argument: lte finds the
   most-significant set bit at or below `bitPos`; gt starts at the next
   compressed tick and finds the least-significant set bit at or above.
4. `flipTick` XORs `1 << bitPos` when `tick` is aligned to `spacing`.
5. `spacing <= 0`, `word < 0`, `INT64_MIN` ticks, and misaligned flips fail-close.

Word is a function argument, not hidden contract storage. Independent Python
`//` and C11 `__builtin_clzll` / `__builtin_ctzll` oracles recompute the same
vectors.

## What is not claimed

- Solidity **uint256** / **int24** / **int16** / **uint8** / mainnet Uniswap v4 TickBitmap parity (256 bits per word)
- Yul `assembly` / `signextend` / `sar` / `keccak256` / `sstore` / `mapping`
- BitMath msb/lsb, LPFeeLibrary, ProtocolFeeLibrary, ParseBytes/BeforeSwapDelta, SwapMath, or LiquidityMath (cloned separately)
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_tickbitmap_evidence.json`
(produced by the harness; do not hand-edit).
