/* Pointer-free C kernel: Morpho Blue setFeeRecipient leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int fr_addr_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int fr_already(int cur, int neu) {
  if (fr_addr_ok(cur) == 0) { return 0; }
  if (fr_addr_ok(neu) == 0) { return 0; }
  if (cur == neu) { return 1; }
  return 0;
}

int fr_zero_ok(int neu) {
  if (fr_addr_ok(neu) == 0) { return 0; }
  return 1;
}

int fr_ok(int cur, int neu) {
  if (fr_addr_ok(cur) == 0) { return 0; }
  if (fr_addr_ok(neu) == 0) { return 0; }
  if (fr_already(cur, neu) == 1) { return 0; }
  return 1;
}

int fr_next(int cur, int neu) {
  if (fr_ok(cur, neu) == 0) { return 0; }
  return neu;
}

int fr_recon(void) {
  if (fr_already(1, 1) != 1) { return 0; }
  if (fr_already(0, 1) != 0) { return 0; }
  if (fr_already(1, 2) != 0) { return 0; }
  if (fr_already(0, 0) != 1) { return 0; }
  if (fr_zero_ok(0) != 1) { return 0; }
  if (fr_zero_ok(1) != 1) { return 0; }
  if (fr_ok(0, 1) != 1) { return 0; }
  if (fr_ok(1, 1) != 0) { return 0; }
  if (fr_ok(1, 2) != 1) { return 0; }
  if (fr_ok(1, 0) != 1) { return 0; }
  if (fr_ok(0, 0) != 0) { return 0; }
  if (fr_next(0, 1) != 1) { return 0; }
  if (fr_next(1, 2) != 2) { return 0; }
  if (fr_next(1, 0) != 0) { return 0; }
  if (fr_next(1, 1) != 0) { return 0; }
  if (fr_next(0, 0) != 0) { return 0; }
  return 1;
}

int fr_gate(void) {
  if (fr_next(0, 1) != 1) { return 0; }
  if (fr_next(1, 2) != 2) { return 0; }
  if (fr_next(1, 1) != 0) { return 0; }
  if (fr_ok(1, 0) != 1) { return 0; }
  if (fr_ok(0, 0) != 0) { return 0; }
  if (fr_zero_ok(0) != 1) { return 0; }
  return 1;
}
