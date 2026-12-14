# Uniswap v4 Pool.swap leftover — LIN proofs (results only)

Experimental **uint64-scale** LIN leftover of Uniswap v4-core `Pool.swap`
(the remaining Pool library loop: fee compose, limit gates, remaining/calculated,
protocol take, Q16 growth, crossTick addDelta, toBalanceDelta pack).

**Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-swap

- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6` `src/libraries/Pool.sol` (BUSL-1.1)
- **LIN clone:** `src/lin_uniswap_v4_swap.lin`
- **Proofs:** `make uniswap-v4-swap-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not TVL, not zk, not a production Uniswap v4 Pool.

Machine-written evidence for a given run is in `uniswap_v4_swap_evidence.json` (do not hand-edit).
