# Uniswap v4 Pool.initialize leftover (EXPERIMENTAL)

Uint64-scale LIN leftover of Uniswap v4-core `Pool.initialize` — the pool
birth function that writes Slot0 from `wrap(0)`.

**Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-initialize

**Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core)
`bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`

- `src/libraries/Pool.sol` sha256 `59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e`
- `src/types/Slot0.sol` sha256 `378b45486644dc7e49726358e83d0e2fffdaee088d18cac1a3df00d02c3635b4`
- `src/libraries/TickMath.sol` sha256 `272d4f6d3ff9ae33596ebcdb84a71a3c2d4542ae8fb5c88ddf1aca8043f5d06b`

Specified leftover (not mainnet uint160 / Yul Slot0 wrap / Q64.96):

- `already` leftover of `PoolAlreadyInitialized` (`sqrtPrice != 0`)
- `not_init` leftover of `PoolNotInitialized` (`sqrtPrice == 0`)
- `tick_at` leftover of `TickMath.getTickAtSqrtPrice` at uint16-scale `ONE=256` leftover of `2^96`
- `init_slot` leftover of `Slot0.wrap(bytes32(0)).setSqrtPriceX96.setTick.setLpFee` with `protocolFee=0`
- `set_protocol` leftover of `setProtocolFee` after `checkPoolInitialized`

Reproduce:

```
make uniswap-v4-initialize-proof
```

Class EXPERIMENTAL uint64-scale. Distinct from Slot0 leftover, TickMath leftover,
updateTick leftover, donate leftover, and tickliq leftover. Not TVL, not zk,
not a production Uniswap v4 Pool.
