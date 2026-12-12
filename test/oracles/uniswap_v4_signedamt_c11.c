/*
 * Independent C11 oracle for Uniswap v4 SqrtPriceMath signed
 * getAmount0Delta / getAmount1Delta (specified uint64-scale Q16 leftover).
 *
 * Two implementations of nested floor/ceil Q16 amount0 and amount1:
 *   1. schoolbook overflow check then (a*b)/d (same control flow as LIN)
 *   2. __int128 product XOR the same overflow bound
 *
 * Two implementations of remainder:
 *   1. restore remainder  (a*b) - q*d
 *   2. C11 (a*b)%d remainder identity  prod == q*d + r with 0<=r<d
 *
 * Signed leftover: L>0 returns -ceil(unsigned); L<0 returns +floor(unsigned).
 * Consensus of (1) XOR (2) is required before any LIN comparison.
 * Not linked into the LIN compiler TCB. Yul mulmod / Q64.96 is not called.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/SqrtPriceMath.sol (MIT).
 * Original C11. Assembly, uint160, uint128, uint256, int128, int256, mulmod,
 * Q96, FullMath, UnsafeMath, unchecked and SafeCast.toInt256 are sentinels,
 * not executed. Solidity source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((int64_t)9223372036854775807LL)
#define Q16 ((int64_t)65536)

static int use_cmod = 0;
static int use_i128 = 0;

static int64_t u4sa_i64_max(void) { return I64MAX; }
static int64_t u4sa_q(void) { return Q16; }

static int64_t u4sa_mul_ok(int64_t a, int64_t b) {
  int64_t q;
  if (a < 0 || b < 0) return 0;
  if (a == 0 || b == 0) return 1;
  q = I64MAX / a;
  if (b > q) return 0;
  return 1;
}

static int64_t u4sa_lo(int64_t a, int64_t b) { return a < b ? a : b; }
static int64_t u4sa_hi(int64_t a, int64_t b) { return a > b ? a : b; }

static int64_t u4sa_mag_ok(int64_t L) {
  if (L == 0) return 0;
  if (L < 0 && L + I64MAX < 0) return 0;
  return 1;
}

static int64_t u4sa_mag(int64_t L) {
  if (!u4sa_mag_ok(L)) return 0;
  if (L < 0) return 0 - L;
  return L;
}

static int64_t u4sa_lq_ok(int64_t L) {
  if (L <= 0) return 0;
  if (!u4sa_mul_ok(L, Q16)) return 0;
  return 1;
}

static int64_t u4sa_lq(int64_t L) {
  if (!u4sa_lq_ok(L)) return 0;
  return L * Q16;
}

static int64_t u4sa_amount0_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, hi, num, d;
  if (sa <= 0 || sb <= 0) return 0;
  if (!u4sa_lq_ok(L)) return 0;
  lo = u4sa_lo(sa, sb);
  hi = u4sa_hi(sa, sb);
  num = u4sa_lq(L);
  d = hi - lo;
  if (!u4sa_mul_ok(num, d)) return 0;
  return 1;
}

static int64_t u4sa_step_school(int64_t sa, int64_t sb, int64_t L) {
  int64_t hi, num, d;
  if (!u4sa_amount0_ok(sa, sb, L)) return 0;
  hi = u4sa_hi(sa, sb);
  num = u4sa_lq(L);
  d = hi - u4sa_lo(sa, sb);
  return (num * d) / hi;
}

static int64_t u4sa_step_i128(int64_t sa, int64_t sb, int64_t L) {
#if defined(__SIZEOF_INT128__)
  int64_t hi, num, d;
  __int128 p;
  if (!u4sa_amount0_ok(sa, sb, L)) return 0;
  hi = u4sa_hi(sa, sb);
  num = u4sa_lq(L);
  d = hi - u4sa_lo(sa, sb);
  p = (__int128)num * (__int128)d;
  if (p > (__int128)I64MAX) return 0;
  return (int64_t)(p / (__int128)hi);
#else
  return u4sa_step_school(sa, sb, L);
#endif
}

static int64_t u4sa_step(int64_t sa, int64_t sb, int64_t L) {
  return use_i128 ? u4sa_step_i128(sa, sb, L) : u4sa_step_school(sa, sb, L);
}

static int64_t u4sa_amount0(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, st;
  if (!u4sa_amount0_ok(sa, sb, L)) return 0;
  lo = u4sa_lo(sa, sb);
  st = u4sa_step(sa, sb, L);
  return st / lo;
}

static int64_t u4sa_amount0_rem_restore(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, st, q;
  if (!u4sa_amount0_ok(sa, sb, L)) return 0;
  lo = u4sa_lo(sa, sb);
  st = u4sa_step(sa, sb, L);
  q = st / lo;
  return st - q * lo;
}

static int64_t u4sa_amount0_rem_c(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, st, q, r;
  if (!u4sa_amount0_ok(sa, sb, L)) return 0;
  lo = u4sa_lo(sa, sb);
  st = u4sa_step(sa, sb, L);
  q = st / lo;
  r = st % lo;
  if (r < 0) return 0;
  if (st != q * lo + r) return 0;
  return r;
}

static int64_t u4sa_amount0_rem(int64_t sa, int64_t sb, int64_t L) {
  return use_cmod ? u4sa_amount0_rem_c(sa, sb, L) : u4sa_amount0_rem_restore(sa, sb, L);
}

static int64_t u4sa_amount0_up_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, hi, num, d, st, r1, q, r2;
  if (!u4sa_amount0_ok(sa, sb, L)) return 0;
  lo = u4sa_lo(sa, sb);
  hi = u4sa_hi(sa, sb);
  num = u4sa_lq(L);
  d = hi - lo;
  st = u4sa_step(sa, sb, L);
  if (use_cmod) {
    r1 = (num * d) % hi;
    if (r1 < 0) return 0;
    if (num * d != st * hi + r1) return 0;
  } else {
    r1 = (num * d) - st * hi;
  }
  if (r1 > 0) {
    if (st == I64MAX) return 0;
    st = st + 1;
  }
  q = st / lo;
  r2 = use_cmod ? (st % lo) : (st - q * lo);
  if (use_cmod && (r2 < 0 || st != q * lo + r2)) return 0;
  if (r2 > 0 && q == I64MAX) return 0;
  return 1;
}

static int64_t u4sa_amount0_up(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, hi, num, d, st, r1, q, r2;
  if (!u4sa_amount0_up_ok(sa, sb, L)) return 0;
  lo = u4sa_lo(sa, sb);
  hi = u4sa_hi(sa, sb);
  num = u4sa_lq(L);
  d = hi - lo;
  st = u4sa_step(sa, sb, L);
  r1 = use_cmod ? ((num * d) % hi) : ((num * d) - st * hi);
  if (r1 > 0) st = st + 1;
  q = st / lo;
  r2 = use_cmod ? (st % lo) : (st - q * lo);
  if (r2 > 0) return q + 1;
  return q;
}

static int64_t u4sa_amount1_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t d;
  if (sa <= 0 || sb <= 0) return 0;
  if (!u4sa_lq_ok(L)) return 0;
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  if (!u4sa_mul_ok(L, d)) return 0;
  return 1;
}

static int64_t u4sa_amount1_school(int64_t sa, int64_t sb, int64_t L) {
  int64_t d;
  if (!u4sa_amount1_ok(sa, sb, L)) return 0;
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  return (L * d) / Q16;
}

static int64_t u4sa_amount1_i128(int64_t sa, int64_t sb, int64_t L) {
#if defined(__SIZEOF_INT128__)
  int64_t d;
  __int128 p;
  if (!u4sa_amount1_ok(sa, sb, L)) return 0;
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  p = (__int128)L * (__int128)d;
  if (p > (__int128)I64MAX) return 0;
  return (int64_t)(p / (__int128)Q16);
#else
  return u4sa_amount1_school(sa, sb, L);
#endif
}

static int64_t u4sa_amount1(int64_t sa, int64_t sb, int64_t L) {
  return use_i128 ? u4sa_amount1_i128(sa, sb, L) : u4sa_amount1_school(sa, sb, L);
}

static int64_t u4sa_amount1_rem_restore(int64_t sa, int64_t sb, int64_t L) {
  int64_t d, prod, q;
  if (!u4sa_amount1_ok(sa, sb, L)) return 0;
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  prod = L * d;
  q = prod / Q16;
  return prod - q * Q16;
}

static int64_t u4sa_amount1_rem_c(int64_t sa, int64_t sb, int64_t L) {
  int64_t d, prod, q, r;
  if (!u4sa_amount1_ok(sa, sb, L)) return 0;
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  prod = L * d;
  q = prod / Q16;
  r = prod % Q16;
  if (r < 0) return 0;
  if (prod != q * Q16 + r) return 0;
  return r;
}

static int64_t u4sa_amount1_rem(int64_t sa, int64_t sb, int64_t L) {
  return use_cmod ? u4sa_amount1_rem_c(sa, sb, L) : u4sa_amount1_rem_restore(sa, sb, L);
}

static int64_t u4sa_amount1_up_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t d, prod, q, r;
  if (!u4sa_amount1_ok(sa, sb, L)) return 0;
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  prod = L * d;
  q = prod / Q16;
  r = use_cmod ? (prod % Q16) : (prod - q * Q16);
  if (use_cmod && (r < 0 || prod != q * Q16 + r)) return 0;
  if (r > 0 && q == I64MAX) return 0;
  return 1;
}

static int64_t u4sa_amount1_up(int64_t sa, int64_t sb, int64_t L) {
  int64_t d, prod, q, r;
  if (!u4sa_amount1_up_ok(sa, sb, L)) return 0;
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  prod = L * d;
  q = prod / Q16;
  r = use_cmod ? (prod % Q16) : (prod - q * Q16);
  if (r > 0) return q + 1;
  return q;
}

static int64_t u4sa_amount0_signed_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t mag;
  if (!u4sa_mag_ok(L)) return 0;
  mag = u4sa_mag(L);
  if (L < 0) return u4sa_amount0_ok(sa, sb, mag);
  return u4sa_amount0_up_ok(sa, sb, mag);
}

static int64_t u4sa_amount0_signed(int64_t sa, int64_t sb, int64_t L) {
  int64_t mag, a;
  if (!u4sa_amount0_signed_ok(sa, sb, L)) return 0;
  mag = u4sa_mag(L);
  if (L < 0) return u4sa_amount0(sa, sb, mag);
  a = u4sa_amount0_up(sa, sb, mag);
  return 0 - a;
}

static int64_t u4sa_amount1_signed_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t mag;
  if (!u4sa_mag_ok(L)) return 0;
  mag = u4sa_mag(L);
  if (L < 0) return u4sa_amount1_ok(sa, sb, mag);
  return u4sa_amount1_up_ok(sa, sb, mag);
}

static int64_t u4sa_amount1_signed(int64_t sa, int64_t sb, int64_t L) {
  int64_t mag, a;
  if (!u4sa_amount1_signed_ok(sa, sb, L)) return 0;
  mag = u4sa_mag(L);
  if (L < 0) return u4sa_amount1(sa, sb, mag);
  a = u4sa_amount1_up(sa, sb, mag);
  return 0 - a;
}

static int selftest(void) {
  int64_t minv;
  use_cmod = 0;
  use_i128 = 0;
  if (u4sa_amount0(65536, 131072, 1000) != 500) return 1;
  if (u4sa_amount0_up(65536, 131072, 1000) != 500) return 1;
  if (u4sa_amount0_signed(65536, 131072, 1000) != -500) return 1;
  if (u4sa_amount0_signed(65536, 131072, -1000) != 500) return 1;
  if (u4sa_amount0(65536, 65537, 1000) != 0) return 1;
  if (u4sa_amount0_up(65536, 65537, 1000) != 1) return 1;
  if (u4sa_amount0_signed(65536, 65537, 1000) != -1) return 1;
  if (u4sa_amount0_signed(65536, 65537, -1000) != 0) return 1;
  if (u4sa_amount1(65536, 131072, 1000) != 1000) return 1;
  if (u4sa_amount1_signed(65536, 131072, 1000) != -1000) return 1;
  if (u4sa_amount1_signed(65536, 131072, -1000) != 1000) return 1;
  if (u4sa_amount1(65536, 65537, 1000) != 0) return 1;
  if (u4sa_amount1_up(65536, 65537, 1000) != 1) return 1;
  if (u4sa_amount1_signed(65536, 65537, 1000) != -1) return 1;
  if (u4sa_amount1_signed(65536, 65537, -1000) != 0) return 1;
  if (u4sa_amount0_signed(65536, 98304, 2000) != -667) return 1;
  if (u4sa_amount0_signed(65536, 98304, -2000) != 666) return 1;
  if (u4sa_amount1_signed(65536, 98304, 2000) != -1000) return 1;
  if (u4sa_amount0_signed_ok(0, 65536, 1000) != 0) return 1;
  if (u4sa_amount0_signed_ok(65536, 131072, 0) != 0) return 1;
  minv = 0 - I64MAX;
  minv = minv - 1;
  if (u4sa_mag_ok(minv) != 0) return 1;
  if (u4sa_amount0_signed_ok(65536, 131072, minv) != 0) return 1;
  if (u4sa_amount0_signed(65536, 131072, minv) != 0) return 1;
  if (u4sa_amount0_rem(65536, 65537, 1000) != 999) return 1;
  if (u4sa_amount1_rem(65536, 65537, 1000) != 1000) return 1;
  use_cmod = 1;
  if (u4sa_amount0_rem(65536, 65537, 1000) != 999) return 1;
  if (u4sa_amount1_rem(65536, 65537, 1000) != 1000) return 1;
  if (u4sa_amount0_signed(65536, 65537, 1000) != -1) return 1;
  if (u4sa_amount1_signed(65536, 65537, 1000) != -1) return 1;
  if (u4sa_amount0_signed(65536, 98304, 2000) != -667) return 1;
  use_i128 = 1;
  use_cmod = 0;
  if (u4sa_amount0_signed(65536, 131072, 1000) != -500) return 1;
  if (u4sa_amount0_signed(65536, 65537, 1000) != -1) return 1;
  if (u4sa_amount1_signed(65536, 131072, -1000) != 1000) return 1;
  if (u4sa_amount0_signed(65536, 98304, -2000) != 666) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_signedamt_c11 selftest\n", stderr);
  fputs("  i64_max | q | mag_ok L | mag L | mul_ok A B | lo A B | hi A B\n", stderr);
  fputs("  amount0_ok SA SB L | amount0 SA SB L [--i128]\n", stderr);
  fputs("  amount0_rem SA SB L [--cmod] | amount0_up SA SB L [--cmod|--i128]\n", stderr);
  fputs("  amount1_ok SA SB L | amount1 SA SB L [--i128]\n", stderr);
  fputs("  amount1_rem SA SB L [--cmod] | amount1_up SA SB L [--cmod|--i128]\n", stderr);
  fputs("  amount0_signed_ok SA SB L | amount0_signed SA SB L [--cmod|--i128]\n", stderr);
  fputs("  amount1_signed_ok SA SB L | amount1_signed SA SB L [--cmod|--i128]\n", stderr);
}

static int has_flag(int argc, char **argv, const char *flag) {
  int i;
  for (i = 2; i < argc; i++)
    if (strcmp(argv[i], flag) == 0) return 1;
  return 0;
}

static int64_t arg(char **argv, int i) { return strtoll(argv[i], NULL, 10); }

int main(int argc, char **argv) {
  const char *cmd;
  if (argc < 2) {
    usage();
    return 2;
  }
  use_cmod = has_flag(argc, argv, "--cmod");
  use_i128 = has_flag(argc, argv, "--i128");
  cmd = argv[1];
  if (strcmp(cmd, "selftest") == 0) return selftest();
  if (strcmp(cmd, "i64_max") == 0) {
    printf("%" PRId64 "\n", u4sa_i64_max());
    return 0;
  }
  if (strcmp(cmd, "q") == 0) {
    printf("%" PRId64 "\n", u4sa_q());
    return 0;
  }
  if (strcmp(cmd, "mag_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4sa_mag_ok(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "mag") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4sa_mag(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "mul_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4sa_mul_ok(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "lo") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4sa_lo(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "hi") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4sa_hi(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "amount0_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount0_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount0") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount0(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount0_rem") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount0_rem(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount0_up_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount0_up_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount0_up") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount0_up(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount1_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount1(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1_rem") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount1_rem(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1_up_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount1_up_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1_up") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount1_up(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount0_signed_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount0_signed_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount0_signed") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount0_signed(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1_signed_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount1_signed_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1_signed") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sa_amount1_signed(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  usage();
  return 2;
}
