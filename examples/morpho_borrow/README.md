# Morpho Blue `borrow` leftover (EXPERIMENTAL)

uint64-scale LIN clone of Morpho Blue `borrow`: market-created leftover of
`lastUpdate != 0`, exactly-one-zero leftover of `xor(iszero(assets), iszero(shares))`,
receiver leftover of `!= 0`, then `toSharesUp` / `toAssetsDown` without
`VIRTUAL_SHARES` on **borrow** totals, then **add** totals and liquidity leftover of
`totalBorrowAssets <= totalSupplyAssets`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-borrow
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **LIN kernel:** `src/lin_morpho_borrow.lin`
- **Proofs:** `make morpho-borrow-proof`

Distinct from `withdraw` leftover (`clone-lin-morpho-withdraw`: same ceil/floor but
subtract on supply totals), `supply` leftover (`clone-lin-morpho-supply`: floor/ceil
opposite and add on supply), and SharesMathLib leftover as standalone (`VIRTUAL_SHARES=1e6`).
`_isHealthy` / IOracle are fail-closed (already cloned in `clone-lin-morpho-liq`).

Class EXPERIMENTAL. Not mainnet uint256. Not TVL. Not zk.
