/* Independent C11 oracle for Morpho Blue accrue-interest leftover.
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
static int64_t should_fn(int64_t elapsed) {
  if (!amt_ok(elapsed)) return 0;
  return elapsed != 0;
}
static int64_t irm_on(int64_t irm) {
  if (!amt_ok(irm)) return 0;
  return irm != 0;
}
static int64_t muldiv_down(int64_t x, int64_t y, int64_t d) {
  int64_t prod;
  if (x < 0 || y < 0 || d <= 0 || !mul_ok(x, y)) return 0;
  prod = x * y;
  return prod / d;
}
static int64_t wmul(int64_t x, int64_t y) { return muldiv_down(x, y, 10000); }
static int64_t taylor(int64_t rate, int64_t n) {
  int64_t first, second, third, s;
  if (!amt_ok(rate) || !amt_ok(n) || !mul_ok(rate, n)) return 0;
  first = rate * n;
  second = muldiv_down(first, first, 20000);
  third = muldiv_down(second, first, 30000);
  if (first > I64MAX - second) return 0;
  s = first + second;
  if (s > I64MAX - third) return 0;
  return s + third;
}
static int64_t interest_fn(int64_t tba, int64_t rate, int64_t elapsed) {
  int64_t t;
  if (!amt_ok(tba) || !amt_ok(rate) || !amt_ok(elapsed)) return 0;
  t = taylor(rate, elapsed);
  return wmul(tba, t);
}
static int64_t apply_fn(int64_t elapsed, int64_t irm, int64_t rate, int64_t tba) {
  if (!amt_ok(elapsed) || !amt_ok(irm) || !amt_ok(rate) || !amt_ok(tba)) return 0;
  if (!should_fn(elapsed) || !irm_on(irm)) return 0;
  return interest_fn(tba, rate, elapsed);
}
static int64_t fee_amt(int64_t interest, int64_t fee) {
  if (!amt_ok(interest) || !amt_ok(fee) || fee > 2500) return 0;
  return wmul(interest, fee);
}
static int64_t shares_down(int64_t assets, int64_t total_assets, int64_t total_shares) {
  if (!amt_ok(assets) || !amt_ok(total_assets) || !amt_ok(total_shares) || total_assets == 0) return 0;
  return muldiv_down(assets, total_shares, total_assets);
}
static int64_t fee_shares(int64_t interest, int64_t tsa, int64_t tss, int64_t fee) {
  int64_t fa, tsa_after, denom;
  if (!amt_ok(interest) || !amt_ok(tsa) || !amt_ok(tss) || !amt_ok(fee)) return 0;
  if (fee == 0 || fee > 2500) return 0;
  fa = fee_amt(interest, fee);
  if (tsa > 65535 - interest) return 0;
  tsa_after = tsa + interest;
  if (fa > tsa_after) return 0;
  denom = tsa_after - fa;
  if (denom == 0) return 0;
  return shares_down(fa, denom, tss);
}
static int64_t next_tba(int64_t tba, int64_t interest) {
  if (!amt_ok(tba) || !amt_ok(interest) || tba > 65535 - interest) return 0;
  return tba + interest;
}
static int64_t next_tsa(int64_t tsa, int64_t interest) {
  if (!amt_ok(tsa) || !amt_ok(interest) || tsa > 65535 - interest) return 0;
  return tsa + interest;
}
static int64_t next_tss(int64_t tss, int64_t shares) {
  if (!amt_ok(tss) || !amt_ok(shares) || tss > 65535 - shares) return 0;
  return tss + shares;
}
static int64_t recon(void) {
  if (should_fn(0) != 0) return 0;
  if (should_fn(1) != 1) return 0;
  if (irm_on(0) != 0) return 0;
  if (irm_on(1) != 1) return 0;
  if (taylor(100, 1) != 100) return 0;
  if (taylor(100, 2) != 202) return 0;
  if (taylor(100, 10) != 1051) return 0;
  if (apply_fn(1, 1, 100, 10000) != 100) return 0;
  if (apply_fn(0, 1, 100, 10000) != 0) return 0;
  if (apply_fn(1, 0, 100, 10000) != 0) return 0;
  if (fee_amt(100, 1000) != 10) return 0;
  if (fee_shares(100, 20000, 20000, 1000) != 9) return 0;
  if (next_tba(10000, 100) != 10100) return 0;
  if (next_tsa(20000, 100) != 20100) return 0;
  if (next_tss(20000, 9) != 20009) return 0;
  return 1;
}
static int64_t acc_gate(void) {
  if (apply_fn(1, 1, 100, 10000) != 100) return 0;
  if (apply_fn(0, 1, 100, 10000) != 0) return 0;
  if (apply_fn(1, 0, 100, 10000) != 0) return 0;
  if (apply_fn(2, 1, 100, 10000) != 202) return 0;
  if (apply_fn(10, 1, 100, 10000) != 1051) return 0;
  if (fee_shares(100, 20000, 20000, 0) != 0) return 0;
  if (fee_shares(100, 20000, 20000, 2501) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t amt_ok_i128(int64_t a) { return (__int128)a >= 0 && (__int128)a <= 65535; }
static int64_t mul_ok_i128(int64_t a, int64_t b) {
  if ((__int128)a < 0 || (__int128)b < 0) return 0;
  if ((__int128)b == 0) return 1;
  return (__int128)a <= (__int128)I64MAX / (__int128)b;
}
static int64_t should_i128(int64_t elapsed) {
  if (!amt_ok_i128(elapsed)) return 0;
  return (__int128)elapsed != 0;
}
static int64_t irm_on_i128(int64_t irm) {
  if (!amt_ok_i128(irm)) return 0;
  return (__int128)irm != 0;
}
static int64_t muldiv_down_i128(int64_t x, int64_t y, int64_t d) {
  __int128 prod;
  if ((__int128)x < 0 || (__int128)y < 0 || (__int128)d <= 0 || !mul_ok_i128(x, y)) return 0;
  prod = (__int128)x * (__int128)y;
  return (int64_t)(prod / (__int128)d);
}
static int64_t wmul_i128(int64_t x, int64_t y) { return muldiv_down_i128(x, y, 10000); }
static int64_t taylor_i128(int64_t rate, int64_t n) {
  int64_t first, second, third, s;
  if (!amt_ok_i128(rate) || !amt_ok_i128(n) || !mul_ok_i128(rate, n)) return 0;
  first = (int64_t)((__int128)rate * (__int128)n);
  second = muldiv_down_i128(first, first, 20000);
  third = muldiv_down_i128(second, first, 30000);
  if ((__int128)first > (__int128)I64MAX - (__int128)second) return 0;
  s = (int64_t)((__int128)first + (__int128)second);
  if ((__int128)s > (__int128)I64MAX - (__int128)third) return 0;
  return (int64_t)((__int128)s + (__int128)third);
}
static int64_t interest_i128(int64_t tba, int64_t rate, int64_t elapsed) {
  int64_t t;
  if (!amt_ok_i128(tba) || !amt_ok_i128(rate) || !amt_ok_i128(elapsed)) return 0;
  t = taylor_i128(rate, elapsed);
  return wmul_i128(tba, t);
}
static int64_t apply_i128(int64_t elapsed, int64_t irm, int64_t rate, int64_t tba) {
  if (!amt_ok_i128(elapsed) || !amt_ok_i128(irm) || !amt_ok_i128(rate) || !amt_ok_i128(tba)) return 0;
  if (!should_i128(elapsed) || !irm_on_i128(irm)) return 0;
  return interest_i128(tba, rate, elapsed);
}
static int64_t fee_amt_i128(int64_t interest, int64_t fee) {
  if (!amt_ok_i128(interest) || !amt_ok_i128(fee) || (__int128)fee > 2500) return 0;
  return wmul_i128(interest, fee);
}
static int64_t shares_down_i128(int64_t assets, int64_t total_assets, int64_t total_shares) {
  if (!amt_ok_i128(assets) || !amt_ok_i128(total_assets) || !amt_ok_i128(total_shares) || (__int128)total_assets == 0)
    return 0;
  return muldiv_down_i128(assets, total_shares, total_assets);
}
static int64_t fee_shares_i128(int64_t interest, int64_t tsa, int64_t tss, int64_t fee) {
  int64_t fa, tsa_after, denom;
  if (!amt_ok_i128(interest) || !amt_ok_i128(tsa) || !amt_ok_i128(tss) || !amt_ok_i128(fee)) return 0;
  if ((__int128)fee == 0 || (__int128)fee > 2500) return 0;
  fa = fee_amt_i128(interest, fee);
  if ((__int128)tsa > 65535 - (__int128)interest) return 0;
  tsa_after = (int64_t)((__int128)tsa + (__int128)interest);
  if ((__int128)fa > (__int128)tsa_after) return 0;
  denom = (int64_t)((__int128)tsa_after - (__int128)fa);
  if ((__int128)denom == 0) return 0;
  return shares_down_i128(fa, denom, tss);
}
static int64_t next_tba_i128(int64_t tba, int64_t interest) {
  if (!amt_ok_i128(tba) || !amt_ok_i128(interest) || (__int128)tba > 65535 - (__int128)interest) return 0;
  return (int64_t)((__int128)tba + (__int128)interest);
}
static int64_t next_tsa_i128(int64_t tsa, int64_t interest) {
  if (!amt_ok_i128(tsa) || !amt_ok_i128(interest) || (__int128)tsa > 65535 - (__int128)interest) return 0;
  return (int64_t)((__int128)tsa + (__int128)interest);
}
static int64_t next_tss_i128(int64_t tss, int64_t shares) {
  if (!amt_ok_i128(tss) || !amt_ok_i128(shares) || (__int128)tss > 65535 - (__int128)shares) return 0;
  return (int64_t)((__int128)tss + (__int128)shares);
}
static int64_t recon_i128(void) {
  if (should_i128(0) != 0) return 0;
  if (should_i128(1) != 1) return 0;
  if (irm_on_i128(0) != 0) return 0;
  if (irm_on_i128(1) != 1) return 0;
  if (taylor_i128(100, 1) != 100) return 0;
  if (taylor_i128(100, 2) != 202) return 0;
  if (taylor_i128(100, 10) != 1051) return 0;
  if (apply_i128(1, 1, 100, 10000) != 100) return 0;
  if (apply_i128(0, 1, 100, 10000) != 0) return 0;
  if (apply_i128(1, 0, 100, 10000) != 0) return 0;
  if (fee_amt_i128(100, 1000) != 10) return 0;
  if (fee_shares_i128(100, 20000, 20000, 1000) != 9) return 0;
  if (next_tba_i128(10000, 100) != 10100) return 0;
  if (next_tsa_i128(20000, 100) != 20100) return 0;
  if (next_tss_i128(20000, 9) != 20009) return 0;
  return 1;
}
static int64_t acc_gate_i128(void) {
  if (apply_i128(1, 1, 100, 10000) != 100) return 0;
  if (apply_i128(0, 1, 100, 10000) != 0) return 0;
  if (apply_i128(1, 0, 100, 10000) != 0) return 0;
  if (apply_i128(2, 1, 100, 10000) != 202) return 0;
  if (apply_i128(10, 1, 100, 10000) != 1051) return 0;
  if (fee_shares_i128(100, 20000, 20000, 0) != 0) return 0;
  if (fee_shares_i128(100, 20000, 20000, 2501) != 0) return 0;
  return 1;
}
#else
static int64_t amt_ok_i128(int64_t a) { return amt_ok(a); }
static int64_t mul_ok_i128(int64_t a, int64_t b) { return mul_ok(a, b); }
static int64_t should_i128(int64_t elapsed) { return should_fn(elapsed); }
static int64_t irm_on_i128(int64_t irm) { return irm_on(irm); }
static int64_t muldiv_down_i128(int64_t x, int64_t y, int64_t d) { return muldiv_down(x, y, d); }
static int64_t wmul_i128(int64_t x, int64_t y) { return wmul(x, y); }
static int64_t taylor_i128(int64_t rate, int64_t n) { return taylor(rate, n); }
static int64_t interest_i128(int64_t tba, int64_t rate, int64_t elapsed) { return interest_fn(tba, rate, elapsed); }
static int64_t apply_i128(int64_t elapsed, int64_t irm, int64_t rate, int64_t tba) {
  return apply_fn(elapsed, irm, rate, tba);
}
static int64_t fee_amt_i128(int64_t interest, int64_t fee) { return fee_amt(interest, fee); }
static int64_t shares_down_i128(int64_t assets, int64_t total_assets, int64_t total_shares) {
  return shares_down(assets, total_assets, total_shares);
}
static int64_t fee_shares_i128(int64_t interest, int64_t tsa, int64_t tss, int64_t fee) {
  return fee_shares(interest, tsa, tss, fee);
}
static int64_t next_tba_i128(int64_t tba, int64_t interest) { return next_tba(tba, interest); }
static int64_t next_tsa_i128(int64_t tsa, int64_t interest) { return next_tsa(tsa, interest); }
static int64_t next_tss_i128(int64_t tss, int64_t shares) { return next_tss(tss, shares); }
static int64_t recon_i128(void) { return recon(); }
static int64_t acc_gate_i128(void) { return acc_gate(); }
#endif

static int selftest(void) {
  if (should_fn(0) != 0) return 1;
  if (should_fn(1) != 1) return 1;
  if (irm_on(0) != 0) return 1;
  if (irm_on(1) != 1) return 1;
  if (taylor(100, 1) != 100) return 1;
  if (taylor(100, 2) != 202) return 1;
  if (taylor(100, 10) != 1051) return 1;
  if (interest_fn(10000, 100, 1) != 100) return 1;
  if (apply_fn(0, 1, 100, 10000) != 0) return 1;
  if (apply_fn(1, 0, 100, 10000) != 0) return 1;
  if (apply_fn(1, 1, 100, 10000) != 100) return 1;
  if (apply_fn(2, 1, 100, 10000) != 202) return 1;
  if (apply_fn(10, 1, 100, 10000) != 1051) return 1;
  if (fee_amt(100, 1000) != 10) return 1;
  if (fee_amt(100, 2500) != 25) return 1;
  if (fee_amt(100, 0) != 0) return 1;
  if (fee_shares(100, 20000, 20000, 1000) != 9) return 1;
  if (fee_shares(100, 20000, 20000, 2500) != 24) return 1;
  if (fee_shares(100, 20000, 20000, 0) != 0) return 1;
  if (fee_shares(100, 20000, 20000, 2501) != 0) return 1;
  if (next_tba(10000, 100) != 10100) return 1;
  if (next_tsa(20000, 100) != 20100) return 1;
  if (next_tss(20000, 9) != 20009) return 1;
  if (apply_fn(1, 1, HOST_WAD, 10000) != 0) return 1;
  if (should_fn(I64MIN) != 0) return 1;
  if (taylor(I64MIN, 1) != 0) return 1;
  if (apply_i128(1, 1, 100, 10000) != 100) return 1;
  if (taylor_i128(100, 10) != 1051) return 1;
  if (fee_shares_i128(100, 20000, 20000, 1000) != 9) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (acc_gate() != 1 || acc_gate_i128() != 1) return 1;
  (void)I64MAX;
  (void)mul_ok_i128;
  (void)muldiv_down_i128;
  (void)shares_down_i128;
  (void)interest_i128;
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
  else if (strcmp(kind, "should") == 0)
    out = use_i128 ? should_i128(a[0]) : should_fn(a[0]);
  else if (strcmp(kind, "irm_on") == 0)
    out = use_i128 ? irm_on_i128(a[0]) : irm_on(a[0]);
  else if (strcmp(kind, "muldiv_down") == 0)
    out = use_i128 ? muldiv_down_i128(a[0], a[1], a[2]) : muldiv_down(a[0], a[1], a[2]);
  else if (strcmp(kind, "wmul") == 0)
    out = use_i128 ? wmul_i128(a[0], a[1]) : wmul(a[0], a[1]);
  else if (strcmp(kind, "taylor") == 0)
    out = use_i128 ? taylor_i128(a[0], a[1]) : taylor(a[0], a[1]);
  else if (strcmp(kind, "interest") == 0)
    out = use_i128 ? interest_i128(a[0], a[1], a[2]) : interest_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "apply") == 0)
    out = use_i128 ? apply_i128(a[0], a[1], a[2], a[3]) : apply_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "fee_amt") == 0)
    out = use_i128 ? fee_amt_i128(a[0], a[1]) : fee_amt(a[0], a[1]);
  else if (strcmp(kind, "shares_down") == 0)
    out = use_i128 ? shares_down_i128(a[0], a[1], a[2]) : shares_down(a[0], a[1], a[2]);
  else if (strcmp(kind, "fee_shares") == 0)
    out = use_i128 ? fee_shares_i128(a[0], a[1], a[2], a[3]) : fee_shares(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "next_tba") == 0)
    out = use_i128 ? next_tba_i128(a[0], a[1]) : next_tba(a[0], a[1]);
  else if (strcmp(kind, "next_tsa") == 0)
    out = use_i128 ? next_tsa_i128(a[0], a[1]) : next_tsa(a[0], a[1]);
  else if (strcmp(kind, "next_tss") == 0)
    out = use_i128 ? next_tss_i128(a[0], a[1]) : next_tss(a[0], a[1]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "acc_gate") == 0)
    out = use_i128 ? acc_gate_i128() : acc_gate();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
