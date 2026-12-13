# LFJ PairParameterHelper leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `PairParameterHelper` as a specified uint64-scale leftover of
`getDeltaId` / `updateVolatilityReference` / `updateVolatilityAccumulator` /
`getBaseFee` / `getVariableFee` / `getTotalFee` / `updateReferences`
(BASIS=10000 bps, no 1e10 scale).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-pairparams
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/PairParameterHelper.sol` (MIT), hash-pinned, not vendored. Host `bytes32`/`uint256`/`uint24`/`uint16`/`uint40`/`unchecked` and `* 1e10` are fail-closed.
- **LIN clone:** `src/lin_lfj_pairparams.lin`
- **C11 oracle:** `test/oracles/lfj_pairparams_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_pairparams_kernel.c`
- **Harness:** `make lfj-pairparams-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book pair-parameter math:
absolute active-id delta, floor vol-ref, capped vol-acc, base fee as
`baseFactor * binStep` (without 1e10), variable fee `(prod^2 * vfc + 99) / 100`,
and filter/decay reference branch. Independent C11, `__int128`, Python bigint
and `lin_c0` recompute the same vectors. Ids, vol and fees are function arguments.

## What is not claimed

- Mainnet bytes32 / uint256 / uint24 / uint16 / uint40 / unchecked 1e10 parity
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- FeeHelper leftover, BinHelper leftover, TreeMath leftover, Encoded leftover, SampleMath leftover, or PackedUint128Math leftover (cloned separately)
