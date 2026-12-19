# Morpho Blue `_isHealthy` leftover — LIN proofs

Experimental **uint64-scale** LIN leftover of Morpho Blue
`_isHealthy`
(3-arg leftover of `borrowShares == 0` returns true **without**
`IOracle.price`;
4-arg leftover of `toAssetsUp` without VIRTUAL then
`coll.mulDivDown(price, SCALE).wMulDown(lltv)` VIEW `maxb >= borrowed`;
no `HEALTHY_POSITION` invert; no LIF/seize).

Host keccak256 / IOracle / mapping / uint256 / VIRTUAL_SHARES are **not executed**.

- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
  - `src/Morpho.sol` sha256 `bc0f0e49d54ccc94557b20b1a1d962f6b64bb3cd7c57c1e74f76e51a47ffa0f6` blob `ab064b646bf161b1510e2575a99412cdc2a43ebb` (GPL-2.0-or-later)
- **LIN clone (separate repo):** https://github.com/kbelludoo/clone-lin-morpho-healthy HEAD `4f2d8839ac18c9a85e6ff319442cfb73c23c5d3c`
- **LIN clone (this tree, proofs only):** `src/lin_morpho_healthy.lin`
- **C11 oracle:** `test/oracles/morpho_healthy_c11.c`
- **Pointer-free kernel:** `test/oracles/morpho_healthy_kernel.c`
- **Harness:** `make morpho-healthy-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / keccak / IOracle / VIRTUAL.

## Reproduce

```
make morpho-healthy-proof
```

Machine-written evidence for a given run is in `morpho_healthy_evidence.json`
(produced by the harness; do not hand-edit).
