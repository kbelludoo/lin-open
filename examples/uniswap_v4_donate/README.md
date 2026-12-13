# Uniswap v4 Pool.donate leftover (EXPERIMENTAL)

Uint64-scale LIN leftover of Uniswap v4-core `Pool.donate` — the in-range LP
fee-growth injector.

**Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-donate

**Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core)
`bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`

- `src/libraries/Pool.sol` sha256 `59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e`
- `src/libraries/UnsafeMath.sol` sha256 `2de236e7ca0b9572a6b0184557565b6fd54e177224e202c727fe248785ede427`
- `src/libraries/FixedPoint128.sol` sha256 `1ca2f55160697b73bd66fd27c8724d79a57108121ce1e8a0ab8b79f38bb58fbb`

Specified leftover (not mainnet uint256 / Q128 / Yul):

- `SCALE=65536` leftover of `FixedPoint128.Q128`
- `growth` leftover of `feeGrowthGlobal += simpleMulDiv(amount, Q128, liquidity)`
- `L<=0` fail-closes leftover of `NoLiquidityToReceiveFees`
- `delta` leftover of `toBalanceDelta(-(amount.toInt128()))`
- `collect` leftover of `floor(L*growth/Q)` for reconstruction

Reproduce:

```
make uniswap-v4-donate-proof
```

Class EXPERIMENTAL uint64-scale. Distinct from getFeeGrowthInside leftover,
Position.update leftover, UnsafeMath leftover, and FullMath leftover.
Not TVL, not zk, not a production Uniswap v4 Pool.
