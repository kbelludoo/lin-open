# Uniswap v4 Pool.modifyLiquidity leftover (EXPERIMENTAL uint64-scale)

LIN leftover of Uniswap v4-core `Pool.modifyLiquidity` — the three-region
token demand plus in-range `LiquidityMath.addDelta` that mint/burn runs after
`checkTicks`.

**Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-modliq

**Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core)
`bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
`src/libraries/Pool.sol` sha256 `59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e` (BUSL-1.1)

```
make uniswap-v4-modliq-proof
```

Class: EXPERIMENTAL uint64-scale. Distinct from updateTick leftover,
clearTick leftover, tickliq leftover, Position.update leftover,
getFeeGrowthInside leftover, LiquidityMath.addDelta leftover as standalone,
signedamt leftover as standalone, and BalanceDelta leftover.
Not TVL, not zk, not a production Uniswap v4 Pool. Host uint128/int128/int24/uint160/Yul/CustomRevert/mapping are not executed.
