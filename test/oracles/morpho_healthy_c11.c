/* Independent C11 oracle for Morpho Blue _isHealthy leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * shares leftover of borrowShares; tba/tbs leftover of totals without VIRTUAL;
 * coll leftover of collateral; price leftover of IOracle.price as an argument.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t HOST_WAD = 1000000000000000000LL;

static int64_t amt_ok(int64_t a) {
  if (a < 0) return 0;
  if (a > 65535) return 0;
  return 1;
}
static int64_t price_ok(int64_t p) {
  if (p <= 0) return 0;
  if (p > 65535) return 0;
  return 1;
}
static int64_t lltv_ok(int64_t lltv) {
  if (lltv < 0) return 0;
  if (lltv >= 10000) return 0;
  return 1;
}
static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0) return 0;
  if (b < 0) return 0;
  if (b == 0) return 1;
  if (a > I64MAX / b) return 0;
  return 1;
}
static int64_t zero_fn(int64_t shares) {
  if (shares < 0) return 0;
  return shares == 0;
}
static int64_t needs_oracle(int64_t shares) {
  if (shares < 0) return 0;
  return shares != 0;
}
static int64_t assets_up(int64_t shares, int64_t tba, int64_t tbs) {
  int64_t prod;
  if (!amt_ok(shares) || !amt_ok(tba) || !amt_ok(tbs) || tbs == 0) return 0;
  if (!mul_ok(shares, tba)) return 0;
  prod = shares * tba;
  if (prod > I64MAX - (tbs - 1)) return 0;
  return (prod + tbs - 1) / tbs;
}
static int64_t quoted_fn(int64_t coll, int64_t price) {
  if (!amt_ok(coll) || !price_ok(price) || !mul_ok(coll, price)) return 0;
  return (coll * price) / 10000;
}
static int64_t maxb_fn(int64_t coll, int64_t price, int64_t lltv) {
  int64_t q;
  if (!lltv_ok(lltv)) return 0;
  q = quoted_fn(coll, price);
  if (!mul_ok(q, lltv)) return 0;
  return (q * lltv) / 10000;
}
static int64_t healthy4(int64_t coll, int64_t price, int64_t lltv, int64_t shares, int64_t tba, int64_t tbs) {
  int64_t borrowed;
  int64_t maxb;
  if (!amt_ok(coll) || !price_ok(price) || !lltv_ok(lltv) || !amt_ok(shares) || tbs <= 0) return 0;
  borrowed = assets_up(shares, tba, tbs);
  if (shares > 0 && borrowed <= 0) return 0;
  maxb = maxb_fn(coll, price, lltv);
  return maxb >= borrowed;
}
static int64_t healthy3(int64_t coll, int64_t price, int64_t lltv, int64_t shares, int64_t tba, int64_t tbs) {
  if (shares < 0) return 0;
  if (shares == 0) return 1;
  return healthy4(coll, price, lltv, shares, tba, tbs);
}
static int64_t view_fn(void) { return 1; }
static int64_t seize_fn(void) { return 0; }
static int64_t invert_fn(void) { return 0; }
static int64_t anyone_ok(void) { return 1; }
static int64_t owner_ok(void) { return 0; }
static int64_t oracle_fn(void) { return 0; }
static int64_t wad_fn(void) { return 10000; }
static int64_t scale_fn(void) { return 10000; }
static int64_t recon(void) {
  if (zero_fn(0) != 1) return 0;
  if (zero_fn(1) != 0) return 0;
  if (needs_oracle(0) != 0) return 0;
  if (needs_oracle(1) != 1) return 0;
  if (assets_up(1000, 20000, 20000) != 1000) return 0;
  if (assets_up(1, 20000, 3000) != 7) return 0;
  if (quoted_fn(1000, 10000) != 1000) return 0;
  if (maxb_fn(1000, 10000, 8600) != 860) return 0;
  if (maxb_fn(8, 10000, 8600) != 6) return 0;
  if (healthy4(1000, 10000, 8600, 860, 20000, 20000) != 1) return 0;
  if (healthy4(1000, 10000, 8600, 861, 20000, 20000) != 0) return 0;
  if (healthy4(8, 10000, 8600, 1, 20000, 3000) != 0) return 0;
  if (healthy3(0, 0, 0, 0, 0, 0) != 1) return 0;
  if (view_fn() != 1) return 0;
  if (seize_fn() != 0) return 0;
  if (invert_fn() != 0) return 0;
  if (anyone_ok() != 1) return 0;
  if (owner_ok() != 0) return 0;
  if (oracle_fn() != 0) return 0;
  return 1;
}
static int64_t gate_fn(void) {
  int64_t h_eq = healthy4(1000, 10000, 8600, 860, 20000, 20000);
  int64_t h_over = healthy4(1000, 10000, 8600, 861, 20000, 20000);
  int64_t h_dust = healthy4(8, 10000, 8600, 1, 20000, 3000);
  int64_t h_okdust = healthy4(1000, 10000, 8600, 1, 20000, 3000);
  int64_t z3 = healthy3(0, 0, 0, 0, 0, 0);
  if (zero_fn(0) != 1) return 0;
  if (needs_oracle(0) != 0) return 0;
  if (assets_up(1, 20000, 3000) != 7) return 0;
  if (maxb_fn(8, 10000, 8600) != 6) return 0;
  if (h_eq != 1) return 0;
  if (h_over != 0) return 0;
  if (h_dust != 0) return 0;
  if (h_okdust != 1) return 0;
  if (z3 != 1) return 0;
  if (healthy3(1000, 10000, 8600, 861, 20000, 20000) != 0) return 0;
  if (seize_fn() != 0) return 0;
  if (invert_fn() != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t amt_ok_i128(int64_t a) {
  if ((__int128)a < 0) return 0;
  if ((__int128)a > 65535) return 0;
  return 1;
}
static int64_t price_ok_i128(int64_t p) {
  if ((__int128)p <= 0) return 0;
  if ((__int128)p > 65535) return 0;
  return 1;
}
static int64_t lltv_ok_i128(int64_t lltv) {
  if ((__int128)lltv < 0) return 0;
  if ((__int128)lltv >= 10000) return 0;
  return 1;
}
static int64_t mul_ok_i128(int64_t a, int64_t b) {
  if ((__int128)a < 0 || (__int128)b < 0) return 0;
  if ((__int128)b == 0) return 1;
  if ((__int128)a > (__int128)I64MAX / (__int128)b) return 0;
  return 1;
}
static int64_t zero_i128(int64_t shares) {
  if ((__int128)shares < 0) return 0;
  return (__int128)shares == 0;
}
static int64_t needs_oracle_i128(int64_t shares) {
  if ((__int128)shares < 0) return 0;
  return (__int128)shares != 0;
}
static int64_t assets_up_i128(int64_t shares, int64_t tba, int64_t tbs) {
  __int128 prod;
  if (!amt_ok_i128(shares) || !amt_ok_i128(tba) || !amt_ok_i128(tbs) || (__int128)tbs == 0) return 0;
  if (!mul_ok_i128(shares, tba)) return 0;
  prod = (__int128)shares * (__int128)tba;
  if (prod > (__int128)I64MAX - ((__int128)tbs - 1)) return 0;
  return (int64_t)((prod + (__int128)tbs - 1) / (__int128)tbs);
}
static int64_t quoted_i128(int64_t coll, int64_t price) {
  if (!amt_ok_i128(coll) || !price_ok_i128(price) || !mul_ok_i128(coll, price)) return 0;
  return (int64_t)(((__int128)coll * (__int128)price) / 10000);
}
static int64_t maxb_i128(int64_t coll, int64_t price, int64_t lltv) {
  int64_t q;
  if (!lltv_ok_i128(lltv)) return 0;
  q = quoted_i128(coll, price);
  if (!mul_ok_i128(q, lltv)) return 0;
  return (int64_t)(((__int128)q * (__int128)lltv) / 10000);
}
static int64_t healthy4_i128(int64_t coll, int64_t price, int64_t lltv, int64_t shares, int64_t tba, int64_t tbs) {
  int64_t borrowed;
  int64_t maxb;
  if (!amt_ok_i128(coll) || !price_ok_i128(price) || !lltv_ok_i128(lltv) || !amt_ok_i128(shares) || (__int128)tbs <= 0)
    return 0;
  borrowed = assets_up_i128(shares, tba, tbs);
  if ((__int128)shares > 0 && (__int128)borrowed <= 0) return 0;
  maxb = maxb_i128(coll, price, lltv);
  return (__int128)maxb >= (__int128)borrowed;
}
static int64_t healthy3_i128(int64_t coll, int64_t price, int64_t lltv, int64_t shares, int64_t tba, int64_t tbs) {
  if ((__int128)shares < 0) return 0;
  if ((__int128)shares == 0) return 1;
  return healthy4_i128(coll, price, lltv, shares, tba, tbs);
}
static int64_t view_i128(void) { return 1; }
static int64_t seize_i128(void) { return 0; }
static int64_t invert_i128(void) { return 0; }
static int64_t anyone_ok_i128(void) { return 1; }
static int64_t owner_ok_i128(void) { return 0; }
static int64_t oracle_i128(void) { return 0; }
static int64_t wad_i128(void) { return 10000; }
static int64_t scale_i128(void) { return 10000; }
static int64_t recon_i128(void) {
  if (zero_i128(0) != 1) return 0;
  if (zero_i128(1) != 0) return 0;
  if (needs_oracle_i128(0) != 0) return 0;
  if (needs_oracle_i128(1) != 1) return 0;
  if (assets_up_i128(1000, 20000, 20000) != 1000) return 0;
  if (assets_up_i128(1, 20000, 3000) != 7) return 0;
  if (quoted_i128(1000, 10000) != 1000) return 0;
  if (maxb_i128(1000, 10000, 8600) != 860) return 0;
  if (maxb_i128(8, 10000, 8600) != 6) return 0;
  if (healthy4_i128(1000, 10000, 8600, 860, 20000, 20000) != 1) return 0;
  if (healthy4_i128(1000, 10000, 8600, 861, 20000, 20000) != 0) return 0;
  if (healthy4_i128(8, 10000, 8600, 1, 20000, 3000) != 0) return 0;
  if (healthy3_i128(0, 0, 0, 0, 0, 0) != 1) return 0;
  if (view_i128() != 1) return 0;
  if (seize_i128() != 0) return 0;
  if (invert_i128() != 0) return 0;
  if (anyone_ok_i128() != 1) return 0;
  if (owner_ok_i128() != 0) return 0;
  if (oracle_i128() != 0) return 0;
  return 1;
}
static int64_t gate_i128(void) {
  int64_t h_eq = healthy4_i128(1000, 10000, 8600, 860, 20000, 20000);
  int64_t h_over = healthy4_i128(1000, 10000, 8600, 861, 20000, 20000);
  int64_t h_dust = healthy4_i128(8, 10000, 8600, 1, 20000, 3000);
  int64_t h_okdust = healthy4_i128(1000, 10000, 8600, 1, 20000, 3000);
  int64_t z3 = healthy3_i128(0, 0, 0, 0, 0, 0);
  if (zero_i128(0) != 1) return 0;
  if (needs_oracle_i128(0) != 0) return 0;
  if (assets_up_i128(1, 20000, 3000) != 7) return 0;
  if (maxb_i128(8, 10000, 8600) != 6) return 0;
  if (h_eq != 1) return 0;
  if (h_over != 0) return 0;
  if (h_dust != 0) return 0;
  if (h_okdust != 1) return 0;
  if (z3 != 1) return 0;
  if (healthy3_i128(1000, 10000, 8600, 861, 20000, 20000) != 0) return 0;
  if (seize_i128() != 0) return 0;
  if (invert_i128() != 0) return 0;
  return 1;
}
#else
static int64_t amt_ok_i128(int64_t a) { return amt_ok(a); }
static int64_t price_ok_i128(int64_t p) { return price_ok(p); }
static int64_t lltv_ok_i128(int64_t lltv) { return lltv_ok(lltv); }
static int64_t mul_ok_i128(int64_t a, int64_t b) { return mul_ok(a, b); }
static int64_t zero_i128(int64_t shares) { return zero_fn(shares); }
static int64_t needs_oracle_i128(int64_t shares) { return needs_oracle(shares); }
static int64_t assets_up_i128(int64_t shares, int64_t tba, int64_t tbs) { return assets_up(shares, tba, tbs); }
static int64_t quoted_i128(int64_t coll, int64_t price) { return quoted_fn(coll, price); }
static int64_t maxb_i128(int64_t coll, int64_t price, int64_t lltv) { return maxb_fn(coll, price, lltv); }
static int64_t healthy4_i128(int64_t coll, int64_t price, int64_t lltv, int64_t shares, int64_t tba, int64_t tbs) {
  return healthy4(coll, price, lltv, shares, tba, tbs);
}
static int64_t healthy3_i128(int64_t coll, int64_t price, int64_t lltv, int64_t shares, int64_t tba, int64_t tbs) {
  return healthy3(coll, price, lltv, shares, tba, tbs);
}
static int64_t view_i128(void) { return view_fn(); }
static int64_t seize_i128(void) { return seize_fn(); }
static int64_t invert_i128(void) { return invert_fn(); }
static int64_t anyone_ok_i128(void) { return anyone_ok(); }
static int64_t owner_ok_i128(void) { return owner_ok(); }
static int64_t oracle_i128(void) { return oracle_fn(); }
static int64_t wad_i128(void) { return wad_fn(); }
static int64_t scale_i128(void) { return scale_fn(); }
static int64_t recon_i128(void) { return recon(); }
static int64_t gate_i128(void) { return gate_fn(); }
#endif

static int selftest(void) {
  if (zero_fn(0) != 1) return 1;
  if (zero_fn(1) != 0) return 1;
  if (zero_fn(I64MIN) != 0) return 1;
  if (needs_oracle(0) != 0) return 1;
  if (needs_oracle(1) != 1) return 1;
  if (assets_up(1000, 20000, 20000) != 1000) return 1;
  if (assets_up(1, 20000, 3000) != 7) return 1;
  if (assets_up(1, 20000, 20000) != 1) return 1;
  if (assets_up(0, 20000, 20000) != 0) return 1;
  if (assets_up(1, 20000, 0) != 0) return 1;
  if (quoted_fn(1000, 10000) != 1000) return 1;
  if (quoted_fn(1000, 20000) != 2000) return 1;
  if (maxb_fn(1000, 10000, 8600) != 860) return 1;
  if (maxb_fn(8, 10000, 8600) != 6) return 1;
  if (healthy4(1000, 10000, 8600, 860, 20000, 20000) != 1) return 1;
  if (healthy4(1000, 10000, 8600, 861, 20000, 20000) != 0) return 1;
  if (healthy4(1000, 10000, 8600, 1000, 20000, 20000) != 0) return 1;
  if (healthy4(8, 10000, 8600, 1, 20000, 3000) != 0) return 1;
  if (healthy4(1000, 10000, 8600, 1, 20000, 3000) != 1) return 1;
  if (healthy3(0, 0, 0, 0, 0, 0) != 1) return 1;
  if (healthy3(I64MIN, I64MIN, I64MIN, 0, 0, 0) != 1) return 1;
  if (healthy3(1000, 10000, 8600, 860, 20000, 20000) != 1) return 1;
  if (healthy3(1000, 10000, 8600, 861, 20000, 20000) != 0) return 1;
  if (healthy4(I64MIN, 10000, 8600, 860, 20000, 20000) != 0) return 1;
  if (healthy4(HOST_WAD, 10000, 8600, 860, 20000, 20000) != 0) return 1;
  if (healthy4(1000, 0, 8600, 860, 20000, 20000) != 0) return 1;
  if (healthy4(1000, 10000, 10000, 860, 20000, 20000) != 0) return 1;
  if (view_fn() != 1) return 1;
  if (seize_fn() != 0) return 1;
  if (invert_fn() != 0) return 1;
  if (anyone_ok() != 1) return 1;
  if (owner_ok() != 0) return 1;
  if (oracle_fn() != 0) return 1;
  if (lltv_ok(8600) != 1) return 1;
  if (lltv_ok(10000) != 0) return 1;
  if (price_ok(0) != 0) return 1;
  if (amt_ok(65535) != 1) return 1;
  if (amt_ok(65536) != 0) return 1;
  if (assets_up(I64MIN, 20000, 20000) != 0) return 1;
  if (quoted_fn(I64MIN, 10000) != 0) return 1;
  if (quoted_fn(1000, HOST_WAD) != 0) return 1;
  if (wad_fn() != 10000) return 1;
  if (scale_fn() != 10000) return 1;
  if (assets_up_i128(1, 20000, 3000) != 7) return 1;
  if (healthy4_i128(8, 10000, 8600, 1, 20000, 3000) != 0) return 1;
  if (healthy3_i128(0, 0, 0, 0, 0, 0) != 1) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (gate_fn() != 1 || gate_i128() != 1) return 1;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) { return strtoll(s, NULL, 10); }

int main(int argc, char **argv) {
  const char *kind;
  int use_i128 = 0;
  int i;
  int64_t a[16] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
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
    if (n < 16) a[n++] = parse_i64(argv[i]);
  }
  out = 0;
  if (strcmp(kind, "amt_ok") == 0)
    out = use_i128 ? amt_ok_i128(a[0]) : amt_ok(a[0]);
  else if (strcmp(kind, "price_ok") == 0)
    out = use_i128 ? price_ok_i128(a[0]) : price_ok(a[0]);
  else if (strcmp(kind, "lltv_ok") == 0)
    out = use_i128 ? lltv_ok_i128(a[0]) : lltv_ok(a[0]);
  else if (strcmp(kind, "mul_ok") == 0)
    out = use_i128 ? mul_ok_i128(a[0], a[1]) : mul_ok(a[0], a[1]);
  else if (strcmp(kind, "zero") == 0)
    out = use_i128 ? zero_i128(a[0]) : zero_fn(a[0]);
  else if (strcmp(kind, "needs_oracle") == 0)
    out = use_i128 ? needs_oracle_i128(a[0]) : needs_oracle(a[0]);
  else if (strcmp(kind, "assets_up") == 0)
    out = use_i128 ? assets_up_i128(a[0], a[1], a[2]) : assets_up(a[0], a[1], a[2]);
  else if (strcmp(kind, "quoted") == 0)
    out = use_i128 ? quoted_i128(a[0], a[1]) : quoted_fn(a[0], a[1]);
  else if (strcmp(kind, "maxb") == 0)
    out = use_i128 ? maxb_i128(a[0], a[1], a[2]) : maxb_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "healthy4") == 0)
    out = use_i128 ? healthy4_i128(a[0], a[1], a[2], a[3], a[4], a[5])
                   : healthy4(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "healthy3") == 0)
    out = use_i128 ? healthy3_i128(a[0], a[1], a[2], a[3], a[4], a[5])
                   : healthy3(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "view") == 0)
    out = use_i128 ? view_i128() : view_fn();
  else if (strcmp(kind, "seize") == 0)
    out = use_i128 ? seize_i128() : seize_fn();
  else if (strcmp(kind, "invert") == 0)
    out = use_i128 ? invert_i128() : invert_fn();
  else if (strcmp(kind, "anyone_ok") == 0)
    out = use_i128 ? anyone_ok_i128() : anyone_ok();
  else if (strcmp(kind, "owner_ok") == 0)
    out = use_i128 ? owner_ok_i128() : owner_ok();
  else if (strcmp(kind, "oracle") == 0)
    out = use_i128 ? oracle_i128() : oracle_fn();
  else if (strcmp(kind, "wad") == 0)
    out = use_i128 ? wad_i128() : wad_fn();
  else if (strcmp(kind, "scale") == 0)
    out = use_i128 ? scale_i128() : scale_fn();
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "gate") == 0)
    out = use_i128 ? gate_i128() : gate_fn();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
