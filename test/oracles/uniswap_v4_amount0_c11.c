/*
 * Independent C11 oracle for Uniswap v4 SqrtPriceMath.getAmount0Delta
 * / getNextSqrtPriceFromAmount0RoundingUp (specified uint64-scale
 * Q16 leftover).
 *
 * Two implementations of nested floor((L*Q*|sb-sa|/hi)/lo) and
 * ceil((L*Q)*sqrtP/den):
 *   1. schoolbook overflow check then (a*b)/d
 *      (same control flow as the LIN clone)
 *   2. __int128 product XOR the same overflow bound
 *
 * Two implementations of remainder:
 *   1. restore remainder  (a*b) - q*d
 *   2. C11 (a*b)%d remainder identity  prod == q*d + r with 0<=r<d
 *
 * Nested ceil is floor + 1 iff remainder > 0, fail-close if floor==I64MAX.
 * Consensus of (1) XOR (2) is required before any LIN comparison.
 * Not linked into the LIN compiler TCB. Yul mulmod / Q64.96 is
 * not called.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/SqrtPriceMath.sol (MIT).
 * Original C11. Assembly, uint160, uint128, uint256, mulmod, Q96,
 * FullMath, UnsafeMath, unchecked, SafeCast and getAmount1Delta are
 * sentinels, not executed. Solidity source is not vendored.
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

static int64_t u4a0_i64_max(void) { return I64MAX; }
static int64_t u4a0_q(void) { return Q16; }

static int64_t u4a0_mul_ok(int64_t a, int64_t b) {
  int64_t q;
  if (a < 0 || b < 0) return 0;
  if (a == 0 || b == 0) return 1;
  q = I64MAX / a;
  if (b > q) return 0;
  return 1;
}

static int64_t u4a0_lo(int64_t a, int64_t b) { return a < b ? a : b; }
static int64_t u4a0_hi(int64_t a, int64_t b) { return a > b ? a : b; }

static int64_t u4a0_lq_ok(int64_t L) {
  if (L <= 0) return 0;
  if (!u4a0_mul_ok(L, Q16)) return 0;
  return 1;
}

static int64_t u4a0_lq(int64_t L) {
  if (!u4a0_lq_ok(L)) return 0;
  return L * Q16;
}

static int64_t u4a0_amount0_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, hi, num, d;
  if (sa <= 0 || sb <= 0) return 0;
  if (!u4a0_lq_ok(L)) return 0;
  lo = u4a0_lo(sa, sb);
  hi = u4a0_hi(sa, sb);
  num = u4a0_lq(L);
  d = hi - lo;
  if (!u4a0_mul_ok(num, d)) return 0;
  return 1;
}

static int64_t u4a0_step_school(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, hi, num, d;
  if (!u4a0_amount0_ok(sa, sb, L)) return 0;
  lo = u4a0_lo(sa, sb);
  hi = u4a0_hi(sa, sb);
  num = u4a0_lq(L);
  d = hi - lo;
  (void)lo;
  return (num * d) / hi;
}

static int64_t u4a0_step_i128(int64_t sa, int64_t sb, int64_t L) {
#if defined(__SIZEOF_INT128__)
  int64_t lo, hi, num, d;
  __int128 p;
  if (!u4a0_amount0_ok(sa, sb, L)) return 0;
  lo = u4a0_lo(sa, sb);
  hi = u4a0_hi(sa, sb);
  num = u4a0_lq(L);
  d = hi - lo;
  (void)lo;
  p = (__int128)num * (__int128)d;
  if (p > (__int128)I64MAX) return 0;
  return (int64_t)(p / (__int128)hi);
#else
  return u4a0_step_school(sa, sb, L);
#endif
}

static int64_t u4a0_step(int64_t sa, int64_t sb, int64_t L) {
  return use_i128 ? u4a0_step_i128(sa, sb, L) : u4a0_step_school(sa, sb, L);
}

static int64_t u4a0_amount0(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, st;
  if (!u4a0_amount0_ok(sa, sb, L)) return 0;
  lo = u4a0_lo(sa, sb);
  st = u4a0_step(sa, sb, L);
  return st / lo;
}

static int64_t u4a0_amount0_rem_restore(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, st, q;
  if (!u4a0_amount0_ok(sa, sb, L)) return 0;
  lo = u4a0_lo(sa, sb);
  st = u4a0_step(sa, sb, L);
  q = st / lo;
  return st - q * lo;
}

static int64_t u4a0_amount0_rem_c(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, st, q, r;
  if (!u4a0_amount0_ok(sa, sb, L)) return 0;
  lo = u4a0_lo(sa, sb);
  st = u4a0_step(sa, sb, L);
  q = st / lo;
  r = st % lo;
  if (r < 0) return 0;
  if (st != q * lo + r) return 0;
  return r;
}

static int64_t u4a0_amount0_rem(int64_t sa, int64_t sb, int64_t L) {
  return use_cmod ? u4a0_amount0_rem_c(sa, sb, L) : u4a0_amount0_rem_restore(sa, sb, L);
}

static int64_t u4a0_amount0_up_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, hi, num, d, st, r1, q, r2;
  if (!u4a0_amount0_ok(sa, sb, L)) return 0;
  lo = u4a0_lo(sa, sb);
  hi = u4a0_hi(sa, sb);
  num = u4a0_lq(L);
  d = hi - lo;
  st = u4a0_step(sa, sb, L);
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

static int64_t u4a0_amount0_up(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo, hi, num, d, st, r1, q, r2;
  if (!u4a0_amount0_up_ok(sa, sb, L)) return 0;
  lo = u4a0_lo(sa, sb);
  hi = u4a0_hi(sa, sb);
  num = u4a0_lq(L);
  d = hi - lo;
  st = u4a0_step(sa, sb, L);
  r1 = use_cmod ? ((num * d) % hi) : ((num * d) - st * hi);
  if (r1 > 0) st = st + 1;
  q = st / lo;
  r2 = use_cmod ? (st % lo) : (st - q * lo);
  if (r2 > 0) return q + 1;
  return q;
}

static int64_t u4a0_muldiv_ceil_ok(int64_t a, int64_t b, int64_t d) {
  int64_t q, r, prod;
  if (d <= 0) return 0;
  if (!u4a0_mul_ok(a, b)) return 0;
  prod = a * b;
  q = prod / d;
  r = use_cmod ? (prod % d) : (prod - q * d);
  if (use_cmod && (r < 0 || prod != q * d + r)) return 0;
  if (r > 0 && q == I64MAX) return 0;
  return 1;
}

static int64_t u4a0_muldiv_ceil_school(int64_t a, int64_t b, int64_t d) {
  int64_t q, r, prod;
  if (!u4a0_muldiv_ceil_ok(a, b, d)) return 0;
  prod = a * b;
  q = prod / d;
  r = use_cmod ? (prod % d) : (prod - q * d);
  if (r > 0) return q + 1;
  return q;
}

static int64_t u4a0_muldiv_ceil_i128(int64_t a, int64_t b, int64_t d) {
#if defined(__SIZEOF_INT128__)
  __int128 p;
  int64_t q, r;
  if (d <= 0) return 0;
  if (!u4a0_mul_ok(a, b)) return 0;
  p = (__int128)a * (__int128)b;
  if (p > (__int128)I64MAX) return 0;
  q = (int64_t)(p / (__int128)d);
  r = (int64_t)(p - (__int128)q * (__int128)d);
  if (r > 0) {
    if (q == I64MAX) return 0;
    return q + 1;
  }
  return q;
#else
  return u4a0_muldiv_ceil_school(a, b, d);
#endif
}

static int64_t u4a0_muldiv_ceil(int64_t a, int64_t b, int64_t d) {
  return use_i128 ? u4a0_muldiv_ceil_i128(a, b, d) : u4a0_muldiv_ceil_school(a, b, d);
}

static int64_t u4a0_next_add_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num, prod, room, den;
  if (sqrtP <= 0 || amount < 0) return 0;
  if (!u4a0_lq_ok(L)) return 0;
  num = u4a0_lq(L);
  if (!u4a0_mul_ok(amount, sqrtP)) return 0;
  prod = amount * sqrtP;
  room = I64MAX - num;
  if (prod > room) return 0;
  den = num + prod;
  if (!u4a0_muldiv_ceil_ok(num, sqrtP, den)) return 0;
  return 1;
}

static int64_t u4a0_next_add(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num, prod, den;
  if (!u4a0_next_add_ok(sqrtP, L, amount)) return 0;
  num = u4a0_lq(L);
  prod = amount * sqrtP;
  den = num + prod;
  return u4a0_muldiv_ceil(num, sqrtP, den);
}

static int64_t u4a0_next_sub_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num, prod, den;
  if (sqrtP <= 0 || amount < 0) return 0;
  if (!u4a0_lq_ok(L)) return 0;
  num = u4a0_lq(L);
  if (!u4a0_mul_ok(amount, sqrtP)) return 0;
  prod = amount * sqrtP;
  if (num <= prod) return 0;
  den = num - prod;
  if (!u4a0_muldiv_ceil_ok(num, sqrtP, den)) return 0;
  return 1;
}

static int64_t u4a0_next_sub(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num, prod, den;
  if (!u4a0_next_sub_ok(sqrtP, L, amount)) return 0;
  num = u4a0_lq(L);
  prod = amount * sqrtP;
  den = num - prod;
  return u4a0_muldiv_ceil(num, sqrtP, den);
}

static int selftest(void) {
  use_cmod = 0;
  use_i128 = 0;
  if (u4a0_amount0(65536, 131072, 1000) != 500) return 1;
  if (u4a0_amount0_up(65536, 131072, 1000) != 500) return 1;
  if (u4a0_amount0(65536, 65537, 1000) != 0) return 1;
  if (u4a0_amount0_up(65536, 65537, 1000) != 1) return 1;
  if (u4a0_amount0_rem(65536, 65537, 1000) != 999) return 1;
  if (u4a0_amount0(131072, 65536, 1000) != 500) return 1;
  if (u4a0_amount0(65536, 65536, 1000) != 0) return 1;
  if (u4a0_amount0_up(65536, 65536, 1000) != 0) return 1;
  if (u4a0_next_add(131072, 1000, 500) != 65536) return 1;
  if (u4a0_next_sub(65536, 1000, 500) != 131072) return 1;
  if (u4a0_next_sub_ok(65536, 1000, 1000) != 0) return 1;
  if (u4a0_next_sub(65536, 1000, 1000) != 0) return 1;
  if (u4a0_next_add(65536, 1000, 0) != 65536) return 1;
  if (u4a0_next_add(131072, 1000, 1) != 130811) return 1;
  if (u4a0_next_sub(65536, 1000, 1) != 65602) return 1;
  if (u4a0_amount0_ok(0, 65536, 1000) != 0) return 1;
  if (u4a0_amount0_ok(65536, 131072, 0) != 0) return 1;
  if (u4a0_mul_ok(4294967296LL, 4294967296LL) != 0) return 1;
  if (u4a0_amount0(1, 4294967297LL, 4294967296LL) != 0) return 1;
  if (u4a0_amount0(65536, 98304, 2000) != 666) return 1;
  if (u4a0_amount0_up(65536, 98304, 2000) != 667) return 1;
  use_cmod = 1;
  if (u4a0_amount0_rem(65536, 65537, 1000) != 999) return 1;
  if (u4a0_amount0_up(65536, 65537, 1000) != 1) return 1;
  if (u4a0_amount0_up(65536, 98304, 2000) != 667) return 1;
  if (u4a0_next_add(131072, 1000, 1) != 130811) return 1;
  use_i128 = 1;
  use_cmod = 0;
  if (u4a0_amount0(65536, 131072, 1000) != 500) return 1;
  if (u4a0_amount0_up(65536, 65537, 1000) != 1) return 1;
  if (u4a0_next_add(131072, 1000, 500) != 65536) return 1;
  if (u4a0_next_sub(65536, 1000, 500) != 131072) return 1;
  if (u4a0_amount0(1, 4294967297LL, 4294967296LL) != 0) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_amount0_c11 selftest\n", stderr);
  fputs("  i64_max | q\n", stderr);
  fputs("  mul_ok A B | lo A B | hi A B | amount0_ok SA SB L\n", stderr);
  fputs("  amount0 SA SB L [--i128] | amount0_rem SA SB L [--cmod]\n", stderr);
  fputs("  amount0_up_ok SA SB L | amount0_up SA SB L [--cmod|--i128]\n", stderr);
  fputs("  step SA SB L [--i128]\n", stderr);
  fputs("  next_add_ok SQRTP L AMOUNT | next_add SQRTP L AMOUNT [--i128|--cmod]\n", stderr);
  fputs("  next_sub_ok SQRTP L AMOUNT | next_sub SQRTP L AMOUNT [--i128|--cmod]\n", stderr);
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
    printf("%" PRId64 "\n", u4a0_i64_max());
    return 0;
  }
  if (strcmp(cmd, "q") == 0) {
    printf("%" PRId64 "\n", u4a0_q());
    return 0;
  }
  if (strcmp(cmd, "mul_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4a0_mul_ok(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "lo") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4a0_lo(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "hi") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4a0_hi(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "amount0_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4a0_amount0_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "step") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4a0_step(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount0") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4a0_amount0(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount0_rem") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4a0_amount0_rem(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount0_up_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4a0_amount0_up_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount0_up") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4a0_amount0_up(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "next_add_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4a0_next_add_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "next_add") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4a0_next_add(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "next_sub_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4a0_next_sub_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "next_sub") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4a0_next_sub(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  usage();
  return 2;
}
