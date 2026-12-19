/* Pointer-free C kernel: Morpho Blue healthy leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 * shares leftover of borrow-share count; tba/tbs leftover of borrow totals
 * without virtual share padding; coll leftover of collateral; price leftover of
 * quoted price as an argument; lltv leftover of market LLTV.
 */
int ih_amt_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int ih_price_ok(int p) {
  if (p <= 0) { return 0; }
  if (p > 65535) { return 0; }
  return 1;
}

int ih_lltv_ok(int lltv) {
  if (lltv < 0) { return 0; }
  if (lltv >= 10000) { return 0; }
  return 1;
}

int ih_mul_ok(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (b == 0) { return 1; }
  if (a > (2147483647 / b)) { return 0; }
  return 1;
}

int ih_zero(int shares) {
  if (shares < 0) { return 0; }
  if (shares == 0) { return 1; }
  return 0;
}

int ih_needs_oracle(int shares) {
  if (shares < 0) { return 0; }
  if (shares == 0) { return 0; }
  return 1;
}

int ih_assets_up(int shares, int tba, int tbs) {
  int prod;
  if (ih_amt_ok(shares) == 0) { return 0; }
  if (ih_amt_ok(tba) == 0) { return 0; }
  if (ih_amt_ok(tbs) == 0) { return 0; }
  if (tbs == 0) { return 0; }
  if (ih_mul_ok(shares, tba) == 0) { return 0; }
  prod = shares * tba;
  if (prod > (2147483647 - (tbs - 1))) { return 0; }
  return (prod + tbs - 1) / tbs;
}

int ih_quoted(int coll, int price) {
  if (ih_amt_ok(coll) == 0) { return 0; }
  if (ih_price_ok(price) == 0) { return 0; }
  if (ih_mul_ok(coll, price) == 0) { return 0; }
  return (coll * price) / 10000;
}

int ih_maxb(int coll, int price, int lltv) {
  int q;
  if (ih_lltv_ok(lltv) == 0) { return 0; }
  q = ih_quoted(coll, price);
  if (ih_mul_ok(q, lltv) == 0) { return 0; }
  return (q * lltv) / 10000;
}

int ih_healthy4(int coll, int price, int lltv, int shares, int tba, int tbs) {
  int borrowed;
  int maxb;
  if (ih_amt_ok(coll) == 0) { return 0; }
  if (ih_price_ok(price) == 0) { return 0; }
  if (ih_lltv_ok(lltv) == 0) { return 0; }
  if (ih_amt_ok(shares) == 0) { return 0; }
  if (tbs <= 0) { return 0; }
  borrowed = ih_assets_up(shares, tba, tbs);
  if (shares > 0) {
    if (borrowed <= 0) { return 0; }
  }
  maxb = ih_maxb(coll, price, lltv);
  if (maxb >= borrowed) { return 1; }
  return 0;
}

int ih_healthy3(int coll, int price, int lltv, int shares, int tba, int tbs) {
  if (shares < 0) { return 0; }
  if (shares == 0) { return 1; }
  return ih_healthy4(coll, price, lltv, shares, tba, tbs);
}

int ih_view(void) {
  return 1;
}

int ih_seize(void) {
  return 0;
}

int ih_invert(void) {
  return 0;
}

int ih_anyone_ok(void) {
  return 1;
}

int ih_owner_ok(void) {
  return 0;
}

int ih_oracle(void) {
  return 0;
}

int ih_recon(void) {
  if (ih_zero(0) != 1) { return 0; }
  if (ih_zero(1) != 0) { return 0; }
  if (ih_needs_oracle(0) != 0) { return 0; }
  if (ih_needs_oracle(1) != 1) { return 0; }
  if (ih_assets_up(1000, 20000, 20000) != 1000) { return 0; }
  if (ih_assets_up(1, 20000, 3000) != 7) { return 0; }
  if (ih_quoted(1000, 10000) != 1000) { return 0; }
  if (ih_maxb(1000, 10000, 8600) != 860) { return 0; }
  if (ih_maxb(8, 10000, 8600) != 6) { return 0; }
  if (ih_healthy4(1000, 10000, 8600, 860, 20000, 20000) != 1) { return 0; }
  if (ih_healthy4(1000, 10000, 8600, 861, 20000, 20000) != 0) { return 0; }
  if (ih_healthy4(8, 10000, 8600, 1, 20000, 3000) != 0) { return 0; }
  if (ih_healthy3(0, 0, 0, 0, 0, 0) != 1) { return 0; }
  if (ih_view() != 1) { return 0; }
  if (ih_seize() != 0) { return 0; }
  if (ih_invert() != 0) { return 0; }
  if (ih_anyone_ok() != 1) { return 0; }
  if (ih_owner_ok() != 0) { return 0; }
  if (ih_oracle() != 0) { return 0; }
  return 1;
}

int ih_gate(void) {
  int h_eq;
  int h_over;
  int h_dust;
  int h_okdust;
  int z3;
  h_eq = ih_healthy4(1000, 10000, 8600, 860, 20000, 20000);
  h_over = ih_healthy4(1000, 10000, 8600, 861, 20000, 20000);
  h_dust = ih_healthy4(8, 10000, 8600, 1, 20000, 3000);
  h_okdust = ih_healthy4(1000, 10000, 8600, 1, 20000, 3000);
  z3 = ih_healthy3(0, 0, 0, 0, 0, 0);
  if (ih_zero(0) != 1) { return 0; }
  if (ih_needs_oracle(0) != 0) { return 0; }
  if (ih_assets_up(1, 20000, 3000) != 7) { return 0; }
  if (ih_maxb(8, 10000, 8600) != 6) { return 0; }
  if (h_eq != 1) { return 0; }
  if (h_over != 0) { return 0; }
  if (h_dust != 0) { return 0; }
  if (h_okdust != 1) { return 0; }
  if (z3 != 1) { return 0; }
  if (ih_healthy3(1000, 10000, 8600, 861, 20000, 20000) != 0) { return 0; }
  if (ih_seize() != 0) { return 0; }
  if (ih_invert() != 0) { return 0; }
  return 1;
}
