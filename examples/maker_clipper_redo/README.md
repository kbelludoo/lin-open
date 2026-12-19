# Maker / Sky `Clipper.redo` leftover — LIN proofs

Experimental **uint64-scale** LIN leftover of MakerDAO / Sky `Clipper.redo`
(running leftover of `usr != 0` `not-running-auction`;
done leftover of `(now - tic > tail) OR (rdiv(price, top) < cusp)` `cannot-reset`;
stopped leftover of `isStopped(2)` unlike `kick` leftover of `isStopped(1)`;
anyone leftover of **no** `auth` unlike `kick`;
kicks leftover of **no** `++kicks` unlike `kick`;
then `tic = now` and `top = rmul(feed, buf)`;
coin leftover of `tip + wmul(tab, chip)` **only if**
`tab >= chost AND mul(lot, feed) >= chost` unlike `kick` which always pays
when `tip || chip`).

Host uint256 rad/wad/ray / mapping / Yul / keccak / ecrecover / unchecked /
address / auth / `msg.sender` / emit / Abacus / OSM / `vat.suck` / `chost`
storage / `block.timestamp` are **not executed**.

- **Upstream (hash-pinned, not vendored):** [sky-ecosystem/dss](https://github.com/sky-ecosystem/dss) `fa4f6630afb0624d04a003e920b0d71a00331d98`
  - `src/clip.sol` sha256 `1ea897fc0e8e0964a2e5098716d86fdcd93d11e0b2e4f65998eb1b7650d167de` blob `c43d8fff46a4ad225d1fa031b4b1de618345cba7` (AGPL-3.0-or-later)
- **LIN clone (separate repo):** https://github.com/kbelludoo/clone-lin-maker-clipper-redo HEAD `b0bf0c2a515094a7ef234fc0e8d4c585a2757eaa`
- **LIN clone (this tree, proofs only):** `src/lin_maker_clipper_redo.lin`
- **C11 oracle:** `test/oracles/maker_clipper_redo_c11.c`
- **Pointer-free kernel:** `test/oracles/maker_clipper_redo_kernel.c`
- **Harness:** `make maker-clipper-redo-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / Abacus / OSM / `vat.suck`.

## Reproduce

```
make maker-clipper-redo-proof
```

Machine-written evidence for a given run is in `maker_clipper_redo_evidence.json`
(produced by the harness; do not hand-edit).
