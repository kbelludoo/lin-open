# Sky DssLitePsm.file tin/tout/buf — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Sky
`DssLitePsm.file(bytes32,uint256)` fee/buffer governance. The published LIN copy
lives in a separate repository.

- **Upstream (hash-pinned, not vendored):** [sky-ecosystem/dss-lite-psm](https://github.com/sky-ecosystem/dss-lite-psm) `src/DssLitePsm.sol` AGPL-3.0-or-later
  commit `dbf0022225f645f5697e5517d0cf00810471bccf`
  sha256 `502eed38778ac29758959cadbb3d2f36aa3af21144e7374483795581a6279ce8`
  blob `8e18705eed287cfdf7f6b6e0a74b398b792cc243`
- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-maker-litepsm-file
- **LIN kernel (lin-open, for recomputing proofs):** `src/lin_maker_litepsm_file.lin`
- **C11 oracle:** `test/oracles/maker_litepsm_file_c11.c`
- **Pointer-free kernel:** `test/oracles/maker_litepsm_file_kernel.c`
- **Harness:** `python3 test/prove_maker_litepsm_file_external.py` / `make maker-litepsm-file-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint256. Not a production LitePSM replacement.

## What is claimed

Experimental, uint64-scale reproduction of

- `file("tin")` requires `data == HALTED || data <= WAD`
- `file("tout")` same range
- `file("buf")` any non-negative wad (no WAD cap)
- unauthorized (`auth != 1`) and unrecognized `what` fail-close

with `WAD'=1e9`, `HALTED'=-1` (Solidity `type(uint256).max` does not fit i64).
`auth` / `what` (1=tin, 2=tout, 3=buf) / `data` / current tin/tout/buf are arguments.
Wrapping add/mul fail-close to 0. `wards`, `emit File`, `bytes32 what` and
`type(uint256).max` are not executed.

Named goldens (uint64-scale):

| id | inputs | result |
|---|---|---|
| tin 0.1% | auth=1 what=tin data=1e6 | **1000000** |
| tin 0% | data=0 | **0** (ok=1) |
| tin 100% | data=WAD' | **1000000000** |
| tin over | data=WAD'+1 | **ok=0** |
| tin HALTED | data=-1 | **-1** |
| tout HALTED | what=tout data=-1 | **-1** |
| buf | what=buf data=50e9 | **50000000000** |
| buf HALTED | data=-1 | **ok=0** (does not fit i64) |
| no auth | auth=0 | **ok=0** |
| unknown what | what=99 | **ok=0** |

Distinct from LitePSM `_sellGem`/`_buyGem` (`clone-lin-maker-litepsm`) and
`rush`/`gush`/`cut` (`clone-lin-maker-litepsm-fill`).

## What is not claimed

- Solidity **uint256** / mainnet WAD=1e18 / USDC-6 `* 1e12` parity
- LIN replacing Maker, Sky, or the EVM
- TVL or dollar savings
- zk soundness
- Hidden `wards[msg.sender]` / `emit File` / `type(uint256).max` side effects
- sellGem/buyGem tin/tout quotes or fill/trim/chug bookkeeping

Machine-written evidence for a given run is in `maker_litepsm_file_evidence.json`
(produced by the harness; do not hand-edit).
