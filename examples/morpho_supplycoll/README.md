# Morpho Blue supplyCollateral leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `supplyCollateral`
(created leftover of `lastUpdate!=0` `MARKET_NOT_CREATED`;
zero leftover of `assets!=0` `ZERO_ASSETS` unlike supply leftover of
`exactlyOneZero`;
onBehalf leftover of `onBehalf!=0` `ZERO_ADDRESS`;
accrue leftover of skip `_accrueInterest`;
shares leftover of no `toSharesDown`/`toAssetsUp`;
anyone leftover of no `isAuthorized` unlike `withdrawCollateral`;
then `collateral += assets`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-supplycoll (HEAD `464163494fe75c3c6780f5ad2b9685cbb6ef068b`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-supplycoll-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / keccak `MarketParams.id` / mapping / `onMorphoSupplyCollateral` / `safeTransferFrom`.

Distinct from `supply` leftover of `exactlyOneZero` + `toSharesDown`/`toAssetsUp`
(`clone-lin-morpho-supply`), `createMarket` leftover of `IRM_NOT_ENABLED` +
`LLTV_NOT_ENABLED` + `MARKET_ALREADY_CREATED` (`clone-lin-morpho-createmarket`),
`withdraw` leftover, `borrow` leftover, `repay` leftover, `setFee` leftover,
`_accrueInterest` leftover, liquidate leftover LIF/isHealthy/seize, and
liquidate leftover bad-debt.
