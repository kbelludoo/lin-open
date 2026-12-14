/* Pointer-free C kernel: Morpho Blue enableLltv leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 * WAD leftover = 10000 (100%). MAX_LLTV leftover is exclusive: lltv < 10000.
 */
int el_cap_ok(int lltv) {
  if (lltv < 0) { return 0; }
  if (lltv >= 10000) { return 0; }
  return 1;
}

int el_zero_ok(int lltv) {
  if (el_cap_ok(lltv) == 0) { return 0; }
  return 1;
}

int el_already(int cur) {
  if (cur < 0) { return 0; }
  if (cur > 1) { return 0; }
  if (cur == 1) { return 1; }
  return 0;
}

int el_disable_ok(void) {
  return 0;
}

int el_ok(int cur, int lltv) {
  if (el_cap_ok(lltv) == 0) { return 0; }
  if (cur < 0) { return 0; }
  if (cur > 1) { return 0; }
  if (el_already(cur) == 1) { return 0; }
  return 1;
}

int el_next(int cur, int lltv) {
  if (el_ok(cur, lltv) == 0) { return 0; }
  return 1;
}

int el_is_enabled(int cur) {
  if (cur < 0) { return 0; }
  if (cur > 1) { return 0; }
  if (cur == 1) { return 1; }
  return 0;
}

int el_recon(void) {
  if (el_already(0) != 0) { return 0; }
  if (el_already(1) != 1) { return 0; }
  if (el_zero_ok(0) != 1) { return 0; }
  if (el_disable_ok() != 0) { return 0; }
  if (el_cap_ok(8600) != 1) { return 0; }
  if (el_cap_ok(9999) != 1) { return 0; }
  if (el_cap_ok(10000) != 0) { return 0; }
  if (el_cap_ok(2501) != 1) { return 0; }
  if (el_ok(0, 8600) != 1) { return 0; }
  if (el_ok(1, 8600) != 0) { return 0; }
  if (el_ok(0, 10000) != 0) { return 0; }
  if (el_ok(0, 0) != 1) { return 0; }
  if (el_next(0, 8600) != 1) { return 0; }
  if (el_next(1, 8600) != 0) { return 0; }
  if (el_next(0, 10000) != 0) { return 0; }
  if (el_next(0, 0) != 1) { return 0; }
  if (el_is_enabled(0) != 0) { return 0; }
  if (el_is_enabled(1) != 1) { return 0; }
  return 1;
}

int el_gate(void) {
  int nxt;
  nxt = el_next(0, 8600);
  if (el_already(0) != 0) { return 0; }
  if (el_zero_ok(0) != 1) { return 0; }
  if (el_disable_ok() != 0) { return 0; }
  if (el_cap_ok(10000) != 0) { return 0; }
  if (el_cap_ok(2501) != 1) { return 0; }
  if (nxt != 1) { return 0; }
  if (el_next(1, 8600) != 0) { return 0; }
  if (el_is_enabled(nxt) != 1) { return 0; }
  return 1;
}
