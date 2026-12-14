# Morpho Blue supply leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `supply`
(market-created leftover of `lastUpdate != 0`, exactly-one-zero leftover of
`xor(iszero(assets), iszero(shares))`, then `toSharesDown` / `toAssetsUp`
without `VIRTUAL_SHARES`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-supply (HEAD `59e78eab970f2b41b91d568ed98293ec8ea518e7`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-supply-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / uint128 / IERC20 / `_accrueInterest` / VIRTUAL.

Distinct from SharesMathLib leftover as standalone, `setFee` leftover
(`clone-lin-morpho-setfee`), `_accrueInterest` leftover (`clone-lin-morpho-accrue`),
liquidate leftover LIF/isHealthy/seize (`clone-lin-morpho-liq`),
and liquidate leftover bad-debt (`clone-lin-morpho-baddebt`).
