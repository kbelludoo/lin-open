/* Pointer-free C kernel: Morpho Blue setOwner leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int so_addr_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int so_ctor_ok(int neu) {
  if (so_addr_ok(neu) == 0) { return 0; }
  if (neu == 0) { return 0; }
  return 1;
}

int so_already(int cur, int neu) {
  if (so_addr_ok(cur) == 0) { return 0; }
  if (so_addr_ok(neu) == 0) { return 0; }
  if (cur == neu) { return 1; }
  return 0;
}

int so_set_zero_ok(int neu) {
  if (so_addr_ok(neu) == 0) { return 0; }
  return 1;
}

int so_ok(int cur, int neu) {
  if (so_addr_ok(cur) == 0) { return 0; }
  if (so_addr_ok(neu) == 0) { return 0; }
  if (so_already(cur, neu) == 1) { return 0; }
  return 1;
}

int so_next(int cur, int neu) {
  if (so_ok(cur, neu) == 0) { return 0; }
  return neu;
}

int so_ctor_next(int neu) {
  if (so_ctor_ok(neu) == 0) { return 0; }
  return neu;
}

int so_is_owner(int cur, int who) {
  if (so_addr_ok(cur) == 0) { return 0; }
  if (so_addr_ok(who) == 0) { return 0; }
  if (cur == who) { return 1; }
  return 0;
}

int so_recon(void) {
  if (so_ctor_ok(0) != 0) { return 0; }
  if (so_ctor_ok(1) != 1) { return 0; }
  if (so_ctor_next(0) != 0) { return 0; }
  if (so_ctor_next(1) != 1) { return 0; }
  if (so_already(1, 1) != 1) { return 0; }
  if (so_already(1, 2) != 0) { return 0; }
  if (so_already(1, 0) != 0) { return 0; }
  if (so_set_zero_ok(0) != 1) { return 0; }
  if (so_ok(1, 2) != 1) { return 0; }
  if (so_ok(1, 1) != 0) { return 0; }
  if (so_ok(1, 0) != 1) { return 0; }
  if (so_next(1, 2) != 2) { return 0; }
  if (so_next(1, 0) != 0) { return 0; }
  if (so_next(1, 1) != 0) { return 0; }
  if (so_is_owner(2, 1) != 0) { return 0; }
  if (so_is_owner(2, 2) != 1) { return 0; }
  return 1;
}

int so_gate(void) {
  int nxt;
  nxt = so_next(1, 2);
  if (so_ctor_ok(0) != 0) { return 0; }
  if (so_set_zero_ok(0) != 1) { return 0; }
  if (so_ok(1, 0) != 1) { return 0; }
  if (nxt != 2) { return 0; }
  if (so_next(1, 1) != 0) { return 0; }
  if (so_is_owner(nxt, 1) != 0) { return 0; }
  return 1;
}
