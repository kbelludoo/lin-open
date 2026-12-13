# Uniswap v4 CurrencyReserves leftover — LIN proofs

Experimental **uint64-scale** leftover of Uniswap v4
`CurrencyReserves` / `TransientStateLibrary.getSyncedReserves`.

**Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-reserves

Upstream `Uniswap/v4-core` at `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6` is
hash-pinned and **not vendored** (`CurrencyReserves.sol` BUSL-1.1,
`TransientStateLibrary.sol` MIT).

Reproduce:

```
make uniswap-v4-reserves-proof
```

Named goldens (uint64-scale leftover of sync/settle paid):

| leftover | result |
|---|---|
| get_currency(1,10000) | **1** |
| get_reserves(1,10000) | **10000** |
| get_reserves(0,10000) native TSL zero | **0** |
| get_reserves_raw(0,10000) slot lingers | **10000** |
| paid(11000,10000) leftover of 1000-in | **1000** |
| paid(10997,10000) leftover of 997-in | **997** |
| paid underflow / settle-from-below | **ok=0** (host wrapping sub not executed) |
| reset currency / raw reserves | **0** / **10000** |
| settle_native(1000) leftover of ETH | **1000** |

Class: EXPERIMENTAL. Not mainnet uint256/tload/exttload/address. Distinct from
CurrencyDelta leftover and NonzeroDeltaCount leftover.
