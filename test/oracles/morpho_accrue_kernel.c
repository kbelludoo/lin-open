/* Pointer-free C kernel: Morpho Blue accrue-interest leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int ma_amt_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int ma_mul_ok(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (b == 0) { return 1; }
  if (a > (9223372036854775807 / b)) { return 0; }
  return 1;
}

int ma_should(int elapsed) {
  if (ma_amt_ok(elapsed) == 0) { return 0; }
  if (elapsed == 0) { return 0; }
  return 1;
}

int ma_irm_on(int irm) {
  if (ma_amt_ok(irm) == 0) { return 0; }
  if (irm == 0) { return 0; }
  return 1;
}

int ma_muldiv_down(int x, int y, int d) {
  int prod;
  if (x < 0) { return 0; }
  if (y < 0) { return 0; }
  if (d <= 0) { return 0; }
  if (ma_mul_ok(x, y) == 0) { return 0; }
  prod = x * y;
  return prod / d;
}

int ma_wmul(int x, int y) {
  return ma_muldiv_down(x, y, 10000);
}

int ma_taylor(int rate, int n) {
  int first;
  int second;
  int third;
  int s;
  if (ma_amt_ok(rate) == 0) { return 0; }
  if (ma_amt_ok(n) == 0) { return 0; }
  if (ma_mul_ok(rate, n) == 0) { return 0; }
  first = rate * n;
  second = ma_muldiv_down(first, first, 20000);
  third = ma_muldiv_down(second, first, 30000);
  if (first > (9223372036854775807 - second)) { return 0; }
  s = first + second;
  if (s > (9223372036854775807 - third)) { return 0; }
  return s + third;
}

int ma_interest(int tba, int rate, int elapsed) {
  int t;
  if (ma_amt_ok(tba) == 0) { return 0; }
  if (ma_amt_ok(rate) == 0) { return 0; }
  if (ma_amt_ok(elapsed) == 0) { return 0; }
  t = ma_taylor(rate, elapsed);
  return ma_wmul(tba, t);
}

int ma_apply(int elapsed, int irm, int rate, int tba) {
  if (ma_amt_ok(elapsed) == 0) { return 0; }
  if (ma_amt_ok(irm) == 0) { return 0; }
  if (ma_amt_ok(rate) == 0) { return 0; }
  if (ma_amt_ok(tba) == 0) { return 0; }
  if (ma_should(elapsed) == 0) { return 0; }
  if (ma_irm_on(irm) == 0) { return 0; }
  return ma_interest(tba, rate, elapsed);
}

int ma_fee_amt(int interest, int fee) {
  if (ma_amt_ok(interest) == 0) { return 0; }
  if (ma_amt_ok(fee) == 0) { return 0; }
  if (fee > 2500) { return 0; }
  return ma_wmul(interest, fee);
}

int ma_shares_down(int assets, int total_assets, int total_shares) {
  if (ma_amt_ok(assets) == 0) { return 0; }
  if (ma_amt_ok(total_assets) == 0) { return 0; }
  if (ma_amt_ok(total_shares) == 0) { return 0; }
  if (total_assets == 0) { return 0; }
  return ma_muldiv_down(assets, total_shares, total_assets);
}

int ma_fee_shares(int interest, int tsa, int tss, int fee) {
  int fa;
  int tsa_after;
  int denom;
  if (ma_amt_ok(interest) == 0) { return 0; }
  if (ma_amt_ok(tsa) == 0) { return 0; }
  if (ma_amt_ok(tss) == 0) { return 0; }
  if (ma_amt_ok(fee) == 0) { return 0; }
  if (fee == 0) { return 0; }
  if (fee > 2500) { return 0; }
  fa = ma_fee_amt(interest, fee);
  if (tsa > (65535 - interest)) { return 0; }
  tsa_after = tsa + interest;
  if (fa > tsa_after) { return 0; }
  denom = tsa_after - fa;
  if (denom == 0) { return 0; }
  return ma_shares_down(fa, denom, tss);
}

int ma_next_tba(int tba, int interest) {
  if (ma_amt_ok(tba) == 0) { return 0; }
  if (ma_amt_ok(interest) == 0) { return 0; }
  if (tba > (65535 - interest)) { return 0; }
  return tba + interest;
}

int ma_next_tsa(int tsa, int interest) {
  if (ma_amt_ok(tsa) == 0) { return 0; }
  if (ma_amt_ok(interest) == 0) { return 0; }
  if (tsa > (65535 - interest)) { return 0; }
  return tsa + interest;
}

int ma_next_tss(int tss, int shares) {
  if (ma_amt_ok(tss) == 0) { return 0; }
  if (ma_amt_ok(shares) == 0) { return 0; }
  if (tss > (65535 - shares)) { return 0; }
  return tss + shares;
}

int ma_recon(void) {
  if (ma_should(0) != 0) { return 0; }
  if (ma_should(1) != 1) { return 0; }
  if (ma_irm_on(0) != 0) { return 0; }
  if (ma_irm_on(1) != 1) { return 0; }
  if (ma_taylor(100, 1) != 100) { return 0; }
  if (ma_taylor(100, 2) != 202) { return 0; }
  if (ma_taylor(100, 10) != 1051) { return 0; }
  if (ma_apply(1, 1, 100, 10000) != 100) { return 0; }
  if (ma_apply(0, 1, 100, 10000) != 0) { return 0; }
  if (ma_apply(1, 0, 100, 10000) != 0) { return 0; }
  if (ma_fee_amt(100, 1000) != 10) { return 0; }
  if (ma_fee_shares(100, 20000, 20000, 1000) != 9) { return 0; }
  if (ma_next_tba(10000, 100) != 10100) { return 0; }
  if (ma_next_tsa(20000, 100) != 20100) { return 0; }
  if (ma_next_tss(20000, 9) != 20009) { return 0; }
  return 1;
}

int ma_acc_gate(void) {
  if (ma_apply(1, 1, 100, 10000) != 100) { return 0; }
  if (ma_apply(0, 1, 100, 10000) != 0) { return 0; }
  if (ma_apply(1, 0, 100, 10000) != 0) { return 0; }
  if (ma_apply(2, 1, 100, 10000) != 202) { return 0; }
  if (ma_apply(10, 1, 100, 10000) != 1051) { return 0; }
  if (ma_fee_shares(100, 20000, 20000, 0) != 0) { return 0; }
  if (ma_fee_shares(100, 20000, 20000, 2501) != 0) { return 0; }
  return 1;
}
