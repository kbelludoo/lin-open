# Maker / Sky Clipper.upchost leftover — LIN results

Experimental **uint64-scale** leftover of MakerDAO / Sky `Clipper.upchost`
(the permissionless `chost = wmul(dust, chop)` cache write).

**Clone-LIN (LIN copy):** https://github.com/kbelludoo/clone-lin-maker-clipper-upchost

- **Upstream (hash-pinned, not vendored):** [sky-ecosystem/dss](https://github.com/sky-ecosystem/dss) `fa4f6630afb0624d04a003e920b0d71a00331d98`
  - `src/clip.sol` sha256 `1ea897fc0e8e0964a2e5098716d86fdcd93d11e0b2e4f65998eb1b7650d167de` blob `c43d8fff46a4ad225d1fa031b4b1de618345cba7`
  - License AGPL-3.0-or-later. lin-open does **not** vendor the Solidity source.
- **LIN kernel:** [`src/lin_maker_clipper_upchost.lin`](../../src/lin_maker_clipper_upchost.lin)
- **C11 oracle:** [`test/oracles/maker_clipper_upchost_c11.c`](../../test/oracles/maker_clipper_upchost_c11.c)
- **Transpilable kernel:** [`test/oracles/maker_clipper_upchost_kernel.c`](../../test/oracles/maker_clipper_upchost_kernel.c)
- **Harness:** `make maker-clipper-upchost-proof`
- **Class:** EXPERIMENTAL uint64-scale. Not mainnet uint256 rad/wad/ray. Not a production clipper replacement.

Named goldens (`WAD=1000`, `RAY=10000`):

| id | call | value |
|---|---|---|
| anyone | no wards unlike yank | **1** |
| auth_ok | no auth unlike yank/kick/file | **0** |
| stopped_ok(0..3) | NO isStopped unlike kick/redo/take | **1** |
| is_stopped_gate | no breaker | **0** |
| lock_gate | no lock unlike yank | **0** |
| kicks_inc | NO ++kicks unlike kick | **0** |
| coin | no tip/chip unlike kick/redo | **0** |
| running_required | no usr!=0 unlike yank | **0** |
| flux / digs / yank_delete | no vat.flux / dog.digs / delete unlike yank | **0** |
| wmul(50000,1130) | dust*chop/WAD | **56500** |
| rem(1,1) | floor leftover | **1** |
| next_chost(50000,1130) | chost write | **56500** |
| mul(7e9,3e9) | overflow fail-close | **0** |

`dust` / `chop` are arguments (Solidity uses `vat.ilks` + `dog.chop` + `chost` storage).

## Reproduce

```
make maker-clipper-upchost-proof
```

## Not claimed

Uint256 rad/wad/ray / mainnet Clipper.upchost / OSM / Abacus / `vat.ilks` / `dog.chop` host parity.
LIN replacing Maker, Sky, clipper, or the EVM. TVL or dollar savings. zk soundness.
`Clipper.yank` auth cancel. `Clipper.kick` start. `Clipper.redo` reset (uses chost, does not write it).
`Clipper.take` buy math (uses chost as a partial-purchase floor, does not write it). Hidden `sales[]` maps.
