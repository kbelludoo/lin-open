# Morpho Blue setFee leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `setFee`
(market-created leftover of `lastUpdate != 0`, already-set leftover of
`newFee != current`, then `MAX_FEE` leftover of `0.25e18`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-setfee (HEAD `9088c6a5773bd2e0bfc81d1e9c659a4378523508`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-setfee-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / uint128 / `onlyOwner` / `_accrueInterest`.

Distinct from `_accrueInterest` leftover (`clone-lin-morpho-accrue`),
liquidate leftover LIF/isHealthy/seize (`clone-lin-morpho-liq`),
liquidate leftover bad-debt (`clone-lin-morpho-baddebt`), MathLib leftover,
AdaptiveCurveIRM leftover, and SharesMathLib leftover.
