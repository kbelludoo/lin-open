# Fluid DexCalcs leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Fluid
`DexCalcs` as a specified uint64-scale leftover of DEX user-supply withdrawal
floor and user-borrow ceiling (`calcWithdrawalLimitBeforeOperate` /
`AfterOperate` / `calcBorrowLimitBeforeOperate` / `AfterOperate`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-fluid-dexcalcs
- **Upstream:** [Instadapp/fluid-contracts-public](https://github.com/Instadapp/fluid-contracts-public) `contracts/libraries/dexCalcs.sol` (BUSL-1.1), hash-pinned, not vendored. Host packed `uint256`, `BigMathMinified.fromBigNumber`, X64/X18/X14/X24/X33 unpack, `unchecked` 1e73, and `block.timestamp` are fail-closed.
- **LIN clone:** `src/lin_fluid_dexcalcs.lin`
- **C11 oracle:** `test/oracles/fluid_dexcalcs_c11.c`
- **Pointer-free kernel:** `test/oracles/fluid_dexcalcs_kernel.c`
- **Harness:** `make fluid-dexcalcs-proof`

## What is claimed

Experimental, uint64-scale leftover of Fluid DEX limit-decay / limit-expansion:
`FOUR_DECIMALS=10000` leftover of `1e4`, expandPercent leftover of 14-bit 1e2,
expandDuration leftover of 24-bit seconds. Independent C11, `__int128`, Python
bigint and `lin_c0` recompute the same vectors. Operands are function arguments.

## What is not claimed

- Mainnet uint256 / packed-slot / BigMath / `block.timestamp` parity
- TVL, zk, or replacement of Fluid / Instadapp / the EVM
- LiquidityCalcs.calcExchangePrices leftover (cloned separately)
