/* Pointer-free C kernel: Morpho Blue flashLoan leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 * assets leftover of empty assets; cash leftover of Morpho ERC20 balance;
 * repaid leftover of callback returning the same amount; next leftover of cash sandwich restore.
 */
int fl_zero(int assets) {
  if (assets < 0) { return 0; }
  if (assets == 0) { return 1; }
  return 0;
}

int fl_zero_ok(int assets) {
  if (assets <= 0) { return 0; }
  return 1;
}

int fl_market_ok(void) {
  return 1;
}

int fl_onb_ok(void) {
  return 1;
}

int fl_anyone_ok(void) {
  return 1;
}

int fl_accrue(void) {
  return 0;
}

int fl_uses_shares(void) {
  return 0;
}

int fl_always_cb(void) {
  return 1;
}

int fl_token_ok(int token) {
  if (token < 0) { return 0; }
  return 1;
}

int fl_cash_ok(int cash, int assets) {
  if (cash < 0) { return 0; }
  if (assets <= 0) { return 0; }
  if (cash < assets) { return 0; }
  return 1;
}

int fl_repay_ok(int assets, int repaid) {
  if (assets <= 0) { return 0; }
  if (repaid < 0) { return 0; }
  if (repaid != assets) { return 0; }
  return 1;
}

int fl_ok(int cash, int assets, int repaid) {
  if (fl_zero_ok(assets) == 0) { return 0; }
  if (fl_cash_ok(cash, assets) == 0) { return 0; }
  if (fl_repay_ok(assets, repaid) == 0) { return 0; }
  return 1;
}

int fl_next(int cash, int assets, int repaid) {
  if (fl_ok(cash, assets, repaid) == 0) { return 0; }
  return cash;
}

int fl_is_cash(int cash) {
  if (cash <= 0) { return 0; }
  return 1;
}

int fl_recon(void) {
  if (fl_zero(0) != 1) { return 0; }
  if (fl_zero(1000) != 0) { return 0; }
  if (fl_zero_ok(0) != 0) { return 0; }
  if (fl_zero_ok(1000) != 1) { return 0; }
  if (fl_market_ok() != 1) { return 0; }
  if (fl_onb_ok() != 1) { return 0; }
  if (fl_anyone_ok() != 1) { return 0; }
  if (fl_accrue() != 0) { return 0; }
  if (fl_uses_shares() != 0) { return 0; }
  if (fl_always_cb() != 1) { return 0; }
  if (fl_token_ok(0) != 1) { return 0; }
  if (fl_token_ok(1) != 1) { return 0; }
  if (fl_cash_ok(10000, 1000) != 1) { return 0; }
  if (fl_cash_ok(999, 1000) != 0) { return 0; }
  if (fl_cash_ok(1000, 1000) != 1) { return 0; }
  if (fl_repay_ok(1000, 1000) != 1) { return 0; }
  if (fl_repay_ok(1000, 999) != 0) { return 0; }
  if (fl_ok(10000, 1000, 1000) != 1) { return 0; }
  if (fl_ok(10000, 0, 0) != 0) { return 0; }
  if (fl_ok(999, 1000, 1000) != 0) { return 0; }
  if (fl_ok(10000, 1000, 999) != 0) { return 0; }
  if (fl_next(10000, 1000, 1000) != 10000) { return 0; }
  if (fl_next(10000, 0, 0) != 0) { return 0; }
  if (fl_next(999, 1000, 1000) != 0) { return 0; }
  if (fl_next(10000, 1000, 999) != 0) { return 0; }
  if (fl_is_cash(0) != 0) { return 0; }
  if (fl_is_cash(10000) != 1) { return 0; }
  return 1;
}

int fl_gate(void) {
  int nxt;
  int drain;
  nxt = fl_next(10000, 1000, 1000);
  drain = fl_next(1000, 1000, 1000);
  if (fl_zero(0) != 1) { return 0; }
  if (fl_market_ok() != 1) { return 0; }
  if (fl_onb_ok() != 1) { return 0; }
  if (fl_anyone_ok() != 1) { return 0; }
  if (fl_accrue() != 0) { return 0; }
  if (fl_uses_shares() != 0) { return 0; }
  if (fl_always_cb() != 1) { return 0; }
  if (fl_token_ok(0) != 1) { return 0; }
  if (fl_cash_ok(999, 1000) != 0) { return 0; }
  if (fl_repay_ok(1000, 999) != 0) { return 0; }
  if (nxt != 10000) { return 0; }
  if (drain != 1000) { return 0; }
  if (fl_ok(10000, 0, 0) != 0) { return 0; }
  if (fl_next(10000, 1000, 999) != 0) { return 0; }
  if (fl_is_cash(nxt) != 1) { return 0; }
  if (fl_is_cash(drain) != 1) { return 0; }
  return 1;
}
