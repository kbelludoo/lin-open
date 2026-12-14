/* Pointer-free C kernel: Morpho Blue liquidate leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int ml_wad_ok(int x) {
  if (x < 0) { return 0; }
  if (x > 10000) { return 0; }
  return 1;
}

int ml_lltv_ok(int lltv) {
  if (lltv < 0) { return 0; }
  if (lltv >= 10000) { return 0; }
  return 1;
}

int ml_price_ok(int p) {
  if (p <= 0) { return 0; }
  if (p > 65535) { return 0; }
  return 1;
}

int ml_amt_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int ml_mul_ok(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (b == 0) { return 1; }
  if (a > (9223372036854775807 / b)) { return 0; }
  return 1;
}

int ml_min(int a, int b) {
  if (a < b) { return a; }
  return b;
}

int ml_wmul(int x, int y) {
  if (ml_amt_ok(x) == 0) { return 0; }
  if (y < 0) { return 0; }
  if (y > 65535) { return 0; }
  if (ml_mul_ok(x, y) == 0) { return 0; }
  return (x * y) / 10000;
}

int ml_wdiv(int x, int y) {
  if (x < 0) { return 0; }
  if (y <= 0) { return 0; }
  if (ml_mul_ok(x, 10000) == 0) { return 0; }
  return (x * 10000) / y;
}

int ml_muldiv(int x, int y, int d) {
  if (x < 0) { return 0; }
  if (y < 0) { return 0; }
  if (d <= 0) { return 0; }
  if (ml_mul_ok(x, y) == 0) { return 0; }
  return (x * y) / d;
}

int ml_inner(int lltv) {
  if (ml_lltv_ok(lltv) == 0) { return 0; }
  return ml_wmul(3000, 10000 - lltv);
}

int ml_denom(int lltv) {
  int inn;
  if (ml_lltv_ok(lltv) == 0) { return 0; }
  inn = ml_inner(lltv);
  if (inn > 10000) { return 0; }
  return 10000 - inn;
}

int ml_raw(int lltv) {
  int den;
  den = ml_denom(lltv);
  if (den <= 0) { return 0; }
  return ml_wdiv(10000, den);
}

int ml_lif(int lltv) {
  int raw;
  if (ml_lltv_ok(lltv) == 0) { return 0; }
  raw = ml_raw(lltv);
  if (raw <= 0) { return 0; }
  return ml_min(11500, raw);
}

int ml_quoted(int coll, int price) {
  if (ml_amt_ok(coll) == 0) { return 0; }
  if (ml_price_ok(price) == 0) { return 0; }
  return ml_muldiv(coll, price, 10000);
}

int ml_maxb(int coll, int price, int lltv) {
  int q;
  if (ml_lltv_ok(lltv) == 0) { return 0; }
  q = ml_quoted(coll, price);
  return ml_wmul(q, lltv);
}

int ml_healthy(int coll, int price, int lltv, int borrowed) {
  int maxb;
  if (borrowed < 0) { return 0; }
  if (borrowed == 0) { return 1; }
  if (ml_amt_ok(borrowed) == 0) { return 0; }
  maxb = ml_maxb(coll, price, lltv);
  if (maxb >= borrowed) { return 1; }
  return 0;
}

int ml_bonus(int repaid, int lif) {
  if (ml_amt_ok(repaid) == 0) { return 0; }
  if (repaid == 0) { return 0; }
  if (lif <= 0) { return 0; }
  return ml_wmul(repaid, lif);
}

int ml_seize(int repaid, int lltv, int price) {
  int lif;
  int bonus;
  if (ml_price_ok(price) == 0) { return 0; }
  lif = ml_lif(lltv);
  if (lif <= 0) { return 0; }
  bonus = ml_bonus(repaid, lif);
  if (bonus <= 0) { return 0; }
  return ml_muldiv(bonus, 10000, price);
}

int ml_apply(int coll, int price, int lltv, int borrowed, int repaid) {
  int seized;
  if (ml_amt_ok(coll) == 0) { return 0; }
  if (ml_price_ok(price) == 0) { return 0; }
  if (ml_lltv_ok(lltv) == 0) { return 0; }
  if (ml_amt_ok(repaid) == 0) { return 0; }
  if (repaid == 0) { return 0; }
  if (ml_healthy(coll, price, lltv, borrowed) == 1) { return 0; }
  seized = ml_seize(repaid, lltv, price);
  if (seized <= 0) { return 0; }
  if (seized > coll) { return 0; }
  return seized;
}

int ml_recon(void) {
  if (ml_lif(0) != 11500) { return 0; }
  if (ml_lif(8600) != 10438) { return 0; }
  if (ml_lif(9150) != 10261) { return 0; }
  if (ml_inner(8600) != 420) { return 0; }
  if (ml_denom(8600) != 9580) { return 0; }
  if (ml_quoted(1000, 10000) != 1000) { return 0; }
  if (ml_maxb(1000, 10000, 8600) != 860) { return 0; }
  if (ml_healthy(1000, 10000, 8600, 860) != 1) { return 0; }
  if (ml_healthy(1000, 10000, 8600, 861) != 0) { return 0; }
  if (ml_seize(1000, 8600, 10000) != 1043) { return 0; }
  if (ml_apply(2000, 10000, 8600, 1721, 1000) != 1043) { return 0; }
  return 1;
}

int ml_liq_gate(void) {
  if (ml_apply(2000, 10000, 8600, 1721, 1000) != 1043) { return 0; }
  if (ml_apply(1000, 10000, 8600, 860, 1000) != 0) { return 0; }
  if (ml_apply(100, 10000, 8600, 861, 1000) != 0) { return 0; }
  if (ml_apply(2000, 10000, 8600, 0, 1000) != 0) { return 0; }
  if (ml_lif(10000) != 0) { return 0; }
  if (ml_lif(9999) != 10000) { return 0; }
  return 1;
}
