/* Independent C11 oracle for LFJ PriceHelper leftover.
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
static const int64_t PRECISION = 10000;
static const int64_t BASIS = 10000;
static const int64_t CENTER = 8;
static const int64_t ID_MAX = 16;
static const int64_t NONE_ID = 17;
static const int64_t HOST_UINT24_MAX = 16777215;
static const int64_t HOST_UINT16_MAX = 65535;
static const int64_t REAL_ID_SHIFT = 8388608;
static const int64_t WAD = 1000000000000000000LL;

static int64_t id_ok(int64_t id) {
  return id >= 0 && id <= ID_MAX;
}

static int64_t binstep_ok(int64_t bs) {
  return bs >= 0 && bs <= BASIS;
}

static int64_t dec_ok(int64_t price) {
  return price >= 0 && price <= I64MAX / SCALE;
}

static int64_t q16_ok(int64_t q) {
  return q >= 0 && q <= I64MAX / PRECISION;
}

static int64_t get_base(int64_t bs) {
  int64_t prod;
  if (!binstep_ok(bs)) return 0;
  if (bs == 0) return SCALE;
  if (bs > I64MAX / SCALE) return 0;
  prod = bs * SCALE;
  return SCALE + (prod / BASIS);
}

#ifdef __SIZEOF_INT128__
static int64_t get_base_i128(int64_t bs) {
  __int128 prod;
  if (!binstep_ok(bs)) return 0;
  if (bs == 0) return SCALE;
  prod = (__int128)bs * (__int128)SCALE;
  return (int64_t)((__int128)SCALE + prod / (__int128)BASIS);
}
#else
static int64_t get_base_i128(int64_t bs) {
  return get_base(bs);
}
#endif

static int64_t get_exponent(int64_t id) {
  if (!id_ok(id)) return 0;
  return id - CENTER;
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

static int64_t get_price(int64_t id, int64_t bs) {
  int64_t base;
  int64_t expn;
  int64_t p;
  int64_t i;
  int64_t n;
  if (!id_ok(id) || !binstep_ok(bs)) return 0;
  base = get_base(bs);
  if (base <= 0) return 0;
  expn = id - CENTER;
  p = SCALE;
  i = 0;
  if (expn > 0) {
    n = expn;
    while (i < n) {
      p = qmul(p, base);
      if (p == 0) return 0;
      i = i + 1;
    }
  }
  if (expn < 0) {
    n = 0 - expn;
    while (i < n) {
      p = qdiv(p, base);
      if (p == 0) return 0;
      i = i + 1;
    }
  }
  return p;
}

static int64_t get_id(int64_t p, int64_t bs) {
  int64_t i;
  int64_t pi;
  int64_t best;
  int64_t pmax;
  if (p <= 0 || bs <= 0 || !binstep_ok(bs)) return NONE_ID;
  best = NONE_ID;
  i = 0;
  while (i <= ID_MAX) {
    pi = get_price(i, bs);
    if (pi > 0 && pi <= p) best = i;
    i = i + 1;
  }
  if (best == NONE_ID) return NONE_ID;
  pmax = get_price(ID_MAX, bs);
  if (p > pmax) return NONE_ID;
  return best;
}

static int64_t get_id_rem(int64_t p, int64_t bs) {
  int64_t i;
  int64_t pi;
  if (p <= 0) return 0;
  i = get_id(p, bs);
  if (i == NONE_ID) return 0;
  pi = get_price(i, bs);
  if (p < pi) return 0;
  return p - pi;
}

static int64_t dec_to_q16(int64_t price) {
  if (!dec_ok(price)) return 0;
  return (price * SCALE) / PRECISION;
}

#ifdef __SIZEOF_INT128__
static int64_t dec_to_q16_i128(int64_t price) {
  __int128 p;
  if (!dec_ok(price)) return 0;
  p = (__int128)price * (__int128)SCALE;
  return (int64_t)(p / (__int128)PRECISION);
}
#else
static int64_t dec_to_q16_i128(int64_t price) {
  return dec_to_q16(price);
}
#endif

static int64_t dec_to_q16_rem(int64_t price) {
  if (!dec_ok(price)) return 0;
  return (price * SCALE) % PRECISION;
}

static int64_t q16_to_dec(int64_t q) {
  if (!q16_ok(q)) return 0;
  return (q * PRECISION) / SCALE;
}

#ifdef __SIZEOF_INT128__
static int64_t q16_to_dec_i128(int64_t q) {
  __int128 p;
  if (!q16_ok(q)) return 0;
  p = (__int128)q * (__int128)PRECISION;
  return (int64_t)(p / (__int128)SCALE);
}
#else
static int64_t q16_to_dec_i128(int64_t q) {
  return q16_to_dec(q);
}
#endif

static int64_t q16_to_dec_rem(int64_t q) {
  if (!q16_ok(q)) return 0;
  return (q * PRECISION) % SCALE;
}

static int64_t recon_dec_ok(int64_t d) {
  int64_t q;
  int64_t back;
  if (!dec_ok(d) || d == 0) return 0;
  q = dec_to_q16(d);
  back = q16_to_dec(q);
  if (back > d) return 0;
  if (d == PRECISION) {
    if (q != SCALE) return 0;
    if (back != PRECISION) return 0;
  }
  return 1;
}

static int64_t recon_q16_ok(int64_t q) {
  int64_t d;
  int64_t back;
  if (!q16_ok(q) || q == 0) return 0;
  d = q16_to_dec(q);
  back = dec_to_q16(d);
  if (back > q) return 0;
  if (q == SCALE) {
    if (d != PRECISION) return 0;
    if (back != SCALE) return 0;
  }
  return 1;
}

static int64_t recon_id_ok(int64_t id, int64_t bs) {
  int64_t p;
  if (!id_ok(id) || bs <= 0 || !binstep_ok(bs)) return 0;
  p = get_price(id, bs);
  if (p <= 0) return 0;
  if (get_id(p, bs) != id) return 0;
  if (get_id_rem(p, bs) != 0) return 0;
  return 1;
}

static int selftest(void) {
  if (get_base(0) != 65536) return 1;
  if (get_base(25) != 65699) return 1;
  if (get_base(10000) != 131072) return 1;
  if (get_base_i128(25) != 65699) return 1;
  if (get_exponent(8) != 0) return 1;
  if (get_exponent(9) != 1) return 1;
  if (get_exponent(7) != -1) return 1;
  if (dec_to_q16(10000) != 65536) return 1;
  if (dec_to_q16_i128(10000) != 65536) return 1;
  if (dec_to_q16(20000) != 131072) return 1;
  if (dec_to_q16(5000) != 32768) return 1;
  if (dec_to_q16(1) != 6) return 1;
  if (dec_to_q16(9999) != 65529) return 1;
  if (dec_to_q16_rem(9999) != 4464) return 1;
  if (q16_to_dec(65536) != 10000) return 1;
  if (q16_to_dec_i128(65536) != 10000) return 1;
  if (q16_to_dec(131072) != 20000) return 1;
  if (q16_to_dec(32768) != 5000) return 1;
  if (q16_to_dec(6) != 0) return 1;
  if (q16_to_dec(65529) != 9998) return 1;
  if (q16_to_dec_rem(65529) != 61072) return 1;
  if (get_price(8, 10000) != 65536) return 1;
  if (get_price(9, 10000) != 131072) return 1;
  if (get_price(7, 10000) != 32768) return 1;
  if (get_price(10, 10000) != 262144) return 1;
  if (get_price(0, 10000) != 256) return 1;
  if (get_price(16, 10000) != 16777216) return 1;
  if (get_price(9, 25) != 65699) return 1;
  if (get_price(7, 25) != 65373) return 1;
  if (qmul_i128(131072, 32768) != 65536) return 1;
  if (get_id(65536, 10000) != 8) return 1;
  if (get_id(131071, 10000) != 8) return 1;
  if (get_id(131072, 10000) != 9) return 1;
  if (get_id(32768, 10000) != 7) return 1;
  if (get_id(32769, 10000) != 7) return 1;
  if (get_id(65535, 10000) != 7) return 1;
  if (get_id(256, 10000) != 0) return 1;
  if (get_id(255, 10000) != 17) return 1;
  if (get_id(16777216, 10000) != 16) return 1;
  if (get_id(16777217, 10000) != 17) return 1;
  if (get_id(65698, 25) != 8) return 1;
  if (get_id(65699, 25) != 9) return 1;
  if (get_id_rem(131071, 10000) != 65535) return 1;
  if (get_id_rem(65698, 25) != 162) return 1;
  if (recon_dec_ok(10000) != 1) return 1;
  if (recon_dec_ok(20000) != 1) return 1;
  if (recon_dec_ok(9999) != 1) return 1;
  if (recon_q16_ok(65536) != 1) return 1;
  if (recon_id_ok(8, 10000) != 1) return 1;
  if (recon_id_ok(9, 10000) != 1) return 1;
  if (recon_id_ok(7, 10000) != 1) return 1;
  if (recon_id_ok(9, 25) != 1) return 1;
  if (id_ok(17) != 0) return 1;
  if (id_ok(HOST_UINT24_MAX) != 0) return 1;
  if (id_ok(-1) != 0) return 1;
  if (id_ok(REAL_ID_SHIFT) != 0) return 1;
  if (binstep_ok(HOST_UINT16_MAX) != 0) return 1;
  if (get_price(17, 0) != 0) return 1;
  if (get_id(0, 10000) != 17) return 1;
  if (get_id(65536, 0) != 17) return 1;
  if (dec_to_q16(WAD) != 0) return 1;
  if (q16_to_dec(WAD) != 0) return 1;
  if (dec_to_q16(-1) != 0) return 1;
  if (q16_to_dec(-1) != 0) return 1;
  if (get_base(10001) != 0) return 1;
  if (SCALE_OFF != 16) return 1;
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
  else if (strcmp(kind, "precision") == 0) out = PRECISION;
  else if (strcmp(kind, "basis") == 0) out = BASIS;
  else if (strcmp(kind, "center") == 0) out = CENTER;
  else if (strcmp(kind, "id_max") == 0) out = ID_MAX;
  else if (strcmp(kind, "none_id") == 0) out = NONE_ID;
  else if (strcmp(kind, "uint24_max") == 0) out = HOST_UINT24_MAX;
  else if (strcmp(kind, "uint16_max") == 0) out = HOST_UINT16_MAX;
  else if (strcmp(kind, "real_id_shift") == 0) out = REAL_ID_SHIFT;
  else if (strcmp(kind, "id_ok") == 0) out = id_ok(a[0]);
  else if (strcmp(kind, "binstep_ok") == 0) out = binstep_ok(a[0]);
  else if (strcmp(kind, "dec_ok") == 0) out = dec_ok(a[0]);
  else if (strcmp(kind, "q16_ok") == 0) out = q16_ok(a[0]);
  else if (strcmp(kind, "get_base") == 0)
    out = use_i128 ? get_base_i128(a[0]) : get_base(a[0]);
  else if (strcmp(kind, "get_exponent") == 0) out = get_exponent(a[0]);
  else if (strcmp(kind, "qmul") == 0)
    out = use_i128 ? qmul_i128(a[0], a[1]) : qmul(a[0], a[1]);
  else if (strcmp(kind, "qdiv") == 0)
    out = use_i128 ? qdiv_i128(a[0], a[1]) : qdiv(a[0], a[1]);
  else if (strcmp(kind, "get_price") == 0) out = get_price(a[0], a[1]);
  else if (strcmp(kind, "get_id") == 0) out = get_id(a[0], a[1]);
  else if (strcmp(kind, "get_id_rem") == 0) out = get_id_rem(a[0], a[1]);
  else if (strcmp(kind, "dec_to_q16") == 0)
    out = use_i128 ? dec_to_q16_i128(a[0]) : dec_to_q16(a[0]);
  else if (strcmp(kind, "dec_to_q16_rem") == 0) out = dec_to_q16_rem(a[0]);
  else if (strcmp(kind, "q16_to_dec") == 0)
    out = use_i128 ? q16_to_dec_i128(a[0]) : q16_to_dec(a[0]);
  else if (strcmp(kind, "q16_to_dec_rem") == 0) out = q16_to_dec_rem(a[0]);
  else if (strcmp(kind, "recon_dec_ok") == 0) out = recon_dec_ok(a[0]);
  else if (strcmp(kind, "recon_q16_ok") == 0) out = recon_q16_ok(a[0]);
  else if (strcmp(kind, "recon_id_ok") == 0) out = recon_id_ok(a[0], a[1]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
