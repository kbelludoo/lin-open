/*
 * Independent C11 oracle for Uniswap v4 SqrtPriceMath.getAmount1Delta
 * / getNextSqrtPriceFromAmount1RoundingDown (specified uint64-scale
 * Q16 leftover).
 *
 * Two implementations of floor(L*|sb-sa|/Q) and floor(amount*Q/L):
 *   1. schoolbook overflow check then (a*b)/d
 *      (same control flow as the LIN clone)
 *   2. __int128 product XOR the same overflow bound
 *
 * Two implementations of remainder:
 *   1. restore remainder  (a*b) - q*d
 *   2. C11 (a*b)%d remainder identity  prod == q*d + r with 0<=r<d
 *
 * ceil is floor + 1 iff remainder > 0, fail-close if floor==I64MAX.
 * Consensus of (1) XOR (2) is required before any LIN comparison.
 * Not linked into the LIN compiler TCB. Yul mulmod / Q64.96 is
 * not called.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/SqrtPriceMath.sol (MIT).
 * Original C11. Assembly, uint160, uint128, uint256, mulmod, Q96,
 * FullMath and getAmount0Delta are sentinels, not executed.
 * Solidity source is not vendored.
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

static int64_t u4sp_i64_max(void) { return I64MAX; }
static int64_t u4sp_q(void) { return Q16; }

static int64_t u4sp_mul_ok(int64_t a, int64_t b) {
  int64_t q;
  if (a < 0 || b < 0) return 0;
  if (a == 0 || b == 0) return 1;
  q = I64MAX / a;
  if (b > q) return 0;
  return 1;
}

static int64_t u4sp_abs_diff(int64_t a, int64_t b) {
  return a > b ? a - b : b - a;
}

static int64_t u4sp_amount1_ok(int64_t sa, int64_t sb, int64_t L) {
  if (sa <= 0 || sb <= 0 || L <= 0) return 0;
  if (!u4sp_mul_ok(L, u4sp_abs_diff(sa, sb))) return 0;
  return 1;
}

static int64_t u4sp_amount1_school(int64_t sa, int64_t sb, int64_t L) {
  if (!u4sp_amount1_ok(sa, sb, L)) return 0;
  return (L * u4sp_abs_diff(sa, sb)) / Q16;
}

static int64_t u4sp_amount1_i128(int64_t sa, int64_t sb, int64_t L) {
#if defined(__SIZEOF_INT128__)
  __int128 p;
  int64_t d;
  if (!u4sp_amount1_ok(sa, sb, L)) return 0;
  d = u4sp_abs_diff(sa, sb);
  p = (__int128)L * (__int128)d;
  if (p > (__int128)I64MAX) return 0;
  return (int64_t)(p / (__int128)Q16);
#else
  return u4sp_amount1_school(sa, sb, L);
#endif
}

static int64_t u4sp_amount1(int64_t sa, int64_t sb, int64_t L) {
  return use_i128 ? u4sp_amount1_i128(sa, sb, L) : u4sp_amount1_school(sa, sb, L);
}

static int64_t u4sp_amount1_rem_restore(int64_t sa, int64_t sb, int64_t L) {
  int64_t q;
  int64_t prod;
  if (!u4sp_amount1_ok(sa, sb, L)) return 0;
  prod = L * u4sp_abs_diff(sa, sb);
  q = prod / Q16;
  return prod - q * Q16;
}

static int64_t u4sp_amount1_rem_c(int64_t sa, int64_t sb, int64_t L) {
  int64_t prod;
  int64_t q;
  int64_t r;
  if (!u4sp_amount1_ok(sa, sb, L)) return 0;
  prod = L * u4sp_abs_diff(sa, sb);
  q = prod / Q16;
  r = prod % Q16;
  if (r < 0) return 0;
  if (prod != q * Q16 + r) return 0;
  return r;
}

static int64_t u4sp_amount1_rem(int64_t sa, int64_t sb, int64_t L) {
  return use_cmod ? u4sp_amount1_rem_c(sa, sb, L) : u4sp_amount1_rem_restore(sa, sb, L);
}

static int64_t u4sp_amount1_up_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t q;
  int64_t r;
  if (!u4sp_amount1_ok(sa, sb, L)) return 0;
  q = u4sp_amount1(sa, sb, L);
  r = u4sp_amount1_rem(sa, sb, L);
  if (r > 0 && q == I64MAX) return 0;
  return 1;
}

static int64_t u4sp_amount1_up(int64_t sa, int64_t sb, int64_t L) {
  int64_t q;
  int64_t r;
  if (!u4sp_amount1_up_ok(sa, sb, L)) return 0;
  q = u4sp_amount1(sa, sb, L);
  r = u4sp_amount1_rem(sa, sb, L);
  if (r > 0) return q + 1;
  return q;
}

static int64_t u4sp_quot_ok(int64_t amount, int64_t L) {
  if (amount < 0 || L <= 0) return 0;
  if (!u4sp_mul_ok(amount, Q16)) return 0;
  return 1;
}

static int64_t u4sp_quot_floor_school(int64_t amount, int64_t L) {
  if (!u4sp_quot_ok(amount, L)) return 0;
  return (amount * Q16) / L;
}

static int64_t u4sp_quot_floor_i128(int64_t amount, int64_t L) {
#if defined(__SIZEOF_INT128__)
  __int128 p;
  if (!u4sp_quot_ok(amount, L)) return 0;
  p = (__int128)amount * (__int128)Q16;
  if (p > (__int128)I64MAX) return 0;
  return (int64_t)(p / (__int128)L);
#else
  return u4sp_quot_floor_school(amount, L);
#endif
}

static int64_t u4sp_quot_floor(int64_t amount, int64_t L) {
  return use_i128 ? u4sp_quot_floor_i128(amount, L) : u4sp_quot_floor_school(amount, L);
}

static int64_t u4sp_quot_rem_restore(int64_t amount, int64_t L) {
  int64_t q;
  int64_t prod;
  if (!u4sp_quot_ok(amount, L)) return 0;
  prod = amount * Q16;
  q = prod / L;
  return prod - q * L;
}

static int64_t u4sp_quot_rem_c(int64_t amount, int64_t L) {
  int64_t prod;
  int64_t q;
  int64_t r;
  if (!u4sp_quot_ok(amount, L)) return 0;
  prod = amount * Q16;
  q = prod / L;
  r = prod % L;
  if (r < 0) return 0;
  if (prod != q * L + r) return 0;
  return r;
}

static int64_t u4sp_quot_rem(int64_t amount, int64_t L) {
  return use_cmod ? u4sp_quot_rem_c(amount, L) : u4sp_quot_rem_restore(amount, L);
}

static int64_t u4sp_quot_ceil_ok(int64_t amount, int64_t L) {
  int64_t q;
  int64_t r;
  if (!u4sp_quot_ok(amount, L)) return 0;
  q = u4sp_quot_floor(amount, L);
  r = u4sp_quot_rem(amount, L);
  if (r > 0 && q == I64MAX) return 0;
  return 1;
}

static int64_t u4sp_quot_ceil(int64_t amount, int64_t L) {
  int64_t q;
  int64_t r;
  if (!u4sp_quot_ceil_ok(amount, L)) return 0;
  q = u4sp_quot_floor(amount, L);
  r = u4sp_quot_rem(amount, L);
  if (r > 0) return q + 1;
  return q;
}

static int64_t u4sp_next_add_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t q;
  int64_t room;
  if (sqrtP <= 0) return 0;
  if (!u4sp_quot_ok(amount, L)) return 0;
  q = u4sp_quot_floor(amount, L);
  room = I64MAX - sqrtP;
  if (q > room) return 0;
  return 1;
}

static int64_t u4sp_next_add(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t q;
  if (!u4sp_next_add_ok(sqrtP, L, amount)) return 0;
  q = u4sp_quot_floor(amount, L);
  return sqrtP + q;
}

static int64_t u4sp_next_sub_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t q;
  if (sqrtP <= 0) return 0;
  if (!u4sp_quot_ceil_ok(amount, L)) return 0;
  q = u4sp_quot_ceil(amount, L);
  if (sqrtP <= q) return 0;
  return 1;
}

static int64_t u4sp_next_sub(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t q;
  if (!u4sp_next_sub_ok(sqrtP, L, amount)) return 0;
  q = u4sp_quot_ceil(amount, L);
  return sqrtP - q;
}

static int selftest(void) {
  use_cmod = 0;
  use_i128 = 0;
  if (u4sp_amount1(65536, 131072, 1000) != 1000) return 1;
  if (u4sp_amount1_up(65536, 131072, 1000) != 1000) return 1;
  if (u4sp_amount1(65536, 65537, 1000) != 0) return 1;
  if (u4sp_amount1_up(65536, 65537, 1000) != 1) return 1;
  if (u4sp_amount1_rem(65536, 65537, 1000) != 1000) return 1;
  if (u4sp_amount1(131072, 65536, 1000) != 1000) return 1;
  if (u4sp_amount1(65536, 65536, 1000) != 0) return 1;
  if (u4sp_amount1_up(65536, 65536, 1000) != 0) return 1;
  if (u4sp_next_add(65536, 1000, 1000) != 131072) return 1;
  if (u4sp_next_sub(131072, 1000, 1000) != 65536) return 1;
  if (u4sp_next_sub_ok(65536, 1000, 1000) != 0) return 1;
  if (u4sp_next_sub(65536, 1000, 1000) != 0) return 1;
  if (u4sp_quot_floor(1, 1000) != 65) return 1;
  if (u4sp_quot_rem(1, 1000) != 536) return 1;
  if (u4sp_quot_ceil(1, 1000) != 66) return 1;
  if (u4sp_next_add(65536, 1000, 1) != 65601) return 1;
  if (u4sp_next_sub(131072, 1000, 1) != 131006) return 1;
  if (u4sp_amount1_ok(0, 65536, 1000) != 0) return 1;
  if (u4sp_amount1_ok(65536, 131072, 0) != 0) return 1;
  if (u4sp_mul_ok(4294967296LL, 4294967296LL) != 0) return 1;
  if (u4sp_amount1(1, 4294967297LL, 4294967296LL) != 0) return 1;
  if (u4sp_amount1(65536, 98304, 2000) != 1000) return 1;
  if (u4sp_next_add(65536, 1000, 0) != 65536) return 1;
  use_cmod = 1;
  if (u4sp_amount1_rem(65536, 65537, 1000) != 1000) return 1;
  if (u4sp_amount1_up(65536, 65537, 1000) != 1) return 1;
  if (u4sp_quot_rem(1, 1000) != 536) return 1;
  if (u4sp_quot_ceil(1, 1000) != 66) return 1;
  use_i128 = 1;
  if (u4sp_amount1(65536, 131072, 1000) != 1000) return 1;
  if (u4sp_quot_floor(1, 1000) != 65) return 1;
  if (u4sp_next_add(65536, 1000, 1000) != 131072) return 1;
  if (u4sp_amount1(1, 4294967297LL, 4294967296LL) != 0) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_sqrtprice_c11 selftest\n", stderr);
  fputs("  i64_max | q\n", stderr);
  fputs("  mul_ok A B | abs_diff A B | amount1_ok SA SB L\n", stderr);
  fputs("  amount1 SA SB L [--i128] | amount1_rem SA SB L [--cmod]\n", stderr);
  fputs("  amount1_up_ok SA SB L | amount1_up SA SB L [--cmod|--i128]\n", stderr);
  fputs("  quot_ok AMOUNT L | quot_floor AMOUNT L [--i128]\n", stderr);
  fputs("  quot_rem AMOUNT L [--cmod] | quot_ceil_ok AMOUNT L | quot_ceil AMOUNT L [--cmod|--i128]\n", stderr);
  fputs("  next_add_ok SQRTP L AMOUNT | next_add SQRTP L AMOUNT [--i128]\n", stderr);
  fputs("  next_sub_ok SQRTP L AMOUNT | next_sub SQRTP L AMOUNT [--cmod|--i128]\n", stderr);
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
    printf("%" PRId64 "\n", u4sp_i64_max());
    return 0;
  }
  if (strcmp(cmd, "q") == 0) {
    printf("%" PRId64 "\n", u4sp_q());
    return 0;
  }
  if (strcmp(cmd, "mul_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4sp_mul_ok(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "abs_diff") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4sp_abs_diff(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "amount1_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sp_amount1_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sp_amount1(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1_rem") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sp_amount1_rem(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1_up_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sp_amount1_up_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "amount1_up") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sp_amount1_up(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "quot_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4sp_quot_ok(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "quot_floor") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4sp_quot_floor(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "quot_rem") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4sp_quot_rem(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "quot_ceil_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4sp_quot_ceil_ok(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "quot_ceil") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4sp_quot_ceil(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "next_add_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sp_next_add_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "next_add") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sp_next_add(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "next_sub_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sp_next_sub_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "next_sub") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4sp_next_sub(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  usage();
  return 2;
}
