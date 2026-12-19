# Maker / Sky `Clipper.yank` leftover — LIN proofs

Experimental **uint64-scale** LIN leftover of MakerDAO / Sky `Clipper.yank`
(running leftover of `usr != 0` `not-running-auction`;
auth leftover of `wards == 1` unlike `redo` leftover of **no** `auth`;
stopped leftover of **no** `isStopped` unlike `kick` leftover of `isStopped(1)`
/ `redo` leftover of `isStopped(2)` / `take` leftover of `isStopped(3)`;
kicks leftover of **no** `++kicks` unlike `kick`;
coin leftover of **no** `tip`/`chip` unlike `kick` always-pay and `redo` chost skip;
done leftover of **no** `cannot-reset` unlike `redo`;
needs leftover of **no** `needs-reset` unlike `take`;
flux leftover of `vat.flux` lot to `msg.sender` **not** `usr`;
digs leftover of `dog.digs` entire remaining `tab`;
then delete leftover of `_remove` `sales[id]` so next usr/tab/lot are 0).

Host uint256 rad/wad/ray / mapping / Yul / keccak / ecrecover / unchecked /
address / auth / `msg.sender` / emit / Abacus / OSM / `vat.suck` /
`dog.digs` / `vat.flux` / `_remove` storage / `block.timestamp` are **not executed**.

- **Upstream (hash-pinned, not vendored):** [sky-ecosystem/dss](https://github.com/sky-ecosystem/dss) `fa4f6630afb0624d04a003e920b0d71a00331d98`
  - `src/clip.sol` sha256 `1ea897fc0e8e0964a2e5098716d86fdcd93d11e0b2e4f65998eb1b7650d167de` blob `c43d8fff46a4ad225d1fa031b4b1de618345cba7` (AGPL-3.0-or-later)
- **LIN clone (separate repo):** https://github.com/kbelludoo/clone-lin-maker-clipper-yank HEAD `c1055095b66db4b8a4f37c10de802d9ab9cbf3fc`
- **LIN clone (this tree, proofs only):** `src/lin_maker_clipper_yank.lin`
- **C11 oracle:** `test/oracles/maker_clipper_yank_c11.c`
- **Pointer-free kernel:** `test/oracles/maker_clipper_yank_kernel.c`
- **Harness:** `make maker-clipper-yank-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / Abacus / OSM / `dog.digs` / `vat.flux`.

## Reproduce

```
make maker-clipper-yank-proof
```

Machine-written evidence for a given run is in `maker_clipper_yank_evidence.json`
(produced by the harness; do not hand-edit).
