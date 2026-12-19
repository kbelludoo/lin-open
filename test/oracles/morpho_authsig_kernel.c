/* Pointer-free C kernel: Morpho Blue signed-authorization leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 * now/deadline leftover of the expiry gate; nexp/nact leftover of the nonce gate then ++;
 * authorizer/signatory leftover of the recovered-signer gate; authorized/neu leftover of the nested write
 * without a same-value block (nonce increment is a desired side effect).
 */
int sw_addr_ok(int a) {
  if (a < 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int sw_bool_ok(int b) {
  if (b < 0) { return 0; }
  if (b > 1) { return 0; }
  return 1;
}

int sw_ts_ok(int t) {
  if (t < 0) { return 0; }
  return 1;
}

int sw_deadline_ok(int now, int deadline) {
  if (sw_ts_ok(now) == 0) { return 0; }
  if (sw_ts_ok(deadline) == 0) { return 0; }
  if (now > deadline) { return 0; }
  return 1;
}

int sw_nonce_ok(int nexp, int nact) {
  if (nexp < 0) { return 0; }
  if (nact < 0) { return 0; }
  if (nexp == nact) { return 1; }
  return 0;
}

int sw_sig_ok(int authorizer, int signatory) {
  if (sw_addr_ok(authorizer) == 0) { return 0; }
  if (sw_addr_ok(signatory) == 0) { return 0; }
  if (signatory == 0) { return 0; }
  if (authorizer == signatory) { return 1; }
  return 0;
}

int sw_already(int cur, int neu) {
  if (sw_bool_ok(cur) == 0) { return 0; }
  if (sw_bool_ok(neu) == 0) { return 0; }
  return 0;
}

int sw_owner_ok(void) {
  return 0;
}

int sw_anyone_ok(void) {
  return 1;
}

int sw_zero_ok(int authorized) {
  if (sw_addr_ok(authorized) == 0) { return 0; }
  return 1;
}

int sw_self_ok(void) {
  return 1;
}

int sw_disable_ok(void) {
  return 1;
}

int sw_sender_is_authorizer(void) {
  return 0;
}

int sw_ok(int now, int deadline, int nexp, int nact, int authorizer, int signatory, int authorized, int neu) {
  if (sw_deadline_ok(now, deadline) == 0) { return 0; }
  if (sw_nonce_ok(nexp, nact) == 0) { return 0; }
  if (sw_sig_ok(authorizer, signatory) == 0) { return 0; }
  if (sw_addr_ok(authorized) == 0) { return 0; }
  if (sw_bool_ok(neu) == 0) { return 0; }
  return 1;
}

int sw_next_auth(int now, int deadline, int nexp, int nact, int authorizer, int signatory, int authorized, int neu) {
  if (sw_ok(now, deadline, nexp, nact, authorizer, signatory, authorized, neu) == 0) { return 0; }
  return neu;
}

int sw_next_nonce(int now, int deadline, int nexp, int nact, int authorizer, int signatory, int authorized, int neu) {
  if (sw_ok(now, deadline, nexp, nact, authorizer, signatory, authorized, neu) == 0) { return 0; }
  return nact + 1;
}

int sw_is_auth(int cur) {
  if (sw_bool_ok(cur) == 0) { return 0; }
  if (cur == 1) { return 1; }
  return 0;
}

int sw_recon(void) {
  if (sw_deadline_ok(1000, 1000) != 1) { return 0; }
  if (sw_deadline_ok(1001, 1000) != 0) { return 0; }
  if (sw_nonce_ok(0, 0) != 1) { return 0; }
  if (sw_nonce_ok(1, 0) != 0) { return 0; }
  if (sw_sig_ok(1, 1) != 1) { return 0; }
  if (sw_sig_ok(1, 2) != 0) { return 0; }
  if (sw_sig_ok(1, 0) != 0) { return 0; }
  if (sw_already(1, 1) != 0) { return 0; }
  if (sw_already(0, 1) != 0) { return 0; }
  if (sw_owner_ok() != 0) { return 0; }
  if (sw_anyone_ok() != 1) { return 0; }
  if (sw_zero_ok(0) != 1) { return 0; }
  if (sw_self_ok() != 1) { return 0; }
  if (sw_disable_ok() != 1) { return 0; }
  if (sw_sender_is_authorizer() != 0) { return 0; }
  if (sw_ok(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) { return 0; }
  if (sw_ok(2001, 2000, 0, 0, 1, 1, 2, 1) != 0) { return 0; }
  if (sw_ok(1000, 2000, 1, 0, 1, 1, 2, 1) != 0) { return 0; }
  if (sw_ok(1000, 2000, 0, 0, 1, 2, 2, 1) != 0) { return 0; }
  if (sw_ok(1000, 2000, 0, 0, 1, 0, 2, 1) != 0) { return 0; }
  if (sw_next_auth(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) { return 0; }
  if (sw_next_auth(1000, 2000, 0, 0, 1, 1, 2, 0) != 0) { return 0; }
  if (sw_next_nonce(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) { return 0; }
  if (sw_next_nonce(1000, 2000, 5, 5, 1, 1, 2, 1) != 6) { return 0; }
  if (sw_is_auth(1) != 1) { return 0; }
  if (sw_is_auth(0) != 0) { return 0; }
  return 1;
}

int sw_gate(void) {
  int nxt;
  int rev;
  int nn0;
  int nn1;
  nxt = sw_next_auth(1000, 2000, 0, 0, 1, 1, 2, 1);
  rev = sw_next_auth(1000, 2000, 1, 1, 1, 1, 2, 0);
  nn0 = sw_next_nonce(1000, 2000, 0, 0, 1, 1, 2, 1);
  nn1 = sw_next_nonce(1000, 2000, 5, 5, 1, 1, 2, 1);
  if (sw_deadline_ok(1000, 1000) != 1) { return 0; }
  if (sw_deadline_ok(1001, 1000) != 0) { return 0; }
  if (sw_already(1, 1) != 0) { return 0; }
  if (sw_anyone_ok() != 1) { return 0; }
  if (sw_sender_is_authorizer() != 0) { return 0; }
  if (sw_ok(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) { return 0; }
  if (nxt != 1) { return 0; }
  if (rev != 0) { return 0; }
  if (nn0 != 1) { return 0; }
  if (nn1 != 6) { return 0; }
  if (sw_next_nonce(2001, 2000, 0, 0, 1, 1, 2, 1) != 0) { return 0; }
  if (sw_is_auth(nxt) != 1) { return 0; }
  if (sw_is_auth(rev) != 0) { return 0; }
  return 1;
}
