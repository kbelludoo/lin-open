/* Independent C11 oracle for Uniswap v4 Pool.getFeeGrowthInside leftover.
 * Schoolbook int64 checked subtraction + reconstruction identity.
 * Optional __int128 path for the same three-region formula.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (int64_t)((uint64_t)1 << 63);

static int64_t ticks_ok(int64_t tl, int64_t tu) {
  return tl < tu ? 1 : 0;
}

static int64_t growth_ok(int64_t x) {
  return x < 0 ? 0 : 1;
}

static int64_t sub_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0 || a < b) return 0;
  return 1;
}

static int64_t region(int64_t tick, int64_t tl, int64_t tu) {
  if (!ticks_ok(tl, tu)) return -1;
  if (tick < tl) return 0;
  if (tick >= tu) return 2;
  return 1;
}

static int64_t inside_ok(int64_t tick, int64_t tl, int64_t tu, int64_t glo, int64_t lo, int64_t uo) {
  int64_t d;
  if (!ticks_ok(tl, tu)) return 0;
  if (!growth_ok(glo) || !growth_ok(lo) || !growth_ok(uo)) return 0;
  if (tick < tl) return sub_ok(lo, uo);
  if (tick >= tu) return sub_ok(uo, lo);
  if (!sub_ok(glo, lo)) return 0;
  d = glo - lo;
  return sub_ok(d, uo);
}

static int64_t inside_school(int64_t tick, int64_t tl, int64_t tu, int64_t glo, int64_t lo, int64_t uo) {
  int64_t d;
  if (!inside_ok(tick, tl, tu, glo, lo, uo)) return 0;
  if (tick < tl) return lo - uo;
  if (tick >= tu) return uo - lo;
  d = glo - lo;
  return d - uo;
}

#ifdef __SIZEOF_INT128__
static int64_t inside_i128(int64_t tick, int64_t tl, int64_t tu, int64_t glo, int64_t lo, int64_t uo) {
  __int128 d;
  if (!inside_ok(tick, tl, tu, glo, lo, uo)) return 0;
  if (tick < tl) return (int64_t)((__int128)lo - uo);
  if (tick >= tu) return (int64_t)((__int128)uo - lo);
  d = (__int128)glo - lo;
  return (int64_t)(d - uo);
}
#else
static int64_t inside_i128(int64_t tick, int64_t tl, int64_t tu, int64_t glo, int64_t lo, int64_t uo) {
  return inside_school(tick, tl, tu, glo, lo, uo);
}
#endif

static int64_t recon(int64_t tick, int64_t tl, int64_t tu, int64_t glo, int64_t lo, int64_t uo) {
  int64_t z;
  if (!inside_ok(tick, tl, tu, glo, lo, uo)) return 0;
  z = inside_school(tick, tl, tu, glo, lo, uo);
  if (tick < tl) return z + uo;
  if (tick >= tu) return z + lo;
  return z + lo + uo;
}

static int64_t pair_ok(int64_t tick, int64_t tl, int64_t tu, int64_t glo0, int64_t lo0, int64_t uo0,
                      int64_t glo1, int64_t lo1, int64_t uo1) {
  if (!inside_ok(tick, tl, tu, glo0, lo0, uo0)) return 0;
  if (!inside_ok(tick, tl, tu, glo1, lo1, uo1)) return 0;
  return 1;
}

static int64_t inside0(int64_t tick, int64_t tl, int64_t tu, int64_t glo0, int64_t lo0, int64_t uo0,
                      int64_t glo1, int64_t lo1, int64_t uo1) {
  if (!pair_ok(tick, tl, tu, glo0, lo0, uo0, glo1, lo1, uo1)) return 0;
  return inside_school(tick, tl, tu, glo0, lo0, uo0);
}

static int64_t inside1(int64_t tick, int64_t tl, int64_t tu, int64_t glo0, int64_t lo0, int64_t uo0,
                      int64_t glo1, int64_t lo1, int64_t uo1) {
  if (!pair_ok(tick, tl, tu, glo0, lo0, uo0, glo1, lo1, uo1)) return 0;
  return inside_school(tick, tl, tu, glo1, lo1, uo1);
}

#ifdef __SIZEOF_INT128__
static int64_t inside0_i128(int64_t tick, int64_t tl, int64_t tu, int64_t glo0, int64_t lo0, int64_t uo0,
                           int64_t glo1, int64_t lo1, int64_t uo1) {
  if (!pair_ok(tick, tl, tu, glo0, lo0, uo0, glo1, lo1, uo1)) return 0;
  return inside_i128(tick, tl, tu, glo0, lo0, uo0);
}
static int64_t inside1_i128(int64_t tick, int64_t tl, int64_t tu, int64_t glo0, int64_t lo0, int64_t uo0,
                           int64_t glo1, int64_t lo1, int64_t uo1) {
  if (!pair_ok(tick, tl, tu, glo0, lo0, uo0, glo1, lo1, uo1)) return 0;
  return inside_i128(tick, tl, tu, glo1, lo1, uo1);
}
#else
static int64_t inside0_i128(int64_t tick, int64_t tl, int64_t tu, int64_t glo0, int64_t lo0, int64_t uo0,
                           int64_t glo1, int64_t lo1, int64_t uo1) {
  return inside0(tick, tl, tu, glo0, lo0, uo0, glo1, lo1, uo1);
}
static int64_t inside1_i128(int64_t tick, int64_t tl, int64_t tu, int64_t glo0, int64_t lo0, int64_t uo0,
                           int64_t glo1, int64_t lo1, int64_t uo1) {
  return inside1(tick, tl, tu, glo0, lo0, uo0, glo1, lo1, uo1);
}
#endif

static int selftest(void) {
  if (inside_school(0, -10, 10, 100, 10, 20) != 70) return 1;
  if (recon(0, -10, 10, 100, 10, 20) != 100) return 1;
  if (inside_school(-20, -10, 10, 100, 50, 20) != 30) return 1;
  if (recon(-20, -10, 10, 100, 50, 20) != 50) return 1;
  if (inside_school(20, -10, 10, 100, 20, 50) != 30) return 1;
  if (recon(20, -10, 10, 100, 20, 50) != 50) return 1;
  if (inside_ok(-20, -10, 10, 100, 10, 20) != 0) return 1;
  if (inside_ok(0, -10, 10, 25, 10, 20) != 0) return 1;
  if (inside_ok(20, -10, 10, 100, 20, 10) != 0) return 1;
  if (inside_school(0, -10, 10, 30, 10, 20) != 0) return 1;
  if (inside0(0, -10, 10, 100, 10, 20, 80, 15, 25) != 70) return 1;
  if (inside1(0, -10, 10, 100, 10, 20, 80, 15, 25) != 40) return 1;
  if (inside_i128(0, -10, 10, 100, 10, 20) != 70) return 1;
  if (region(-10, -10, 10) != 1) return 1;
  if (region(10, -10, 10) != 2) return 1;
  if (ticks_ok(10, 10) != 0) return 1;
  (void)I64MAX;
  (void)I64MIN;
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
  int64_t a[12];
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
    if (n < 12) a[n++] = parse_i64(argv[i]);
  }
  out = 0;
  if (strcmp(kind, "i64_max") == 0) out = I64MAX;
  else if (strcmp(kind, "i64_min") == 0) out = I64MIN;
  else if (strcmp(kind, "ticks_ok") == 0) out = ticks_ok(a[0], a[1]);
  else if (strcmp(kind, "growth_ok") == 0) out = growth_ok(a[0]);
  else if (strcmp(kind, "sub_ok") == 0) out = sub_ok(a[0], a[1]);
  else if (strcmp(kind, "region") == 0) out = region(a[0], a[1], a[2]);
  else if (strcmp(kind, "inside_ok") == 0) out = inside_ok(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "inside") == 0)
    out = use_i128 ? inside_i128(a[0], a[1], a[2], a[3], a[4], a[5])
                   : inside_school(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "recon") == 0) out = recon(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "pair_ok") == 0)
    out = pair_ok(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8]);
  else if (strcmp(kind, "inside0") == 0)
    out = use_i128 ? inside0_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8])
                   : inside0(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8]);
  else if (strcmp(kind, "inside1") == 0)
    out = use_i128 ? inside1_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8])
                   : inside1(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
