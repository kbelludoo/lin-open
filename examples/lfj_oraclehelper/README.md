# LFJ OracleHelper leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `OracleHelper` as a specified uint64-scale leftover of
circular 1-based sample wrap, checked add-mod, `getActiveSampleAndSize`,
`MAX_SAMPLE_LIFETIME=120` roll, `LookUpTimestampTooOld`, surrounding interpolation
weights, and `increaseLength`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-oraclehelper
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/OracleHelper.sol` (MIT), hash-pinned, not vendored. Host `bytes32`/`uint256`/`uint64`/`uint40`/`uint16`/`uint24`/`unchecked`/`addmod`/`block.timestamp` are fail-closed.
- **LIN clone:** `src/lin_lfj_oraclehelper.lin`
- **C11 oracle:** `test/oracles/lfj_oraclehelper_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_oraclehelper_kernel.c`
- **Harness:** `make lfj-oraclehelper-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book oracle bookkeeping:
1-based `next_id = (id % length) + 1`, checked `(start+mid)%length`, active-size
max, lifetime-120 roll, too-old/fresh lookup, surrounding weights, and grow
fill. Independent C11, `__int128`, Python bigint and `lin_c0` recompute the same
vectors. Ids, timestamps and lengths are function arguments.

## What is not claimed

- Mainnet bytes32 / uint256 / uint64 / uint40 / uint16 / uint24 / unchecked / Yul addmod / `block.timestamp` parity
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- SampleMath leftover, PairParameterHelper leftover, FeeHelper leftover, BinHelper leftover, TreeMath leftover, Encoded leftover, or PackedUint128Math leftover (cloned separately)
