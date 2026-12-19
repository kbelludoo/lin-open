/* Pointer-free C kernel: Maker Clipper dust*chop cache leftover
 * (experimental 64-bit scale). Eligible for lin_from_c. No pointers, no
 * wide ints, no asm. dust leftover of Vat.ilks dust as an argument
 * (host loads the ilk tuple). chop leftover of Dog.chop as an argument
 * (host calls the liquidation module). next leftover of chost write
 * (host stores the cache).
 */
int uc_wad(void) {
  return 1000;
}

int uc_ray(void) {
  return 10000;
}

int uc_mul(int a, int b) {
  int q;
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (a == 0) { return 0; }
  if (b == 0) { return 0; }
  q = 9223372036854775807 / b;
  if (a > q) { return 0; }
  return a * b;
}

int uc_add(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (a > 9223372036854775807 - b) { return 0; }
  return a + b;
}

int uc_sub(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (b > a) { return 0; }
  return a - b;
}

int uc_wmul(int dust, int chop) {
  int p;
  p = uc_mul(dust, chop);
  if (dust != 0) {
    if (chop != 0) {
      if (p == 0) { return 0; }
    }
  }
  if (p == 0) { return 0; }
  return p / 1000;
}

int uc_rem(int dust, int chop) {
  int p;
  int q;
  p = uc_mul(dust, chop);
  if (dust != 0) {
    if (chop != 0) {
      if (p == 0) { return 0; }
    }
  }
  if (p == 0) { return 0; }
  q = p / 1000;
  return p - q * 1000;
}

int uc_anyone_ok(void) {
  return 1;
}

int uc_auth_ok(void) {
  return 0;
}

int uc_stopped_ok(int stopped) {
  if (stopped < 0) { return 0; }
  if (stopped > 65535) { return 0; }
  return 1;
}

int uc_is_stopped_gate(void) {
  return 0;
}

int uc_lock_gate(void) {
  return 0;
}

int uc_kicks_inc(void) {
  return 0;
}

int uc_coin(void) {
  return 0;
}

int uc_running_required(void) {
  return 0;
}

int uc_flux(void) {
  return 0;
}

int uc_digs(void) {
  return 0;
}

int uc_yank_delete(void) {
  return 0;
}

int uc_ok(int dust, int chop) {
  int p;
  if (dust < 0) { return 0; }
  if (chop < 0) { return 0; }
  if (dust > 65535) { return 0; }
  if (chop > 65535) { return 0; }
  if (dust != 0) {
    if (chop != 0) {
      p = uc_mul(dust, chop);
      if (p == 0) { return 0; }
    }
  }
  return 1;
}

int uc_next_chost(int dust, int chop) {
  if (uc_ok(dust, chop) == 0) { return 0; }
  return uc_wmul(dust, chop);
}

int uc_recon(void) {
  if (uc_anyone_ok() != 1) { return 0; }
  if (uc_auth_ok() != 0) { return 0; }
  if (uc_stopped_ok(0) != 1) { return 0; }
  if (uc_stopped_ok(1) != 1) { return 0; }
  if (uc_stopped_ok(2) != 1) { return 0; }
  if (uc_stopped_ok(3) != 1) { return 0; }
  if (uc_is_stopped_gate() != 0) { return 0; }
  if (uc_lock_gate() != 0) { return 0; }
  if (uc_kicks_inc() != 0) { return 0; }
  if (uc_coin() != 0) { return 0; }
  if (uc_running_required() != 0) { return 0; }
  if (uc_flux() != 0) { return 0; }
  if (uc_digs() != 0) { return 0; }
  if (uc_yank_delete() != 0) { return 0; }
  if (uc_wmul(50000, 1130) != 56500) { return 0; }
  if (uc_rem(50000, 1130) != 0) { return 0; }
  if (uc_wmul(10000, 1000) != 10000) { return 0; }
  if (uc_wmul(0, 1130) != 0) { return 0; }
  if (uc_wmul(10000, 0) != 0) { return 0; }
  if (uc_wmul(1, 1) != 0) { return 0; }
  if (uc_rem(1, 1) != 1) { return 0; }
  if (uc_ok(50000, 1130) != 1) { return 0; }
  if (uc_ok(0, 1130) != 1) { return 0; }
  if (uc_next_chost(50000, 1130) != 56500) { return 0; }
  if (uc_next_chost(0, 1130) != 0) { return 0; }
  return 1;
}

int uc_gate(void) {
  int first;
  int again;
  int nxt;
  first = uc_ok(50000, 1130);
  again = uc_ok(50000, 1130);
  nxt = uc_next_chost(50000, 1130);
  if (uc_anyone_ok() != 1) { return 0; }
  if (uc_auth_ok() != 0) { return 0; }
  if (first != 1) { return 0; }
  if (again != 1) { return 0; }
  if (uc_kicks_inc() != 0) { return 0; }
  if (uc_stopped_ok(3) != 1) { return 0; }
  if (uc_is_stopped_gate() != 0) { return 0; }
  if (uc_lock_gate() != 0) { return 0; }
  if (uc_coin() != 0) { return 0; }
  if (uc_running_required() != 0) { return 0; }
  if (uc_flux() != 0) { return 0; }
  if (uc_digs() != 0) { return 0; }
  if (uc_yank_delete() != 0) { return 0; }
  if (uc_wmul(50000, 1130) != 56500) { return 0; }
  if (nxt != 56500) { return 0; }
  return 1;
}
