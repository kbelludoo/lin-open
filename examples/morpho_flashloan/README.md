# Morpho Blue flashLoan leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `flashLoan`
(zero leftover of `assets!=0` `ZERO_ASSETS` unlike supply leftover of
`exactlyOneZero`;
market leftover of no `lastUpdate`/`MARKET_NOT_CREATED`;
onBehalf leftover of no `onBehalf`;
anyone leftover of no `isAuthorized` unlike `withdrawCollateral`;
accrue leftover of skip `_accrueInterest` like `supplyCollateral`;
shares leftover of no share conversion;
always-callback leftover of ALWAYS `onMorphoFlashLoan` unlike supply leftover
of `data.length>0`;
token leftover of arbitrary token with no `ZERO_ADDRESS`;
cash leftover of `cash>=assets` then sandwich restore).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-flashloan (HEAD `d18a113e46c7d9dc60a4dcbb313b097841f0d248`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-flashloan-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / keccak / mapping / `IMorphoFlashLoanCallback` / `safeTransfer`.

Distinct from `supplyCollateral` leftover of skip accrue + anyone + `coll+=assets`
(`clone-lin-morpho-supplycoll`), `withdrawCollateral` leftover of `ZERO_ASSETS` +
`isAuthorized` + CALL accrue + `_isHealthy` + `coll-=assets`
(`clone-lin-morpho-withdrawcoll`), `withdraw` leftover of `exactlyOneZero` +
`toSharesUp`/`toAssetsDown` (`clone-lin-morpho-withdraw`), `supply` leftover,
`borrow` leftover, `repay` leftover, `createMarket` leftover, `setFee` leftover,
`_accrueInterest` leftover, liquidate leftover LIF/isHealthy/seize, and
liquidate leftover bad-debt.
