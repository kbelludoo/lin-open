# Morpho Blue `setAuthorizationWithSig` leftover — LIN proofs

Experimental **uint64-scale** LIN leftover of Morpho Blue
`setAuthorizationWithSig`
(deadline leftover of `now <= deadline` `SIGNATURE_EXPIRED`;
nonce leftover of `nexp == nact` then `nact+1` `INVALID_NONCE`;
sig leftover of `signatory != 0 && authorizer == signatory` `INVALID_SIGNATURE`;
already leftover of **no** `ALREADY_SET` unlike `setAuthorization`, because
the nonce increment is a desired side effect;
anyone leftover of a third-party submitter unlike `setAuthorization`
authorizer-is-caller).

Host keccak256 / ecrecover / EIP-712 `DOMAIN_SEPARATOR` /
`AUTHORIZATION_TYPEHASH` / mapping / uint256 are **not executed**.

- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
  - `src/Morpho.sol` sha256 `bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6` blob `ab064b646bf161b1510e2575a99412cdc2a43ebb` (GPL-2.0-or-later)
- **LIN clone (separate repo):** https://github.com/kbelludoo/clone-lin-morpho-authsig (HEAD `4293436880cea1f982ec7275def7d8d52827fbce`)
- **LIN clone (this tree, proofs only):** `src/lin_morpho_authsig.lin`
- **C11 oracle:** `test/oracles/morpho_authsig_c11.c`
- **Pointer-free kernel:** `test/oracles/morpho_authsig_kernel.c`
- **Harness:** `make morpho-authsig-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / keccak / ecrecover / EIP-712.

## Reproduce

```
make morpho-authsig-proof
```

Machine-written evidence for a given run is in `morpho_authsig_evidence.json`
(produced by the harness; do not hand-edit).
