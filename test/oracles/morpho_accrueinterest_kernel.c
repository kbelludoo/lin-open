/* Pointer-free C kernel: Morpho Blue public poke leftover
 * (experimental 64-bit scale). Eligible for lin_from_c. No pointers, no
 * wide ints, no asm. lu leftover of the created stamp as an argument
 * (Solidity uses a hashed market id then host storage). now leftover of the
 * wall clock as an unused wrapper argument (the wrapper does not itself
 * write the stamp).
 */
int ai_ts_ok(int t) {
  if (t <= 0) { return 0; }
  if (t > 65535) { return 0; }
  return 1;
}

int ai_created(int lu) {
  if (ai_ts_ok(lu) == 0) { return 0; }
  return 1;
}

int ai_anyone_ok(void) {
  return 1;
}

int ai_owner_ok(void) {
  return 0;
}

int ai_already(void) {
  return 0;
}

int ai_calls_accrue(void) {
  return 1;
}

int ai_skip_accrue(void) {
  return 0;
}

int ai_wrapper_writes(void) {
  return 0;
}

int ai_uses_taylor(void) {
  return 0;
}

int ai_uses_fee(void) {
  return 0;
}

int ai_uses_irm(void) {
  return 0;
}

int ai_uses_keccak(void) {
  return 0;
}

int ai_ok(int lu) {
  if (ai_created(lu) == 0) { return 0; }
  return 1;
}

int ai_next(int lu, int now) {
  if (ai_created(lu) == 0) { return 0; }
  if (now < 0) { return 0; }
  if (now > 65535) { return 0; }
  return lu;
}

int ai_is_created(int lu) {
  if (ai_created(lu) == 0) { return 0; }
  return 1;
}

int ai_recon(void) {
  if (ai_created(0) != 0) { return 0; }
  if (ai_created(1) != 1) { return 0; }
  if (ai_created(1000) != 1) { return 0; }
  if (ai_anyone_ok() != 1) { return 0; }
  if (ai_owner_ok() != 0) { return 0; }
  if (ai_already() != 0) { return 0; }
  if (ai_skip_accrue() != 0) { return 0; }
  if (ai_calls_accrue() != 1) { return 0; }
  if (ai_uses_taylor() != 0) { return 0; }
  if (ai_uses_fee() != 0) { return 0; }
  if (ai_uses_irm() != 0) { return 0; }
  if (ai_uses_keccak() != 0) { return 0; }
  if (ai_wrapper_writes() != 0) { return 0; }
  if (ai_ok(1) != 1) { return 0; }
  if (ai_ok(0) != 0) { return 0; }
  if (ai_ok(1000) != 1) { return 0; }
  if (ai_next(0, 2000) != 0) { return 0; }
  if (ai_next(1000, 2000) != 1000) { return 0; }
  if (ai_next(1000, 1000) != 1000) { return 0; }
  if (ai_is_created(1000) != 1) { return 0; }
  return 1;
}

int ai_gate(void) {
  int first;
  int again;
  int nxt;
  first = ai_ok(1000);
  again = ai_ok(1000);
  nxt = ai_next(1000, 2000);
  if (ai_created(0) != 0) { return 0; }
  if (ai_created(1) != 1) { return 0; }
  if (first != 1) { return 0; }
  if (again != 1) { return 0; }
  if (ai_already() != 0) { return 0; }
  if (ai_calls_accrue() != 1) { return 0; }
  if (ai_skip_accrue() != 0) { return 0; }
  if (ai_wrapper_writes() != 0) { return 0; }
  if (ai_uses_taylor() != 0) { return 0; }
  if (ai_uses_fee() != 0) { return 0; }
  if (nxt != 1000) { return 0; }
  if (ai_next(0, 2000) != 0) { return 0; }
  if (ai_owner_ok() != 0) { return 0; }
  if (ai_anyone_ok() != 1) { return 0; }
  return 1;
}
