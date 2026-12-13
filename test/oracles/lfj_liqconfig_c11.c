/* Independent C11 oracle for LFJ LiquidityConfigurations leftover.
 * Schoolbook int64 plus optional __int128 path for checked products.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t PREC = 10000;
static const int64_t HOST_PREC = 1000000000000000000LL;
static const int64_t OFF_ID = 0;
static const int64_t OFF_Y = 16;
static const int64_t OFF_X = 32;
static const int64_t HOST_OFF_Y = 24;
static const int64_t HOST_OFF_X = 88;
static const int64_t MASK = 65535;
static const int64_t SHY = 65536;
static const int64_t SHX = 4294967296LL;
static const int64_t MAX_CFG = 281474976710655LL;
static const int64_t WAD = 1000000000000000000LL;
static const int64_t UINT24 = 16777215LL;

static int64_t enc_ok(int64_t dx, int64_t dy, int64_t id) {
  if (dx < 0 || dy < 0 || id < 0) return 0;
  if (dx > PREC || dy > PREC || id > MASK) return 0;
  return 1;
}

static int64_t cfg_ok(int64_t c) {
  int64_t dx;
  int64_t dy;
  if (c < 0 || c > MAX_CFG) return 0;
  dx = (c / SHX) % SHY;
  dy = (c / SHY) % SHY;
  if (dx > PREC || dy > PREC) return 0;
  return 1;
}

static int64_t half_ok(int64_t x) {
  if (x < 0 || x > MASK) return 0;
  return 1;
}

static int64_t pack_ok(int64_t p) {
  if (p < 0 || p > 4294967295LL) return 0;
  return 1;
}

static int64_t amt_ok(int64_t x, int64_t d) {
  if (x < 0 || d < 0 || x > MASK || d > PREC) return 0;
  if (d == 0) return 1;
  if (x > I64MAX / d) return 0;
  return 1;
}

static int64_t encode(int64_t dx, int64_t dy, int64_t id) {
  if (!enc_ok(dx, dy, id)) return 0;
  return id + dy * SHY + dx * SHX;
}

static int64_t cfg_id(int64_t c) {
  if (!cfg_ok(c)) return 0;
  return c % SHY;
}

static int64_t cfg_dy(int64_t c) {
  if (!cfg_ok(c)) return 0;
  return (c / SHY) % SHY;
}

static int64_t cfg_dx(int64_t c) {
  if (!cfg_ok(c)) return 0;
  return (c / SHX) % SHY;
}

static int64_t pack(int64_t x1, int64_t x2) {
  if (!half_ok(x1) || !half_ok(x2)) return 0;
  return x1 + x2 * SHY;
}

static int64_t unpack_x(int64_t p) {
  if (!pack_ok(p)) return 0;
  return p % SHY;
}

static int64_t unpack_y(int64_t p) {
  if (!pack_ok(p)) return 0;
  return p / SHY;
}

static int64_t amt_x(int64_t c, int64_t x1) {
  int64_t d;
  if (!cfg_ok(c)) return 0;
  d = cfg_dx(c);
  if (!amt_ok(x1, d)) return 0;
  return (x1 * d) / PREC;
}

#ifdef __SIZEOF_INT128__
static int64_t amt_x_i128(int64_t c, int64_t x1) {
  int64_t d;
  __int128 p;
  if (!cfg_ok(c)) return 0;
  d = cfg_dx(c);
  if (!amt_ok(x1, d)) return 0;
  p = (__int128)x1 * (__int128)d;
  return (int64_t)(p / (__int128)PREC);
}
#else
static int64_t amt_x_i128(int64_t c, int64_t x1) {
  return amt_x(c, x1);
}
#endif

static int64_t amt_x_rem(int64_t c, int64_t x1) {
  int64_t d;
  if (!cfg_ok(c)) return 0;
  d = cfg_dx(c);
  if (!amt_ok(x1, d)) return 0;
  return (x1 * d) % PREC;
}

static int64_t amt_y(int64_t c, int64_t x2) {
  int64_t d;
  if (!cfg_ok(c)) return 0;
  d = cfg_dy(c);
  if (!amt_ok(x2, d)) return 0;
  return (x2 * d) / PREC;
}

#ifdef __SIZEOF_INT128__
static int64_t amt_y_i128(int64_t c, int64_t x2) {
  int64_t d;
  __int128 p;
  if (!cfg_ok(c)) return 0;
  d = cfg_dy(c);
  if (!amt_ok(x2, d)) return 0;
  p = (__int128)x2 * (__int128)d;
  return (int64_t)(p / (__int128)PREC);
}
#else
static int64_t amt_y_i128(int64_t c, int64_t x2) {
  return amt_y(c, x2);
}
#endif

static int64_t amt_y_rem(int64_t c, int64_t x2) {
  int64_t d;
  if (!cfg_ok(c)) return 0;
  d = cfg_dy(c);
  if (!amt_ok(x2, d)) return 0;
  return (x2 * d) % PREC;
}

static int64_t get_x(int64_t c, int64_t p) {
  if (!pack_ok(p)) return 0;
  return amt_x(c, unpack_x(p));
}

static int64_t get_y(int64_t c, int64_t p) {
  if (!pack_ok(p)) return 0;
  return amt_y(c, unpack_y(p));
}

static int64_t recon_enc_ok(int64_t dx, int64_t dy, int64_t id) {
  int64_t c;
  if (!enc_ok(dx, dy, id)) return 0;
  c = encode(dx, dy, id);
  if (cfg_dx(c) != dx || cfg_dy(c) != dy || cfg_id(c) != id) return 0;
  if (!cfg_ok(c)) return 0;
  return 1;
}

static int64_t recon_amt_ok(int64_t c, int64_t x1, int64_t x2) {
  int64_t dx;
  int64_t dy;
  int64_t qx;
  int64_t rx;
  int64_t qy;
  int64_t ry;
  if (!cfg_ok(c)) return 0;
  dx = cfg_dx(c);
  dy = cfg_dy(c);
  if (!amt_ok(x1, dx) || !amt_ok(x2, dy)) return 0;
  qx = (x1 * dx) / PREC;
  rx = (x1 * dx) % PREC;
  qy = (x2 * dy) / PREC;
  ry = (x2 * dy) % PREC;
  if (qx > I64MAX / PREC || qy > I64MAX / PREC) return 0;
  if (qx * PREC + rx != x1 * dx) return 0;
  if (qy * PREC + ry != x2 * dy) return 0;
  if (amt_x(c, x1) != qx || amt_y(c, x2) != qy) return 0;
  return 1;
}

static int selftest(void) {
  int64_t c100;
  int64_t c30;
  int64_t c50;
  int64_t c25;
  int64_t p12;
  if (encode(10000, 0, 8) != 42949672960008LL) return 1;
  if (encode(0, 10000, 8) != 655360008LL) return 1;
  if (encode(5000, 5000, 8) != 21475164160008LL) return 1;
  if (encode(10000, 10000, 0) != 42950328320000LL) return 1;
  if (encode(30, 0, 1) != 128849018881LL) return 1;
  if (encode(1, 1, 0) != 4295032832LL) return 1;
  if (encode(2500, 7500, 9) != 10737909760009LL) return 1;
  c100 = encode(10000, 0, 8);
  if (cfg_dx(c100) != 10000 || cfg_dy(c100) != 0 || cfg_id(c100) != 8) return 1;
  if (amt_x(c100, 10000) != 10000) return 1;
  if (amt_x_i128(c100, 10000) != 10000) return 1;
  if (amt_y(c100, 2000) != 0) return 1;
  c30 = encode(30, 0, 1);
  if (amt_x(c30, 10000) != 30) return 1;
  if (amt_x(encode(1, 0, 0), 9999) != 0) return 1;
  if (amt_x_rem(encode(1, 0, 0), 9999) != 9999) return 1;
  c50 = encode(5000, 5000, 8);
  if (amt_x(c50, 10000) != 5000 || amt_y(c50, 10000) != 5000) return 1;
  if (amt_y_i128(c50, 10000) != 5000) return 1;
  c25 = encode(2500, 7500, 9);
  if (amt_x(c25, 8000) != 2000 || amt_y(c25, 8000) != 6000) return 1;
  if (cfg_id(c25) != 9) return 1;
  p12 = pack(1000, 2000);
  if (p12 != 131073000LL) return 1;
  if (unpack_x(p12) != 1000 || unpack_y(p12) != 2000) return 1;
  if (get_x(c100, p12) != 1000 || get_y(c100, p12) != 0) return 1;
  if (get_x(c25, pack(8000, 8000)) != 2000) return 1;
  if (get_y(c25, pack(8000, 8000)) != 6000) return 1;
  if (recon_enc_ok(10000, 0, 8) != 1) return 1;
  if (recon_enc_ok(2500, 7500, 9) != 1) return 1;
  if (recon_amt_ok(c50, 10000, 10000) != 1) return 1;
  if (recon_amt_ok(c30, 9999, 0) != 1) return 1;
  if (encode(10001, 0, 0) != 0) return 1;
  if (enc_ok(10001, 0, 0) != 0 || enc_ok(0, 10001, 0) != 0) return 1;
  if (enc_ok(0, 0, 65536) != 0 || enc_ok(0, 0, UINT24) != 0) return 1;
  if (enc_ok(-1, 0, 0) != 0) return 1;
  if (cfg_ok(281474976710656LL) != 0) return 1;
  if (amt_x(c100, 65536) != 0) return 1;
  if (encode(WAD, 0, 0) != 0) return 1;
  if (half_ok(65536) != 0) return 1;
  if (amt_x_rem(encode(1, 0, 0), 1) != 1) return 1;
  if (OFF_ID != 0 || OFF_Y != 16 || OFF_X != 32) return 1;
  if (HOST_OFF_Y != 24 || HOST_OFF_X != 88 || HOST_PREC != WAD) return 1;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) {
  return strtoll(s, NULL, 10);
}

int main(int argc, char **argv) {
  const char *kind;
  int use_i128 = 0;
  int i;
  int64_t a[8];
  int n = 0;
  int64_t out;

  if (argc < 2) {
    fprintf(stderr, "usage: %s selftest | KIND ARGS... [--i128]\n", argv[0]);
    return 2;
  }
  if (strcmp(argv[1], "selftest") == 0) return selftest();
  kind = argv[1];
  for (i = 2; i < argc; i++) {
    if (strcmp(argv[i], "--i128") == 0) {
      use_i128 = 1;
      continue;
    }
    if (n < 8) a[n++] = parse_i64(argv[i]);
  }
  out = 0;
  if (strcmp(kind, "i64_max") == 0) out = I64MAX;
  else if (strcmp(kind, "precision") == 0) out = PREC;
  else if (strcmp(kind, "host_precision") == 0) out = HOST_PREC;
  else if (strcmp(kind, "off_id") == 0) out = OFF_ID;
  else if (strcmp(kind, "off_y") == 0) out = OFF_Y;
  else if (strcmp(kind, "off_x") == 0) out = OFF_X;
  else if (strcmp(kind, "host_off_y") == 0) out = HOST_OFF_Y;
  else if (strcmp(kind, "host_off_x") == 0) out = HOST_OFF_X;
  else if (strcmp(kind, "mask") == 0) out = MASK;
  else if (strcmp(kind, "shift_y") == 0) out = SHY;
  else if (strcmp(kind, "shift_x") == 0) out = SHX;
  else if (strcmp(kind, "max_cfg") == 0) out = MAX_CFG;
  else if (strcmp(kind, "enc_ok") == 0) out = enc_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "cfg_ok") == 0) out = cfg_ok(a[0]);
  else if (strcmp(kind, "half_ok") == 0) out = half_ok(a[0]);
  else if (strcmp(kind, "pack_ok") == 0) out = pack_ok(a[0]);
  else if (strcmp(kind, "amt_ok") == 0) out = amt_ok(a[0], a[1]);
  else if (strcmp(kind, "encode") == 0) out = encode(a[0], a[1], a[2]);
  else if (strcmp(kind, "id") == 0) out = cfg_id(a[0]);
  else if (strcmp(kind, "dy") == 0) out = cfg_dy(a[0]);
  else if (strcmp(kind, "dx") == 0) out = cfg_dx(a[0]);
  else if (strcmp(kind, "pack") == 0) out = pack(a[0], a[1]);
  else if (strcmp(kind, "unpack_x") == 0) out = unpack_x(a[0]);
  else if (strcmp(kind, "unpack_y") == 0) out = unpack_y(a[0]);
  else if (strcmp(kind, "amt_x") == 0)
    out = use_i128 ? amt_x_i128(a[0], a[1]) : amt_x(a[0], a[1]);
  else if (strcmp(kind, "amt_x_rem") == 0) out = amt_x_rem(a[0], a[1]);
  else if (strcmp(kind, "amt_y") == 0)
    out = use_i128 ? amt_y_i128(a[0], a[1]) : amt_y(a[0], a[1]);
  else if (strcmp(kind, "amt_y_rem") == 0) out = amt_y_rem(a[0], a[1]);
  else if (strcmp(kind, "get_x") == 0) out = get_x(a[0], a[1]);
  else if (strcmp(kind, "get_y") == 0) out = get_y(a[0], a[1]);
  else if (strcmp(kind, "recon_enc_ok") == 0) out = recon_enc_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "recon_amt_ok") == 0) out = recon_amt_ok(a[0], a[1], a[2]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
