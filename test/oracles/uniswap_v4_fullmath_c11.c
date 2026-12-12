/*
 * Independent C11 oracle for Uniswap v4 FullMath.mulDiv /
 * mulDivRoundingUp (specified uint64-scale leftover).
 *
 * Two implementations of floor(a*b/d):
 *   1. schoolbook overflow check then (a*b)/d
 *      (same control flow as the LIN clone)
 *   2. __int128 product XOR the same overflow bound
 *
 * Two implementations of product remainder:
 *   1. restore remainder  (a*b) - q*d
 *   2. C11 (a*b)%d remainder identity  prod == q*d + r with 0<=r<d
 *
 * ceil is floor + 1 iff remainder > 0, fail-close if floor==I64MAX.
 * Consensus of (1) XOR (2) is required before any LIN comparison.
 * Not linked into the LIN compiler TCB. Yul mulmod / 512-bit CRT is
 * not called.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/FullMath.sol (MIT).
 * Original C11. Assembly, uint256, mulmod, not(0), unchecked Newton
 * inverse and phantom-overflow CRT are sentinels, not executed.
 * Solidity source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((int64_t)9223372036854775807LL)
#define FEE_SCALE ((int64_t)1000000)

static int use_cmod = 0;
static int use_i128 = 0;

static int64_t u4fm_i64_max(void) { return I64MAX; }
static int64_t u4fm_fee_scale(void) { return FEE_SCALE; }

static int64_t u4fm_mul_ok(int64_t a, int64_t b) {
  int64_t q;
  if (a < 0 || b < 0) return 0;
  if (a == 0 || b == 0) return 1;
  q = I64MAX / a;
  if (b > q) return 0;
  return 1;
}

static int64_t u4fm_muldiv_ok(int64_t a, int64_t b, int64_t d) {
  if (d <= 0) return 0;
  if (!u4fm_mul_ok(a, b)) return 0;
  return 1;
}

static int64_t u4fm_muldiv_school(int64_t a, int64_t b, int64_t d) {
  if (!u4fm_muldiv_ok(a, b, d)) return 0;
  return (a * b) / d;
}

static int64_t u4fm_muldiv_i128(int64_t a, int64_t b, int64_t d) {
#if defined(__SIZEOF_INT128__)
  __int128 p;
  if (d <= 0 || a < 0 || b < 0) return 0;
  p = (__int128)a * (__int128)b;
  if (p > (__int128)I64MAX) return 0;
  return (int64_t)(p / (__int128)d);
#else
  return u4fm_muldiv_school(a, b, d);
#endif
}

static int64_t u4fm_muldiv(int64_t a, int64_t b, int64_t d) {
  return use_i128 ? u4fm_muldiv_i128(a, b, d) : u4fm_muldiv_school(a, b, d);
}

static int64_t u4fm_prod_rem_restore(int64_t a, int64_t b, int64_t d) {
  int64_t q;
  if (!u4fm_muldiv_ok(a, b, d)) return 0;
  q = (a * b) / d;
  return (a * b) - q * d;
}

static int64_t u4fm_prod_rem_c(int64_t a, int64_t b, int64_t d) {
  int64_t prod;
  int64_t q;
  int64_t r;
  if (!u4fm_muldiv_ok(a, b, d)) return 0;
  prod = a * b;
  q = prod / d;
  r = prod % d;
  if (r < 0) return 0;
  if (prod != q * d + r) return 0;
  return r;
}

static int64_t u4fm_prod_rem(int64_t a, int64_t b, int64_t d) {
  return use_cmod ? u4fm_prod_rem_c(a, b, d) : u4fm_prod_rem_restore(a, b, d);
}

static int64_t u4fm_muldiv_up_ok(int64_t a, int64_t b, int64_t d) {
  int64_t q;
  int64_t r;
  if (!u4fm_muldiv_ok(a, b, d)) return 0;
  q = u4fm_muldiv(a, b, d);
  r = u4fm_prod_rem(a, b, d);
  if (r > 0 && q == I64MAX) return 0;
  return 1;
}

static int64_t u4fm_muldiv_up(int64_t a, int64_t b, int64_t d) {
  int64_t q;
  int64_t r;
  if (!u4fm_muldiv_up_ok(a, b, d)) return 0;
  q = u4fm_muldiv(a, b, d);
  r = u4fm_prod_rem(a, b, d);
  if (r > 0) return q + 1;
  return q;
}

static int64_t u4fm_fee_floor(int64_t amount, int64_t pips) {
  return u4fm_muldiv(amount, pips, FEE_SCALE);
}

static int64_t u4fm_fee_ceil(int64_t amount, int64_t pips) {
  return u4fm_muldiv_up(amount, pips, FEE_SCALE);
}

static int selftest(void) {
  use_cmod = 0;
  use_i128 = 0;
  if (u4fm_muldiv(10, 3, 2) != 15) return 1;
  if (u4fm_muldiv(10, 3, 4) != 7) return 1;
  if (u4fm_muldiv_up(10, 3, 4) != 8) return 1;
  if (u4fm_prod_rem(10, 3, 4) != 2) return 1;
  if (u4fm_muldiv(1, 1, 3) != 0) return 1;
  if (u4fm_muldiv_up(1, 1, 3) != 1) return 1;
  if (u4fm_muldiv(9, 3, 3) != 9) return 1;
  if (u4fm_muldiv_up(9, 3, 3) != 9) return 1;
  if (u4fm_fee_floor(1000000, 3000) != 3000) return 1;
  if (u4fm_fee_ceil(1000000, 3000) != 3000) return 1;
  if (u4fm_fee_floor(1, 1) != 0) return 1;
  if (u4fm_fee_ceil(1, 1) != 1) return 1;
  if (u4fm_muldiv(1000000000000000LL, 997, 1000) != 997000000000000LL) return 1;
  if (u4fm_muldiv_ok(1000000000000000000LL, 997, 1000) != 0) return 1;
  if (u4fm_muldiv(1000000000000000000LL, 997, 1000) != 0) return 1;
  if (u4fm_mul_ok(4294967296LL, 4294967296LL) != 0) return 1;
  if (u4fm_muldiv(4294967296LL, 4294967296LL, 4294967296LL) != 0) return 1;
  if (u4fm_muldiv_up(4294967296LL, 4294967296LL, 4294967296LL) != 0) return 1;
  if (u4fm_muldiv_ok(10, 3, 0) != 0) return 1;
  if (u4fm_muldiv(1, 1, 1) != 1) return 1;
  if (u4fm_muldiv(0, 99, 7) != 0) return 1;
  if (u4fm_muldiv_up(0, 99, 7) != 0) return 1;
  if (u4fm_fee_floor(1000000000000000LL, 3000) != 3000000000000LL) return 1;
  use_cmod = 1;
  if (u4fm_prod_rem(10, 3, 4) != 2) return 1;
  if (u4fm_muldiv_up(10, 3, 4) != 8) return 1;
  if (u4fm_prod_rem(9, 3, 3) != 0) return 1;
  use_i128 = 1;
  if (u4fm_muldiv(10, 3, 2) != 15) return 1;
  if (u4fm_fee_floor(1000000, 3000) != 3000) return 1;
  if (u4fm_muldiv(1000000000000000LL, 997, 1000) != 997000000000000LL) return 1;
  if (u4fm_muldiv(1000000000000000000LL, 997, 1000) != 0) return 1;
  if (u4fm_muldiv(4294967296LL, 4294967296LL, 4294967296LL) != 0) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_fullmath_c11 selftest\n", stderr);
  fputs("  i64_max | fee_scale\n", stderr);
  fputs("  mul_ok A B | muldiv_ok A B D | muldiv A B D [--i128]\n", stderr);
  fputs("  prod_rem A B D [--cmod] | muldiv_up_ok A B D | muldiv_up A B D [--cmod|--i128]\n", stderr);
  fputs("  fee_floor AMOUNT PIPS [--i128] | fee_ceil AMOUNT PIPS [--cmod|--i128]\n", stderr);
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
    printf("%" PRId64 "\n", u4fm_i64_max());
    return 0;
  }
  if (strcmp(cmd, "fee_scale") == 0) {
    printf("%" PRId64 "\n", u4fm_fee_scale());
    return 0;
  }
  if (strcmp(cmd, "mul_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4fm_mul_ok(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "muldiv_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4fm_muldiv_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "muldiv") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4fm_muldiv(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "prod_rem") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4fm_prod_rem(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "muldiv_up_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4fm_muldiv_up_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "muldiv_up") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4fm_muldiv_up(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "fee_floor") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4fm_fee_floor(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "fee_ceil") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4fm_fee_ceil(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  usage();
  return 2;
}
