/* Pointer-free C kernel: Morpho Blue withdraw leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int wd_amt_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int wd_created(int last) {
  if (wd_amt_ok(last) == 0) { return 0; }
  if (last == 0) { return 0; }
  return 1;
}

int wd_exactly(int assets, int shares) {
  if (wd_amt_ok(assets) == 0) { return 0; }
  if (wd_amt_ok(shares) == 0) { return 0; }
  if (assets == 0) {
    if (shares == 0) { return 0; }
    return 1;
  }
  if (shares == 0) { return 1; }
  return 0;
}

int wd_recv(int recv) {
  if (wd_amt_ok(recv) == 0) { return 0; }
  if (recv == 0) { return 0; }
  return 1;
}

int wd_auth(int sender, int onb) {
  if (wd_amt_ok(sender) == 0) { return 0; }
  if (wd_amt_ok(onb) == 0) { return 0; }
  if (sender == 0) { return 0; }
  if (onb == 0) { return 0; }
  if (sender == onb) { return 1; }
  return 0;
}

int wd_shares_up(int assets, int tsa, int tss) {
  int sh;
  if (wd_amt_ok(assets) == 0) { return 0; }
  if (wd_amt_ok(tsa) == 0) { return 0; }
  if (wd_amt_ok(tss) == 0) { return 0; }
  if (tsa == 0) { return 0; }
  sh = (assets * tss + tsa - 1) / tsa;
  if (wd_amt_ok(sh) == 0) { return 0; }
  return sh;
}

int wd_assets_down(int shares, int tsa, int tss) {
  int ast;
  if (wd_amt_ok(shares) == 0) { return 0; }
  if (wd_amt_ok(tsa) == 0) { return 0; }
  if (wd_amt_ok(tss) == 0) { return 0; }
  if (tss == 0) { return 0; }
  ast = (shares * tsa) / tss;
  if (wd_amt_ok(ast) == 0) { return 0; }
  return ast;
}

int wd_liq(int tba, int next_tsa) {
  if (wd_amt_ok(tba) == 0) { return 0; }
  if (wd_amt_ok(next_tsa) == 0) { return 0; }
  if (tba > next_tsa) { return 0; }
  return 1;
}

int wd_ok(int last, int assets, int shares, int recv, int tsa, int tss, int tba, int pos) {
  int sh;
  int ast;
  if (wd_amt_ok(last) == 0) { return 0; }
  if (wd_amt_ok(assets) == 0) { return 0; }
  if (wd_amt_ok(shares) == 0) { return 0; }
  if (wd_amt_ok(recv) == 0) { return 0; }
  if (wd_amt_ok(tsa) == 0) { return 0; }
  if (wd_amt_ok(tss) == 0) { return 0; }
  if (wd_amt_ok(tba) == 0) { return 0; }
  if (wd_amt_ok(pos) == 0) { return 0; }
  if (wd_created(last) == 0) { return 0; }
  if (wd_exactly(assets, shares) == 0) { return 0; }
  if (wd_recv(recv) == 0) { return 0; }
  if (assets > 0) {
    if (tsa == 0) { return 0; }
    sh = (assets * tss + tsa - 1) / tsa;
    if (wd_amt_ok(sh) == 0) { return 0; }
    if (tsa < assets) { return 0; }
    if (tss < sh) { return 0; }
    if (pos < sh) { return 0; }
    if (tba > tsa - assets) { return 0; }
    return 1;
  }
  if (tss == 0) { return 0; }
  ast = (shares * tsa) / tss;
  if (wd_amt_ok(ast) == 0) { return 0; }
  if (tsa < ast) { return 0; }
  if (tss < shares) { return 0; }
  if (pos < shares) { return 0; }
  if (tba > tsa - ast) { return 0; }
  return 1;
}

int wd_out_shares(int last, int assets, int shares, int recv, int tsa, int tss, int tba, int pos) {
  if (wd_ok(last, assets, shares, recv, tsa, tss, tba, pos) == 0) { return 0; }
  if (assets > 0) { return (assets * tss + tsa - 1) / tsa; }
  return shares;
}

int wd_out_assets(int last, int assets, int shares, int recv, int tsa, int tss, int tba, int pos) {
  if (wd_ok(last, assets, shares, recv, tsa, tss, tba, pos) == 0) { return 0; }
  if (assets > 0) { return assets; }
  return (shares * tsa) / tss;
}

int wd_next_tsa(int last, int assets, int shares, int recv, int tsa, int tss, int tba, int pos) {
  int ast;
  if (wd_ok(last, assets, shares, recv, tsa, tss, tba, pos) == 0) { return 0; }
  ast = wd_out_assets(last, assets, shares, recv, tsa, tss, tba, pos);
  return tsa - ast;
}

int wd_next_tss(int last, int assets, int shares, int recv, int tsa, int tss, int tba, int pos) {
  int sh;
  if (wd_ok(last, assets, shares, recv, tsa, tss, tba, pos) == 0) { return 0; }
  sh = wd_out_shares(last, assets, shares, recv, tsa, tss, tba, pos);
  return tss - sh;
}

int wd_next_pos(int last, int assets, int shares, int recv, int tsa, int tss, int tba, int pos) {
  int sh;
  if (wd_ok(last, assets, shares, recv, tsa, tss, tba, pos) == 0) { return 0; }
  sh = wd_out_shares(last, assets, shares, recv, tsa, tss, tba, pos);
  return pos - sh;
}

int wd_recon(void) {
  if (wd_created(0) != 0) { return 0; }
  if (wd_created(1) != 1) { return 0; }
  if (wd_exactly(1000, 0) != 1) { return 0; }
  if (wd_exactly(0, 1000) != 1) { return 0; }
  if (wd_exactly(1000, 1000) != 0) { return 0; }
  if (wd_exactly(0, 0) != 0) { return 0; }
  if (wd_recv(0) != 0) { return 0; }
  if (wd_recv(1) != 1) { return 0; }
  if (wd_auth(1, 1) != 1) { return 0; }
  if (wd_auth(1, 2) != 0) { return 0; }
  if (wd_shares_up(1000, 20000, 20000) != 1000) { return 0; }
  if (wd_shares_up(1000, 20000, 10000) != 500) { return 0; }
  if (wd_shares_up(1, 20000, 3000) != 1) { return 0; }
  if (wd_assets_down(1000, 20000, 20000) != 1000) { return 0; }
  if (wd_assets_down(1000, 20000, 10000) != 2000) { return 0; }
  if (wd_assets_down(1, 20000, 3000) != 6) { return 0; }
  if (wd_liq(19000, 19000) != 1) { return 0; }
  if (wd_liq(19001, 19000) != 0) { return 0; }
  if (wd_ok(0, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) { return 0; }
  if (wd_ok(1, 1000, 1000, 1, 20000, 20000, 0, 1000) != 0) { return 0; }
  if (wd_ok(1, 1000, 0, 0, 20000, 20000, 0, 1000) != 0) { return 0; }
  if (wd_ok(1, 1000, 0, 1, 0, 0, 0, 1000) != 0) { return 0; }
  if (wd_ok(1, 1000, 0, 1, 20000, 20000, 19001, 1000) != 0) { return 0; }
  if (wd_ok(1, 1000, 0, 1, 20000, 20000, 0, 999) != 0) { return 0; }
  if (wd_ok(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 1) { return 0; }
  if (wd_ok(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 1) { return 0; }
  if (wd_next_tsa(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) { return 0; }
  if (wd_next_tss(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) { return 0; }
  if (wd_next_pos(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) { return 0; }
  if (wd_next_tsa(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) { return 0; }
  if (wd_next_tss(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) { return 0; }
  if (wd_next_tsa(1, 1, 0, 1, 20000, 3000, 0, 1) != 19999) { return 0; }
  if (wd_next_tss(1, 1, 0, 1, 20000, 3000, 0, 1) != 2999) { return 0; }
  if (wd_next_pos(1, 1, 0, 1, 20000, 3000, 0, 1) != 0) { return 0; }
  return 1;
}

int wd_gate(void) {
  if (wd_next_tsa(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) { return 0; }
  if (wd_next_tss(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) { return 0; }
  if (wd_next_tsa(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) { return 0; }
  if (wd_next_tsa(1, 1000, 0, 1, 20000, 10000, 0, 1000) != 19000) { return 0; }
  if (wd_next_tss(1, 1000, 0, 1, 20000, 10000, 0, 1000) != 9500) { return 0; }
  if (wd_next_tsa(1, 1, 0, 1, 20000, 3000, 0, 1) != 19999) { return 0; }
  if (wd_next_tss(1, 1, 0, 1, 20000, 3000, 0, 1) != 2999) { return 0; }
  if (wd_ok(0, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) { return 0; }
  if (wd_ok(1, 1000, 1000, 1, 20000, 20000, 0, 1000) != 0) { return 0; }
  if (wd_ok(1, 1000, 0, 1, 20000, 20000, 19001, 1000) != 0) { return 0; }
  return 1;
}
