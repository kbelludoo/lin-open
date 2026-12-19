# Morpho Blue setAuthorization leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `setAuthorization`
(already leftover of `newIsAuthorized != isAuthorized[msg.sender][authorized]`
`ALREADY_SET`;
owner leftover of no `onlyOwner` unlike `setOwner`/`setFeeRecipient`/`enableIrm`;
zero leftover of authorized may be 0 unlike constructor `ZERO_ADDRESS`;
self leftover of authorized may equal sender;
sig leftover of no deadline/nonce/ecrecover unlike `setAuthorizationWithSig`;
disable leftover of can write 1→0 unlike `enableIrm` one-way latch;
sender leftover of authorizer is always the caller).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-setauth (HEAD `1b2c979c1b1ccbeeb616191c86dfa771a473fd71`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-setauth-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / keccak / mapping / ecrecover / `onlyOwner`.

Distinct from `setOwner` leftover of constructor ZERO vs ALREADY_SET
(`clone-lin-morpho-setowner`), `setFeeRecipient` leftover of ALREADY_SET on
feeRecipient (`clone-lin-morpho-feerecipient`), `enableIrm` leftover of
ALREADY_SET one-way latch (`clone-lin-morpho-enableirm`), `flashLoan` leftover,
`withdrawCollateral` leftover of isAuthorized as a gate, and
`setAuthorizationWithSig` leftover of deadline/nonce/ecrecover.
