# Uniswap v4 SlippageCheck leftover — LIN clone (results only)

This directory holds **results and proofs** for the experimental LIN leftover of
Uniswap v4-periphery `SlippageCheck` (min-out / max-in capital gate). The LIN
copy lives in a separate public repo.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-slippage
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-periphery](https://github.com/Uniswap/v4-periphery) `b7cab4b22d5df30ba2ab947aa1fcc9e878ad0fef`
  - `src/libraries/SlippageCheck.sol` sha256 `2f106f2f4773b8d7ef8c2364a95074ceb07ec2c80d38a7751e80fdfc9996ec02` blob `e4c7e960e1c8469a13cee86ab5333bf51858e7c1` (MIT)
- **LIN kernel (this tree):** `src/lin_uniswap_v4_slippage.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_slippage_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_slippage_kernel.c`
- **Harness:** `make uniswap-v4-slippage-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint128/int128/int256/SafeCast.

## What is claimed

A leftover of Uniswap v4's PositionManager slippage gate: `min_out` leftover of
`validateMinOut` (SafeCast `toUint128` then both legs `>= min`), `max_in`
leftover of `validateMaxIn` (only negative legs checked; positive hook-credit
skipped). Distinct from BalanceDelta leftover pack/add/sub and BipsLibrary leftover.

## What is not claimed

uint128 / int128 / int256 / uint256 / SafeCast / BalanceDelta packing / Yul wrapping.
LIN replacing Uniswap or the EVM. TVL or dollar savings. zk soundness.
BalanceDelta leftover (cloned separately).

Machine-written evidence for a given run is in `uniswap_v4_slippage_evidence.json`
(produced by the harness; do not hand-edit).
