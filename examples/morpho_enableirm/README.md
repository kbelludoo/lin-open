# Morpho Blue enableIrm leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `enableIrm`
(already-set leftover of `!isIrmEnabled[irm]` one-way mapping latch;
zero leftover of `irm` may be `address(0)`; disable leftover of no
`disableIrm`; then latch write 0→1).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-enableirm (HEAD `6fe6d33750ef066aa1c2bd244ea766d63d8c05bc`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-enableirm-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / address / `onlyOwner` / mapping.

Distinct from `setOwner` leftover of constructor ZERO vs ALREADY_SET identity
rotate/disable (`clone-lin-morpho-setowner`), `setFeeRecipient` leftover of
`ALREADY_SET` on feeRecipient (`clone-lin-morpho-feerecipient`: can rotate,
zero allowed), `setFee` leftover of `MAX_FEE` (`clone-lin-morpho-setfee`),
`enableLltv` leftover of `MAX_LLTV`, `_accrueInterest` leftover
(`clone-lin-morpho-accrue`), liquidate leftover LIF/isHealthy/seize
(`clone-lin-morpho-liq`), liquidate leftover bad-debt
(`clone-lin-morpho-baddebt`), MathLib leftover, AdaptiveCurveIRM leftover,
and SharesMathLib leftover.
