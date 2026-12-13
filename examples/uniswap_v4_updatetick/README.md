# Uniswap v4 Pool.updateTick leftover (EXPERIMENTAL)

Uint64-scale LIN leftover of Uniswap v4-core `Pool.updateTick` — the LP
mint/burn tick initializer that flips the bitmap and copies fee growth.

**Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-updatetick

**Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core)
`bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`

- `src/libraries/Pool.sol` sha256 `59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e`
- `src/libraries/LiquidityMath.sol` sha256 `67a39e58732340af4870342ba9230691f35501d89ed8725ca1b338deaa0eb26a`

Specified leftover (not mainnet uint128 / int128 / Yul sstore pack):

- `after` leftover of `LiquidityMath.addDelta` on `liquidityGross`
- `flipped` leftover of `(liquidityGrossAfter == 0) != (liquidityGrossBefore == 0)`
- `copy_fo` leftover of first-init `feeGrowthOutside = feeGrowthGlobal` when `before==0` and `tick <= current`
- `net` leftover of `upper ? liquidityNet - delta : liquidityNet + delta`
- underflow / `INT64_MIN` fail-close leftover of unsigned gross / int128

Reproduce:

```
make uniswap-v4-updatetick-proof
```

Class EXPERIMENTAL uint64-scale. Distinct from tickliq leftover,
LiquidityMath.addDelta leftover, crossTick leftover, getFeeGrowthInside leftover,
and Position.update leftover. Not TVL, not zk, not a production Uniswap v4 Pool.
