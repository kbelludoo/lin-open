# Ethena mint quote — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Ethena's
USDe minting route split, per-block cap, and nonce bitmap. The LIN copy
itself lives in a separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-ethena-mint-quote
- **Upstream (hash-pinned, not vendored):** [code-423n4/2023-10-ethena](https://github.com/code-423n4/2023-10-ethena) `contracts/EthenaMinting.sol` (GPL-3.0) commit `9fd8e26fc596601c3359ceac8951740c4d5e09c7`
- **LIN kernel (this tree, proofs only):** [`src/lin_ethena_mint_quote.lin`](../../src/lin_ethena_mint_quote.lin)
- **C11 oracle:** `test/oracles/ethena_mint_quote_c11.c`
- **Harness:** `make ethena-mint-quote-proof`

## What is claimed

Experimental, uint64-scale reproduction of EthenaMinting:

1. Route ratios must each be > 0 and sum to `10000` bps.
2. Custodian leg: `floor(amount * ratio / 10000)`; dust goes to the last address (`amount - sum(floor legs)`).
3. Block mint cap: `used + add <= cap` (fail-closed on overflow or exceed).
4. Nonce slot = `nonce / 256`, bit = `1 << (nonce % 256)` for bits 0..62.

Amounts / ratios / used / add / cap / nonce / bitmap are function arguments,
not hidden contract storage. `(a*b)` that does not fit in uint64 fail-closes
to 0. Remainder identity is checked by an independent Python bigint oracle.

## What is not claimed

- Solidity **uint256** / mainnet USDe mint parity
- ECDSA recover / EIP712 typed-data / keccak256
- EnumerableSet, `mapping`, SafeERC20, `block.number`
- `uint64(nonce)` truncation of a 256-bit nonce; nonce bits 63..255
- LIN replacing Ethena, USDe, or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `ethena_mint_quote_evidence.json`
(produced by the harness; do not hand-edit).
