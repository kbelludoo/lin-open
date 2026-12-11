# Chainlink OCR OffchainAggregator median — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Chainlink
`OffchainAggregator.transmit` sorted-observation median + min/max bound.
The published LIN copy lives in a separate repository.

- **Upstream (hash-pinned, not vendored):** [smartcontractkit/libocr](https://github.com/smartcontractkit/libocr) `contract/OffchainAggregator.sol` MIT
  commit `7112dc75ac4720640a4aa9816ded8fc2ee398f7c`
  sha256 `9d32021813adb12add6c68dc733a1a9da19a46dae129574605516a2394d9c0c3`
  blob `92beb4771d50b1d6a81b2e8b88c58648b9e61e2f`
- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-chainlink-ocr-median
- **LIN kernel (lin-open, for recomputing proofs):** `src/lin_chainlink_ocr_median.lin`
- **C11 oracle:** `test/oracles/chainlink_ocr_median_c11.c`
- **Pointer-free kernel:** `test/oracles/chainlink_ocr_median_kernel.c`
- **Harness:** `python3 test/prove_chainlink_ocr_median_external.py` / `make chainlink-ocr-median-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet int192. Not a production OCR aggregator.

## What is claimed

Experimental reproduction of

- observations must be non-decreasing (`observations not sorted` fail-closes)
- `median = observations[n/2]` with Solidity truncating division (even `n=4` takes index 2, **not** an average)
- `n > 2*f` (`too few values to trust median` fail-closes)
- `minAnswer <= median <= maxAnswer` (`median is out of min-max range` fail-closes)
- `threshold > 0`

Observations / `f` / min / max are arguments. `ecrecover` / `keccak256` / `assembly` / `configDigest` / `emit NewTransmission` are not executed.
Wrapping add/mul fail-close to 0.

Named goldens (int64-scale):

| id | inputs | result |
|---|---|---|
| median5 | 8,9,10,11,12 | **10** |
| even n=4 | 8,9,10,11 | **10** (index 2, not 9.5) |
| median3 | 8,10,12 | **10** |
| unsorted | 12,9,10,11,8 | **ok=0** |
| too few | n=5 f=3 | **ok=0** |
| out of range | median=10 min=20 | **ok=0** |
| transmit f=2 | 8..12 min=1 max=100 | **10** |
| ETH/USD 8dec-scale | 1999e8..2003e8 | **200100000000** |

Distinct from Ethena sUSDe vest (`clone-lin-ethena-susde`).

## What is not claimed

- `ecrecover` / `keccak256` / `assembly` / `configDigest` / `emit NewTransmission` execution
- LIN replacing Chainlink, OCR, or the EVM
- TVL or dollar savings
- zk soundness
- mainnet int192 answers / live aggregator SLOADs
- Data Streams / OCR2 aggregator variants not in this pin

Machine-written evidence for a given run is in `chainlink_ocr_median_evidence.json`
(produced by the harness; do not hand-edit).
