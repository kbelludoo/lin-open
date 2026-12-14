# Morpho Blue `repay` leftover (EXPERIMENTAL)

uint64-scale LIN clone of Morpho Blue `repay`: market-created leftover of
`lastUpdate != 0`, exactly-one-zero leftover of `xor(iszero(assets), iszero(shares))`,
onBehalf leftover of `!= 0`, then `toSharesDown` / `toAssetsUp` without
`VIRTUAL_SHARES` on **borrow** totals, then subtract shares and
`UtilsLib.zeroFloorSub` of `totalBorrowAssets` (assets may exceed tba by 1).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-repay
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **LIN kernel:** `src/lin_morpho_repay.lin`
- **Proofs:** `make morpho-repay-proof`

Distinct from `borrow` leftover (`clone-lin-morpho-borrow`: ceil/floor opposite then
add on borrow), `supply` leftover (`clone-lin-morpho-supply`: same floor/ceil but add
on supply), `withdraw` leftover (`clone-lin-morpho-withdraw`: ceil/floor then subtract
on supply), and SharesMathLib leftover as standalone (`VIRTUAL_SHARES=1e6`).
`onMorphoRepay` callback / IERC20 `safeTransferFrom` are fail-closed.

Class EXPERIMENTAL. Not mainnet uint256. Not TVL. Not zk.
