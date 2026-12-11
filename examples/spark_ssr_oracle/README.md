# Spark/Sky SSR oracle — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Spark's
cross-chain Sky Savings Rate oracle (`getAPR`, linear chi, binomial chi).
The LIN copy itself lives in a separate public repository:

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-spark-ssr-oracle
- **Upstream (hash-pinned, not vendored):** [sky-ecosystem/xchain-ssr-oracle](https://github.com/sky-ecosystem/xchain-ssr-oracle) `src/SSROracleBase.sol` (AGPL-3.0-or-later) commit `4a23d1f826e32b0bf92a71436dd00ec8dfadef59`
- **LIN kernel (this tree, proofs only):** [`src/lin_spark_ssr_oracle.lin`](../../src/lin_spark_ssr_oracle.lin)
- **C11 oracle:** `test/oracles/spark_ssr_oracle_c11.c`
- **Harness:** `make spark-ssr-oracle-proof`

## What is claimed

Experimental, uint64-scale reproduction of SSROracleBase:

1. `getAPR = (ssr - RAY) * YEAR` with `RAY'=1e9` and `YEAR'=365` (day-scale, not `365 days` in seconds).
2. Linear chi: `chi * (RAY + rate * duration) / RAY`.
3. Binomial chi: Aave-style third-order Taylor terms (`basePowerTwo`, `secondTerm/2`, `thirdTerm/6`).
4. `timestamp == rho` returns `chi`; `timestamp < rho` fail-closes to 0.

Amounts / ssr / chi / rho / timestamp are function arguments, not hidden
contract storage. `(a*b)` that does not fit in uint64 fail-closes to 0.
Remainder identity is checked by an independent Python bigint oracle.

## What is not claimed

- Solidity **uint256** / mainnet **1e27 RAY** / **365 days** parity
- Yul `_rpow` exact conversion (assembly is fail-closed)
- Unchecked wrap of `ssr - RAY` when `ssr < RAY`
- Packed `uint96`/`uint120`/`uint40` `SUSDSData`
- LIN replacing Spark, Sky, or the EVM
- TVL or dollar savings; zk soundness

Machine-written evidence for a given run is in `spark_ssr_oracle_evidence.json`
(produced by the harness; do not hand-edit).
