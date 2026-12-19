/* Pointer-free C kernel: Morpho Blue setAuthorization leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 * cur leftover of the nested auth bit; neu leftover of the requested bit;
 * authorized leftover of the nested auth key (authorizer is always the caller).
 */
int sa_addr_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int sa_bool_ok(int b) {
  if (b < 0) { return 0; }
  if (b > 1) { return 0; }
  return 1;
}

int sa_already(int cur, int neu) {
  if (sa_bool_ok(cur) == 0) { return 0; }
  if (sa_bool_ok(neu) == 0) { return 0; }
  if (cur == neu) { return 1; }
  return 0;
}

int sa_owner_ok(void) {
  return 0;
}

int sa_zero_ok(int authorized) {
  if (sa_addr_ok(authorized) == 0) { return 0; }
  return 1;
}

int sa_self_ok(void) {
  return 1;
}

int sa_sig_ok(void) {
  return 0;
}

int sa_disable_ok(void) {
  return 1;
}

int sa_sender_ok(void) {
  return 1;
}

int sa_ok(int cur, int neu, int authorized) {
  if (sa_addr_ok(authorized) == 0) { return 0; }
  if (sa_bool_ok(cur) == 0) { return 0; }
  if (sa_bool_ok(neu) == 0) { return 0; }
  if (sa_already(cur, neu) == 1) { return 0; }
  return 1;
}

int sa_next(int cur, int neu, int authorized) {
  if (sa_ok(cur, neu, authorized) == 0) { return 0; }
  return neu;
}

int sa_is_auth(int cur) {
  if (sa_bool_ok(cur) == 0) { return 0; }
  if (cur == 1) { return 1; }
  return 0;
}

int sa_recon(void) {
  if (sa_already(0, 1) != 0) { return 0; }
  if (sa_already(1, 1) != 1) { return 0; }
  if (sa_already(0, 0) != 1) { return 0; }
  if (sa_already(1, 0) != 0) { return 0; }
  if (sa_owner_ok() != 0) { return 0; }
  if (sa_zero_ok(0) != 1) { return 0; }
  if (sa_self_ok() != 1) { return 0; }
  if (sa_sig_ok() != 0) { return 0; }
  if (sa_disable_ok() != 1) { return 0; }
  if (sa_sender_ok() != 1) { return 0; }
  if (sa_ok(0, 1, 1) != 1) { return 0; }
  if (sa_ok(1, 1, 1) != 0) { return 0; }
  if (sa_ok(1, 0, 1) != 1) { return 0; }
  if (sa_ok(0, 0, 1) != 0) { return 0; }
  if (sa_ok(0, 1, 0) != 1) { return 0; }
  if (sa_next(0, 1, 1) != 1) { return 0; }
  if (sa_next(1, 0, 1) != 0) { return 0; }
  if (sa_next(1, 1, 1) != 0) { return 0; }
  if (sa_next(0, 0, 1) != 0) { return 0; }
  if (sa_next(0, 1, 0) != 1) { return 0; }
  if (sa_is_auth(1) != 1) { return 0; }
  if (sa_is_auth(0) != 0) { return 0; }
  return 1;
}

int sa_gate(void) {
  int nxt;
  int rev;
  nxt = sa_next(0, 1, 1);
  rev = sa_next(1, 0, 1);
  if (sa_already(1, 1) != 1) { return 0; }
  if (sa_owner_ok() != 0) { return 0; }
  if (sa_zero_ok(0) != 1) { return 0; }
  if (sa_self_ok() != 1) { return 0; }
  if (sa_sig_ok() != 0) { return 0; }
  if (sa_disable_ok() != 1) { return 0; }
  if (sa_sender_ok() != 1) { return 0; }
  if (nxt != 1) { return 0; }
  if (rev != 0) { return 0; }
  if (sa_next(1, 1, 1) != 0) { return 0; }
  if (sa_ok(0, 0, 1) != 0) { return 0; }
  if (sa_is_auth(nxt) != 1) { return 0; }
  if (sa_is_auth(rev) != 0) { return 0; }
  return 1;
}
