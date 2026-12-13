# Uniswap v4 Pool.clearTick leftover (EXPERIMENTAL)

Uint64-scale LIN leftover of Uniswap v4-core `Pool.clearTick` — the
storage-delete that runs after a drain flip in `modifyLiquidity`.

**Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-cleartick

**Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core)
`bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`

- `src/libraries/Pool.sol` sha256 `59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e`

Specified leftover (not mainnet mapping / delete / int24 / uint128):

- `should` leftover of `modifyLiquidity` (`liquidityDelta < 0` AND `flipped`)
- `clear` leftover of `delete self.ticks[tick]` (all TickInfo fields to 0)
- `is_empty` leftover of Echidna `liquidityGross == 0` before `clearTick`
- `apply` leftover of `should ? delete : keep` packed TickInfo
- pack 16+16+16+15 of gross|net|fo0|fo1 leftover of uint128|int128|uint256|uint256

Reproduce:

```
make uniswap-v4-cleartick-proof
```

Class EXPERIMENTAL uint64-scale. Distinct from updateTick leftover, tickliq leftover,
crossTick leftover, getFeeGrowthInside leftover, and Position.update leftover.
Not TVL, not zk, not a production Uniswap v4 Pool.
