/* Independent C11 oracle for LFJ BinHelper getPriceFromId leftover.
 * Schoolbook int64 Q16 geometric price plus optional __int128 path for
 * qmul / liquidity. Not eligible for lin_from_c (host stdio / __int128).
 * Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t SCALE = 65536;
static const int64_t CENTER = 8;
static const int64_t BASIS = 10000;
static const int64_t ID_MAX = 16;
static const int64_t BS_MAX = 10000;
static const int64_t NONE_ID = 17;
static const int64_t U24_MAX = 16777215;
static const int64_t U16_MAX = 65535;
static const int64_t REAL_ID_SHIFT = 8388608;
static const int64_t WAD = 1000000000000000000LL;

static int64_t id_ok(int64_t id) {
  return id >= 0 && id <= ID_MAX;
}

static int64_t binstep_ok(int64_t bs) {
  return bs >= 0 && bs <= BS_MAX;
}

static int64_t get_base_school(int64_t bs) {
  int64_t prod;
  if (!binstep_ok(bs)) return 0;
  if (bs == 0) return SCALE;
  if (bs > I64MAX / SCALE) return 0;
  prod = bs * SCALE;
  return SCALE + (prod / BASIS);
}

static int64_t qmul_school(int64_t a, int64_t b) {
  if (a < 0 || b < 0 || b == 0) return 0;
  if (a > I64MAX / b) return 0;
  return (a * b) / SCALE;
}

#ifdef __SIZEOF_INT128__
static int64_t qmul_i128(int64_t a, int64_t b) {
  __int128 prod;
  if (a < 0 || b < 0 || b == 0) return 0;
  prod = (__int128)a * (__int128)b;
  if (prod / SCALE > (__int128)I64MAX) return 0;
  return (int64_t)(prod / SCALE);
}
#else
static int64_t qmul_i128(int64_t a, int64_t b) {
  return qmul_school(a, b);
}
#endif

static int64_t qdiv_school(int64_t a, int64_t b) {
  if (a < 0 || b <= 0) return 0;
  if (a > I64MAX / SCALE) return 0;
  return (a * SCALE) / b;
}

#ifdef __SIZEOF_INT128__
static int64_t qdiv_i128(int64_t a, int64_t b) {
  __int128 prod;
  if (a < 0 || b <= 0) return 0;
  prod = (__int128)a * (__int128)SCALE;
  return (int64_t)(prod / b);
}
#else
static int64_t qdiv_i128(int64_t a, int64_t b) {
  return qdiv_school(a, b);
}
#endif

static int64_t get_price_school(int64_t id, int64_t bs) {
  int64_t base;
  int64_t expn;
  int64_t p;
  int64_t i;
  int64_t n;
  if (!id_ok(id) || !binstep_ok(bs)) return 0;
  base = get_base_school(bs);
  if (base <= 0) return 0;
  expn = id - CENTER;
  p = SCALE;
  i = 0;
  if (expn > 0) {
    n = expn;
    while (i < n) {
      p = qmul_school(p, base);
      if (p == 0) return 0;
      i = i + 1;
    }
  }
  if (expn < 0) {
    n = 0 - expn;
    while (i < n) {
      p = qdiv_school(p, base);
      if (p == 0) return 0;
      i = i + 1;
    }
  }
  return p;
}

static int64_t get_price_i128(int64_t id, int64_t bs) {
  int64_t base;
  int64_t expn;
  int64_t p;
  int64_t i;
  int64_t n;
  if (!id_ok(id) || !binstep_ok(bs)) return 0;
  base = get_base_school(bs);
  if (base <= 0) return 0;
  expn = id - CENTER;
  p = SCALE;
  i = 0;
  if (expn > 0) {
    n = expn;
    while (i < n) {
      p = qmul_i128(p, base);
      if (p == 0) return 0;
      i = i + 1;
    }
  }
  if (expn < 0) {
    n = 0 - expn;
    while (i < n) {
      p = qdiv_i128(p, base);
      if (p == 0) return 0;
      i = i + 1;
    }
  }
  return p;
}

static int64_t get_id_school(int64_t p, int64_t bs) {
  int64_t i;
  if (p <= 0 || !binstep_ok(bs)) return NONE_ID;
  i = 0;
  while (i <= ID_MAX) {
    if (get_price_school(i, bs) == p) return i;
    i = i + 1;
  }
  return NONE_ID;
}

static int64_t get_liq_school(int64_t x, int64_t y, int64_t price) {
  int64_t px = 0;
  int64_t ys = 0;
  if (x < 0 || y < 0 || price <= 0) return 0;
  if (x > 0) {
    if (price > I64MAX / x) return 0;
    px = price * x;
  }
  if (y > 0) {
    if (y > I64MAX / SCALE) return 0;
    ys = y * SCALE;
    if (px > I64MAX - ys) return 0;
  }
  return px + ys;
}

#ifdef __SIZEOF_INT128__
static int64_t get_liq_i128(int64_t x, int64_t y, int64_t price) {
  __int128 px = 0;
  __int128 ys = 0;
  __int128 L;
  if (x < 0 || y < 0 || price <= 0) return 0;
  if (x > 0) {
    px = (__int128)price * (__int128)x;
    if (px > (__int128)I64MAX) return 0;
  }
  if (y > 0) {
    ys = (__int128)y * (__int128)SCALE;
    if (ys > (__int128)I64MAX) return 0;
  }
  L = px + ys;
  if (L > (__int128)I64MAX) return 0;
  return (int64_t)L;
}
#else
static int64_t get_liq_i128(int64_t x, int64_t y, int64_t price) {
  return get_liq_school(x, y, price);
}
#endif

static int64_t recon_ok(int64_t id, int64_t bs) {
  int64_t p;
  int64_t q;
  if (!id_ok(id) || !binstep_ok(bs)) return 0;
  p = get_price_school(id, bs);
  if (p <= 0) return 0;
  if (get_liq_school(1, 0, p) != p) return 0;
  if (get_liq_school(0, 1, p) != SCALE) return 0;
  if (id == CENTER && p != SCALE) return 0;
  if (bs == 10000) {
    q = get_price_school(CENTER + CENTER - id, bs);
    if (qmul_school(p, q) != SCALE) return 0;
  }
  return 1;
}

static int selftest(void) {
  if (get_base_school(0) != 65536) return 1;
  if (get_base_school(25) != 65699) return 1;
  if (get_base_school(10000) != 131072) return 1;
  if (get_price_school(8, 0) != 65536) return 1;
  if (get_price_school(8, 25) != 65536) return 1;
  if (get_price_school(8, 10000) != 65536) return 1;
  if (get_price_school(9, 10000) != 131072) return 1;
  if (get_price_school(7, 10000) != 32768) return 1;
  if (get_price_school(10, 10000) != 262144) return 1;
  if (get_price_school(6, 10000) != 16384) return 1;
  if (get_price_school(9, 0) != 65536) return 1;
  if (get_price_school(9, 25) != 65699) return 1;
  if (get_price_school(10, 25) != 65862) return 1;
  if (get_price_school(7, 25) != 65373) return 1;
  if (get_price_school(16, 10000) != 16777216) return 1;
  if (get_price_school(0, 10000) != 256) return 1;
  if (get_price_i128(9, 10000) != 131072) return 1;
  if (get_price_i128(7, 25) != 65373) return 1;
  if (get_id_school(131072, 10000) != 9) return 1;
  if (get_id_school(32768, 10000) != 7) return 1;
  if (get_id_school(65536, 10000) != 8) return 1;
  if (get_id_school(65699, 25) != 9) return 1;
  if (get_liq_school(1, 0, 65536) != 65536) return 1;
  if (get_liq_school(0, 1, 65536) != 65536) return 1;
  if (get_liq_school(1, 1, 65536) != 131072) return 1;
  if (get_liq_school(2, 3, 131072) != 458752) return 1;
  if (get_liq_i128(2, 3, 131072) != 458752) return 1;
  if (qmul_school(131072, 32768) != 65536) return 1;
  if (qmul_i128(131072, 32768) != 65536) return 1;
  if (recon_ok(8, 10000) != 1) return 1;
  if (recon_ok(9, 10000) != 1) return 1;
  if (recon_ok(7, 10000) != 1) return 1;
  if (recon_ok(10, 25) != 1) return 1;
  if (id_ok(17) != 0) return 1;
  if (id_ok(U24_MAX) != 0) return 1;
  if (id_ok(REAL_ID_SHIFT) != 0) return 1;
  if (binstep_ok(10001) != 0) return 1;
  if (binstep_ok(U16_MAX) != 0) return 1;
  if (get_price_school(17, 0) != 0) return 1;
  if (get_liq_school(WAD, 0, 65536) != 0) return 1;
  if (get_price_school(16, 25) != 66848) return 1;
  if (get_price_school(0, 25) != 64243) return 1;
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
  else if (strcmp(kind, "center") == 0) out = CENTER;
  else if (strcmp(kind, "basis") == 0) out = BASIS;
  else if (strcmp(kind, "id_max") == 0) out = ID_MAX;
  else if (strcmp(kind, "binstep_max") == 0) out = BS_MAX;
  else if (strcmp(kind, "none_id") == 0) out = NONE_ID;
  else if (strcmp(kind, "uint24_max") == 0) out = U24_MAX;
  else if (strcmp(kind, "uint16_max") == 0) out = U16_MAX;
  else if (strcmp(kind, "real_id_shift") == 0) out = REAL_ID_SHIFT;
  else if (strcmp(kind, "id_ok") == 0) out = id_ok(a[0]);
  else if (strcmp(kind, "binstep_ok") == 0) out = binstep_ok(a[0]);
  else if (strcmp(kind, "get_base") == 0) out = get_base_school(a[0]);
  else if (strcmp(kind, "get_exponent") == 0) out = id_ok(a[0]) ? a[0] - CENTER : 0;
  else if (strcmp(kind, "qmul") == 0)
    out = use_i128 ? qmul_i128(a[0], a[1]) : qmul_school(a[0], a[1]);
  else if (strcmp(kind, "qdiv") == 0)
    out = use_i128 ? qdiv_i128(a[0], a[1]) : qdiv_school(a[0], a[1]);
  else if (strcmp(kind, "get_price") == 0)
    out = use_i128 ? get_price_i128(a[0], a[1]) : get_price_school(a[0], a[1]);
  else if (strcmp(kind, "get_id") == 0) out = get_id_school(a[0], a[1]);
  else if (strcmp(kind, "get_liquidity") == 0)
    out = use_i128 ? get_liq_i128(a[0], a[1], a[2]) : get_liq_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "recon_ok") == 0) out = recon_ok(a[0], a[1]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
