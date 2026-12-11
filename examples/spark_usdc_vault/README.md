# Spark UsdcVault convert/preview (experimental LIN clone)

Scalar kernel of Spark `UsdcVault` `convertToShares` / `convertToAssets` /
`previewDeposit` / `previewMint` / `previewWithdraw` / `previewRedeem`
plus PSM gem↔USDS adapters (uint64-scale).

**Clone-LIN (LIN copy only):** https://github.com/kbelludoo/clone-lin-spark-usdc-vault

**Proofs:** `make spark-usdc-vault-proof`

- **Upstream (hash-pinned, not vendored):** [sparkdotfi/spark-vaults](https://github.com/sparkdotfi/spark-vaults) `78d37c8919f0d8c9943db02b9bca7077b6c38c10`
  - `src/UsdcVault.sol` sha256 `cf100c0d5faefec0576673f53189363ec2e78d02d3730d9d65c7ec1a3794ba57` blob `0a5b3c0bea4cea92da1ef827650fa09d40edf6a6`
  - License AGPL-3.0-or-later. This tree does **not** vendor the Solidity source.
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint256. Not a production vault.

Named goldens (`USDC=1e6`, `WAD'/RAY'/SCALE` = `1e9 / 1e9 / 1e3`):

| id | inputs | result |
|---|---|---|
| 1 USDC convertToShares | chi=1.0 (fee-ignored) | **1000000000** |
| 1 USDC convertToShares | chi=1.05 | **952380952** |
| 1e9 shares convertToAssets | chi=1.05 | **1050000** |
| 1 USDC previewDeposit | tin=0 | **1000000000** |
| 1 USDC previewDeposit | tin=0.1% | **999000000** |
| 1e9 shares previewMint | tin=0.1% ceil / floor | **1001002** / **1001001** |
| 1e9 shares previewRedeem | tout=0.1% | **999000** |
| tin=WAD / tout=HALTED | | **ok=0** |

## Not claimed

UUPSUpgradeable / ecrecover / IERC1271 permit / 1e18 WAD / 10**12 scale / uint192 chi / `type(uint256).max`.
LIN replacing Spark or the EVM. TVL or dollar savings. zk soundness.
Distinct from Spark PSM3 swap quotes and Sky sUSDS ERC-4626 convert.
