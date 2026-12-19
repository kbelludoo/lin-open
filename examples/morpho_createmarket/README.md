# Morpho Blue createMarket leftover — LIN clone (results only)

Experimental uint64-scale LIN leftover of Morpho Blue `createMarket`
(irm leftover of `isIrmEnabled[irm]` `IRM_NOT_ENABLED`;
lltv leftover of `isLltvEnabled[lltv]` `LLTV_NOT_ENABLED`;
already leftover of `lastUpdate!=0` `MARKET_ALREADY_CREATED`;
now leftover of timestamp `>0`;
zero leftover of address(0) IRM allowed then skip `IIrm.borrowRate`;
anyone leftover of no `onlyOwner` unlike `enableIrm`/`enableLltv`;
then `lastUpdate` write 0→now).

- **Clone-LIN:** https://github.com/kbelludoo/clone-lin-morpho-createmarket (HEAD `e8ae24a9b135c3420b174404c4aaf423b1899ac4`)
- **Upstream (hash-pinned, not vendored):** [morpho-org/morpho-blue](https://github.com/morpho-org/morpho-blue) `a4e7e59d1260200a3e40ada6de1a4414d151ac25`
- **Proofs:** `make morpho-createmarket-proof`
- **Class:** EXPERIMENTAL. Not TVL. Not zk. Not uint256 / keccak `MarketParams.id` / mapping / `IIrm.borrowRate`.

Distinct from `enableIrm` leftover of `ALREADY_SET` one-way latch on address IRM
(`clone-lin-morpho-enableirm`), `enableLltv` leftover of exclusive `MAX_LLTV`
leftover of WAD (`clone-lin-morpho-enablelltv`), `setFee` leftover of
`MARKET_NOT_CREATED` invert plus `MAX_FEE` (`clone-lin-morpho-setfee`),
`setOwner` leftover of constructor ZERO vs ALREADY_SET
(`clone-lin-morpho-setowner`), `setFeeRecipient` leftover of `ALREADY_SET`
(`clone-lin-morpho-feerecipient`), repay leftover, borrow leftover, supply
leftover, withdraw leftover, `_accrueInterest` leftover, liquidate leftover
LIF/isHealthy/seize, and liquidate leftover bad-debt.
