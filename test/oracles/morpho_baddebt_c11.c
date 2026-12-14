/* Independent C11 oracle for Morpho Blue liquidate bad-debt leftover.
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
static const int64_t HOST_WAD = 1000000000000000000LL;

static int64_t amt_ok(int64_t a) { return a >= 0 && a <= 65535; }
static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b == 0) return 1;
  return a <= I64MAX / b;
}
static int64_t min_fn(int64_t a, int64_t b) { return a < b ? a : b; }
static int64_t should_fn(int64_t coll) {
  if (!amt_ok(coll)) return 0;
  return coll == 0;
}
static int64_t muldiv_up(int64_t x, int64_t y, int64_t d) {
  int64_t prod;
  if (x < 0 || y < 0 || d <= 0 || !mul_ok(x, y)) return 0;
  prod = x * y;
  if (prod > I64MAX - (d - 1)) return 0;
  return (prod + d - 1) / d;
}
static int64_t assets_up(int64_t shares, int64_t tba, int64_t tbs) {
  if (!amt_ok(shares) || !amt_ok(tba) || !amt_ok(tbs) || tbs == 0 || shares > tbs) return 0;
  return muldiv_up(shares, tba, tbs);
}
static int64_t apply_fn(int64_t coll, int64_t shares, int64_t tba, int64_t tbs, int64_t tsa) {
  int64_t assets;
  if (!amt_ok(coll) || !amt_ok(shares) || !amt_ok(tba) || !amt_ok(tbs) || !amt_ok(tsa)) return 0;
  if (tbs == 0 || shares > tbs) return 0;
  if (!should_fn(coll)) return 0;
  assets = min_fn(tba, assets_up(shares, tba, tbs));
  if (assets < 0 || assets > tba || assets > tsa) return 0;
  return assets;
}
static int64_t next_tba(int64_t tba, int64_t assets) {
  if (!amt_ok(tba) || !amt_ok(assets) || assets > tba) return 0;
  return tba - assets;
}
static int64_t next_tbs(int64_t tbs, int64_t shares) {
  if (!amt_ok(tbs) || !amt_ok(shares) || shares > tbs) return 0;
  return tbs - shares;
}
static int64_t next_tsa(int64_t tsa, int64_t assets) {
  if (!amt_ok(tsa) || !amt_ok(assets) || assets > tsa) return 0;
  return tsa - assets;
}
static int64_t recon(void) {
  if (should_fn(0) != 1) return 0;
  if (should_fn(1) != 0) return 0;
  if (assets_up(1000, 10000, 10000) != 1000) return 0;
  if (assets_up(1, 10000, 3000) != 4) return 0;
  if (assets_up(1000, 500, 10000) != 50) return 0;
  if (min_fn(10000, 4) != 4) return 0;
  if (apply_fn(0, 1000, 10000, 10000, 20000) != 1000) return 0;
  if (apply_fn(1, 1000, 10000, 10000, 20000) != 0) return 0;
  if (apply_fn(0, 1, 10000, 3000, 20000) != 4) return 0;
  if (next_tba(10000, 1000) != 9000) return 0;
  if (next_tsa(20000, 1000) != 19000) return 0;
  if (next_tbs(10000, 1000) != 9000) return 0;
  return 1;
}
static int64_t bd_gate(void) {
  if (apply_fn(0, 1000, 10000, 10000, 20000) != 1000) return 0;
  if (apply_fn(1, 1000, 10000, 10000, 20000) != 0) return 0;
  if (apply_fn(0, 1000, 10000, 10000, 500) != 0) return 0;
  if (apply_fn(0, 0, 10000, 10000, 20000) != 0) return 0;
  if (apply_fn(0, 1000, 1000, 1000, 10000) != 1000) return 0;
  if (assets_up(10001, 10000, 10000) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t amt_ok_i128(int64_t a) { return (__int128)a >= 0 && (__int128)a <= 65535; }
static int64_t mul_ok_i128(int64_t a, int64_t b) {
  if ((__int128)a < 0 || (__int128)b < 0) return 0;
  if ((__int128)b == 0) return 1;
  return (__int128)a <= (__int128)I64MAX / (__int128)b;
}
static int64_t min_i128(int64_t a, int64_t b) { return (__int128)a < (__int128)b ? a : b; }
static int64_t should_i128(int64_t coll) {
  if (!amt_ok_i128(coll)) return 0;
  return (__int128)coll == 0;
}
static int64_t muldiv_up_i128(int64_t x, int64_t y, int64_t d) {
  __int128 prod;
  if ((__int128)x < 0 || (__int128)y < 0 || (__int128)d <= 0 || !mul_ok_i128(x, y)) return 0;
  prod = (__int128)x * (__int128)y;
  if (prod > (__int128)I64MAX - ((__int128)d - 1)) return 0;
  return (int64_t)((prod + (__int128)d - 1) / (__int128)d);
}
static int64_t assets_up_i128(int64_t shares, int64_t tba, int64_t tbs) {
  if (!amt_ok_i128(shares) || !amt_ok_i128(tba) || !amt_ok_i128(tbs) || (__int128)tbs == 0 || (__int128)shares > (__int128)tbs)
    return 0;
  return muldiv_up_i128(shares, tba, tbs);
}
static int64_t apply_i128(int64_t coll, int64_t shares, int64_t tba, int64_t tbs, int64_t tsa) {
  int64_t assets;
  if (!amt_ok_i128(coll) || !amt_ok_i128(shares) || !amt_ok_i128(tba) || !amt_ok_i128(tbs) || !amt_ok_i128(tsa)) return 0;
  if ((__int128)tbs == 0 || (__int128)shares > (__int128)tbs) return 0;
  if (!should_i128(coll)) return 0;
  assets = min_i128(tba, assets_up_i128(shares, tba, tbs));
  if ((__int128)assets < 0 || (__int128)assets > (__int128)tba || (__int128)assets > (__int128)tsa) return 0;
  return assets;
}
static int64_t next_tba_i128(int64_t tba, int64_t assets) {
  if (!amt_ok_i128(tba) || !amt_ok_i128(assets) || (__int128)assets > (__int128)tba) return 0;
  return (int64_t)((__int128)tba - (__int128)assets);
}
static int64_t next_tbs_i128(int64_t tbs, int64_t shares) {
  if (!amt_ok_i128(tbs) || !amt_ok_i128(shares) || (__int128)shares > (__int128)tbs) return 0;
  return (int64_t)((__int128)tbs - (__int128)shares);
}
static int64_t next_tsa_i128(int64_t tsa, int64_t assets) {
  if (!amt_ok_i128(tsa) || !amt_ok_i128(assets) || (__int128)assets > (__int128)tsa) return 0;
  return (int64_t)((__int128)tsa - (__int128)assets);
}
static int64_t recon_i128(void) {
  if (should_i128(0) != 1) return 0;
  if (should_i128(1) != 0) return 0;
  if (assets_up_i128(1000, 10000, 10000) != 1000) return 0;
  if (assets_up_i128(1, 10000, 3000) != 4) return 0;
  if (assets_up_i128(1000, 500, 10000) != 50) return 0;
  if (min_i128(10000, 4) != 4) return 0;
  if (apply_i128(0, 1000, 10000, 10000, 20000) != 1000) return 0;
  if (apply_i128(1, 1000, 10000, 10000, 20000) != 0) return 0;
  if (apply_i128(0, 1, 10000, 3000, 20000) != 4) return 0;
  if (next_tba_i128(10000, 1000) != 9000) return 0;
  if (next_tsa_i128(20000, 1000) != 19000) return 0;
  if (next_tbs_i128(10000, 1000) != 9000) return 0;
  return 1;
}
static int64_t bd_gate_i128(void) {
  if (apply_i128(0, 1000, 10000, 10000, 20000) != 1000) return 0;
  if (apply_i128(1, 1000, 10000, 10000, 20000) != 0) return 0;
  if (apply_i128(0, 1000, 10000, 10000, 500) != 0) return 0;
  if (apply_i128(0, 0, 10000, 10000, 20000) != 0) return 0;
  if (apply_i128(0, 1000, 1000, 1000, 10000) != 1000) return 0;
  if (assets_up_i128(10001, 10000, 10000) != 0) return 0;
  return 1;
}
#else
static int64_t amt_ok_i128(int64_t a) { return amt_ok(a); }
static int64_t mul_ok_i128(int64_t a, int64_t b) { return mul_ok(a, b); }
static int64_t min_i128(int64_t a, int64_t b) { return min_fn(a, b); }
static int64_t should_i128(int64_t coll) { return should_fn(coll); }
static int64_t muldiv_up_i128(int64_t x, int64_t y, int64_t d) { return muldiv_up(x, y, d); }
static int64_t assets_up_i128(int64_t shares, int64_t tba, int64_t tbs) { return assets_up(shares, tba, tbs); }
static int64_t apply_i128(int64_t coll, int64_t shares, int64_t tba, int64_t tbs, int64_t tsa) {
  return apply_fn(coll, shares, tba, tbs, tsa);
}
static int64_t next_tba_i128(int64_t tba, int64_t assets) { return next_tba(tba, assets); }
static int64_t next_tbs_i128(int64_t tbs, int64_t shares) { return next_tbs(tbs, shares); }
static int64_t next_tsa_i128(int64_t tsa, int64_t assets) { return next_tsa(tsa, assets); }
static int64_t recon_i128(void) { return recon(); }
static int64_t bd_gate_i128(void) { return bd_gate(); }
#endif

static int selftest(void) {
  if (should_fn(0) != 1) return 1;
  if (should_fn(1) != 0) return 1;
  if (should_fn(100) != 0) return 1;
  if (assets_up(1000, 10000, 10000) != 1000) return 1;
  if (assets_up(1, 10000, 3000) != 4) return 1;
  if (assets_up(1000, 500, 10000) != 50) return 1;
  if (assets_up(3, 10, 3) != 10) return 1;
  if (assets_up(0, 10000, 10000) != 0) return 1;
  if (assets_up(10001, 10000, 10000) != 0) return 1;
  if (min_fn(10000, 4) != 4) return 1;
  if (apply_fn(0, 1000, 10000, 10000, 20000) != 1000) return 1;
  if (apply_fn(1, 1000, 10000, 10000, 20000) != 0) return 1;
  if (apply_fn(0, 1, 10000, 3000, 20000) != 4) return 1;
  if (apply_fn(0, 1000, 10000, 10000, 500) != 0) return 1;
  if (apply_fn(0, 0, 10000, 10000, 20000) != 0) return 1;
  if (apply_fn(0, 1000, 1000, 1000, 10000) != 1000) return 1;
  if (apply_fn(0, 1000, 500, 10000, 20000) != 50) return 1;
  if (next_tba(10000, 1000) != 9000) return 1;
  if (next_tsa(20000, 1000) != 19000) return 1;
  if (next_tbs(10000, 1000) != 9000) return 1;
  if (apply_fn(0, 1000, 10000, 10000, HOST_WAD) != 0) return 1;
  if (apply_fn(HOST_WAD, 1000, 10000, 10000, 20000) != 0) return 1;
  if (should_fn(I64MIN) != 0) return 1;
  if (assets_up(I64MIN, 10000, 10000) != 0) return 1;
  if (apply_i128(0, 1000, 10000, 10000, 20000) != 1000) return 1;
  if (assets_up_i128(1, 10000, 3000) != 4) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (bd_gate() != 1 || bd_gate_i128() != 1) return 1;
  (void)I64MAX;
  (void)mul_ok_i128;
  (void)muldiv_up_i128;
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
  if (strcmp(kind, "amt_ok") == 0)
    out = use_i128 ? amt_ok_i128(a[0]) : amt_ok(a[0]);
  else if (strcmp(kind, "min") == 0)
    out = use_i128 ? min_i128(a[0], a[1]) : min_fn(a[0], a[1]);
  else if (strcmp(kind, "should") == 0)
    out = use_i128 ? should_i128(a[0]) : should_fn(a[0]);
  else if (strcmp(kind, "muldiv_up") == 0)
    out = use_i128 ? muldiv_up_i128(a[0], a[1], a[2]) : muldiv_up(a[0], a[1], a[2]);
  else if (strcmp(kind, "assets_up") == 0)
    out = use_i128 ? assets_up_i128(a[0], a[1], a[2]) : assets_up(a[0], a[1], a[2]);
  else if (strcmp(kind, "apply") == 0)
    out = use_i128 ? apply_i128(a[0], a[1], a[2], a[3], a[4]) : apply_fn(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "next_tba") == 0)
    out = use_i128 ? next_tba_i128(a[0], a[1]) : next_tba(a[0], a[1]);
  else if (strcmp(kind, "next_tbs") == 0)
    out = use_i128 ? next_tbs_i128(a[0], a[1]) : next_tbs(a[0], a[1]);
  else if (strcmp(kind, "next_tsa") == 0)
    out = use_i128 ? next_tsa_i128(a[0], a[1]) : next_tsa(a[0], a[1]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "bd_gate") == 0)
    out = use_i128 ? bd_gate_i128() : bd_gate();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
