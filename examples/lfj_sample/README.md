# LFJ SampleMath — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `SampleMath` as a specified uint64-scale leftover of four
small oracle-sample fields packed as
`length + cid*256 + vol*16777216 + life*1099511627776`, plus floor weighted
average of two cumulatives and checked `cum + value*dt`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-sample
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/math/SampleMath.sol` (MIT), hash-pinned, not vendored
- **LIN clone:** `src/lin_lfj_sample.lin`
- **C11 oracle:** `test/oracles/lfj_sample_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_sample_kernel.c`
- **Harness:** `make lfj-sample-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book oracle samples:
`encode` packs length/cid/vol/life when each field fits its leftover mask;
`getWeightedAverage` is floor `((c1*w1 + c2*w2)/(w1+w2))` with the
`weight2==0 → sample1` / `weight1==0 → sample2` short-circuit; `update` is
checked `cum + value*dt`. Independent C11, `__int128`, Python bigint and
`lin_c0` recompute the same vectors. Fields and weights are function
arguments.

## What is not claimed

- Mainnet bytes32 / uint256 / uint64 / uint40 SampleMath parity
- Yul, `Encoded.set` / `decodeUint64`, `OFFSET_SAMPLE_CREATION=216`,
  `MASK_UINT64`, cumulativeBinCrossed uint64, createdAt uint40
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- PackedUint128Math leftover (cloned separately)
