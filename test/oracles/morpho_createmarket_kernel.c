/* Pointer-free C kernel: Morpho Blue createMarket leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 * stamp leftover: 0 = not created; now leftover of timestamp > 0.
 */
int cm_flag_ok(int en) {
  if (en < 0) { return 0; }
  if (en > 1) { return 0; }
  if (en == 1) { return 1; }
  return 0;
}

int cm_irm_ok(int en) {
  return cm_flag_ok(en);
}

int cm_lltv_ok(int en) {
  return cm_flag_ok(en);
}

int cm_already(int last) {
  if (last < 0) { return 0; }
  if (last == 0) { return 0; }
  return 1;
}

int cm_now_ok(int now) {
  if (now <= 0) { return 0; }
  return 1;
}

int cm_zero_irm_ok(int irm) {
  if (irm < 0) { return 0; }
  return 1;
}

int cm_irm_init(int irm) {
  if (irm < 0) { return 0; }
  if (irm == 0) { return 0; }
  return 1;
}

int cm_anyone_ok(void) {
  return 1;
}

int cm_ok(int irm_en, int lltv_en, int last, int now) {
  if (cm_irm_ok(irm_en) == 0) { return 0; }
  if (cm_lltv_ok(lltv_en) == 0) { return 0; }
  if (last < 0) { return 0; }
  if (cm_already(last) == 1) { return 0; }
  if (cm_now_ok(now) == 0) { return 0; }
  return 1;
}

int cm_next(int irm_en, int lltv_en, int last, int now) {
  if (cm_ok(irm_en, lltv_en, last, now) == 0) { return 0; }
  return now;
}

int cm_is_created(int last) {
  if (last <= 0) { return 0; }
  return 1;
}

int cm_recon(void) {
  if (cm_irm_ok(0) != 0) { return 0; }
  if (cm_irm_ok(1) != 1) { return 0; }
  if (cm_lltv_ok(0) != 0) { return 0; }
  if (cm_lltv_ok(1) != 1) { return 0; }
  if (cm_already(0) != 0) { return 0; }
  if (cm_already(1) != 1) { return 0; }
  if (cm_already(1000) != 1) { return 0; }
  if (cm_zero_irm_ok(0) != 1) { return 0; }
  if (cm_irm_init(0) != 0) { return 0; }
  if (cm_irm_init(1) != 1) { return 0; }
  if (cm_anyone_ok() != 1) { return 0; }
  if (cm_now_ok(0) != 0) { return 0; }
  if (cm_now_ok(1000) != 1) { return 0; }
  if (cm_ok(1, 1, 0, 1000) != 1) { return 0; }
  if (cm_ok(0, 1, 0, 1000) != 0) { return 0; }
  if (cm_ok(1, 0, 0, 1000) != 0) { return 0; }
  if (cm_ok(1, 1, 1, 1000) != 0) { return 0; }
  if (cm_ok(1, 1, 0, 0) != 0) { return 0; }
  if (cm_next(1, 1, 0, 1000) != 1000) { return 0; }
  if (cm_next(1, 1, 1, 1000) != 0) { return 0; }
  if (cm_next(0, 1, 0, 1000) != 0) { return 0; }
  if (cm_next(1, 0, 0, 1000) != 0) { return 0; }
  if (cm_is_created(0) != 0) { return 0; }
  if (cm_is_created(1000) != 1) { return 0; }
  return 1;
}

int cm_gate(void) {
  int nxt;
  nxt = cm_next(1, 1, 0, 1000);
  if (cm_irm_ok(0) != 0) { return 0; }
  if (cm_lltv_ok(0) != 0) { return 0; }
  if (cm_already(0) != 0) { return 0; }
  if (cm_anyone_ok() != 1) { return 0; }
  if (cm_now_ok(0) != 0) { return 0; }
  if (cm_zero_irm_ok(0) != 1) { return 0; }
  if (cm_irm_init(0) != 0) { return 0; }
  if (nxt != 1000) { return 0; }
  if (cm_next(1, 1, 1, 1000) != 0) { return 0; }
  if (cm_is_created(nxt) != 1) { return 0; }
  return 1;
}
