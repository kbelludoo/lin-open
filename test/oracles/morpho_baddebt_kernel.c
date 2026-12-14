/* Pointer-free C kernel: Morpho Blue liquidate bad-debt leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int mb_amt_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int mb_mul_ok(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (b == 0) { return 1; }
  if (a > (9223372036854775807 / b)) { return 0; }
  return 1;
}

int mb_min(int a, int b) {
  if (a < b) { return a; }
  return b;
}

int mb_should(int coll) {
  if (mb_amt_ok(coll) == 0) { return 0; }
  if (coll == 0) { return 1; }
  return 0;
}

int mb_muldiv_up(int x, int y, int d) {
  int prod;
  if (x < 0) { return 0; }
  if (y < 0) { return 0; }
  if (d <= 0) { return 0; }
  if (mb_mul_ok(x, y) == 0) { return 0; }
  prod = x * y;
  if (prod > (9223372036854775807 - (d - 1))) { return 0; }
  return (prod + d - 1) / d;
}

int mb_assets_up(int shares, int tba, int tbs) {
  if (mb_amt_ok(shares) == 0) { return 0; }
  if (mb_amt_ok(tba) == 0) { return 0; }
  if (mb_amt_ok(tbs) == 0) { return 0; }
  if (tbs == 0) { return 0; }
  if (shares > tbs) { return 0; }
  return mb_muldiv_up(shares, tba, tbs);
}

int mb_apply(int coll, int shares, int tba, int tbs, int tsa) {
  int assets;
  if (mb_amt_ok(coll) == 0) { return 0; }
  if (mb_amt_ok(shares) == 0) { return 0; }
  if (mb_amt_ok(tba) == 0) { return 0; }
  if (mb_amt_ok(tbs) == 0) { return 0; }
  if (mb_amt_ok(tsa) == 0) { return 0; }
  if (tbs == 0) { return 0; }
  if (shares > tbs) { return 0; }
  if (mb_should(coll) == 0) { return 0; }
  assets = mb_min(tba, mb_assets_up(shares, tba, tbs));
  if (assets < 0) { return 0; }
  if (assets > tba) { return 0; }
  if (assets > tsa) { return 0; }
  return assets;
}

int mb_next_tba(int tba, int assets) {
  if (mb_amt_ok(tba) == 0) { return 0; }
  if (mb_amt_ok(assets) == 0) { return 0; }
  if (assets > tba) { return 0; }
  return tba - assets;
}

int mb_next_tbs(int tbs, int shares) {
  if (mb_amt_ok(tbs) == 0) { return 0; }
  if (mb_amt_ok(shares) == 0) { return 0; }
  if (shares > tbs) { return 0; }
  return tbs - shares;
}

int mb_next_tsa(int tsa, int assets) {
  if (mb_amt_ok(tsa) == 0) { return 0; }
  if (mb_amt_ok(assets) == 0) { return 0; }
  if (assets > tsa) { return 0; }
  return tsa - assets;
}

int mb_recon(void) {
  if (mb_should(0) != 1) { return 0; }
  if (mb_should(1) != 0) { return 0; }
  if (mb_assets_up(1000, 10000, 10000) != 1000) { return 0; }
  if (mb_assets_up(1, 10000, 3000) != 4) { return 0; }
  if (mb_assets_up(1000, 500, 10000) != 50) { return 0; }
  if (mb_min(10000, 4) != 4) { return 0; }
  if (mb_apply(0, 1000, 10000, 10000, 20000) != 1000) { return 0; }
  if (mb_apply(1, 1000, 10000, 10000, 20000) != 0) { return 0; }
  if (mb_apply(0, 1, 10000, 3000, 20000) != 4) { return 0; }
  if (mb_next_tba(10000, 1000) != 9000) { return 0; }
  if (mb_next_tsa(20000, 1000) != 19000) { return 0; }
  if (mb_next_tbs(10000, 1000) != 9000) { return 0; }
  return 1;
}

int mb_bd_gate(void) {
  if (mb_apply(0, 1000, 10000, 10000, 20000) != 1000) { return 0; }
  if (mb_apply(1, 1000, 10000, 10000, 20000) != 0) { return 0; }
  if (mb_apply(0, 1000, 10000, 10000, 500) != 0) { return 0; }
  if (mb_apply(0, 0, 10000, 10000, 20000) != 0) { return 0; }
  if (mb_apply(0, 1000, 1000, 1000, 10000) != 1000) { return 0; }
  if (mb_assets_up(10001, 10000, 10000) != 0) { return 0; }
  return 1;
}
