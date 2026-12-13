# Uniswap v4 NonzeroDeltaCount leftover — LIN proofs

Experimental **uint64-scale** leftover of Uniswap v4
`NonzeroDeltaCount` / `TransientStateLibrary.getNonzeroDeltaCount`.

**Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-ndelta

Upstream `Uniswap/v4-core` at `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6` is
hash-pinned and **not vendored** (`NonzeroDeltaCount.sol` BUSL-1.1,
`TransientStateLibrary.sol` MIT).

Reproduce:

```
make uniswap-v4-ndelta-proof
```

Named goldens (uint64-scale leftover of increment/decrement/unlock settle):

| leftover | result |
|---|---|
| inc(0) | **1** |
| apply_count(0,0,1000) open token0 | **1** |
| apply_count(1,0,-997) open token1 leftover of 1000-in 997-out | **2** |
| apply_count settle both legs | **0** and lock_ok |
| dec(0) / settle-from-zero | **ok=0** (host wrapping underflow not executed) |

Class: EXPERIMENTAL. Not mainnet uint256/tload/exttload. Distinct from
CurrencyDelta leftover.
