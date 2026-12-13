# LFJ LiquidityConfigurations leftover — LIN clone (results only)

This directory holds **results and proofs** for the LIN clone of Trader Joe /
LFJ Liquidity Book `LiquidityConfigurations` as a specified uint64-scale leftover of
`encodeParams`/`decodeParams` (16+16+16 pack leftover of
`[0-24:id][24-88:distributionY][88-152:distributionX]`) and `getAmountsAndId`
(`floor(amount * dist / 10000)` leftover of Yul `div(mul(x, dist), 1e18)`).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-lfj-liqconfig
- **Upstream:** [lfj-gg/joe-v2](https://github.com/lfj-gg/joe-v2) `src/libraries/math/LiquidityConfigurations.sol` (MIT), hash-pinned, not vendored. Host `bytes32`/`uint256`/`uint64`/`uint24`/`uint128`/Yul `assembly`/`PackedUint128Math`/`Encoded`/`PRECISION=1e18`/`type(uint152).max` are fail-closed.
- **LIN clone:** `src/lin_lfj_liqconfig.lin`
- **C11 oracle:** `test/oracles/lfj_liqconfig_c11.c`
- **Pointer-free kernel:** `test/oracles/lfj_liqconfig_kernel.c`
- **Harness:** `make lfj-liqconfig-proof`

## What is claimed

Experimental, uint64-scale leftover of Liquidity Book LP deposit routing:
independent X/Y distributions at 10000 bps plus a bin id packed in 16+16+16.
Independent C11, `__int128`, Python bigint and `lin_c0` recompute the same
vectors. Operands are function arguments.

## What is not claimed

- Mainnet bytes32 / uint256 / uint64 / uint24 / uint128 / Yul / PackedUint128Math / Encoded / 1e18 / uint152 parity
- TVL, zk, or replacement of LFJ / Trader Joe / the EVM
- PackedUint128Math leftover, Encoded leftover, BipsLibrary leftover, FeeHelper leftover, or PositionInfo leftover (cloned separately)
