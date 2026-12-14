# Morpho Blue enableLltv leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `enableLltv`
(already-set leftover of `!isLltvEnabled[lltv]` one-way mapping latch;
cap leftover of `lltv < WAD` leftover of 10000 exclusive 100%, unlike
`setFee` leftover of `newFee <= MAX_FEE` leftover of 2500 inclusive 25%;
zero leftover of 0% LLTV allowed; disable leftover of no `disableLltv`;
then latch write 0→1).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-enablelltv (HEAD `07cb1942d04b24b4f01dfb45a9e61fc215caf087`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-enablelltv-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / address / `onlyOwner` / mapping.

Distinct from `enableIrm` leftover of `ALREADY_SET` on address IRM with no MAX
cap (`clone-lin-morpho-enableirm`), `setFee` leftover of `MAX_FEE`
(`clone-lin-morpho-setfee`: inclusive 0.25e18, per-market `lastUpdate`),
`setOwner` leftover of constructor ZERO vs ALREADY_SET identity rotate/disable
(`clone-lin-morpho-setowner`), `setFeeRecipient` leftover of `ALREADY_SET` on
feeRecipient (`clone-lin-morpho-feerecipient`), `createMarket` leftover of
IRM_NOT_ENABLED + LLTV_NOT_ENABLED + MARKET_ALREADY_CREATED, `_accrueInterest`
leftover (`clone-lin-morpho-accrue`), liquidate leftover LIF/isHealthy/seize
(`clone-lin-morpho-liq`), liquidate leftover bad-debt
(`clone-lin-morpho-baddebt`), MathLib leftover, AdaptiveCurveIRM leftover,
and SharesMathLib leftover.
