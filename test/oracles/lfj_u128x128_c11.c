/* Independent C11 oracle for LFJ Uint128x128Math leftover.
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
static const int64_t LOG_OFF = 15;
static const int64_t YMAX = 8;
static const int64_t XMAX = 16777216;
static const int64_t TWO = 131072;
static const int64_t HALF = 32768;
static const int64_t ABSY_HOST = 1048576;
static const int64_t WAD = 1000000000000000000LL;

static int64_t x_ok(int64_t x) {
  return x > 0 && x <= XMAX;
}

static int64_t y_ok(int64_t y) {
  return y >= -YMAX && y <= YMAX;
}

static int64_t qmul(int64_t a, int64_t b) {
  if (a < 0 || b <= 0) return 0;
  if (a > I64MAX / b) return 0;
  return (a * b) / SCALE;
}

#ifdef __SIZEOF_INT128__
static int64_t qmul_i128(int64_t a, int64_t b) {
  __int128 p;
  if (a < 0 || b <= 0) return 0;
  p = (__int128)a * (__int128)b;
  return (int64_t)(p / (__int128)SCALE);
}
#else
static int64_t qmul_i128(int64_t a, int64_t b) {
  return qmul(a, b);
}
#endif

static int64_t qdiv(int64_t a, int64_t b) {
  if (a < 0 || b <= 0) return 0;
  if (a > I64MAX / SCALE) return 0;
  return (a * SCALE) / b;
}

#ifdef __SIZEOF_INT128__
static int64_t qdiv_i128(int64_t a, int64_t b) {
  __int128 p;
  if (a < 0 || b <= 0) return 0;
  p = (__int128)a * (__int128)SCALE;
  return (int64_t)(p / (__int128)b);
}
#else
static int64_t qdiv_i128(int64_t a, int64_t b) {
  return qdiv(a, b);
}
#endif

static int64_t qdiv_rem(int64_t a, int64_t b) {
  if (a < 0 || b <= 0) return 0;
  if (a > I64MAX / SCALE) return 0;
  return (a * SCALE) % b;
}

static int64_t raise_q16(int64_t x, int64_t y) {
  int64_t absy;
  int64_t invert;
  int64_t result;
  int64_t base;
  int64_t expn;
  if (y == 0) return SCALE;
  if (!x_ok(x) || !y_ok(y)) return 0;
  invert = 0;
  absy = y;
  if (y < 0) {
    invert = 1;
    absy = -y;
  }
  result = SCALE;
  base = x;
  expn = absy;
  while (expn > 0) {
    if (expn % 2 == 1) {
      result = qmul(result, base);
      if (result == 0) return 0;
    }
    expn = expn / 2;
    if (expn > 0) {
      base = qmul(base, base);
      if (base == 0) return 0;
    }
  }
  if (invert == 1) {
    if (result <= 0) return 0;
    return qdiv(SCALE, result);
  }
  return result;
}

static int64_t blog_ok(int64_t x) {
  int64_t p;
  int64_t k;
  if (x <= 1 || x > XMAX) return 0;
  p = SCALE;
  k = 0;
  if (x == p) return 1;
  if (x > p) {
    while (p < x) {
      if (k >= YMAX) return 0;
      if (p > I64MAX / 2) return 0;
      p = p * 2;
      k = k + 1;
    }
    return p == x;
  }
  while (p > x) {
    if (k <= -YMAX) return 0;
    if (p % 2 != 0) return 0;
    p = p / 2;
    k = k - 1;
  }
  return p == x;
}

static int64_t blog(int64_t x) {
  int64_t p;
  int64_t k;
  if (!blog_ok(x)) return 0;
  p = SCALE;
  k = 0;
  if (x == p) return 0;
  if (x > p) {
    while (p < x) {
      p = p * 2;
      k = k + 1;
    }
    return k * SCALE;
  }
  while (p > x) {
    p = p / 2;
    k = k - 1;
  }
  return k * SCALE;
}

static int64_t recon_raise_ok(int64_t x, int64_t y) {
  int64_t p;
  int64_t inv;
  int64_t prod;
  if (!x_ok(x) || !y_ok(y)) return 0;
  p = raise_q16(x, y);
  if (p <= 0) return 0;
  inv = raise_q16(x, -y);
  if (inv <= 0) return 0;
  prod = qmul(p, inv);
  return prod == SCALE;
}

static int64_t recon_blog_ok(int64_t k) {
  int64_t x;
  int64_t lg;
  if (!y_ok(k)) return 0;
  x = raise_q16(TWO, k);
  if (x <= 0) return 0;
  if (!blog_ok(x)) return 0;
  lg = blog(x);
  if (lg != k * SCALE) return 0;
  if (raise_q16(TWO, k) != x) return 0;
  return 1;
}

static int selftest(void) {
  if (qmul(TWO, HALF) != SCALE) return 1;
  if (qmul_i128(TWO, HALF) != SCALE) return 1;
  if (qdiv(TWO, HALF) != 262144) return 1;
  if (qdiv_i128(TWO, HALF) != 262144) return 1;
  if (raise_q16(TWO, 0) != SCALE) return 1;
  if (raise_q16(TWO, 1) != TWO) return 1;
  if (raise_q16(TWO, 2) != 262144) return 1;
  if (raise_q16(TWO, 3) != 524288) return 1;
  if (raise_q16(TWO, 4) != 1048576) return 1;
  if (raise_q16(TWO, 8) != XMAX) return 1;
  if (raise_q16(TWO, -1) != HALF) return 1;
  if (raise_q16(TWO, -2) != 16384) return 1;
  if (raise_q16(TWO, -3) != 8192) return 1;
  if (raise_q16(HALF, 1) != HALF) return 1;
  if (raise_q16(HALF, 2) != 16384) return 1;
  if (raise_q16(HALF, -1) != TWO) return 1;
  if (raise_q16(SCALE, 5) != SCALE) return 1;
  if (raise_q16(196608, 2) != 589824) return 1;
  if (raise_q16(196608, -1) != 21845) return 1;
  if (qdiv_i128(SCALE, 196608) != 21845) return 1;
  if (qdiv_rem(SCALE, 196608) != SCALE) return 1;
  if (blog(SCALE) != 0) return 1;
  if (blog_ok(SCALE) != 1) return 1;
  if (blog(TWO) != SCALE) return 1;
  if (blog(262144) != 131072) return 1;
  if (blog(524288) != 196608) return 1;
  if (blog(XMAX) != 524288) return 1;
  if (blog(HALF) != -SCALE) return 1;
  if (blog(16384) != -131072) return 1;
  if (blog(8192) != -196608) return 1;
  if (blog(256) != -524288) return 1;
  if (blog_ok(196608) != 0) return 1;
  if (blog(196608) != 0) return 1;
  if (blog_ok(1) != 0) return 1;
  if (blog_ok(0) != 0) return 1;
  if (blog_ok(128) != 0) return 1;
  if (blog_ok(131073) != 0) return 1;
  if (recon_raise_ok(TWO, 3) != 1) return 1;
  if (recon_raise_ok(TWO, -3) != 1) return 1;
  if (recon_raise_ok(SCALE, 5) != 1) return 1;
  if (recon_raise_ok(HALF, 2) != 1) return 1;
  if (recon_blog_ok(0) != 1) return 1;
  if (recon_blog_ok(3) != 1) return 1;
  if (recon_blog_ok(-3) != 1) return 1;
  if (recon_blog_ok(8) != 1) return 1;
  if (raise_q16(TWO, 9) != 0) return 1;
  if (raise_q16(TWO, -9) != 0) return 1;
  if (raise_q16(0, 1) != 0) return 1;
  if (raise_q16(-1, 1) != 0) return 1;
  if (raise_q16(WAD, 1) != 0) return 1;
  if (raise_q16(TWO, ABSY_HOST) != 0) return 1;
  if (blog_ok(WAD) != 0) return 1;
  if (x_ok(16777217) != 0) return 1;
  if (y_ok(ABSY_HOST) != 0) return 1;
  if (recon_raise_ok(196608, -1) != 0) return 1;
  if (SCALE_OFF != 16 || LOG_OFF != 15) return 1;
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
  else if (strcmp(kind, "log_off") == 0) out = LOG_OFF;
  else if (strcmp(kind, "ymax") == 0) out = YMAX;
  else if (strcmp(kind, "xmax") == 0) out = XMAX;
  else if (strcmp(kind, "two") == 0) out = TWO;
  else if (strcmp(kind, "half") == 0) out = HALF;
  else if (strcmp(kind, "absy_host") == 0) out = ABSY_HOST;
  else if (strcmp(kind, "x_ok") == 0) out = x_ok(a[0]);
  else if (strcmp(kind, "y_ok") == 0) out = y_ok(a[0]);
  else if (strcmp(kind, "qmul") == 0)
    out = use_i128 ? qmul_i128(a[0], a[1]) : qmul(a[0], a[1]);
  else if (strcmp(kind, "qdiv") == 0)
    out = use_i128 ? qdiv_i128(a[0], a[1]) : qdiv(a[0], a[1]);
  else if (strcmp(kind, "qdiv_rem") == 0) out = qdiv_rem(a[0], a[1]);
  else if (strcmp(kind, "raise") == 0) out = raise_q16(a[0], a[1]);
  else if (strcmp(kind, "blog_ok") == 0) out = blog_ok(a[0]);
  else if (strcmp(kind, "blog") == 0) out = blog(a[0]);
  else if (strcmp(kind, "recon_raise_ok") == 0) out = recon_raise_ok(a[0], a[1]);
  else if (strcmp(kind, "recon_blog_ok") == 0) out = recon_blog_ok(a[0]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
