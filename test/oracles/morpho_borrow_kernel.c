/* Pointer-free C kernel: Morpho Blue borrow leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int br_amt_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int br_created(int last) {
  if (br_amt_ok(last) == 0) { return 0; }
  if (last == 0) { return 0; }
  return 1;
}

int br_exactly(int assets, int shares) {
  if (br_amt_ok(assets) == 0) { return 0; }
  if (br_amt_ok(shares) == 0) { return 0; }
  if (assets == 0) {
    if (shares == 0) { return 0; }
    return 1;
  }
  if (shares == 0) { return 1; }
  return 0;
}

int br_recv(int recv) {
  if (br_amt_ok(recv) == 0) { return 0; }
  if (recv == 0) { return 0; }
  return 1;
}

int br_auth(int sender, int onb) {
  if (br_amt_ok(sender) == 0) { return 0; }
  if (br_amt_ok(onb) == 0) { return 0; }
  if (sender == 0) { return 0; }
  if (onb == 0) { return 0; }
  if (sender == onb) { return 1; }
  return 0;
}

int br_shares_up(int assets, int tba, int tbs) {
  int sh;
  if (br_amt_ok(assets) == 0) { return 0; }
  if (br_amt_ok(tba) == 0) { return 0; }
  if (br_amt_ok(tbs) == 0) { return 0; }
  if (tba == 0) { return 0; }
  sh = (assets * tbs + tba - 1) / tba;
  if (br_amt_ok(sh) == 0) { return 0; }
  return sh;
}

int br_assets_down(int shares, int tba, int tbs) {
  int ast;
  if (br_amt_ok(shares) == 0) { return 0; }
  if (br_amt_ok(tba) == 0) { return 0; }
  if (br_amt_ok(tbs) == 0) { return 0; }
  if (tbs == 0) { return 0; }
  ast = (shares * tba) / tbs;
  if (br_amt_ok(ast) == 0) { return 0; }
  return ast;
}

int br_liq(int next_tba, int tsa) {
  if (br_amt_ok(next_tba) == 0) { return 0; }
  if (br_amt_ok(tsa) == 0) { return 0; }
  if (next_tba > tsa) { return 0; }
  return 1;
}

int br_ok(int last, int assets, int shares, int recv, int tba, int tbs, int tsa, int pos) {
  int sh;
  int ast;
  if (br_amt_ok(last) == 0) { return 0; }
  if (br_amt_ok(assets) == 0) { return 0; }
  if (br_amt_ok(shares) == 0) { return 0; }
  if (br_amt_ok(recv) == 0) { return 0; }
  if (br_amt_ok(tba) == 0) { return 0; }
  if (br_amt_ok(tbs) == 0) { return 0; }
  if (br_amt_ok(tsa) == 0) { return 0; }
  if (br_amt_ok(pos) == 0) { return 0; }
  if (br_created(last) == 0) { return 0; }
  if (br_exactly(assets, shares) == 0) { return 0; }
  if (br_recv(recv) == 0) { return 0; }
  if (assets > 0) {
    if (tba == 0) { return 0; }
    sh = (assets * tbs + tba - 1) / tba;
    if (br_amt_ok(sh) == 0) { return 0; }
    if (br_amt_ok(tba + assets) == 0) { return 0; }
    if (br_amt_ok(tbs + sh) == 0) { return 0; }
    if (br_amt_ok(pos + sh) == 0) { return 0; }
    if (tba + assets > tsa) { return 0; }
    return 1;
  }
  if (tbs == 0) { return 0; }
  ast = (shares * tba) / tbs;
  if (br_amt_ok(ast) == 0) { return 0; }
  if (br_amt_ok(tba + ast) == 0) { return 0; }
  if (br_amt_ok(tbs + shares) == 0) { return 0; }
  if (br_amt_ok(pos + shares) == 0) { return 0; }
  if (tba + ast > tsa) { return 0; }
  return 1;
}

int br_out_shares(int last, int assets, int shares, int recv, int tba, int tbs, int tsa, int pos) {
  if (br_ok(last, assets, shares, recv, tba, tbs, tsa, pos) == 0) { return 0; }
  if (assets > 0) { return (assets * tbs + tba - 1) / tba; }
  return shares;
}

int br_out_assets(int last, int assets, int shares, int recv, int tba, int tbs, int tsa, int pos) {
  if (br_ok(last, assets, shares, recv, tba, tbs, tsa, pos) == 0) { return 0; }
  if (assets > 0) { return assets; }
  return (shares * tba) / tbs;
}

int br_next_tba(int last, int assets, int shares, int recv, int tba, int tbs, int tsa, int pos) {
  int ast;
  if (br_ok(last, assets, shares, recv, tba, tbs, tsa, pos) == 0) { return 0; }
  ast = br_out_assets(last, assets, shares, recv, tba, tbs, tsa, pos);
  return tba + ast;
}

int br_next_tbs(int last, int assets, int shares, int recv, int tba, int tbs, int tsa, int pos) {
  int sh;
  if (br_ok(last, assets, shares, recv, tba, tbs, tsa, pos) == 0) { return 0; }
  sh = br_out_shares(last, assets, shares, recv, tba, tbs, tsa, pos);
  return tbs + sh;
}

int br_next_pos(int last, int assets, int shares, int recv, int tba, int tbs, int tsa, int pos) {
  int sh;
  if (br_ok(last, assets, shares, recv, tba, tbs, tsa, pos) == 0) { return 0; }
  sh = br_out_shares(last, assets, shares, recv, tba, tbs, tsa, pos);
  return pos + sh;
}

int br_recon(void) {
  if (br_created(0) != 0) { return 0; }
  if (br_created(1) != 1) { return 0; }
  if (br_exactly(1000, 0) != 1) { return 0; }
  if (br_exactly(0, 1000) != 1) { return 0; }
  if (br_exactly(1000, 1000) != 0) { return 0; }
  if (br_exactly(0, 0) != 0) { return 0; }
  if (br_recv(0) != 0) { return 0; }
  if (br_recv(1) != 1) { return 0; }
  if (br_auth(1, 1) != 1) { return 0; }
  if (br_auth(1, 2) != 0) { return 0; }
  if (br_shares_up(1000, 20000, 20000) != 1000) { return 0; }
  if (br_shares_up(1000, 20000, 10000) != 500) { return 0; }
  if (br_shares_up(1, 20000, 3000) != 1) { return 0; }
  if (br_assets_down(1000, 20000, 20000) != 1000) { return 0; }
  if (br_assets_down(1000, 20000, 10000) != 2000) { return 0; }
  if (br_assets_down(1, 20000, 3000) != 6) { return 0; }
  if (br_liq(21000, 21000) != 1) { return 0; }
  if (br_liq(21001, 21000) != 0) { return 0; }
  if (br_ok(0, 1000, 0, 1, 20000, 20000, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 1000, 1, 20000, 20000, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 0, 20000, 20000, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 1, 0, 0, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 1, 20000, 20000, 20999, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 1, 20000, 20000, 30000, 65535) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 1) { return 0; }
  if (br_ok(1, 0, 1000, 1, 20000, 20000, 30000, 0) != 1) { return 0; }
  if (br_next_tba(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tbs(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_pos(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 1000) { return 0; }
  if (br_next_tba(1, 0, 1000, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tbs(1, 0, 1000, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tba(1, 1, 0, 1, 20000, 3000, 30000, 0) != 20001) { return 0; }
  if (br_next_tbs(1, 1, 0, 1, 20000, 3000, 30000, 0) != 3001) { return 0; }
  if (br_next_pos(1, 1, 0, 1, 20000, 3000, 30000, 0) != 1) { return 0; }
  return 1;
}

int br_gate(void) {
  if (br_next_tba(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tbs(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tba(1, 0, 1000, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tba(1, 1000, 0, 1, 20000, 10000, 30000, 0) != 21000) { return 0; }
  if (br_next_tbs(1, 1000, 0, 1, 20000, 10000, 30000, 0) != 10500) { return 0; }
  if (br_next_tba(1, 1, 0, 1, 20000, 3000, 30000, 0) != 20001) { return 0; }
  if (br_next_tbs(1, 1, 0, 1, 20000, 3000, 30000, 0) != 3001) { return 0; }
  if (br_ok(0, 1000, 0, 1, 20000, 20000, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 1000, 1, 20000, 20000, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 1, 20000, 20000, 20999, 0) != 0) { return 0; }
  return 1;
}
