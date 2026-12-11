# Spark PSM3 swap quote (experimental LIN clone)

Scalar kernel of Spark L2 `PSM3` `_getSwapQuote` / `_convertOneToOne` /
`_convertToSUsds` / `_convertFromSUsds` (uint64-scale).

**Clone-LIN (LIN copy only):** https://github.com/kbelludoo/clone-lin-spark-psm-quote

**Proofs:** `make spark-psm-quote-proof`

- **Upstream (hash-pinned, not vendored):** [sparkdotfi/spark-psm](https://github.com/sparkdotfi/spark-psm) `2b1a72a7c24f95db0c4bda13ea9062ce9824577b`
  - `src/PSM3.sol` sha256 `3cba3f2a68149d6f486b20cd28a374c4f8c254f3c17f67bec90c41a98cdd7e3d` blob `3298e9734a5012220e0e6ed0bff17df89285ef27`
  - License AGPL-3.0-or-later. This tree does **not** vendor the Solidity source.
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint256. Not a production PSM.

Named goldens (`USDC=1e6`, `USDS/sUSDS=1e9`, `RAY=1e9=1.0`):

| id | inputs | result |
|---|---|---|
| 1 USDC → USDS | exact-in | **1000000000** |
| 1 USDS → USDC | exact-in | **1000000** |
| 1500 USDS' → USDC | floor / ceil | **1** / **2** |
| 1 USDS → sUSDS @ 1.05 | exact-in floor | **952380952** |
| 1 sUSDS → USDS @ 1.05 | exact-in | **1050000000** |
| 1 USDC → sUSDS @ 1.05 | exact-in | **952380000** |
| 1 sUSDS out, USDC in @ 1.05 | exact-out ceil | **1050000** |
| amount=0 / rate=0 | | **ok=0** |

## Not claimed

IERC20 / SafeERC20 / pocket / `getConversionRate` / `Math.ceilDiv` / 1e27 RAY / 1e18 decimals.
LIN replacing Spark or the EVM. TVL or dollar savings. zk soundness.
Distinct from Maker `DssLitePsm` sellGem/buyGem and sUSDS ERC-4626 convert.
