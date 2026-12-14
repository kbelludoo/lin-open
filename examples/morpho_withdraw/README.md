# Morpho Blue `withdraw` leftover (EXPERIMENTAL)

uint64-scale LIN clone of Morpho Blue `withdraw`: market-created leftover of
`lastUpdate != 0`, exactly-one-zero leftover of `xor(iszero(assets), iszero(shares))`,
receiver leftover of `!= 0`, then `toSharesUp` / `toAssetsDown` without
`VIRTUAL_SHARES`, then subtract totals and liquidity leftover of
`totalBorrowAssets <= totalSupplyAssets`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-withdraw
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **LIN kernel:** `src/lin_morpho_withdraw.lin`
- **Proofs:** `make morpho-withdraw-proof`

Distinct from `supply` leftover (`clone-lin-morpho-supply`: floor/ceil opposite and add)
and from SharesMathLib leftover as standalone (`VIRTUAL_SHARES=1e6`).

Class EXPERIMENTAL. Not mainnet uint256. Not TVL. Not zk.
