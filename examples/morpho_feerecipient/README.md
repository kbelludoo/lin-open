# Morpho Blue setFeeRecipient leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `setFeeRecipient`
(already-set leftover of `newFeeRecipient != feeRecipient`; zero leftover of
recipient may be `address(0)`, unlike supply `onBehalf`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-feerecipient (HEAD `a43f56fd8580c52f3926fa98c1c7277e014874c9`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-feerecipient-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / address / `onlyOwner`.

Distinct from `setFee` leftover of `MAX_FEE` (`clone-lin-morpho-setfee`),
`setOwner` leftover of `ALREADY_SET` on owner, `enableIrm` leftover,
`enableLltv` leftover of `MAX_LLTV`, `_accrueInterest` leftover
(`clone-lin-morpho-accrue`), liquidate leftover LIF/isHealthy/seize
(`clone-lin-morpho-liq`), liquidate leftover bad-debt
(`clone-lin-morpho-baddebt`), MathLib leftover, AdaptiveCurveIRM leftover,
and SharesMathLib leftover.
