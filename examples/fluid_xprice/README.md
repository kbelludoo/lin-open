# Fluid LiquidityCalcs exchange prices — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Fluid
`LiquidityCalcs.calcExchangePrices` (borrow ceil + supply floor).
The published LIN copy lives in a separate repository.

- **Upstream (hash-pinned, not vendored):** [Instadapp/fluid-contracts-public](https://github.com/Instadapp/fluid-contracts-public) `contracts/libraries/liquidityCalcs.sol` BUSL-1.1
  commit `404d73f91e6806f881f8dabeb30494f93f9e99b7`
  sha256 `fe6830ff3b2f44cd174b047e973a64a3c8da73607ea13cd306743e68953fc377`
  blob `5f637b4a2567ed25af69394d421f28cde5b699d8`
- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-fluid-xprice
- **LIN kernel (lin-open, for recomputing proofs):** `src/lin_fluid_xprice.lin`
- **C11 oracle:** `test/oracles/fluid_xprice_c11.c`
- **Pointer-free kernel:** `test/oracles/fluid_xprice_kernel.c`
- **Harness:** `python3 test/prove_fluid_xprice_external.py` / `make fluid-xprice-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint256. Not a production Liquidity pool.

## What is claimed

Experimental reproduction of

- borrow exchange price grows with **ceil** `(price * rate * dt + YEAR*FOUR - 1) / (YEAR*FOUR)`
- supply exchange price grows with **floor** after `supplyRate = borrowRate * (FOUR-fee)/FOUR * ratioYield * borrowPaying`
- `ratioYield = util * (FOUR + supplyRatio) / FOUR` (with-interest majority only)
- `borrowPaying = FOUR - (borrowRatio * FOUR / (FOUR + borrowRatio))`
- zero time / zero rate keep the previous price; zero price fail-closes

Prices / rate / fee / utilization / dt / ratios are arguments.
Packed `exchangePricesAndConfig`, `block.timestamp`, `BigMathMinified`, 1e12 precision and inverted 1e27 ratios are not executed.
Wrapping add/mul fail-close to 0.

Named goldens (int64-scale, `1e6 = 1.0`, `FOUR=1e4`, half year = 15768000 s):

| id | inputs | result |
|---|---|---|
| borrow 40% half year | price=1e6 rate=4000 dt=half | **1200000** |
| supply 40% 0 fee 100% util | 1e6, 4000, 0, 10000, half, 0, 0 | **1200000** |
| supply 40% 10% fee 60% util | 1e6, 4000, 1000, 6000, half, 0, 0 | **1108000** |
| comment ratios 25%/20% | 1e6, 4000, 1000, 6000, half, 2500, 2000 | **1112500** |
| dt=0 / rate=0 | 1e6 | **1000000** |
| zero price | 0 | **ok=0** |
| inverted ratio | sratio=-1 | **ok=0** |

Distinct from Chainlink OCR median (`clone-lin-chainlink-ocr-median`).

## What is not claimed

- packed `uint256 exchangePricesAndConfig` / `block.timestamp` / `BigMathMinified` execution
- LIN replacing Fluid, Instadapp, or the EVM
- TVL or dollar savings
- zk soundness
- mainnet uint256 / 1e12 `EXCHANGE_PRICES_PRECISION` / 1e27 inverted-ratio path
- DEX vault, merkl, or stallion math not in this pin

Machine-written evidence for a given run is in `fluid_xprice_evidence.json`
(produced by the harness; do not hand-edit).
