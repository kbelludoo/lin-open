/* Pointer-free C kernel: Morpho Blue repay leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int rp_amt_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int rp_created(int last) {
  if (rp_amt_ok(last) == 0) { return 0; }
  if (last == 0) { return 0; }
  return 1;
}

int rp_exactly(int assets, int shares) {
  if (rp_amt_ok(assets) == 0) { return 0; }
  if (rp_amt_ok(shares) == 0) { return 0; }
  if (assets == 0) {
    if (shares == 0) { return 0; }
    return 1;
  }
  if (shares == 0) { return 1; }
  return 0;
}

int rp_onb(int onb) {
  if (rp_amt_ok(onb) == 0) { return 0; }
  if (onb == 0) { return 0; }
  return 1;
}

int rp_shares_down(int assets, int tba, int tbs) {
  int sh;
  if (rp_amt_ok(assets) == 0) { return 0; }
  if (rp_amt_ok(tba) == 0) { return 0; }
  if (rp_amt_ok(tbs) == 0) { return 0; }
  if (tba == 0) { return 0; }
  sh = (assets * tbs) / tba;
  if (rp_amt_ok(sh) == 0) { return 0; }
  return sh;
}

int rp_assets_up(int shares, int tba, int tbs) {
  int ast;
  if (rp_amt_ok(shares) == 0) { return 0; }
  if (rp_amt_ok(tba) == 0) { return 0; }
  if (rp_amt_ok(tbs) == 0) { return 0; }
  if (tbs == 0) { return 0; }
  ast = (shares * tba + tbs - 1) / tbs;
  if (rp_amt_ok(ast) == 0) { return 0; }
  return ast;
}

int rp_zfs(int x, int y) {
  if (rp_amt_ok(x) == 0) { return 0; }
  if (rp_amt_ok(y) == 0) { return 0; }
  if (x > y) { return x - y; }
  return 0;
}

int rp_ok(int last, int assets, int shares, int onb, int tba, int tbs, int pos) {
  int sh;
  int ast;
  if (rp_amt_ok(last) == 0) { return 0; }
  if (rp_amt_ok(assets) == 0) { return 0; }
  if (rp_amt_ok(shares) == 0) { return 0; }
  if (rp_amt_ok(onb) == 0) { return 0; }
  if (rp_amt_ok(tba) == 0) { return 0; }
  if (rp_amt_ok(tbs) == 0) { return 0; }
  if (rp_amt_ok(pos) == 0) { return 0; }
  if (rp_created(last) == 0) { return 0; }
  if (rp_exactly(assets, shares) == 0) { return 0; }
  if (rp_onb(onb) == 0) { return 0; }
  if (assets > 0) {
    if (tba == 0) { return 0; }
    sh = (assets * tbs) / tba;
    if (rp_amt_ok(sh) == 0) { return 0; }
    if (sh > pos) { return 0; }
    if (sh > tbs) { return 0; }
    return 1;
  }
  if (tbs == 0) { return 0; }
  ast = (shares * tba + tbs - 1) / tbs;
  if (rp_amt_ok(ast) == 0) { return 0; }
  if (shares > pos) { return 0; }
  if (shares > tbs) { return 0; }
  return 1;
}

int rp_out_shares(int last, int assets, int shares, int onb, int tba, int tbs, int pos) {
  if (rp_ok(last, assets, shares, onb, tba, tbs, pos) == 0) { return 0; }
  if (assets > 0) { return (assets * tbs) / tba; }
  return shares;
}

int rp_out_assets(int last, int assets, int shares, int onb, int tba, int tbs, int pos) {
  if (rp_ok(last, assets, shares, onb, tba, tbs, pos) == 0) { return 0; }
  if (assets > 0) { return assets; }
  return (shares * tba + tbs - 1) / tbs;
}

int rp_next_tba(int last, int assets, int shares, int onb, int tba, int tbs, int pos) {
  int ast;
  if (rp_ok(last, assets, shares, onb, tba, tbs, pos) == 0) { return 0; }
  ast = rp_out_assets(last, assets, shares, onb, tba, tbs, pos);
  if (tba > ast) { return tba - ast; }
  return 0;
}

int rp_next_tbs(int last, int assets, int shares, int onb, int tba, int tbs, int pos) {
  int sh;
  if (rp_ok(last, assets, shares, onb, tba, tbs, pos) == 0) { return 0; }
  sh = rp_out_shares(last, assets, shares, onb, tba, tbs, pos);
  return tbs - sh;
}

int rp_next_pos(int last, int assets, int shares, int onb, int tba, int tbs, int pos) {
  int sh;
  if (rp_ok(last, assets, shares, onb, tba, tbs, pos) == 0) { return 0; }
  sh = rp_out_shares(last, assets, shares, onb, tba, tbs, pos);
  return pos - sh;
}

int rp_recon(void) {
  if (rp_created(0) != 0) { return 0; }
  if (rp_created(1) != 1) { return 0; }
  if (rp_exactly(1000, 0) != 1) { return 0; }
  if (rp_exactly(0, 1000) != 1) { return 0; }
  if (rp_exactly(1000, 1000) != 0) { return 0; }
  if (rp_exactly(0, 0) != 0) { return 0; }
  if (rp_onb(0) != 0) { return 0; }
  if (rp_onb(1) != 1) { return 0; }
  if (rp_shares_down(1000, 20000, 20000) != 1000) { return 0; }
  if (rp_shares_down(1000, 20000, 10000) != 500) { return 0; }
  if (rp_shares_down(1, 20000, 3000) != 0) { return 0; }
  if (rp_assets_up(1000, 20000, 20000) != 1000) { return 0; }
  if (rp_assets_up(1000, 20000, 10000) != 2000) { return 0; }
  if (rp_assets_up(1, 20000, 3000) != 7) { return 0; }
  if (rp_zfs(20000, 1000) != 19000) { return 0; }
  if (rp_zfs(20000, 20000) != 0) { return 0; }
  if (rp_zfs(20000, 20001) != 0) { return 0; }
  if (rp_zfs(0, 1) != 0) { return 0; }
  if (rp_ok(0, 1000, 0, 1, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 1000, 1000, 1, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 1000, 0, 0, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 1000, 0, 1, 0, 0, 0) != 0) { return 0; }
  if (rp_ok(1, 1000, 0, 1, 20000, 20000, 0) != 0) { return 0; }
  if (rp_ok(1, 20001, 0, 1, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 1000, 0, 1, 20000, 20000, 20000) != 1) { return 0; }
  if (rp_ok(1, 0, 1000, 1, 20000, 20000, 20000) != 1) { return 0; }
  if (rp_next_tba(1, 1000, 0, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tbs(1, 1000, 0, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_pos(1, 1000, 0, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tba(1, 0, 1000, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tbs(1, 0, 1000, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tba(1, 1, 0, 1, 20000, 3000, 3000) != 19999) { return 0; }
  if (rp_next_tbs(1, 1, 0, 1, 20000, 3000, 3000) != 3000) { return 0; }
  if (rp_next_pos(1, 1, 0, 1, 20000, 3000, 3000) != 3000) { return 0; }
  if (rp_next_tba(1, 101, 0, 1, 100, 1, 1) != 0) { return 0; }
  if (rp_next_tbs(1, 101, 0, 1, 100, 1, 1) != 0) { return 0; }
  if (rp_next_pos(1, 101, 0, 1, 100, 1, 1) != 0) { return 0; }
  return 1;
}

int rp_gate(void) {
  if (rp_next_tba(1, 1000, 0, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tbs(1, 1000, 0, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tba(1, 0, 1000, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tba(1, 1000, 0, 1, 20000, 10000, 10000) != 19000) { return 0; }
  if (rp_next_tbs(1, 1000, 0, 1, 20000, 10000, 10000) != 9500) { return 0; }
  if (rp_next_tba(1, 1, 0, 1, 20000, 3000, 3000) != 19999) { return 0; }
  if (rp_next_tbs(1, 1, 0, 1, 20000, 3000, 3000) != 3000) { return 0; }
  if (rp_next_tba(1, 101, 0, 1, 100, 1, 1) != 0) { return 0; }
  if (rp_ok(0, 1000, 0, 1, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 1000, 1000, 1, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 20001, 0, 1, 20000, 20000, 20000) != 0) { return 0; }
  return 1;
}
