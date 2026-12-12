/* Independent C11 oracle for Uniswap v4 LiquidityAmounts Q16 leftover.
 * Schoolbook int64, C % remainder identity, optional __int128 muldiv.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t Q16 = 65536;

static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (a == 0 || b == 0) return 1;
  return b <= I64MAX / a ? 1 : 0;
}

static int64_t lo64(int64_t a, int64_t b) { return a < b ? a : b; }
static int64_t hi64(int64_t a, int64_t b) { return a > b ? a : b; }

static int64_t liq0_ok(int64_t sa, int64_t sb, int64_t a0) {
  int64_t lo, hi, prod, inter, d;
  if (sa <= 0 || sb <= 0 || a0 < 0 || sa == sb) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  if (!mul_ok(lo, hi)) return 0;
  prod = lo * hi;
  inter = prod / Q16;
  d = hi - lo;
  (void)d;
  if (!mul_ok(a0, inter)) return 0;
  return 1;
}

static int64_t liq0_inter(int64_t sa, int64_t sb) {
  int64_t lo, hi, prod;
  if (!liq0_ok(sa, sb, 0)) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  prod = lo * hi;
  return prod / Q16;
}

static int64_t liq0_inter_rem_school(int64_t sa, int64_t sb) {
  int64_t lo, hi, prod, q;
  if (!liq0_ok(sa, sb, 0)) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  prod = lo * hi;
  q = prod / Q16;
  return prod - q * Q16;
}

static int64_t liq0_inter_rem_cmod(int64_t sa, int64_t sb) {
  int64_t lo, hi, prod;
  if (!liq0_ok(sa, sb, 0)) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  prod = lo * hi;
  return prod % Q16;
}

static int64_t liq0_school(int64_t sa, int64_t sb, int64_t a0) {
  int64_t lo, hi, prod, inter, d;
  if (!liq0_ok(sa, sb, a0)) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  prod = lo * hi;
  inter = prod / Q16;
  d = hi - lo;
  return (a0 * inter) / d;
}

static int64_t liq0_rem_school(int64_t sa, int64_t sb, int64_t a0) {
  int64_t lo, hi, prod, inter, d, num, q;
  if (!liq0_ok(sa, sb, a0)) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  prod = lo * hi;
  inter = prod / Q16;
  d = hi - lo;
  num = a0 * inter;
  q = num / d;
  return num - q * d;
}

static int64_t liq0_rem_cmod(int64_t sa, int64_t sb, int64_t a0) {
  int64_t lo, hi, prod, inter, d, num;
  if (!liq0_ok(sa, sb, a0)) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  prod = lo * hi;
  inter = prod / Q16;
  d = hi - lo;
  num = a0 * inter;
  return num % d;
}

#ifdef __SIZEOF_INT128__
static int64_t liq0_i128(int64_t sa, int64_t sb, int64_t a0) {
  __int128 lo, hi, prod, inter, d, num;
  if (!liq0_ok(sa, sb, a0)) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  prod = lo * hi;
  inter = prod / Q16;
  d = hi - lo;
  num = (__int128)a0 * inter;
  return (int64_t)(num / d);
}

static int64_t liq0_inter_i128(int64_t sa, int64_t sb) {
  __int128 lo, hi, prod;
  if (!liq0_ok(sa, sb, 0)) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  prod = lo * hi;
  return (int64_t)(prod / Q16);
}
#else
static int64_t liq0_i128(int64_t sa, int64_t sb, int64_t a0) { return liq0_school(sa, sb, a0); }
static int64_t liq0_inter_i128(int64_t sa, int64_t sb) { return liq0_inter(sa, sb); }
#endif

static int64_t liq1_ok(int64_t sa, int64_t sb, int64_t a1) {
  if (sa <= 0 || sb <= 0 || a1 < 0 || sa == sb) return 0;
  if (!mul_ok(a1, Q16)) return 0;
  return 1;
}

static int64_t liq1_school(int64_t sa, int64_t sb, int64_t a1) {
  int64_t d;
  if (!liq1_ok(sa, sb, a1)) return 0;
  d = hi64(sa, sb) - lo64(sa, sb);
  return (a1 * Q16) / d;
}

static int64_t liq1_rem_school(int64_t sa, int64_t sb, int64_t a1) {
  int64_t d, prod, q;
  if (!liq1_ok(sa, sb, a1)) return 0;
  d = hi64(sa, sb) - lo64(sa, sb);
  prod = a1 * Q16;
  q = prod / d;
  return prod - q * d;
}

static int64_t liq1_rem_cmod(int64_t sa, int64_t sb, int64_t a1) {
  int64_t d, prod;
  if (!liq1_ok(sa, sb, a1)) return 0;
  d = hi64(sa, sb) - lo64(sa, sb);
  prod = a1 * Q16;
  return prod % d;
}

#ifdef __SIZEOF_INT128__
static int64_t liq1_i128(int64_t sa, int64_t sb, int64_t a1) {
  __int128 d, prod;
  if (!liq1_ok(sa, sb, a1)) return 0;
  d = hi64(sa, sb) - lo64(sa, sb);
  prod = (__int128)a1 * Q16;
  return (int64_t)(prod / d);
}
#else
static int64_t liq1_i128(int64_t sa, int64_t sb, int64_t a1) { return liq1_school(sa, sb, a1); }
#endif

static int64_t liqs_ok(int64_t sp, int64_t sa, int64_t sb, int64_t a0, int64_t a1) {
  int64_t lo, hi;
  if (sp <= 0 || sa <= 0 || sb <= 0 || a0 < 0 || a1 < 0) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  if (sp <= lo) return liq0_ok(lo, hi, a0);
  if (sp < hi) return liq0_ok(sp, hi, a0) && liq1_ok(lo, sp, a1);
  return liq1_ok(lo, hi, a1);
}

static int64_t liqs_school(int64_t sp, int64_t sa, int64_t sb, int64_t a0, int64_t a1) {
  int64_t lo, hi, L0, L1;
  if (!liqs_ok(sp, sa, sb, a0, a1)) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  if (sp <= lo) return liq0_school(lo, hi, a0);
  if (sp < hi) {
    L0 = liq0_school(sp, hi, a0);
    L1 = liq1_school(lo, sp, a1);
    return L0 < L1 ? L0 : L1;
  }
  return liq1_school(lo, hi, a1);
}

#ifdef __SIZEOF_INT128__
static int64_t liqs_i128(int64_t sp, int64_t sa, int64_t sb, int64_t a0, int64_t a1) {
  int64_t lo, hi, L0, L1;
  if (!liqs_ok(sp, sa, sb, a0, a1)) return 0;
  lo = lo64(sa, sb);
  hi = hi64(sa, sb);
  if (sp <= lo) return liq0_i128(lo, hi, a0);
  if (sp < hi) {
    L0 = liq0_i128(sp, hi, a0);
    L1 = liq1_i128(lo, sp, a1);
    return L0 < L1 ? L0 : L1;
  }
  return liq1_i128(lo, hi, a1);
}
#else
static int64_t liqs_i128(int64_t sp, int64_t sa, int64_t sb, int64_t a0, int64_t a1) {
  return liqs_school(sp, sa, sb, a0, a1);
}
#endif

static int selftest(void) {
  if (liq0_school(65536, 131072, 500) != 1000) return 1;
  if (liq1_school(65536, 131072, 1000) != 1000) return 1;
  if (liqs_school(98304, 65536, 131072, 500, 1000) != 2000) return 1;
  if (liq0_rem_school(70000, 80000, 7) != 8143) return 1;
  if (liq0_rem_cmod(70000, 80000, 7) != 8143) return 1;
  if (liq0_inter_rem_school(70000, 80000) != 14336) return 1;
  if (liq0_inter_rem_cmod(70000, 80000) != 14336) return 1;
  if (liq1_rem_school(70000, 80000, 7) != 8752) return 1;
  if (liq1_rem_cmod(70000, 80000, 7) != 8752) return 1;
  if (liq0_i128(65536, 131072, 500) != 1000) return 1;
  if (liq1_i128(65536, 131072, 1000) != 1000) return 1;
  if (liqs_i128(98304, 65536, 131072, 500, 1000) != 2000) return 1;
  if (liq0_ok(0, 131072, 500) != 0) return 1;
  if (liq0_ok(65536, 65536, 500) != 0) return 1;
  if (mul_ok(4294967296LL, 4294967296LL) != 0) return 1;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) {
  return strtoll(s, NULL, 10);
}

int main(int argc, char **argv) {
  const char *kind;
  int use_cmod = 0;
  int use_i128 = 0;
  int i;
  int64_t a[8];
  int n = 0;
  int64_t out;

  if (argc < 2) {
    fprintf(stderr, "usage: %s selftest | KIND ARGS... [--cmod|--i128]\n", argv[0]);
    return 2;
  }
  if (strcmp(argv[1], "selftest") == 0) return selftest();
  kind = argv[1];
  for (i = 2; i < argc; i++) {
    if (strcmp(argv[i], "--cmod") == 0) {
      use_cmod = 1;
      continue;
    }
    if (strcmp(argv[i], "--i128") == 0) {
      use_i128 = 1;
      continue;
    }
    if (n < 8) a[n++] = parse_i64(argv[i]);
  }
  out = 0;
  if (strcmp(kind, "i64_max") == 0) out = I64MAX;
  else if (strcmp(kind, "q") == 0) out = Q16;
  else if (strcmp(kind, "mul_ok") == 0) out = mul_ok(a[0], a[1]);
  else if (strcmp(kind, "lo") == 0) out = lo64(a[0], a[1]);
  else if (strcmp(kind, "hi") == 0) out = hi64(a[0], a[1]);
  else if (strcmp(kind, "liq0_ok") == 0) out = liq0_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "liq0_inter") == 0) out = use_i128 ? liq0_inter_i128(a[0], a[1]) : liq0_inter(a[0], a[1]);
  else if (strcmp(kind, "liq0_inter_rem") == 0) out = use_cmod ? liq0_inter_rem_cmod(a[0], a[1]) : liq0_inter_rem_school(a[0], a[1]);
  else if (strcmp(kind, "liq0") == 0) out = use_i128 ? liq0_i128(a[0], a[1], a[2]) : liq0_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "liq0_rem") == 0) out = use_cmod ? liq0_rem_cmod(a[0], a[1], a[2]) : liq0_rem_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "liq1_ok") == 0) out = liq1_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "liq1") == 0) out = use_i128 ? liq1_i128(a[0], a[1], a[2]) : liq1_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "liq1_rem") == 0) out = use_cmod ? liq1_rem_cmod(a[0], a[1], a[2]) : liq1_rem_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "liqs_ok") == 0) out = liqs_ok(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "liqs") == 0) out = use_i128 ? liqs_i128(a[0], a[1], a[2], a[3], a[4]) : liqs_school(a[0], a[1], a[2], a[3], a[4]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
