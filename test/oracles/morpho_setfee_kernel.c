/* Pointer-free C kernel: Morpho Blue setFee leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int sf_amt_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int sf_created(int last) {
  if (sf_amt_ok(last) == 0) { return 0; }
  if (last == 0) { return 0; }
  return 1;
}

int sf_already(int cur, int neu) {
  if (sf_amt_ok(cur) == 0) { return 0; }
  if (sf_amt_ok(neu) == 0) { return 0; }
  if (cur == neu) { return 1; }
  return 0;
}

int sf_cap_ok(int neu) {
  if (sf_amt_ok(neu) == 0) { return 0; }
  if (neu > 2500) { return 0; }
  return 1;
}

int sf_ok(int last, int cur, int neu) {
  if (sf_amt_ok(last) == 0) { return 0; }
  if (sf_amt_ok(cur) == 0) { return 0; }
  if (sf_amt_ok(neu) == 0) { return 0; }
  if (sf_created(last) == 0) { return 0; }
  if (sf_already(cur, neu) == 1) { return 0; }
  if (sf_cap_ok(neu) == 0) { return 0; }
  return 1;
}

int sf_next(int last, int cur, int neu) {
  if (sf_ok(last, cur, neu) == 0) { return 0; }
  return neu;
}

int sf_recon(void) {
  if (sf_created(0) != 0) { return 0; }
  if (sf_created(1) != 1) { return 0; }
  if (sf_already(1000, 1000) != 1) { return 0; }
  if (sf_already(0, 1000) != 0) { return 0; }
  if (sf_cap_ok(2500) != 1) { return 0; }
  if (sf_cap_ok(2501) != 0) { return 0; }
  if (sf_ok(0, 0, 1000) != 0) { return 0; }
  if (sf_ok(1, 1000, 1000) != 0) { return 0; }
  if (sf_ok(1, 0, 2501) != 0) { return 0; }
  if (sf_ok(1, 0, 1000) != 1) { return 0; }
  if (sf_ok(1, 0, 2500) != 1) { return 0; }
  if (sf_ok(1, 1000, 0) != 1) { return 0; }
  if (sf_next(1, 0, 1000) != 1000) { return 0; }
  if (sf_next(1, 1000, 500) != 500) { return 0; }
  if (sf_next(1, 0, 2500) != 2500) { return 0; }
  if (sf_next(1, 1000, 0) != 0) { return 0; }
  if (sf_next(0, 0, 1000) != 0) { return 0; }
  if (sf_next(1, 1000, 1000) != 0) { return 0; }
  if (sf_next(1, 0, 2501) != 0) { return 0; }
  return 1;
}

int sf_fee_gate(void) {
  if (sf_next(1, 0, 1000) != 1000) { return 0; }
  if (sf_next(1, 0, 2500) != 2500) { return 0; }
  if (sf_next(0, 0, 1000) != 0) { return 0; }
  if (sf_next(1, 1000, 1000) != 0) { return 0; }
  if (sf_next(1, 0, 2501) != 0) { return 0; }
  if (sf_ok(1, 1000, 0) != 1) { return 0; }
  if (sf_ok(1, 0, 0) != 0) { return 0; }
  return 1;
}
