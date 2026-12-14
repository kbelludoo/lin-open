# Morpho Blue liquidate bad-debt leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `liquidate` **bad-debt**
realization (remaining collateral == 0, then `UtilsLib.min(totalBorrowAssets,
remainingShares.toAssetsUp(...))` socialized onto `totalSupplyAssets`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-baddebt (HEAD `0378c5ee10f18e24b820cf9aa46f06005f4d5a58`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-baddebt-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / VIRTUAL_SHARES.

Distinct from the liquidate leftover of LIF compose + `_isHealthy` + seize
(`clone-lin-morpho-liq`), SharesMathLib leftover, MathLib
`wTaylorCompounded` leftover, and AdaptiveCurveIRM leftover.
