/*
 * Independent C11 oracle for Uniswap v4 UnsafeMath.divRoundingUp /
 * simpleMulDiv (specified uint64-scale leftover).
 *
 * Two implementations of ceil-div:
 *   1. restore remainder  x - (x/y)*y  then +1 if r>0
 *      (same control flow as the LIN clone)
 *   2. C11 x%y remainder identity  x == q*y + r with 0<=r<y
 *
 * Two implementations of floor(a*b/d):
 *   1. schoolbook overflow check then (a*b)/d
 *   2. __int128 product XOR the same overflow bound
 *
 * Consensus of (1) XOR (2) is required before any LIN comparison.
 * Not linked into the LIN compiler TCB. Yul wrapping mul is not called.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/UnsafeMath.sol (MIT).
 * Original C11. Yul assembly, uint256 wrap, div-by-zero-returns-0 and
 * wrapping a*b are sentinels, not executed. Solidity source is not vendored.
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

static int64_t u4um_i64_max(void) { return I64MAX; }
static int64_t u4um_fee_scale(void) { return FEE_SCALE; }

static int64_t u4um_divup_ok(int64_t x, int64_t y) {
  if (x < 0 || y <= 0) return 0;
  return 1;
}

static int64_t u4um_floor_div(int64_t x, int64_t y) {
  if (!u4um_divup_ok(x, y)) return 0;
  return x / y;
}

static int64_t u4um_rem_restore(int64_t x, int64_t y) {
  int64_t q;
  if (!u4um_divup_ok(x, y)) return 0;
  q = x / y;
  return x - q * y;
}

static int64_t u4um_rem_c(int64_t x, int64_t y) {
  int64_t q;
  int64_t r;
  if (!u4um_divup_ok(x, y)) return 0;
  q = x / y;
  r = x % y;
  if (r < 0) return 0;
  if (x != q * y + r) return 0;
  return r;
}

static int64_t u4um_rem(int64_t x, int64_t y) {
  return use_cmod ? u4um_rem_c(x, y) : u4um_rem_restore(x, y);
}

static int64_t u4um_divup(int64_t x, int64_t y) {
  int64_t q;
  int64_t r;
  if (!u4um_divup_ok(x, y)) return 0;
  q = x / y;
  r = u4um_rem(x, y);
  if (r > 0) return q + 1;
  return q;
}

static int64_t u4um_mul_ok(int64_t a, int64_t b) {
  int64_t q;
  if (a < 0 || b < 0) return 0;
  if (a == 0 || b == 0) return 1;
  q = I64MAX / a;
  if (b > q) return 0;
  return 1;
}

static int64_t u4um_muldiv_ok(int64_t a, int64_t b, int64_t d) {
  if (d <= 0) return 0;
  if (!u4um_mul_ok(a, b)) return 0;
  return 1;
}

static int64_t u4um_muldiv_school(int64_t a, int64_t b, int64_t d) {
  if (!u4um_muldiv_ok(a, b, d)) return 0;
  return (a * b) / d;
}

static int64_t u4um_muldiv_i128(int64_t a, int64_t b, int64_t d) {
#if defined(__SIZEOF_INT128__)
  __int128 p;
  if (d <= 0 || a < 0 || b < 0) return 0;
  p = (__int128)a * (__int128)b;
  if (p > (__int128)I64MAX) return 0;
  return (int64_t)(p / (__int128)d);
#else
  return u4um_muldiv_school(a, b, d);
#endif
}

static int64_t u4um_muldiv(int64_t a, int64_t b, int64_t d) {
  return use_i128 ? u4um_muldiv_i128(a, b, d) : u4um_muldiv_school(a, b, d);
}

static int64_t u4um_fee(int64_t amount, int64_t pips) {
  return u4um_muldiv(amount, pips, FEE_SCALE);
}

static int selftest(void) {
  use_cmod = 0;
  use_i128 = 0;
  if (u4um_divup(10, 3) != 4) return 1;
  if (u4um_divup(9, 3) != 3) return 1;
  if (u4um_floor_div(10, 3) != 3) return 1;
  if (u4um_rem(10, 3) != 1) return 1;
  if (u4um_divup(1000000, 3) != 333334) return 1;
  if (u4um_floor_div(1000000, 3) != 333333) return 1;
  if (u4um_divup(0, 5) != 0) return 1;
  if (u4um_divup(1, 1000000) != 1) return 1;
  if (u4um_divup_ok(1, 0) != 0) return 1;
  if (u4um_divup(1, 0) != 0) return 1;
  if (u4um_divup_ok(-1, 2) != 0) return 1;
  if (u4um_fee(1000000, 3000) != 3000) return 1;
  if (u4um_muldiv(10, 3, 2) != 15) return 1;
  if (u4um_muldiv(1000000000000000LL, 997, 1000) != 997000000000000LL) return 1;
  if (u4um_muldiv_ok(1000000000000000000LL, 997, 1000) != 0) return 1;
  if (u4um_muldiv(1000000000000000000LL, 997, 1000) != 0) return 1;
  if (u4um_mul_ok(4294967296LL, 4294967296LL) != 0) return 1;
  if (u4um_muldiv(4294967296LL, 4294967296LL, 1) != 0) return 1;
  if (u4um_muldiv_ok(10, 3, 0) != 0) return 1;
  if (u4um_muldiv(1, 1, 1) != 1) return 1;
  if (u4um_muldiv(0, 99, 7) != 0) return 1;
  if (u4um_fee(1000000000000000LL, 3000) != 3000000000000LL) return 1;
  use_cmod = 1;
  if (u4um_divup(10, 3) != 4) return 1;
  if (u4um_divup(1000000, 3) != 333334) return 1;
  if (u4um_rem(10, 3) != 1) return 1;
  if (u4um_rem(9, 3) != 0) return 1;
  use_i128 = 1;
  if (u4um_muldiv(10, 3, 2) != 15) return 1;
  if (u4um_fee(1000000, 3000) != 3000) return 1;
  if (u4um_muldiv(1000000000000000LL, 997, 1000) != 997000000000000LL) return 1;
  if (u4um_muldiv(1000000000000000000LL, 997, 1000) != 0) return 1;
  if (u4um_muldiv(4294967296LL, 4294967296LL, 1) != 0) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_unsafemath_c11 selftest\n", stderr);
  fputs("  i64_max | fee_scale\n", stderr);
  fputs("  divup_ok X Y | floor_div X Y | rem X Y [--cmod] | divup X Y [--cmod]\n", stderr);
  fputs("  mul_ok A B | muldiv_ok A B D | muldiv A B D [--i128]\n", stderr);
  fputs("  fee AMOUNT PIPS [--i128]\n", stderr);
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
    printf("%" PRId64 "\n", u4um_i64_max());
    return 0;
  }
  if (strcmp(cmd, "fee_scale") == 0) {
    printf("%" PRId64 "\n", u4um_fee_scale());
    return 0;
  }
  if (strcmp(cmd, "divup_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4um_divup_ok(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "floor_div") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4um_floor_div(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "rem") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4um_rem(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "divup") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4um_divup(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "mul_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4um_mul_ok(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "muldiv_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4um_muldiv_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "muldiv") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4um_muldiv(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "fee") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4um_fee(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  usage();
  return 2;
}
