# Uniswap v4 hook leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
hook return leftover: `ParseBytes.parseFee` / `parseSelector` /
`parseReturnDelta` plus `BeforeSwapDelta` specified/unspecified pack. The LIN
copy itself lives in a separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-parsefee
- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/ParseBytes.sol` + `src/types/BeforeSwapDelta.sol` (MIT) commit `bea7f6d1c11cd5dc4f0d5151ffa37a1c239feee6`
- **LIN kernel (this tree, proofs only):** [`src/lin_uniswap_v4_parsefee.lin`](../../src/lin_uniswap_v4_parsefee.lin)
- **C11 oracle:** `test/oracles/uniswap_v4_parsefee_c11.c`
- **Harness:** `make uniswap-v4-parsefee-proof`

## What is claimed

Experimental, uint64-scale reproduction of Uniswap v4 hook leftover:

1. `parseFee` is the low 24 bits of a nonnegative fee word (`uint24`).
2. `parseSelector` is a uint32 selector argument (ABI left-align in a 256-bit word is not executed).
3. `parseReturnDelta` is the leftover delta word; `BeforeSwapDelta` splits it into specified (high 32) and unspecified (sign-extended low 32). Upstream is int128+int128 in int256; this clone is int32+int32 in i64 (`HALF=2^32`).
4. `INT32_MIN` specified fail-closes (would pack to `INT64_MIN`).

Words / amounts are function arguments, not hidden contract storage. Checked
add/mul that does not fit in uint64 fail-closes to 0. Remainder identity of
the pack/unpack is checked by an independent Python bigint oracle.

## What is not claimed

- Solidity **uint256** / mainnet Uniswap v4 pool parity
- Yul `assembly` / `shl` / `sar` / `signextend` / `abi.decode` / `bytes memory`
- `int128` halves; `INT32_MIN` specified
- LPFeeLibrary dynamic/override **validation** (cloned separately) or ProtocolFeeLibrary packed 12+12
- LIN replacing Uniswap or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `uniswap_v4_parsefee_evidence.json`
(produced by the harness; do not hand-edit).
