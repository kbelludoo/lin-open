# LFJ PackedUint128Math — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `PackedUint128Math` as a specified uint64-scale leftover of
two uint16 halves packed as `x1 + x2*65536`, per-half checked add/sub, and
`floor(half * m / 10000)` with `m <= 10000`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-packed128
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/math/PackedUint128Math.sol` (MIT), hash-pinned, not vendored
- **LIN clone:** `src/lin_lfj_packed128.lin`
- **C11 oracle:** `test/oracles/lfj_packed128_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_packed128_kernel.c`
- **Harness:** `make lfj-packed128-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book packed bin reserves:
`encode(x1,x2)` is `x1 + x2*65536` when both halves fit in uint16; `add`/`sub`
fail-close per half; `scalarMulDivBasisPointRoundDown` is floor-muldiv by 10000
on each half when `0 <= m <= 10000`. Independent C11, `__int128`, Python bigint
and `lin_c0` recompute the same vectors. Halves and multiplier are function
arguments.

## What is not claimed

- Mainnet uint128 / bytes32 / uint256 PackedUint128Math parity
- Yul, `PackedUint128Math__AddOverflow` / `SubUnderflow` / `MultiplierTooLarge`,
  `MASK_128`, `OFFSET=128`, `10_000` underscore host literals
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- Uniswap v4 BipsLibrary, ProtocolFeeLibrary, PositionInfo (cloned separately)
