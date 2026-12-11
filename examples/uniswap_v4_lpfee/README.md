# Uniswap v4 LPFeeLibrary — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Uniswap v4
`LPFeeLibrary` dynamic-fee sentinel, static-fee validation, and hook override
flag. The published LIN copy lives in a separate repository.

- **Upstream (hash-pinned, not vendored):** [Uniswap/v4-core](https://github.com/Uniswap/v4-core) `src/libraries/LPFeeLibrary.sol` MIT
  commit `0f17b65aa61edee384d5129b7ea080f22905faa0`
  sha256 `e96c3fa7deac991dc09b6c5e560a340d01d6c68ccba483d4b29f8a66e5aa44e0`
  blob `5a68f963e6346082ebf5633c8c5cc7ce5501cc22`
- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-uniswap-v4-lpfee
- **LIN kernel (lin-open, for recomputing proofs):** `src/lin_uniswap_v4_lpfee.lin`
- **C11 oracle:** `test/oracles/uniswap_v4_lpfee_c11.c`
- **Pointer-free kernel:** `test/oracles/uniswap_v4_lpfee_kernel.c`
- **Harness:** `python3 test/prove_uniswap_v4_lpfee_external.py` / `make uniswap-v4-lpfee-proof`
- **Class:** EXPERIMENTAL. Pips are native (`MAX_LP_FEE=1e6` fits i64). Not `Pool.swap`. Not a production Uniswap v4 replacement.

## What is claimed

Experimental reproduction of

- `isDynamicFee`: `self == 0x800000` (sentinel, not a static 838.8608% fee)
- `isValid`: `self <= 1_000_000` (100% in hundredths of a bip)
- `getInitialLPFee`: dynamic → 0; else validate then return `self` (invalid fail-closes to 0, no `CustomRevert`)
- `isOverride` / `removeOverrideFlag` / `removeOverrideFlagAndValidate`: bit `0x400000` then `& 0xBFFFFF`

Packed `self` is an argument. `CustomRevert.revertWith` is not executed.
Wrapping add/mul fail-close to 0.

Named goldens (pips, 1e6 = 100%):

| id | inputs | result |
|---|---|---|
| dynamic flag | self=8388608 | **dyn=1** |
| 0.30% static | self=3000 | **dyn=0 initial=3000** |
| dynamic initial | self=8388608 | **initial=0** |
| 100% cap | self=1e6 | **valid=1** |
| over max | self=1000001 | **valid=0** |
| override strip | self=0x400000\|3000 | **3000** |
| override too large | self=0x400000\|1000001 | **0** |
| 0.05% static | self=500 | **initial=500** |

Distinct from Uniswap v4 ProtocolFeeLibrary packed 12+12 compose
(`clone-lin-uniswap-v4-protocolfee`), V2 mint/burn, and V3 sqrt/tick.

## What is not claimed

- `Pool.swap` / hook `beforeSwap` / `PoolManager` storage
- LIN replacing Uniswap or the EVM
- TVL or dollar savings
- zk soundness
- Host `CustomRevert` / `uint24` execution
- uint256 host type (LIN uses the int `1000000`)

Machine-written evidence for a given run is in `uniswap_v4_lpfee_evidence.json`
(produced by the harness; do not hand-edit).
