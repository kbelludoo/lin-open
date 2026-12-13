# Uniswap v4 Pool.setLPFee leftover (EXPERIMENTAL uint64-scale)

LIN leftover of Uniswap v4-core `Pool.setLPFee` — the Slot0 lpFee write
`PoolManager.updateDynamicLPFee` runs after `isDynamicFee` + hooks auth +
`validate`, so a dynamic-fee hook can change the stored swap fee.

**Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-setlpfee

**Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core)
`bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
`src/libraries/Pool.sol` sha256 `59c493035ad25d56f24a457e8b40d9d1e3784504b8ff13d171db1eb25c6f128e` (BUSL-1.1)

```
make uniswap-v4-setlpfee-proof
```

Class: EXPERIMENTAL uint64-scale. Distinct from LPFeeLibrary leftover,
initialize leftover, Slot0 leftover, and ProtocolFeeLibrary leftover.
Not TVL, not zk, not a production Uniswap v4 Pool. Host uint24/uint160/bytes32/Yul wrap/CustomRevert are not executed.
