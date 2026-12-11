# Uniswap v4 ProtocolFeeLibrary — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`ProtocolFeeLibrary` packed-fee decode and swap-fee composition. The published
LIN copy lives in a separate repository.

- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/ProtocolFeeLibrary.sol` MIT
  commit `0f17b65aa61edee384d5129b7ea080f22905faa0`
  sha256 `f8d96d9c8b5d12ab927b34551699bd7086750475f70254c9505e636f2cafe56a`
  blob `c155b86aae9b4aee580db976f77582f7b52d3579`
- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-protocolfee
- **LIN kernel (lin-open, for recomputing proofs):** `src/lin_uniswap_v4_protocolfee.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_protocolfee_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_protocolfee_kernel.c`
- **Harness:** `python3 test/prove_uniswap_v4_protocolfee_external.py` / `make uniswap-v4-protocolfee-proof`
- **Class:** EXPERIMENTAL. Pips are native (`PIPS=1e6` fits i64). Not `Pool.swap`. Not a production Uniswap v4 replacement.

## What is claimed

Experimental reproduction of

- packed `uint24` → `getZeroForOneFee` (`& 0xfff`) / `getOneForZeroFee` (`>> 12`)
- `isValidProtocolFee`: each 12-bit half `< 1001` (max protocol fee 0.1% = 1000 pips)
- `calculateSwapFee(protocolFee, lpFee) = protocolFee + lpFee - (protocolFee * lpFee / 1_000_000)`
  after masking protocol to 12 bits and lp to 24 bits

`proto` / `lp` / packed `self` are arguments. Yul `assembly ("memory-safe")` is not
executed. Wrapping add/mul fail-close to 0.

Named goldens (pips, 1e6 = 100%):

| id | inputs | result |
|---|---|---|
| LP 0.30% | proto=0 lp=3000 | **3000** |
| proto 0.10% + LP 0.30% | proto=1000 lp=3000 | **3997** (not 4000) |
| proto only | proto=1000 lp=0 | **1000** |
| 100% LP cap | proto=1000 lp=1e6 | **1000000** |
| half LP | proto=1000 lp=5e5 | **500500** |
| packed max ok | packed=(1000<<12)\|1000 | **valid=1** |
| over max | packed=1001 | **valid=0** |
| packed ofz | packed=(500<<12)\|1000 | **ofz=500** |

Distinct from Uniswap V2 mint/burn (`clone-lin-uniswap-v2-*`) and V3 sqrt/tick
(`clone-lin-uniswap-v3-*`).

## What is not claimed

- `Pool.swap` / hook dynamic fees / `PoolManager` storage
- LIN replacing Uniswap or the EVM
- TVL or dollar savings
- zk soundness
- Hidden Yul wrapping `mul`/`add`/`sub` side effects
- uint256 `PIPS_DENOMINATOR` host type (LIN uses the int `1000000`)

Machine-written evidence for a given run is in `uniswap_v4_protocolfee_evidence.json`
(produced by the harness; do not hand-edit).
