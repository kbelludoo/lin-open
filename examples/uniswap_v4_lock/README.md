# Uniswap v4 Lock leftover — LIN clone (results only)

This directory holds **results and proofs** for the experimental LIN leftover of
Uniswap v4 `Lock` (boolean `isUnlocked` tstore). The LIN copy lives in a
separate public repo.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-lock
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
  - `src/libraries/Lock.sol` sha256 `29cd41a53de22514164e638e7bc965ccf4d9f34b455b43a1a15e06a8cb86e7f1` blob `cea38bf7b25c1b98a410f1a60c91c3bcd8713fdc` (BUSL-1.1)
- **LIN kernel (this tree):** `src/lin_uniswap_v4_lock.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_lock_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_lock_kernel.c`
- **Harness:** `make uniswap-v4-lock-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint256/tload/tstore/bytes32.

## What is claimed

A leftover of Uniswap v4's unlock reentrancy gate: unlocked is `{0,1}` leftover
of `tload(IS_UNLOCKED_SLOT)`, `unlock_enter` leftover of `AlreadyUnlocked`,
`require_unlocked` leftover of `ManagerLocked`, `unlock_exit` leftover of
`CurrencyNotSettled` then `Lock.lock`. Distinct from NonzeroDeltaCount leftover
`lock_ok` which is `count==0`.

## What is not claimed

uint256 / bytes32 / tload / tstore / keccak256 / Yul wrapping.
LIN replacing Uniswap or the EVM. TVL or dollar savings. zk soundness.
NonzeroDeltaCount leftover (cloned separately).

Machine-written evidence for a given run is in `uniswap_v4_lock_evidence.json`
(produced by the harness; do not hand-edit).
