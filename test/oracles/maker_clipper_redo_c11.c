/* Independent C11 oracle for Maker Clipper redo leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * usr leftover of the liquidated vault as an argument; now leftover of
 * block.timestamp as an argument; price leftover of AbacusLike.price as an
 * argument; feed leftover of OSM peek as an argument.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t HOST_WAD = 1000000000000000000LL;
static int g_wide = 0;

static int64_t mul_fn(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (a == 0 || b == 0) return 0;
#ifdef __SIZEOF_INT128__
  if (g_wide) {
    __int128 p = (__int128)a * (__int128)b;
    if (p > I64MAX) return 0;
    return (int64_t)p;
  }
#endif
  if (a > I64MAX / b) return 0;
  return a * b;
}

static int64_t add_fn(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
#ifdef __SIZEOF_INT128__
  if (g_wide) {
    __int128 s = (__int128)a + (__int128)b;
    if (s > I64MAX) return 0;
    return (int64_t)s;
  }
#endif
  if (a > I64MAX - b) return 0;
  return a + b;
}

static int64_t sub_fn(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b > a) return 0;
  return a - b;
}

static int64_t wmul_fn(int64_t x, int64_t y) {
  int64_t p = mul_fn(x, y);
  if (p == 0) return 0;
  return p / 1000;
}

static int64_t rmul_fn(int64_t x, int64_t y) {
  int64_t p = mul_fn(x, y);
  if (p == 0) return 0;
  return p / 10000;
}

static int64_t rdiv_fn(int64_t x, int64_t y) {
  int64_t p;
  if (y <= 0) return 0;
  p = mul_fn(x, 10000);
  if (p == 0) return 0;
  return p / y;
}

static int64_t uses_uint256(void) { return 0; }
static int64_t uses_uint128(void) { return 0; }
static int64_t uses_keccak(void) { return 0; }
static int64_t uses_ecrecover(void) { return 0; }
static int64_t uses_mapping(void) { return 0; }
static int64_t uses_yul(void) { return 0; }
static int64_t uses_unchecked(void) { return 0; }
static int64_t uses_address(void) { return 0; }
static int64_t uses_auth(void) { return 0; }
static int64_t uses_emit(void) { return 0; }
static int64_t uses_abacus(void) { return 0; }
static int64_t uses_osm(void) { return 0; }
static int64_t uses_suck(void) { return 0; }
static int64_t wad_fn(void) { return 1000; }
static int64_t ray_fn(void) { return 10000; }

static int64_t running_fn(int64_t usr) {
  if (usr <= 0) return 0;
  if (usr > 65535) return 0;
  return 1;
}

static int64_t stale_fn(int64_t now, int64_t tic, int64_t tail) {
  int64_t age;
  if (now < 0 || tic < 0 || tail < 0) return 0;
  if (now > 65535 || tic > 65535 || tail > 65535) return 0;
  if (now < tic) return 0;
  age = now - tic;
  if (age > tail) return 1;
  return 0;
}

static int64_t cheap_fn(int64_t price, int64_t top, int64_t cusp) {
  int64_t r;
  if (price < 0 || top <= 0 || cusp < 0) return 0;
  r = rdiv_fn(price, top);
  if (r < cusp) return 1;
  return 0;
}

static int64_t done_fn(int64_t now, int64_t tic, int64_t tail, int64_t price, int64_t top, int64_t cusp) {
  if (stale_fn(now, tic, tail) == 1) return 1;
  if (cheap_fn(price, top, cusp) == 1) return 1;
  return 0;
}

static int64_t stopped_ok(int64_t stopped) {
  if (stopped < 0) return 0;
  if (stopped > 65535) return 0;
  if (stopped < 2) return 1;
  return 0;
}

static int64_t anyone_ok(void) { return 1; }
static int64_t auth_ok(void) { return 0; }
static int64_t kicks_inc(void) { return 0; }

static int64_t dust_ok(int64_t tab, int64_t lot, int64_t feed, int64_t host) {
  int64_t p;
  if (tab < 0 || lot < 0 || feed < 0 || host < 0) return 0;
  if (tab < host) return 0;
  p = mul_fn(lot, feed);
  if (p < host) return 0;
  return 1;
}

static int64_t coin_fn(int64_t tab, int64_t tip, int64_t chip, int64_t lot, int64_t feed, int64_t host) {
  int64_t fee;
  if (tip < 0 || chip < 0) return 0;
  if (tip == 0 && chip == 0) return 0;
  if (dust_ok(tab, lot, feed, host) == 0) return 0;
  fee = wmul_fn(tab, chip);
  return add_fn(tip, fee);
}

static int64_t reset_top(int64_t feed, int64_t buf) {
  int64_t t;
  if (feed <= 0 || buf <= 0) return 0;
  t = rmul_fn(feed, buf);
  if (t <= 0) return 0;
  return t;
}

static int64_t ok_fn(int64_t usr, int64_t stopped, int64_t now, int64_t tic, int64_t tail, int64_t price, int64_t top, int64_t cusp, int64_t feed, int64_t buf) {
  if (running_fn(usr) == 0) return 0;
  if (stopped_ok(stopped) == 0) return 0;
  if (done_fn(now, tic, tail, price, top, cusp) == 0) return 0;
  if (reset_top(feed, buf) == 0) return 0;
  return 1;
}

static int64_t next_tic(int64_t usr, int64_t stopped, int64_t now, int64_t tic, int64_t tail, int64_t price, int64_t top, int64_t cusp, int64_t feed, int64_t buf) {
  if (ok_fn(usr, stopped, now, tic, tail, price, top, cusp, feed, buf) == 0) return 0;
  return now;
}

static int64_t next_top(int64_t usr, int64_t stopped, int64_t now, int64_t tic, int64_t tail, int64_t price, int64_t top, int64_t cusp, int64_t feed, int64_t buf) {
  if (ok_fn(usr, stopped, now, tic, tail, price, top, cusp, feed, buf) == 0) return 0;
  return reset_top(feed, buf);
}

static int64_t same_id(int64_t id) {
  if (id <= 0) return 0;
  if (id > 65535) return 0;
  return id;
}

static int64_t recon(void) {
  if (running_fn(0) != 0) return 0;
  if (running_fn(1) != 1) return 0;
  if (stale_fn(101, 0, 100) != 1) return 0;
  if (stale_fn(100, 0, 100) != 0) return 0;
  if (cheap_fn(3999, 10000, 4000) != 1) return 0;
  if (cheap_fn(4000, 10000, 4000) != 0) return 0;
  if (done_fn(101, 0, 100, 4001, 10000, 4000) != 1) return 0;
  if (done_fn(50, 0, 100, 4000, 10000, 4000) != 0) return 0;
  if (stopped_ok(1) != 1) return 0;
  if (stopped_ok(2) != 0) return 0;
  if (anyone_ok() != 1) return 0;
  if (auth_ok() != 0) return 0;
  if (kicks_inc() != 0) return 0;
  if (reset_top(20000, 11000) != 22000) return 0;
  if (coin_fn(50000, 100, 10, 10, 20000, 10000) != 600) return 0;
  if (coin_fn(9999, 100, 10, 10, 20000, 10000) != 0) return 0;
  if (ok_fn(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 1) return 0;
  if (next_tic(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 101) return 0;
  if (next_top(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 22000) return 0;
  if (same_id(8) != 8) return 0;
  return 1;
}

static int64_t gate_fn(void) {
  int64_t first = ok_fn(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000);
  int64_t again = ok_fn(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000);
  int64_t nxt = next_tic(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000);
  int64_t top = next_top(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000);
  if (running_fn(0) != 0) return 0;
  if (running_fn(1) != 1) return 0;
  if (first != 1) return 0;
  if (again != 1) return 0;
  if (kicks_inc() != 0) return 0;
  if (auth_ok() != 0) return 0;
  if (anyone_ok() != 1) return 0;
  if (stopped_ok(1) != 1) return 0;
  if (stopped_ok(2) != 0) return 0;
  if (nxt != 101) return 0;
  if (top != 22000) return 0;
  if (same_id(8) != 8) return 0;
  if (coin_fn(9999, 100, 10, 10, 20000, 10000) != 0) return 0;
  return 1;
}

static int selftest(void) {
  g_wide = 0;
  if (running_fn(0) != 0) return 1;
  if (running_fn(1) != 1) return 1;
  if (running_fn(I64MIN) != 0) return 1;
  if (running_fn(HOST_WAD) != 0) return 1;
  if (stale_fn(101, 0, 100) != 1) return 1;
  if (stale_fn(100, 0, 100) != 0) return 1;
  if (cheap_fn(3999, 10000, 4000) != 1) return 1;
  if (cheap_fn(4000, 10000, 4000) != 0) return 1;
  if (done_fn(50, 0, 100, 3999, 10000, 4000) != 1) return 1;
  if (done_fn(50, 0, 100, 4000, 10000, 4000) != 0) return 1;
  if (stopped_ok(1) != 1) return 1;
  if (stopped_ok(2) != 0) return 1;
  if (anyone_ok() != 1) return 1;
  if (auth_ok() != 0) return 1;
  if (kicks_inc() != 0) return 1;
  if (reset_top(20000, 11000) != 22000) return 1;
  if (coin_fn(50000, 100, 10, 10, 20000, 10000) != 600) return 1;
  if (coin_fn(9999, 100, 10, 10, 20000, 10000) != 0) return 1;
  if (ok_fn(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 1) return 1;
  if (ok_fn(1, 1, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 1) return 1;
  if (ok_fn(1, 2, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 0) return 1;
  if (next_tic(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 101) return 1;
  if (next_top(1, 0, 101, 0, 100, 4001, 10000, 4000, 20000, 11000) != 22000) return 1;
  if (same_id(8) != 8) return 1;
  if (mul_fn(7000000000LL, 3000000000LL) != 0) return 1;
  if (recon() != 1) return 1;
  if (gate_fn() != 1) return 1;
  g_wide = 1;
  if (reset_top(20000, 11000) != 22000) return 1;
  if (coin_fn(50000, 100, 10, 10, 20000, 10000) != 600) return 1;
  if (mul_fn(7000000000LL, 3000000000LL) != 0) return 1;
  if (recon() != 1) return 1;
  if (gate_fn() != 1) return 1;
  (void)I64MAX;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) { return strtoll(s, NULL, 10); }

int main(int argc, char **argv) {
  const char *kind;
  int i;
  int64_t a[16] = {0};
  int n = 0;
  int64_t out = 0;

  if (argc < 2) {
    fprintf(stderr, "usage: %s selftest | KIND ARGS... [--i128]\n", argv[0]);
    return 2;
  }
  if (strcmp(argv[1], "selftest") == 0) return selftest();
  kind = argv[1];
  for (i = 2; i < argc; i++) {
    if (strcmp(argv[i], "--i128") == 0) {
      g_wide = 1;
      continue;
    }
    if (n < 16) a[n++] = parse_i64(argv[i]);
  }
  if (strcmp(kind, "mul") == 0) out = mul_fn(a[0], a[1]);
  else if (strcmp(kind, "add") == 0) out = add_fn(a[0], a[1]);
  else if (strcmp(kind, "sub") == 0) out = sub_fn(a[0], a[1]);
  else if (strcmp(kind, "wmul") == 0) out = wmul_fn(a[0], a[1]);
  else if (strcmp(kind, "rmul") == 0) out = rmul_fn(a[0], a[1]);
  else if (strcmp(kind, "rdiv") == 0) out = rdiv_fn(a[0], a[1]);
  else if (strcmp(kind, "wad") == 0) out = wad_fn();
  else if (strcmp(kind, "ray") == 0) out = ray_fn();
  else if (strcmp(kind, "running") == 0) out = running_fn(a[0]);
  else if (strcmp(kind, "stale") == 0) out = stale_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "cheap") == 0) out = cheap_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "done") == 0) out = done_fn(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "stopped_ok") == 0) out = stopped_ok(a[0]);
  else if (strcmp(kind, "anyone_ok") == 0) out = anyone_ok();
  else if (strcmp(kind, "auth_ok") == 0) out = auth_ok();
  else if (strcmp(kind, "kicks_inc") == 0) out = kicks_inc();
  else if (strcmp(kind, "dust_ok") == 0) out = dust_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "coin") == 0) out = coin_fn(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "reset_top") == 0) out = reset_top(a[0], a[1]);
  else if (strcmp(kind, "ok") == 0) out = ok_fn(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8], a[9]);
  else if (strcmp(kind, "next_tic") == 0) out = next_tic(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8], a[9]);
  else if (strcmp(kind, "next_top") == 0) out = next_top(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8], a[9]);
  else if (strcmp(kind, "same_id") == 0) out = same_id(a[0]);
  else if (strcmp(kind, "recon") == 0) out = recon();
  else if (strcmp(kind, "gate") == 0) out = gate_fn();
  else if (strcmp(kind, "uses_uint256") == 0) out = uses_uint256();
  else if (strcmp(kind, "uses_abacus") == 0) out = uses_abacus();
  else if (strcmp(kind, "uses_osm") == 0) out = uses_osm();
  else if (strcmp(kind, "uses_suck") == 0) out = uses_suck();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
