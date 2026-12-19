/* Pointer-free C kernel: Maker Clipper auction-reset leftover
 * (experimental 64-bit scale). Eligible for lin_from_c. No pointers, no
 * wide ints, no asm. usr leftover of the liquidated vault as an argument
 * (host uses an auction map). now leftover of the wall clock as an argument
 * (host uses a packed start time). price leftover of the current Dutch
 * price as an argument (host calls an external calculator). feed leftover
 * of the collateral quote as an argument (host peeks a feed).
 */
int cr_wad(void) {
  return 1000;
}

int cr_ray(void) {
  return 10000;
}

int cr_mul(int a, int b) {
  int q;
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (a == 0) { return 0; }
  if (b == 0) { return 0; }
  q = 9223372036854775807 / b;
  if (a > q) { return 0; }
  return a * b;
}

int cr_add(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (a > 9223372036854775807 - b) { return 0; }
  return a + b;
}

int cr_sub(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (b > a) { return 0; }
  return a - b;
}

int cr_wmul(int x, int y) {
  int p;
  p = cr_mul(x, y);
  if (p == 0) { return 0; }
  return p / 1000;
}

int cr_rmul(int x, int y) {
  int p;
  p = cr_mul(x, y);
  if (p == 0) { return 0; }
  return p / 10000;
}

int cr_rdiv(int x, int y) {
  int p;
  if (y <= 0) { return 0; }
  p = cr_mul(x, 10000);
  if (p == 0) { return 0; }
  return p / y;
}

int cr_running(int usr) {
  if (usr <= 0) { return 0; }
  if (usr > 65535) { return 0; }
  return 1;
}

int cr_stale(int now, int tic, int tail) {
  int age;
  if (now < 0) { return 0; }
  if (tic < 0) { return 0; }
  if (tail < 0) { return 0; }
  if (now > 65535) { return 0; }
  if (tic > 65535) { return 0; }
  if (tail > 65535) { return 0; }
  if (now < tic) { return 0; }
  age = now - tic;
  if (age > tail) { return 1; }
  return 0;
}

int cr_cheap(int price, int top, int cusp) {
  int r;
  if (price < 0) { return 0; }
  if (top <= 0) { return 0; }
  if (cusp < 0) { return 0; }
  r = cr_rdiv(price, top);
  if (r < cusp) { return 1; }
  return 0;
}

int cr_done(int now, int tic, int tail, int price, int top, int cusp) {
  if (cr_stale(now, tic, tail) == 1) { return 1; }
  if (cr_cheap(price, top, cusp) == 1) { return 1; }
  return 0;
}

int cr_stopped_ok(int stopped) {
  if (stopped < 0) { return 0; }
  if (stopped > 65535) { return 0; }
  if (stopped < 2) { return 1; }
  return 0;
}

int cr_anyone_ok(void) {
  return 1;
}

int cr_auth_ok(void) {
  return 0;
}

int cr_kicks_inc(void) {
  return 0;
}

int cr_dust_ok(int tab, int lot, int feed, int host) {
  int p;
  if (tab < 0) { return 0; }
  if (lot < 0) { return 0; }
  if (feed < 0) { return 0; }
  if (host < 0) { return 0; }
  if (tab < host) { return 0; }
  p = cr_mul(lot, feed);
  if (p < host) { return 0; }
  return 1;
}

int cr_coin(int tab, int tip, int chip, int lot, int feed, int host) {
  int fee;
  if (tip < 0) { return 0; }
  if (chip < 0) { return 0; }
  if (tip == 0) {
    if (chip == 0) { return 0; }
  }
  if (cr_dust_ok(tab, lot, feed, host) == 0) { return 0; }
  fee = cr_wmul(tab, chip);
  return cr_add(tip, fee);
}

int cr_reset_top(int feed, int buf) {
  int t;
  if (feed <= 0) { return 0; }
  if (buf <= 0) { return 0; }
  t = cr_rmul(feed, buf);
  if (t <= 0) { return 0; }
  return t;
}

int cr_ok(int usr, int stopped, int now, int tic, int tail, int price, int top, int cusp, int feed, int buf) {
  if (cr_running(usr) == 0) { return 0; }
  if (cr_stopped_ok(stopped) == 0) { return 0; }
  if (cr_done(now, tic, tail, price, top, cusp) == 0) { return 0; }
  if (cr_reset_top(feed, buf) == 0) { return 0; }
  return 1;
}

int cr_next_tic(int usr, int stopped, int now, int tic, int tail, int price, int top, int cusp, int feed, int buf) {
  if (cr_ok(usr, stopped, now, tic, tail, price, top, cusp, feed, buf) == 0) { return 0; }
  return now;
}

int cr_next_top(int usr, int stopped, int now, int tic, int tail, int price, int top, int cusp, int feed, int buf) {
  if (cr_ok(usr, stopped, now, tic, tail, price, top, cusp, feed, buf) == 0) { return 0; }
  return cr_reset_top(feed, buf);
}

int cr_same_id(int id) {
  if (id <= 0) { return 0; }
  if (id > 65535) { return 0; }
  return id;
}

int cr_recon(void) {
  if (cr_running(0) != 0) { return 0; }
  if (cr_running(1) != 1) { return 0; }
  if (cr_stale(101, 0, 100) != 1) { return 0; }
  if (cr_stale(100, 0, 100) != 0) { return 0; }
  if (cr_cheap(3999, 10000, 4000) != 1) { return 0; }
  if (cr_cheap(4000, 10000, 4000) != 0) { return 0; }
  if (cr_done(101, 0, 100, 4001, 10000, 4000) != 1) { return 0; }
  if (cr_done(50, 0, 100, 4000, 10000, 4000) != 0) { return 0; }
  if (cr_stopped_ok(1) != 1) { return 0; }
  if (cr_stopped_ok(2) != 0) { return 0; }
  if (cr_anyone_ok() != 1) { return 0; }
  if (cr_auth_ok() != 0) { return 0; }
  if (cr_kicks_inc() != 0) { return 0; }
  if (cr_reset_top(20000, 11000) != 22000) { return 0; }
  if (cr_coin(50000, 100, 10, 10, 20000, 10000) != 600) { return 0; }
  if (cr_coin(9999, 100, 10, 10, 20000, 10000) != 0) { return 0; }
  if (cr_ok(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 1) { return 0; }
  if (cr_next_tic(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 101) { return 0; }
  if (cr_next_top(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 22000) { return 0; }
  if (cr_same_id(8) != 8) { return 0; }
  return 1;
}

int cr_gate(void) {
  int first;
  int again;
  int nxt;
  int top;
  first = cr_ok(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000);
  again = cr_ok(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000);
  nxt = cr_next_tic(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000);
  top = cr_next_top(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000);
  if (cr_running(0) != 0) { return 0; }
  if (cr_running(1) != 1) { return 0; }
  if (first != 1) { return 0; }
  if (again != 1) { return 0; }
  if (cr_kicks_inc() != 0) { return 0; }
  if (cr_auth_ok() != 0) { return 0; }
  if (cr_anyone_ok() != 1) { return 0; }
  if (cr_stopped_ok(1) != 1) { return 0; }
  if (cr_stopped_ok(2) != 0) { return 0; }
  if (nxt != 101) { return 0; }
  if (top != 22000) { return 0; }
  if (cr_same_id(8) != 8) { return 0; }
  if (cr_coin(9999, 100, 10, 10, 20000, 10000) != 0) { return 0; }
  return 1;
}
