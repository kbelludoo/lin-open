# Morpho Blue withdrawCollateral leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `withdrawCollateral`
(created leftover of `lastUpdate!=0` `MARKET_NOT_CREATED`;
zero leftover of `assets!=0` `ZERO_ASSETS` unlike withdraw leftover of
`exactlyOneZero`;
receiver leftover of `receiver!=0` `ZERO_ADDRESS`;
auth leftover of `sender==onBehalf` or `isAuthorized` unlike
`supplyCollateral` anyone;
accrue leftover of CALL `_accrueInterest` unlike `supplyCollateral` skip;
shares leftover of no `toSharesUp`/`toAssetsDown`;
healthy leftover of remaining `coll.wMulDown(lltv)>=borrowed` after sub
`INSUFFICIENT_COLLATERAL`;
then `collateral -= assets`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-withdrawcoll (HEAD `ae19339eb849feb37df3282f4869974cfd51024b`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-withdrawcoll-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / keccak `MarketParams.id` / mapping / `IOracle` / `safeTransfer`.

Distinct from `supplyCollateral` leftover of skip accrue + anyone + `coll+=assets`
(`clone-lin-morpho-supplycoll`), `withdraw` leftover of `exactlyOneZero` +
`toSharesUp`/`toAssetsDown` (`clone-lin-morpho-withdraw`), `supply` leftover,
`borrow` leftover, `repay` leftover, `createMarket` leftover, `setFee` leftover,
`_accrueInterest` leftover, liquidate leftover LIF/isHealthy/seize, and
liquidate leftover bad-debt.
