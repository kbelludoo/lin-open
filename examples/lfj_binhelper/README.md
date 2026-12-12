# LFJ BinHelper getPriceFromId — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `BinHelper` as a specified uint64-scale leftover of
`getPriceFromId` (Q16 geometric bin price, CENTER=8) plus constant-sum
`L = price * x + y * SCALE`.

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-binhelper
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/BinHelper.sol` (MIT), hash-pinned, not vendored. Callee `PriceHelper.getPriceFromId` is fail-closed (Q128.128 `pow`/`log2`).
- **LIN clone:** `src/lin_lfj_binhelper.lin`
- **C11 oracle:** `test/oracles/lfj_binhelper_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_binhelper_kernel.c`
- **Harness:** `make lfj-binhelper-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book bin price and constant-sum
liquidity: `get_base`/`get_price`/`get_id` on Q16 with CENTER=8 and BASIS=10000;
`get_liquidity(x,y,price) = price*x + y*SCALE`. Independent C11, `__int128`,
Python bigint and `lin_c0` recompute the same vectors. Id, binStep, reserves and
price are function arguments.

## What is not claimed

- Mainnet bytes32 / uint256 / uint128 / uint24 / uint16 Q128.128 parity
- `Uint128x128Math.pow`, `.log2`, `REAL_ID_SHIFT = 2^23`, IERC20 transfers
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- TreeMath leftover, Encoded leftover, SampleMath leftover, or PackedUint128Math leftover (cloned separately)
