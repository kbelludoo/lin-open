/* Independent C11 oracle for Uniswap v4 tickSpacingToMaxLiquidityPerTick leftover.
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
static const int64_t WAD = 1000000000000000000LL;
static const int64_t MIN_TICK = -16LL;
static const int64_t MAX_TICK = 16LL;
static const int64_t MAX_LIQ = 4294967295LL;
static const int64_t MAX_SPACING = 32767LL;

static int64_t spacing_ok(int64_t spacing) {
  return spacing > 0 && spacing <= MAX_SPACING;
}

static int64_t sdiv(int64_t a, int64_t b) {
  int64_t q;
  if (b <= 0) return 0;
  if (a >= 0) return a / b;
  if (a == I64MIN) return 0;
  q = (-a) / b;
  return -q;
}

static int64_t smod(int64_t a, int64_t b) {
  if (b <= 0) return 0;
  if (a == I64MIN) return 0;
  return a - sdiv(a, b) * b;
}

static int64_t comp_min(int64_t spacing) {
  int64_t mt;
  if (!spacing_ok(spacing)) return 0;
  mt = sdiv(MIN_TICK, spacing);
  if (smod(MIN_TICK, spacing) < 0) return mt - 1;
  return mt;
}

static int64_t comp_max(int64_t spacing) {
  if (!spacing_ok(spacing)) return 0;
  return sdiv(MAX_TICK, spacing);
}

static int64_t num_ticks(int64_t spacing) {
  if (!spacing_ok(spacing)) return 0;
  return comp_max(spacing) - comp_min(spacing) + 1;
}

static int64_t max_liq(int64_t spacing) {
  int64_t n;
  if (!spacing_ok(spacing)) return 0;
  n = num_ticks(spacing);
  if (n <= 0) return 0;
  return MAX_LIQ / n;
}

static int64_t rem(int64_t spacing) {
  int64_t n;
  if (!spacing_ok(spacing)) return 0;
  n = num_ticks(spacing);
  if (n <= 0) return 0;
  return MAX_LIQ - max_liq(spacing) * n;
}

static int64_t check_ticks(int64_t lo, int64_t hi) {
  if (lo >= hi) return 0;
  if (lo < MIN_TICK) return 0;
  if (hi > MAX_TICK) return 0;
  return 1;
}

static int64_t overflow(int64_t gross, int64_t spacing) {
  int64_t cap;
  if (gross < 0) return 0;
  if (!spacing_ok(spacing)) return 0;
  cap = max_liq(spacing);
  return gross > cap ? 0 : 1;
}

static int64_t recon(void) {
  if (num_ticks(1) != 33) return 0;
  if (max_liq(1) != 130150524LL) return 0;
  if (rem(1) != 3) return 0;
  if ((max_liq(1) * 33 + rem(1)) != MAX_LIQ) return 0;
  if (num_ticks(10) != 4) return 0;
  if (max_liq(10) != 1073741823LL) return 0;
  if (check_ticks(-16, 16) != 1) return 0;
  if (overflow(130150524LL, 1) != 1) return 0;
  if (overflow(130150525LL, 1) != 0) return 0;
  return 1;
}

static int64_t swap_gate(void) {
  if (max_liq(60) != 2147483647LL) return 0;
  if (num_ticks(60) != 2) return 0;
  if (overflow(2147483647LL, 60) != 1) return 0;
  if (overflow(2147483648LL, 60) != 0) return 0;
  if (check_ticks(-16, 16) != 1) return 0;
  if (check_ticks(0, 0) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t spacing_ok_i128(int64_t spacing) {
  if (spacing <= 0) return 0;
  if ((__int128)spacing > (__int128)MAX_SPACING) return 0;
  return 1;
}
static int64_t sdiv_i128(int64_t a, int64_t b) {
  __int128 q;
  if (b <= 0) return 0;
  if (a >= 0) return (int64_t)((__int128)a / (__int128)b);
  q = -(__int128)a / (__int128)b;
  return (int64_t)(-q);
}
static int64_t smod_i128(int64_t a, int64_t b) {
  if (b <= 0) return 0;
  return (int64_t)((__int128)a - (__int128)sdiv_i128(a, b) * (__int128)b);
}
static int64_t comp_min_i128(int64_t spacing) {
  int64_t mt;
  if (!spacing_ok_i128(spacing)) return 0;
  mt = sdiv_i128(MIN_TICK, spacing);
  if (smod_i128(MIN_TICK, spacing) < 0) return mt - 1;
  return mt;
}
static int64_t comp_max_i128(int64_t spacing) {
  if (!spacing_ok_i128(spacing)) return 0;
  return sdiv_i128(MAX_TICK, spacing);
}
static int64_t num_ticks_i128(int64_t spacing) {
  if (!spacing_ok_i128(spacing)) return 0;
  return comp_max_i128(spacing) - comp_min_i128(spacing) + 1;
}
static int64_t max_liq_i128(int64_t spacing) {
  int64_t n;
  if (!spacing_ok_i128(spacing)) return 0;
  n = num_ticks_i128(spacing);
  if (n <= 0) return 0;
  return (int64_t)((__int128)MAX_LIQ / (__int128)n);
}
static int64_t rem_i128(int64_t spacing) {
  int64_t n;
  if (!spacing_ok_i128(spacing)) return 0;
  n = num_ticks_i128(spacing);
  if (n <= 0) return 0;
  return (int64_t)((__int128)MAX_LIQ - (__int128)max_liq_i128(spacing) * (__int128)n);
}
static int64_t check_ticks_i128(int64_t lo, int64_t hi) {
  if ((__int128)lo >= (__int128)hi) return 0;
  if ((__int128)lo < (__int128)MIN_TICK) return 0;
  if ((__int128)hi > (__int128)MAX_TICK) return 0;
  return 1;
}
static int64_t overflow_i128(int64_t gross, int64_t spacing) {
  int64_t cap;
  if (gross < 0) return 0;
  if (!spacing_ok_i128(spacing)) return 0;
  cap = max_liq_i128(spacing);
  return (__int128)gross > (__int128)cap ? 0 : 1;
}
static int64_t recon_i128(void) {
  if (num_ticks_i128(1) != 33) return 0;
  if (max_liq_i128(1) != 130150524LL) return 0;
  if (rem_i128(1) != 3) return 0;
  if ((__int128)max_liq_i128(1) * 33 + rem_i128(1) != (__int128)MAX_LIQ) return 0;
  if (num_ticks_i128(10) != 4) return 0;
  if (max_liq_i128(10) != 1073741823LL) return 0;
  if (check_ticks_i128(-16, 16) != 1) return 0;
  if (overflow_i128(130150524LL, 1) != 1) return 0;
  if (overflow_i128(130150525LL, 1) != 0) return 0;
  return 1;
}
static int64_t swap_gate_i128(void) {
  if (max_liq_i128(60) != 2147483647LL) return 0;
  if (num_ticks_i128(60) != 2) return 0;
  if (overflow_i128(2147483647LL, 60) != 1) return 0;
  if (overflow_i128(2147483648LL, 60) != 0) return 0;
  if (check_ticks_i128(-16, 16) != 1) return 0;
  if (check_ticks_i128(0, 0) != 0) return 0;
  return 1;
}
#else
static int64_t spacing_ok_i128(int64_t spacing) { return spacing_ok(spacing); }
static int64_t sdiv_i128(int64_t a, int64_t b) { return sdiv(a, b); }
static int64_t smod_i128(int64_t a, int64_t b) { return smod(a, b); }
static int64_t comp_min_i128(int64_t spacing) { return comp_min(spacing); }
static int64_t comp_max_i128(int64_t spacing) { return comp_max(spacing); }
static int64_t num_ticks_i128(int64_t spacing) { return num_ticks(spacing); }
static int64_t max_liq_i128(int64_t spacing) { return max_liq(spacing); }
static int64_t rem_i128(int64_t spacing) { return rem(spacing); }
static int64_t check_ticks_i128(int64_t lo, int64_t hi) { return check_ticks(lo, hi); }
static int64_t overflow_i128(int64_t gross, int64_t spacing) { return overflow(gross, spacing); }
static int64_t recon_i128(void) { return recon(); }
static int64_t swap_gate_i128(void) { return swap_gate(); }
#endif

static int selftest(void) {
  if (num_ticks(1) != 33) return 1;
  if (num_ticks_i128(1) != 33) return 1;
  if (max_liq(1) != 130150524LL) return 1;
  if (max_liq_i128(1) != 130150524LL) return 1;
  if (rem(1) != 3) return 1;
  if ((max_liq(1) * 33 + rem(1)) != MAX_LIQ) return 1;
  if (num_ticks(2) != 17) return 1;
  if (max_liq(2) != 252645135LL) return 1;
  if (num_ticks(5) != 8) return 1;
  if (max_liq(5) != 536870911LL) return 1;
  if (num_ticks(10) != 4) return 1;
  if (max_liq(10) != 1073741823LL) return 1;
  if (num_ticks(16) != 3) return 1;
  if (max_liq(16) != 1431655765LL) return 1;
  if (num_ticks(17) != 2) return 1;
  if (max_liq(60) != 2147483647LL) return 1;
  if (max_liq(32767) != 2147483647LL) return 1;
  if (check_ticks(-16, 16) != 1) return 1;
  if (check_ticks(0, 0) != 0) return 1;
  if (check_ticks(-17, 16) != 0) return 1;
  if (check_ticks(-16, 17) != 0) return 1;
  if (overflow(130150524LL, 1) != 1) return 1;
  if (overflow(130150525LL, 1) != 0) return 1;
  if (overflow(0, 1) != 1) return 1;
  if (spacing_ok(0) != 0) return 1;
  if (spacing_ok(-1) != 0) return 1;
  if (max_liq(0) != 0) return 1;
  if (max_liq(WAD) != 0) return 1;
  if (spacing_ok(WAD) != 0) return 1;
  if (spacing_ok(I64MIN) != 0) return 1;
  if (max_liq(I64MIN) != 0) return 1;
  if (comp_min(5) != -4) return 1;
  if (comp_max(5) != 3) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (swap_gate() != 1 || swap_gate_i128() != 1) return 1;
  (void)I64MAX;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) { return strtoll(s, NULL, 10); }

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
  if (strcmp(kind, "spacing_ok") == 0)
    out = use_i128 ? spacing_ok_i128(a[0]) : spacing_ok(a[0]);
  else if (strcmp(kind, "sdiv") == 0)
    out = use_i128 ? sdiv_i128(a[0], a[1]) : sdiv(a[0], a[1]);
  else if (strcmp(kind, "smod") == 0)
    out = use_i128 ? smod_i128(a[0], a[1]) : smod(a[0], a[1]);
  else if (strcmp(kind, "comp_min") == 0)
    out = use_i128 ? comp_min_i128(a[0]) : comp_min(a[0]);
  else if (strcmp(kind, "comp_max") == 0)
    out = use_i128 ? comp_max_i128(a[0]) : comp_max(a[0]);
  else if (strcmp(kind, "num_ticks") == 0)
    out = use_i128 ? num_ticks_i128(a[0]) : num_ticks(a[0]);
  else if (strcmp(kind, "max_liq") == 0)
    out = use_i128 ? max_liq_i128(a[0]) : max_liq(a[0]);
  else if (strcmp(kind, "rem") == 0)
    out = use_i128 ? rem_i128(a[0]) : rem(a[0]);
  else if (strcmp(kind, "check_ticks") == 0)
    out = use_i128 ? check_ticks_i128(a[0], a[1]) : check_ticks(a[0], a[1]);
  else if (strcmp(kind, "overflow") == 0)
    out = use_i128 ? overflow_i128(a[0], a[1]) : overflow(a[0], a[1]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "swap_gate") == 0)
    out = use_i128 ? swap_gate_i128() : swap_gate();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
