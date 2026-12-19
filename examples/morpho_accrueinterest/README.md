# Morpho Blue `accrueInterest` leftover — LIN proofs

Experimental **uint64-scale** LIN leftover of Morpho Blue
public `accrueInterest`
(lastUpdate leftover of `lastUpdate != 0` `MARKET_NOT_CREATED`;
anyone leftover of no `onlyOwner` unlike `setFee`;
already leftover of **no** `ALREADY_SET` unlike `setFee` because a
permissionless poke is a desired side effect;
then CALL `_accrueInterest`;
the wrapper does **not** itself skip elapsed, fetch `IIrm`,
compute `wTaylorCompounded`, mint fee shares, keccak `MarketParams.id`,
or write `lastUpdate`).

Host keccak256 / IIrm / mapping / uint256 / VIRTUAL_SHARES /
`wTaylorCompounded` / `block.timestamp` are **not executed**.

- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
  - `src/Morpho.sol` sha256 `bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6` blob `ab064b646bf161b1510e2575a99412cdc2a43ebb` (GPL-2.0-or-later)
- **LIN clone (separate repo):** https://github.com/kbelludoo/clone-lin-morpho-accrueinterest HEAD `64f108489d22815e1a0709678c7a1987f90d936e`
- **LIN clone (this tree, proofs only):** `src/lin_morpho_accrueinterest.lin`
- **C11 oracle:** `test/oracles/morpho_accrueinterest_c11.c`
- **Pointer-free kernel:** `test/oracles/morpho_accrueinterest_kernel.c`
- **Harness:** `make morpho-accrueinterest-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / keccak / IIrm / VIRTUAL.

## Reproduce

```
make morpho-accrueinterest-proof
```

Machine-written evidence for a given run is in `morpho_accrueinterest_evidence.json`
(produced by the harness; do not hand-edit).
