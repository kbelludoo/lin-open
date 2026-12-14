# Morpho Blue accrue-interest leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `_accrueInterest`
(elapsed skip, IRM-off skip, `tba.wMulDown(rate.wTaylorCompounded(elapsed))`,
then fee shares from `toSharesDown` without VIRTUAL shares).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-accrue (HEAD `93ff9f63b55f217ba93b591770f6c8c48fdcdecb`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-accrue-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / VIRTUAL_SHARES / `block.timestamp` / `IIrm.borrowRate`.

Distinct from MathLib `wTaylorCompounded` leftover as standalone
(`clone-lin-morpho-mathlib`), AdaptiveCurveIRM leftover, liquidate leftover
LIF/isHealthy/seize (`clone-lin-morpho-liq`), and liquidate leftover bad-debt
(`clone-lin-morpho-baddebt`).
