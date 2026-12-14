/* Independent C11 oracle for Morpho Blue liquidate leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t WAD = 10000;
static const int64_t CURSOR = 3000;
static const int64_t MAXLIF = 11500;
static const int64_t SCALE = 10000;
static const int64_t HOST_WAD = 1000000000000000000LL;

static int64_t wad_ok(int64_t x) { return x >= 0 && x <= WAD; }
static int64_t lltv_ok(int64_t lltv) { return lltv >= 0 && lltv < WAD; }
static int64_t price_ok(int64_t p) { return p > 0 && p <= 65535; }
static int64_t amt_ok(int64_t a) { return a >= 0 && a <= 65535; }
static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b == 0) return 1;
  return a <= I64MAX / b;
}
static int64_t min_fn(int64_t a, int64_t b) { return a < b ? a : b; }
static int64_t wmul(int64_t x, int64_t y) {
  if (!amt_ok(x) || y < 0 || y > 65535 || !mul_ok(x, y)) return 0;
  return (x * y) / WAD;
}
static int64_t wdiv(int64_t x, int64_t y) {
  if (x < 0 || y <= 0 || !mul_ok(x, WAD)) return 0;
  return (x * WAD) / y;
}
static int64_t muldiv(int64_t x, int64_t y, int64_t d) {
  if (x < 0 || y < 0 || d <= 0 || !mul_ok(x, y)) return 0;
  return (x * y) / d;
}
static int64_t inner_fn(int64_t lltv) {
  if (!lltv_ok(lltv)) return 0;
  return wmul(CURSOR, WAD - lltv);
}
static int64_t denom_fn(int64_t lltv) {
  int64_t inn;
  if (!lltv_ok(lltv)) return 0;
  inn = inner_fn(lltv);
  if (inn > WAD) return 0;
  return WAD - inn;
}
static int64_t raw_fn(int64_t lltv) {
  int64_t den = denom_fn(lltv);
  if (den <= 0) return 0;
  return wdiv(WAD, den);
}
static int64_t lif_fn(int64_t lltv) {
  int64_t raw;
  if (!lltv_ok(lltv)) return 0;
  raw = raw_fn(lltv);
  if (raw <= 0) return 0;
  return min_fn(MAXLIF, raw);
}
static int64_t quoted_fn(int64_t coll, int64_t price) {
  if (!amt_ok(coll) || !price_ok(price)) return 0;
  return muldiv(coll, price, SCALE);
}
static int64_t maxb_fn(int64_t coll, int64_t price, int64_t lltv) {
  if (!lltv_ok(lltv)) return 0;
  return wmul(quoted_fn(coll, price), lltv);
}
static int64_t healthy_fn(int64_t coll, int64_t price, int64_t lltv, int64_t borrowed) {
  int64_t maxb;
  if (borrowed < 0) return 0;
  if (borrowed == 0) return 1;
  if (!amt_ok(borrowed)) return 0;
  maxb = maxb_fn(coll, price, lltv);
  return maxb >= borrowed;
}
static int64_t bonus_fn(int64_t repaid, int64_t lif) {
  if (!amt_ok(repaid) || repaid == 0 || lif <= 0) return 0;
  return wmul(repaid, lif);
}
static int64_t seize_fn(int64_t repaid, int64_t lltv, int64_t price) {
  int64_t lif, bonus;
  if (!price_ok(price)) return 0;
  lif = lif_fn(lltv);
  if (lif <= 0) return 0;
  bonus = bonus_fn(repaid, lif);
  if (bonus <= 0) return 0;
  return muldiv(bonus, SCALE, price);
}
static int64_t apply_fn(int64_t coll, int64_t price, int64_t lltv, int64_t borrowed, int64_t repaid) {
  int64_t seized;
  if (!amt_ok(coll) || !price_ok(price) || !lltv_ok(lltv) || !amt_ok(repaid) || repaid == 0) return 0;
  if (healthy_fn(coll, price, lltv, borrowed)) return 0;
  seized = seize_fn(repaid, lltv, price);
  if (seized <= 0 || seized > coll) return 0;
  return seized;
}
static int64_t recon(void) {
  if (lif_fn(0) != 11500) return 0;
  if (lif_fn(8600) != 10438) return 0;
  if (lif_fn(9150) != 10261) return 0;
  if (inner_fn(8600) != 420) return 0;
  if (denom_fn(8600) != 9580) return 0;
  if (quoted_fn(1000, 10000) != 1000) return 0;
  if (maxb_fn(1000, 10000, 8600) != 860) return 0;
  if (healthy_fn(1000, 10000, 8600, 860) != 1) return 0;
  if (healthy_fn(1000, 10000, 8600, 861) != 0) return 0;
  if (seize_fn(1000, 8600, 10000) != 1043) return 0;
  if (apply_fn(2000, 10000, 8600, 1721, 1000) != 1043) return 0;
  return 1;
}
static int64_t liq_gate(void) {
  if (apply_fn(2000, 10000, 8600, 1721, 1000) != 1043) return 0;
  if (apply_fn(1000, 10000, 8600, 860, 1000) != 0) return 0;
  if (apply_fn(100, 10000, 8600, 861, 1000) != 0) return 0;
  if (apply_fn(2000, 10000, 8600, 0, 1000) != 0) return 0;
  if (lif_fn(10000) != 0) return 0;
  if (lif_fn(9999) != 10000) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t wad_ok_i128(int64_t x) { return (__int128)x >= 0 && (__int128)x <= (__int128)WAD; }
static int64_t lltv_ok_i128(int64_t lltv) { return (__int128)lltv >= 0 && (__int128)lltv < (__int128)WAD; }
static int64_t price_ok_i128(int64_t p) { return (__int128)p > 0 && (__int128)p <= 65535; }
static int64_t amt_ok_i128(int64_t a) { return (__int128)a >= 0 && (__int128)a <= 65535; }
static int64_t mul_ok_i128(int64_t a, int64_t b) {
  if ((__int128)a < 0 || (__int128)b < 0) return 0;
  if ((__int128)b == 0) return 1;
  return (__int128)a <= (__int128)I64MAX / (__int128)b;
}
static int64_t min_i128(int64_t a, int64_t b) { return (__int128)a < (__int128)b ? a : b; }
static int64_t wmul_i128(int64_t x, int64_t y) {
  if (!amt_ok_i128(x) || (__int128)y < 0 || (__int128)y > 65535 || !mul_ok_i128(x, y)) return 0;
  return (int64_t)(((__int128)x * (__int128)y) / (__int128)WAD);
}
static int64_t wdiv_i128(int64_t x, int64_t y) {
  if ((__int128)x < 0 || (__int128)y <= 0 || !mul_ok_i128(x, WAD)) return 0;
  return (int64_t)(((__int128)x * (__int128)WAD) / (__int128)y);
}
static int64_t muldiv_i128(int64_t x, int64_t y, int64_t d) {
  if ((__int128)x < 0 || (__int128)y < 0 || (__int128)d <= 0 || !mul_ok_i128(x, y)) return 0;
  return (int64_t)(((__int128)x * (__int128)y) / (__int128)d);
}
static int64_t inner_i128(int64_t lltv) {
  if (!lltv_ok_i128(lltv)) return 0;
  return wmul_i128(CURSOR, (int64_t)((__int128)WAD - (__int128)lltv));
}
static int64_t denom_i128(int64_t lltv) {
  int64_t inn;
  if (!lltv_ok_i128(lltv)) return 0;
  inn = inner_i128(lltv);
  if ((__int128)inn > (__int128)WAD) return 0;
  return (int64_t)((__int128)WAD - (__int128)inn);
}
static int64_t raw_i128(int64_t lltv) {
  int64_t den = denom_i128(lltv);
  if ((__int128)den <= 0) return 0;
  return wdiv_i128(WAD, den);
}
static int64_t lif_i128(int64_t lltv) {
  int64_t raw;
  if (!lltv_ok_i128(lltv)) return 0;
  raw = raw_i128(lltv);
  if ((__int128)raw <= 0) return 0;
  return min_i128(MAXLIF, raw);
}
static int64_t quoted_i128(int64_t coll, int64_t price) {
  if (!amt_ok_i128(coll) || !price_ok_i128(price)) return 0;
  return muldiv_i128(coll, price, SCALE);
}
static int64_t maxb_i128(int64_t coll, int64_t price, int64_t lltv) {
  if (!lltv_ok_i128(lltv)) return 0;
  return wmul_i128(quoted_i128(coll, price), lltv);
}
static int64_t healthy_i128(int64_t coll, int64_t price, int64_t lltv, int64_t borrowed) {
  int64_t maxb;
  if ((__int128)borrowed < 0) return 0;
  if ((__int128)borrowed == 0) return 1;
  if (!amt_ok_i128(borrowed)) return 0;
  maxb = maxb_i128(coll, price, lltv);
  return (__int128)maxb >= (__int128)borrowed;
}
static int64_t bonus_i128(int64_t repaid, int64_t lif) {
  if (!amt_ok_i128(repaid) || (__int128)repaid == 0 || (__int128)lif <= 0) return 0;
  return wmul_i128(repaid, lif);
}
static int64_t seize_i128(int64_t repaid, int64_t lltv, int64_t price) {
  int64_t lif, bonus;
  if (!price_ok_i128(price)) return 0;
  lif = lif_i128(lltv);
  if ((__int128)lif <= 0) return 0;
  bonus = bonus_i128(repaid, lif);
  if ((__int128)bonus <= 0) return 0;
  return muldiv_i128(bonus, SCALE, price);
}
static int64_t apply_i128(int64_t coll, int64_t price, int64_t lltv, int64_t borrowed, int64_t repaid) {
  int64_t seized;
  if (!amt_ok_i128(coll) || !price_ok_i128(price) || !lltv_ok_i128(lltv) || !amt_ok_i128(repaid) || (__int128)repaid == 0)
    return 0;
  if (healthy_i128(coll, price, lltv, borrowed)) return 0;
  seized = seize_i128(repaid, lltv, price);
  if ((__int128)seized <= 0 || (__int128)seized > (__int128)coll) return 0;
  return seized;
}
static int64_t recon_i128(void) {
  if (lif_i128(0) != 11500) return 0;
  if (lif_i128(8600) != 10438) return 0;
  if (lif_i128(9150) != 10261) return 0;
  if (inner_i128(8600) != 420) return 0;
  if (denom_i128(8600) != 9580) return 0;
  if (quoted_i128(1000, 10000) != 1000) return 0;
  if (maxb_i128(1000, 10000, 8600) != 860) return 0;
  if (healthy_i128(1000, 10000, 8600, 860) != 1) return 0;
  if (healthy_i128(1000, 10000, 8600, 861) != 0) return 0;
  if (seize_i128(1000, 8600, 10000) != 1043) return 0;
  if (apply_i128(2000, 10000, 8600, 1721, 1000) != 1043) return 0;
  return 1;
}
static int64_t liq_gate_i128(void) {
  if (apply_i128(2000, 10000, 8600, 1721, 1000) != 1043) return 0;
  if (apply_i128(1000, 10000, 8600, 860, 1000) != 0) return 0;
  if (apply_i128(100, 10000, 8600, 861, 1000) != 0) return 0;
  if (apply_i128(2000, 10000, 8600, 0, 1000) != 0) return 0;
  if (lif_i128(10000) != 0) return 0;
  if (lif_i128(9999) != 10000) return 0;
  return 1;
}
#else
static int64_t wad_ok_i128(int64_t x) { return wad_ok(x); }
static int64_t lltv_ok_i128(int64_t lltv) { return lltv_ok(lltv); }
static int64_t price_ok_i128(int64_t p) { return price_ok(p); }
static int64_t amt_ok_i128(int64_t a) { return amt_ok(a); }
static int64_t mul_ok_i128(int64_t a, int64_t b) { return mul_ok(a, b); }
static int64_t min_i128(int64_t a, int64_t b) { return min_fn(a, b); }
static int64_t wmul_i128(int64_t x, int64_t y) { return wmul(x, y); }
static int64_t wdiv_i128(int64_t x, int64_t y) { return wdiv(x, y); }
static int64_t muldiv_i128(int64_t x, int64_t y, int64_t d) { return muldiv(x, y, d); }
static int64_t inner_i128(int64_t lltv) { return inner_fn(lltv); }
static int64_t denom_i128(int64_t lltv) { return denom_fn(lltv); }
static int64_t raw_i128(int64_t lltv) { return raw_fn(lltv); }
static int64_t lif_i128(int64_t lltv) { return lif_fn(lltv); }
static int64_t quoted_i128(int64_t coll, int64_t price) { return quoted_fn(coll, price); }
static int64_t maxb_i128(int64_t coll, int64_t price, int64_t lltv) { return maxb_fn(coll, price, lltv); }
static int64_t healthy_i128(int64_t coll, int64_t price, int64_t lltv, int64_t borrowed) { return healthy_fn(coll, price, lltv, borrowed); }
static int64_t bonus_i128(int64_t repaid, int64_t lif) { return bonus_fn(repaid, lif); }
static int64_t seize_i128(int64_t repaid, int64_t lltv, int64_t price) { return seize_fn(repaid, lltv, price); }
static int64_t apply_i128(int64_t coll, int64_t price, int64_t lltv, int64_t borrowed, int64_t repaid) { return apply_fn(coll, price, lltv, borrowed, repaid); }
static int64_t recon_i128(void) { return recon(); }
static int64_t liq_gate_i128(void) { return liq_gate(); }
#endif

static int selftest(void) {
  if (lif_fn(0) != 11500) return 1;
  if (lif_fn(7700) != 10741) return 1;
  if (lif_fn(8600) != 10438) return 1;
  if (lif_fn(9150) != 10261) return 1;
  if (lif_fn(9450) != 10167) return 1;
  if (lif_fn(9650) != 10106) return 1;
  if (lif_fn(9999) != 10000) return 1;
  if (lif_fn(10000) != 0) return 1;
  if (inner_fn(8600) != 420) return 1;
  if (inner_fn(9999) != 0) return 1;
  if (denom_fn(8600) != 9580) return 1;
  if (raw_fn(0) != 14285) return 1;
  if (quoted_fn(1000, 10000) != 1000) return 1;
  if (maxb_fn(1000, 10000, 8600) != 860) return 1;
  if (healthy_fn(1000, 10000, 8600, 860) != 1) return 1;
  if (healthy_fn(1000, 10000, 8600, 861) != 0) return 1;
  if (healthy_fn(1000, 10000, 8600, 0) != 1) return 1;
  if (bonus_fn(1000, 10438) != 1043) return 1;
  if (seize_fn(1000, 8600, 10000) != 1043) return 1;
  if (apply_fn(2000, 10000, 8600, 1721, 1000) != 1043) return 1;
  if (apply_fn(1000, 10000, 8600, 860, 1000) != 0) return 1;
  if (apply_fn(100, 10000, 8600, 861, 1000) != 0) return 1;
  if (apply_fn(2000, 10000, 8600, 0, 1000) != 0) return 1;
  if (apply_fn(2000, 0, 8600, 861, 1000) != 0) return 1;
  if (apply_fn(2000, 10000, 8600, 1721, HOST_WAD) != 0) return 1;
  if (apply_fn(HOST_WAD, 10000, 8600, 861, 1000) != 0) return 1;
  if (lif_fn(I64MIN) != 0) return 1;
  if (wmul(10000, 10000) != 10000) return 1;
  if (lif_i128(8600) != 10438) return 1;
  if (apply_i128(2000, 10000, 8600, 1721, 1000) != 1043) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (liq_gate() != 1 || liq_gate_i128() != 1) return 1;
  (void)I64MAX;
  (void)wad_ok;
  (void)wad_ok_i128;
  (void)mul_ok_i128;
  (void)min_i128;
  (void)wdiv_i128;
  (void)raw_i128;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) { return strtoll(s, NULL, 10); }

int main(int argc, char **argv) {
  const char *kind;
  int use_i128 = 0;
  int i;
  int64_t a[8] = {0, 0, 0, 0, 0, 0, 0, 0};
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
  if (strcmp(kind, "wad_ok") == 0)
    out = use_i128 ? wad_ok_i128(a[0]) : wad_ok(a[0]);
  else if (strcmp(kind, "lltv_ok") == 0)
    out = use_i128 ? lltv_ok_i128(a[0]) : lltv_ok(a[0]);
  else if (strcmp(kind, "min") == 0)
    out = use_i128 ? min_i128(a[0], a[1]) : min_fn(a[0], a[1]);
  else if (strcmp(kind, "wmul") == 0)
    out = use_i128 ? wmul_i128(a[0], a[1]) : wmul(a[0], a[1]);
  else if (strcmp(kind, "wdiv") == 0)
    out = use_i128 ? wdiv_i128(a[0], a[1]) : wdiv(a[0], a[1]);
  else if (strcmp(kind, "muldiv") == 0)
    out = use_i128 ? muldiv_i128(a[0], a[1], a[2]) : muldiv(a[0], a[1], a[2]);
  else if (strcmp(kind, "inner") == 0)
    out = use_i128 ? inner_i128(a[0]) : inner_fn(a[0]);
  else if (strcmp(kind, "denom") == 0)
    out = use_i128 ? denom_i128(a[0]) : denom_fn(a[0]);
  else if (strcmp(kind, "raw") == 0)
    out = use_i128 ? raw_i128(a[0]) : raw_fn(a[0]);
  else if (strcmp(kind, "lif") == 0)
    out = use_i128 ? lif_i128(a[0]) : lif_fn(a[0]);
  else if (strcmp(kind, "quoted") == 0)
    out = use_i128 ? quoted_i128(a[0], a[1]) : quoted_fn(a[0], a[1]);
  else if (strcmp(kind, "maxb") == 0)
    out = use_i128 ? maxb_i128(a[0], a[1], a[2]) : maxb_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "healthy") == 0)
    out = use_i128 ? healthy_i128(a[0], a[1], a[2], a[3]) : healthy_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "bonus") == 0)
    out = use_i128 ? bonus_i128(a[0], a[1]) : bonus_fn(a[0], a[1]);
  else if (strcmp(kind, "seize") == 0)
    out = use_i128 ? seize_i128(a[0], a[1], a[2]) : seize_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "apply") == 0)
    out = use_i128 ? apply_i128(a[0], a[1], a[2], a[3], a[4]) : apply_fn(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "liq_gate") == 0)
    out = use_i128 ? liq_gate_i128() : liq_gate();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
