# Morpho Blue setOwner leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `setOwner`
(constructor leftover of `newOwner != address(0)`; already-set leftover of
`newOwner != owner`; set-zero leftover of `setOwner` allowing `address(0)`,
unlike the constructor).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-setowner (HEAD `508af60b31ff82f9132d7d034bfd8f8675eb1723`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-setowner-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / address / `onlyOwner`.

Distinct from `setFeeRecipient` leftover of `ALREADY_SET` on feeRecipient
(`clone-lin-morpho-feerecipient`: zero allowed, no constructor ZERO),
`setFee` leftover of `MAX_FEE` (`clone-lin-morpho-setfee`),
`enableIrm` leftover, `enableLltv` leftover of `MAX_LLTV`, `_accrueInterest`
leftover (`clone-lin-morpho-accrue`), liquidate leftover LIF/isHealthy/seize
(`clone-lin-morpho-liq`), liquidate leftover bad-debt
(`clone-lin-morpho-baddebt`), MathLib leftover, AdaptiveCurveIRM leftover,
and SharesMathLib leftover.
