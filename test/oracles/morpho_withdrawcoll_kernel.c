/* Pointer-free C kernel: Morpho Blue withdrawCollateral leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 * last leftover: 0 = not created; assets leftover of empty assets; recv leftover of empty receiver;
 * auth leftover of sender==onBehalf or grant flag; healthy leftover of remaining coll * lltv / 10000.
 */
int wc_created(int last) {
  if (last < 0) { return 0; }
  if (last == 0) { return 0; }
  return 1;
}

int wc_zero(int assets) {
  if (assets < 0) { return 0; }
  if (assets == 0) { return 1; }
  return 0;
}

int wc_zero_ok(int assets) {
  if (assets <= 0) { return 0; }
  return 1;
}

int wc_recv(int recv) {
  if (recv <= 0) { return 0; }
  return 1;
}

int wc_auth(int sender, int onb, int authorized) {
  if (sender <= 0) { return 0; }
  if (onb < 0) { return 0; }
  if (authorized < 0) { return 0; }
  if (sender == onb) { return 1; }
  if (authorized > 0) { return 1; }
  return 0;
}

int wc_anyone_ok(void) {
  return 0;
}

int wc_accrue(void) {
  return 1;
}

int wc_uses_shares(void) {
  return 0;
}

int wc_healthy(int coll, int borrowed, int lltv) {
  int mb;
  if (coll < 0) { return 0; }
  if (borrowed < 0) { return 0; }
  if (lltv <= 0) { return 0; }
  if (lltv >= 10000) { return 0; }
  if (borrowed == 0) { return 1; }
  if (coll > 2147483647 / lltv) { return 0; }
  mb = coll * lltv / 10000;
  if (mb < borrowed) { return 0; }
  return 1;
}

int wc_ok(int last, int assets, int recv, int auth_ok, int coll, int borrowed, int lltv) {
  int rem;
  if (wc_created(last) == 0) { return 0; }
  if (wc_zero_ok(assets) == 0) { return 0; }
  if (wc_recv(recv) == 0) { return 0; }
  if (auth_ok <= 0) { return 0; }
  if (coll < 0) { return 0; }
  if (assets > coll) { return 0; }
  rem = coll - assets;
  if (wc_healthy(rem, borrowed, lltv) == 0) { return 0; }
  return 1;
}

int wc_next(int coll, int assets, int last, int recv, int auth_ok, int borrowed, int lltv) {
  if (wc_ok(last, assets, recv, auth_ok, coll, borrowed, lltv) == 0) { return 0; }
  return coll - assets;
}

int wc_is_coll(int coll) {
  if (coll <= 0) { return 0; }
  return 1;
}

int wc_recon(void) {
  if (wc_created(0) != 0) { return 0; }
  if (wc_created(1) != 1) { return 0; }
  if (wc_created(1000) != 1) { return 0; }
  if (wc_zero(0) != 1) { return 0; }
  if (wc_zero(1000) != 0) { return 0; }
  if (wc_zero_ok(0) != 0) { return 0; }
  if (wc_zero_ok(1000) != 1) { return 0; }
  if (wc_recv(0) != 0) { return 0; }
  if (wc_recv(1) != 1) { return 0; }
  if (wc_auth(1, 1, 0) != 1) { return 0; }
  if (wc_auth(1, 2, 0) != 0) { return 0; }
  if (wc_auth(1, 2, 1) != 1) { return 0; }
  if (wc_anyone_ok() != 0) { return 0; }
  if (wc_accrue() != 1) { return 0; }
  if (wc_uses_shares() != 0) { return 0; }
  if (wc_healthy(1000, 0, 8600) != 1) { return 0; }
  if (wc_healthy(1000, 860, 8600) != 1) { return 0; }
  if (wc_healthy(1000, 861, 8600) != 0) { return 0; }
  if (wc_ok(1000, 400, 1, 1, 2000, 0, 8600) != 1) { return 0; }
  if (wc_ok(0, 400, 1, 1, 2000, 0, 8600) != 0) { return 0; }
  if (wc_ok(1000, 0, 1, 1, 2000, 0, 8600) != 0) { return 0; }
  if (wc_ok(1000, 400, 0, 1, 2000, 0, 8600) != 0) { return 0; }
  if (wc_ok(1000, 400, 1, 0, 2000, 0, 8600) != 0) { return 0; }
  if (wc_ok(1000, 1000, 1, 1, 2000, 861, 8600) != 0) { return 0; }
  if (wc_ok(1000, 1000, 1, 1, 2000, 860, 8600) != 1) { return 0; }
  if (wc_next(2000, 1000, 1000, 1, 1, 0, 8600) != 1000) { return 0; }
  if (wc_next(2000, 2000, 1000, 1, 1, 0, 8600) != 0) { return 0; }
  if (wc_next(2000, 1000, 0, 1, 1, 0, 8600) != 0) { return 0; }
  if (wc_next(2000, 0, 1000, 1, 1, 0, 8600) != 0) { return 0; }
  if (wc_next(2000, 1000, 1000, 0, 1, 0, 8600) != 0) { return 0; }
  if (wc_next(2000, 1000, 1000, 1, 0, 0, 8600) != 0) { return 0; }
  if (wc_next(2000, 1000, 1000, 1, 1, 861, 8600) != 0) { return 0; }
  if (wc_is_coll(0) != 0) { return 0; }
  if (wc_is_coll(1000) != 1) { return 0; }
  return 1;
}

int wc_gate(void) {
  int nxt;
  int drain;
  nxt = wc_next(2000, 1000, 1000, 1, 1, 0, 8600);
  drain = wc_next(2000, 2000, 1000, 1, 1, 0, 8600);
  if (wc_created(0) != 0) { return 0; }
  if (wc_zero(0) != 1) { return 0; }
  if (wc_recv(0) != 0) { return 0; }
  if (wc_auth(1, 2, 0) != 0) { return 0; }
  if (wc_anyone_ok() != 0) { return 0; }
  if (wc_accrue() != 1) { return 0; }
  if (wc_uses_shares() != 0) { return 0; }
  if (wc_healthy(1000, 861, 8600) != 0) { return 0; }
  if (nxt != 1000) { return 0; }
  if (drain != 0) { return 0; }
  if (wc_ok(1000, 2000, 1, 1, 2000, 0, 8600) != 1) { return 0; }
  if (wc_next(2000, 1000, 0, 1, 1, 0, 8600) != 0) { return 0; }
  if (wc_is_coll(nxt) != 1) { return 0; }
  if (wc_is_coll(drain) != 0) { return 0; }
  return 1;
}
