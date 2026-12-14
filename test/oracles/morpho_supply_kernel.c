/* Pointer-free C kernel: Morpho Blue supply leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int su_amt_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int su_created(int last) {
  if (su_amt_ok(last) == 0) { return 0; }
  if (last == 0) { return 0; }
  return 1;
}

int su_exactly(int assets, int shares) {
  if (su_amt_ok(assets) == 0) { return 0; }
  if (su_amt_ok(shares) == 0) { return 0; }
  if (assets == 0) {
    if (shares == 0) { return 0; }
    return 1;
  }
  if (shares == 0) { return 1; }
  return 0;
}

int su_onb(int onb) {
  if (su_amt_ok(onb) == 0) { return 0; }
  if (onb == 0) { return 0; }
  return 1;
}

int su_shares_down(int assets, int tsa, int tss) {
  int sh;
  if (su_amt_ok(assets) == 0) { return 0; }
  if (su_amt_ok(tsa) == 0) { return 0; }
  if (su_amt_ok(tss) == 0) { return 0; }
  if (tsa == 0) { return 0; }
  sh = (assets * tss) / tsa;
  if (su_amt_ok(sh) == 0) { return 0; }
  return sh;
}

int su_assets_up(int shares, int tsa, int tss) {
  int ast;
  if (su_amt_ok(shares) == 0) { return 0; }
  if (su_amt_ok(tsa) == 0) { return 0; }
  if (su_amt_ok(tss) == 0) { return 0; }
  if (tss == 0) { return 0; }
  ast = (shares * tsa + tss - 1) / tss;
  if (su_amt_ok(ast) == 0) { return 0; }
  return ast;
}

int su_ok(int last, int assets, int shares, int onb, int tsa, int tss) {
  int sh;
  int ast;
  if (su_amt_ok(last) == 0) { return 0; }
  if (su_amt_ok(assets) == 0) { return 0; }
  if (su_amt_ok(shares) == 0) { return 0; }
  if (su_amt_ok(onb) == 0) { return 0; }
  if (su_amt_ok(tsa) == 0) { return 0; }
  if (su_amt_ok(tss) == 0) { return 0; }
  if (su_created(last) == 0) { return 0; }
  if (su_exactly(assets, shares) == 0) { return 0; }
  if (su_onb(onb) == 0) { return 0; }
  if (assets > 0) {
    if (tsa == 0) { return 0; }
    sh = (assets * tss) / tsa;
    if (su_amt_ok(sh) == 0) { return 0; }
    if (tsa + assets > 65535) { return 0; }
    if (tss + sh > 65535) { return 0; }
    return 1;
  }
  if (tss == 0) { return 0; }
  ast = (shares * tsa + tss - 1) / tss;
  if (su_amt_ok(ast) == 0) { return 0; }
  if (tsa + ast > 65535) { return 0; }
  if (tss + shares > 65535) { return 0; }
  return 1;
}

int su_out_shares(int last, int assets, int shares, int onb, int tsa, int tss) {
  if (su_ok(last, assets, shares, onb, tsa, tss) == 0) { return 0; }
  if (assets > 0) { return (assets * tss) / tsa; }
  return shares;
}

int su_out_assets(int last, int assets, int shares, int onb, int tsa, int tss) {
  if (su_ok(last, assets, shares, onb, tsa, tss) == 0) { return 0; }
  if (assets > 0) { return assets; }
  return (shares * tsa + tss - 1) / tss;
}

int su_next_tsa(int last, int assets, int shares, int onb, int tsa, int tss) {
  int ast;
  if (su_ok(last, assets, shares, onb, tsa, tss) == 0) { return 0; }
  ast = su_out_assets(last, assets, shares, onb, tsa, tss);
  return tsa + ast;
}

int su_next_tss(int last, int assets, int shares, int onb, int tsa, int tss) {
  int sh;
  if (su_ok(last, assets, shares, onb, tsa, tss) == 0) { return 0; }
  sh = su_out_shares(last, assets, shares, onb, tsa, tss);
  return tss + sh;
}

int su_next_pos(int last, int assets, int shares, int onb, int tsa, int tss, int pos) {
  int sh;
  if (su_amt_ok(pos) == 0) { return 0; }
  if (su_ok(last, assets, shares, onb, tsa, tss) == 0) { return 0; }
  sh = su_out_shares(last, assets, shares, onb, tsa, tss);
  if (pos + sh > 65535) { return 0; }
  return pos + sh;
}

int su_recon(void) {
  if (su_created(0) != 0) { return 0; }
  if (su_created(1) != 1) { return 0; }
  if (su_exactly(1000, 0) != 1) { return 0; }
  if (su_exactly(0, 1000) != 1) { return 0; }
  if (su_exactly(1000, 1000) != 0) { return 0; }
  if (su_exactly(0, 0) != 0) { return 0; }
  if (su_onb(0) != 0) { return 0; }
  if (su_onb(1) != 1) { return 0; }
  if (su_shares_down(1000, 20000, 20000) != 1000) { return 0; }
  if (su_shares_down(1000, 20000, 10000) != 500) { return 0; }
  if (su_shares_down(1, 20000, 3000) != 0) { return 0; }
  if (su_assets_up(1000, 20000, 20000) != 1000) { return 0; }
  if (su_assets_up(1000, 20000, 10000) != 2000) { return 0; }
  if (su_assets_up(1, 20000, 3000) != 7) { return 0; }
  if (su_ok(0, 1000, 0, 1, 20000, 20000) != 0) { return 0; }
  if (su_ok(1, 1000, 1000, 1, 20000, 20000) != 0) { return 0; }
  if (su_ok(1, 1000, 0, 0, 20000, 20000) != 0) { return 0; }
  if (su_ok(1, 1000, 0, 1, 0, 0) != 0) { return 0; }
  if (su_ok(1, 1000, 0, 1, 20000, 20000) != 1) { return 0; }
  if (su_ok(1, 0, 1000, 1, 20000, 20000) != 1) { return 0; }
  if (su_next_tsa(1, 1000, 0, 1, 20000, 20000) != 21000) { return 0; }
  if (su_next_tss(1, 1000, 0, 1, 20000, 20000) != 21000) { return 0; }
  if (su_next_pos(1, 1000, 0, 1, 20000, 20000, 0) != 1000) { return 0; }
  if (su_next_tsa(1, 0, 1000, 1, 20000, 20000) != 21000) { return 0; }
  if (su_next_tss(1, 0, 1000, 1, 20000, 20000) != 21000) { return 0; }
  if (su_next_tsa(1, 1, 0, 1, 20000, 3000) != 20001) { return 0; }
  if (su_next_tss(1, 1, 0, 1, 20000, 3000) != 3000) { return 0; }
  if (su_next_pos(1, 1, 0, 1, 20000, 3000, 0) != 0) { return 0; }
  return 1;
}

int su_sup_gate(void) {
  if (su_next_tsa(1, 1000, 0, 1, 20000, 20000) != 21000) { return 0; }
  if (su_next_tss(1, 1000, 0, 1, 20000, 20000) != 21000) { return 0; }
  if (su_next_tsa(1, 0, 1000, 1, 20000, 20000) != 21000) { return 0; }
  if (su_next_tsa(1, 1000, 0, 1, 20000, 10000) != 21000) { return 0; }
  if (su_next_tss(1, 1000, 0, 1, 20000, 10000) != 10500) { return 0; }
  if (su_next_tsa(1, 1, 0, 1, 20000, 3000) != 20001) { return 0; }
  if (su_next_tss(1, 1, 0, 1, 20000, 3000) != 3000) { return 0; }
  if (su_ok(0, 1000, 0, 1, 20000, 20000) != 0) { return 0; }
  if (su_ok(1, 1000, 1000, 1, 20000, 20000) != 0) { return 0; }
  if (su_ok(1, 1000, 0, 1, 0, 0) != 0) { return 0; }
  return 1;
}
