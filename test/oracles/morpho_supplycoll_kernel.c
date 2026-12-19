/* Pointer-free C kernel: Morpho Blue supplyCollateral leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 * last leftover: 0 = not created; assets leftover of empty assets; onb leftover of empty on-behalf.
 */
int sc_created(int last) {
  if (last < 0) { return 0; }
  if (last == 0) { return 0; }
  return 1;
}

int sc_zero(int assets) {
  if (assets < 0) { return 0; }
  if (assets == 0) { return 1; }
  return 0;
}

int sc_zero_ok(int assets) {
  if (assets <= 0) { return 0; }
  return 1;
}

int sc_onb(int onb) {
  if (onb <= 0) { return 0; }
  return 1;
}

int sc_accrue(void) {
  return 0;
}

int sc_uses_shares(void) {
  return 0;
}

int sc_anyone_ok(void) {
  return 1;
}

int sc_ok(int last, int assets, int onb) {
  if (sc_created(last) == 0) { return 0; }
  if (sc_zero_ok(assets) == 0) { return 0; }
  if (sc_onb(onb) == 0) { return 0; }
  return 1;
}

int sc_next(int coll, int assets, int last, int onb) {
  if (sc_ok(last, assets, onb) == 0) { return 0; }
  if (coll < 0) { return 0; }
  return coll + assets;
}

int sc_is_coll(int coll) {
  if (coll <= 0) { return 0; }
  return 1;
}

int sc_recon(void) {
  if (sc_created(0) != 0) { return 0; }
  if (sc_created(1) != 1) { return 0; }
  if (sc_created(1000) != 1) { return 0; }
  if (sc_zero(0) != 1) { return 0; }
  if (sc_zero(1000) != 0) { return 0; }
  if (sc_zero_ok(0) != 0) { return 0; }
  if (sc_zero_ok(1000) != 1) { return 0; }
  if (sc_onb(0) != 0) { return 0; }
  if (sc_onb(1) != 1) { return 0; }
  if (sc_accrue() != 0) { return 0; }
  if (sc_uses_shares() != 0) { return 0; }
  if (sc_anyone_ok() != 1) { return 0; }
  if (sc_ok(1000, 1000, 1) != 1) { return 0; }
  if (sc_ok(0, 1000, 1) != 0) { return 0; }
  if (sc_ok(1000, 0, 1) != 0) { return 0; }
  if (sc_ok(1000, 1000, 0) != 0) { return 0; }
  if (sc_next(0, 1000, 1000, 1) != 1000) { return 0; }
  if (sc_next(500, 1000, 1000, 1) != 1500) { return 0; }
  if (sc_next(0, 1000, 0, 1) != 0) { return 0; }
  if (sc_next(0, 0, 1000, 1) != 0) { return 0; }
  if (sc_next(0, 1000, 1000, 0) != 0) { return 0; }
  if (sc_is_coll(0) != 0) { return 0; }
  if (sc_is_coll(1000) != 1) { return 0; }
  return 1;
}

int sc_gate(void) {
  int nxt;
  nxt = sc_next(0, 1000, 1000, 1);
  if (sc_created(0) != 0) { return 0; }
  if (sc_zero(0) != 1) { return 0; }
  if (sc_onb(0) != 0) { return 0; }
  if (sc_accrue() != 0) { return 0; }
  if (sc_uses_shares() != 0) { return 0; }
  if (sc_anyone_ok() != 1) { return 0; }
  if (nxt != 1000) { return 0; }
  if (sc_next(0, 1000, 0, 1) != 0) { return 0; }
  if (sc_next(500, 1000, 1000, 1) != 1500) { return 0; }
  if (sc_is_coll(nxt) != 1) { return 0; }
  return 1;
}
