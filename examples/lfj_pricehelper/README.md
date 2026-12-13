# LFJ PriceHelper leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `PriceHelper` as a specified uint64-scale leftover of
`convertDecimalPriceTo128x128` / `convert128x128PriceToDecimal` (Q16
`SCALE=65536`, `PRECISION=10000`) and `getIdFromPrice` as the largest id with
`getPrice(id) <= price` (floor-log leftover, not exact-match).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-pricehelper
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/PriceHelper.sol` (MIT), hash-pinned, not vendored. Host `uint256`/`uint24`/`uint16`/`int256`/`unchecked`/`pow`/`log2`/`shiftDivRoundDown`/`mulShiftRoundDown`/`REAL_ID_SHIFT=2^23` are fail-closed.
- **LIN clone:** `src/lin_lfj_pricehelper.lin`
- **C11 oracle:** `test/oracles/lfj_pricehelper_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_pricehelper_kernel.c`
- **Harness:** `make lfj-pricehelper-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book price conversion:
`floor(price*SCALE/PRECISION)` decimal→Q16, `floor(q*PRECISION/SCALE)` Q16→decimal,
and floor `getIdFromPrice` (in-bin remainder, not exact equality). Independent C11,
`__int128`, Python bigint and `lin_c0` recompute the same vectors. Ids, prices and
bin steps are function arguments.

## What is not claimed

- Mainnet uint256 / uint24 / uint16 / int256 / unchecked / Q128.128 / `pow` / `log2` / `1e18` / `2^23` parity
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- BinHelper leftover (exact-match `get_id` plus constant-sum L), OracleHelper leftover, PairParameterHelper leftover, FeeHelper leftover, TreeMath leftover, Encoded leftover, SampleMath leftover, or PackedUint128Math leftover (cloned separately)
