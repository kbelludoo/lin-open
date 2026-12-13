# Uniswap v4 Hooks leftover — LIN clone (results only)

This directory holds **results and proofs** for the experimental LIN leftover of
Uniswap v4-core `Hooks` (14 permission bits in the hook address). The LIN copy
lives in a separate public repo.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-hooks
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
  - `src/libraries/Hooks.sol` sha256 `297d577998cdede64d48b47b12f15e4f442eea032fbb9676bb3c2f89da89b83c` blob `15e5a38cd9803c1213ab5de060c84473049f0116` (MIT)
  - `src/interfaces/IHooks.sol` blob `5a44a9189012f176fb0702619de19336d42042d1` (MIT)
- **LIN kernel (this tree):** `src/lin_uniswap_v4_hooks.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_hooks_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_hooks_kernel.c`
- **Harness:** `make uniswap-v4-hooks-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint160/address/uint24/IHooks.

## What is claimed

A leftover of Uniswap v4's hook permission gate: `has_perm` leftover of
`hasPermission` (low 14 bits of the hook address), `is_valid` leftover of
`isValidHookAddress` (delta-return flags require the matching action flag;
address(0) cannot carry a dynamic fee), `validate` leftover of
`validateHookPermissions`. Distinct from LPFeeLibrary leftover (dynamic-flag +
override strip) and ProtocolFeeLibrary leftover (12+12 split + compose).

## What is not claimed

uint160 / address / uint24 / IHooks / Yul `call` / `abi.encodeCall` / ParseBytes /
CustomRevert. LIN replacing Uniswap or the EVM. TVL or dollar savings. zk
soundness. LPFeeLibrary leftover and ProtocolFeeLibrary leftover (cloned separately).

Machine-written evidence for a given run is in `uniswap_v4_hooks_evidence.json`
(produced by the harness; do not hand-edit).
