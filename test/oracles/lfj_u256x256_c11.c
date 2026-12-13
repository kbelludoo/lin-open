/* Independent C11 oracle for LFJ Uint256x256Math leftover.
 * Schoolbook int64 plus optional __int128 path for checked products.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t SCALE = 65536;
static const int64_t SCALE_OFF = 16;
static const int64_t HOST_OFF = 128;
static const int64_t HOST_BITS = 256;
static const int64_t XMAX = 16777216;
static const int64_t WAD = 1000000000000000000LL;

static int64_t xy_ok(int64_t x, int64_t y) {
  if (x < 0 || y < 0 || x > XMAX || y > XMAX) return 0;
  if (y == 0) return 1;
  if (x > I64MAX / y) return 0;
  return 1;
}

static int64_t sd_ok(int64_t x, int64_t d) {
  if (x < 0 || d <= 0 || x > XMAX) return 0;
  if (x > I64MAX / SCALE) return 0;
  return 1;
}

static int64_t mul_shift_down(int64_t x, int64_t y) {
  if (!xy_ok(x, y)) return 0;
  return (x * y) / SCALE;
}

#ifdef __SIZEOF_INT128__
static int64_t mul_shift_down_i128(int64_t x, int64_t y) {
  __int128 p;
  if (!xy_ok(x, y)) return 0;
  p = (__int128)x * (__int128)y;
  return (int64_t)(p / (__int128)SCALE);
}
#else
static int64_t mul_shift_down_i128(int64_t x, int64_t y) {
  return mul_shift_down(x, y);
}
#endif

static int64_t mul_shift_rem(int64_t x, int64_t y) {
  if (!xy_ok(x, y)) return 0;
  return (x * y) % SCALE;
}

static int64_t mul_shift_up(int64_t x, int64_t y) {
  int64_t d;
  int64_t r;
  if (!xy_ok(x, y)) return 0;
  d = (x * y) / SCALE;
  r = (x * y) % SCALE;
  if (r == 0) return d;
  if (d == I64MAX) return 0;
  return d + 1;
}

static int64_t shift_div_down(int64_t x, int64_t d) {
  if (!sd_ok(x, d)) return 0;
  return (x * SCALE) / d;
}

#ifdef __SIZEOF_INT128__
static int64_t shift_div_down_i128(int64_t x, int64_t d) {
  __int128 p;
  if (!sd_ok(x, d)) return 0;
  p = (__int128)x * (__int128)SCALE;
  return (int64_t)(p / (__int128)d);
}
#else
static int64_t shift_div_down_i128(int64_t x, int64_t d) {
  return shift_div_down(x, d);
}
#endif

static int64_t shift_div_rem(int64_t x, int64_t d) {
  if (!sd_ok(x, d)) return 0;
  return (x * SCALE) % d;
}

static int64_t shift_div_up(int64_t x, int64_t d) {
  int64_t q;
  int64_t r;
  if (!sd_ok(x, d)) return 0;
  q = (x * SCALE) / d;
  r = (x * SCALE) % d;
  if (r == 0) return q;
  if (q == I64MAX) return 0;
  return q + 1;
}

static int64_t isqrt(int64_t x) {
  int64_t z;
  int64_t y;
  if (x < 0 || x > XMAX) return 0;
  if (x == 0) return 0;
  z = x;
  y = (x + 1) / 2;
  while (y < z) {
    z = y;
    if (z == 0) return 0;
    y = (x / z + z) / 2;
  }
  return z;
}

static int64_t recon_ms_ok(int64_t x, int64_t y) {
  int64_t d;
  int64_t r;
  int64_t u;
  if (!xy_ok(x, y)) return 0;
  d = mul_shift_down(x, y);
  r = mul_shift_rem(x, y);
  if (d > I64MAX / SCALE) return 0;
  if (d * SCALE + r != x * y) return 0;
  u = mul_shift_up(x, y);
  if (r == 0 && u != d) return 0;
  if (r != 0 && u != d + 1) return 0;
  return 1;
}

static int64_t recon_sd_ok(int64_t x, int64_t d) {
  int64_t q;
  int64_t r;
  int64_t u;
  if (!sd_ok(x, d)) return 0;
  q = shift_div_down(x, d);
  r = shift_div_rem(x, d);
  if (q > I64MAX / d) return 0;
  if (q * d + r != x * SCALE) return 0;
  u = shift_div_up(x, d);
  if (r == 0 && u != q) return 0;
  if (r != 0 && u != q + 1) return 0;
  return 1;
}

static int64_t recon_sqrt_ok(int64_t x) {
  int64_t s;
  int64_t np;
  if (x < 0 || x > XMAX) return 0;
  s = isqrt(x);
  if (x == 0) return s == 0;
  if (s <= 0) return 0;
  if (s > I64MAX / s) return 0;
  if (s * s > x) return 0;
  np = s + 1;
  if (np > 0 && np <= I64MAX / np && np * np <= x) return 0;
  return 1;
}

static int selftest(void) {
  if (mul_shift_down(SCALE, SCALE) != SCALE) return 1;
  if (mul_shift_down_i128(SCALE, SCALE) != SCALE) return 1;
  if (mul_shift_down(131072, 32768) != SCALE) return 1;
  if (mul_shift_down_i128(131072, 32768) != SCALE) return 1;
  if (mul_shift_down(1, SCALE) != 1) return 1;
  if (mul_shift_down(7, SCALE) != 7) return 1;
  if (mul_shift_down(65535, 1) != 0) return 1;
  if (mul_shift_rem(65535, 1) != 65535) return 1;
  if (mul_shift_up(65535, 1) != 1) return 1;
  if (mul_shift_down(65536, 1) != 1) return 1;
  if (mul_shift_down(1000, 1000) != 15) return 1;
  if (mul_shift_rem(1000, 1000) != 16960) return 1;
  if (mul_shift_up(1000, 1000) != 16) return 1;
  if (shift_div_down(1, 1) != SCALE) return 1;
  if (shift_div_down_i128(1, 1) != SCALE) return 1;
  if (shift_div_down(1, SCALE) != 1) return 1;
  if (shift_div_down(7, SCALE) != 7) return 1;
  if (shift_div_down(10000, 10000) != SCALE) return 1;
  if (shift_div_down_i128(10000, 10000) != SCALE) return 1;
  if (shift_div_down(1, 10000) != 6) return 1;
  if (shift_div_rem(1, 10000) != 5536) return 1;
  if (shift_div_up(1, 10000) != 7) return 1;
  if (shift_div_down(9999, 10000) != 65529) return 1;
  if (shift_div_rem(9999, 10000) != 4464) return 1;
  if (isqrt(0) != 0) return 1;
  if (isqrt(1) != 1) return 1;
  if (isqrt(2) != 1) return 1;
  if (isqrt(4) != 2) return 1;
  if (isqrt(9) != 3) return 1;
  if (isqrt(10) != 3) return 1;
  if (isqrt(65536) != 256) return 1;
  if (isqrt(65535) != 255) return 1;
  if (isqrt(XMAX) != 4096) return 1;
  if (recon_ms_ok(1000, 1000) != 1) return 1;
  if (recon_ms_ok(SCALE, SCALE) != 1) return 1;
  if (recon_ms_ok(65535, 1) != 1) return 1;
  if (recon_sd_ok(1, 10000) != 1) return 1;
  if (recon_sd_ok(9999, 10000) != 1) return 1;
  if (recon_sd_ok(10000, 10000) != 1) return 1;
  if (recon_sqrt_ok(0) != 1) return 1;
  if (recon_sqrt_ok(65535) != 1) return 1;
  if (recon_sqrt_ok(65536) != 1) return 1;
  if (recon_sqrt_ok(XMAX) != 1) return 1;
  if (mul_shift_down(-1, 1) != 0) return 1;
  if (shift_div_down(1, 0) != 0) return 1;
  if (shift_div_down(1, -1) != 0) return 1;
  if (mul_shift_down(WAD, 1) != 0) return 1;
  if (isqrt(-1) != 0) return 1;
  if (isqrt(16777217) != 0) return 1;
  if (xy_ok(16777217, 1) != 0) return 1;
  if (xy_ok(4294967296LL, 4294967296LL) != 0) return 1;
  if (SCALE_OFF != 16 || HOST_OFF != 128 || HOST_BITS != 256) return 1;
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
  else if (strcmp(kind, "scale") == 0) out = SCALE;
  else if (strcmp(kind, "scale_off") == 0) out = SCALE_OFF;
  else if (strcmp(kind, "host_off") == 0) out = HOST_OFF;
  else if (strcmp(kind, "host_bits") == 0) out = HOST_BITS;
  else if (strcmp(kind, "xmax") == 0) out = XMAX;
  else if (strcmp(kind, "xy_ok") == 0) out = xy_ok(a[0], a[1]);
  else if (strcmp(kind, "sd_ok") == 0) out = sd_ok(a[0], a[1]);
  else if (strcmp(kind, "mul_shift_down") == 0)
    out = use_i128 ? mul_shift_down_i128(a[0], a[1]) : mul_shift_down(a[0], a[1]);
  else if (strcmp(kind, "mul_shift_rem") == 0) out = mul_shift_rem(a[0], a[1]);
  else if (strcmp(kind, "mul_shift_up") == 0) out = mul_shift_up(a[0], a[1]);
  else if (strcmp(kind, "shift_div_down") == 0)
    out = use_i128 ? shift_div_down_i128(a[0], a[1]) : shift_div_down(a[0], a[1]);
  else if (strcmp(kind, "shift_div_rem") == 0) out = shift_div_rem(a[0], a[1]);
  else if (strcmp(kind, "shift_div_up") == 0) out = shift_div_up(a[0], a[1]);
  else if (strcmp(kind, "sqrt") == 0) out = isqrt(a[0]);
  else if (strcmp(kind, "recon_ms_ok") == 0) out = recon_ms_ok(a[0], a[1]);
  else if (strcmp(kind, "recon_sd_ok") == 0) out = recon_sd_ok(a[0], a[1]);
  else if (strcmp(kind, "recon_sqrt_ok") == 0) out = recon_sqrt_ok(a[0]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
