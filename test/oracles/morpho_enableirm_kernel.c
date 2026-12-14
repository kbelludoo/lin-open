/* Pointer-free C kernel: Morpho Blue enableIrm leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int ei_addr_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int ei_zero_ok(int irm) {
  if (ei_addr_ok(irm) == 0) { return 0; }
  return 1;
}

int ei_already(int cur) {
  if (cur < 0) { return 0; }
  if (cur > 1) { return 0; }
  if (cur == 1) { return 1; }
  return 0;
}

int ei_disable_ok(void) {
  return 0;
}

int ei_ok(int cur, int irm) {
  if (ei_addr_ok(irm) == 0) { return 0; }
  if (cur < 0) { return 0; }
  if (cur > 1) { return 0; }
  if (ei_already(cur) == 1) { return 0; }
  return 1;
}

int ei_next(int cur, int irm) {
  if (ei_ok(cur, irm) == 0) { return 0; }
  return 1;
}

int ei_is_enabled(int cur) {
  if (cur < 0) { return 0; }
  if (cur > 1) { return 0; }
  if (cur == 1) { return 1; }
  return 0;
}

int ei_recon(void) {
  if (ei_already(0) != 0) { return 0; }
  if (ei_already(1) != 1) { return 0; }
  if (ei_zero_ok(0) != 1) { return 0; }
  if (ei_disable_ok() != 0) { return 0; }
  if (ei_ok(0, 1) != 1) { return 0; }
  if (ei_ok(1, 1) != 0) { return 0; }
  if (ei_ok(0, 0) != 1) { return 0; }
  if (ei_next(0, 1) != 1) { return 0; }
  if (ei_next(1, 1) != 0) { return 0; }
  if (ei_next(0, 0) != 1) { return 0; }
  if (ei_is_enabled(0) != 0) { return 0; }
  if (ei_is_enabled(1) != 1) { return 0; }
  return 1;
}

int ei_gate(void) {
  int nxt;
  nxt = ei_next(0, 1);
  if (ei_already(0) != 0) { return 0; }
  if (ei_zero_ok(0) != 1) { return 0; }
  if (ei_disable_ok() != 0) { return 0; }
  if (nxt != 1) { return 0; }
  if (ei_next(1, 1) != 0) { return 0; }
  if (ei_is_enabled(nxt) != 1) { return 0; }
  return 1;
}
