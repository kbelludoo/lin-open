/*
 * Independent C11 oracle for Uniswap v4 LiquidityMath.addDelta
 * (uint64-scale).
 *
 * Two implementations:
 *   1. wrapping-detect unsigned add/sub on uint64 capped at INT64_MAX
 *   2. __int128 add of (x, y) with range check
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN
 * comparison. Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/LiquidityMath.sol
 * addDelta (MIT). Original C11. Yul assembly, uint128, int128,
 * signextend and SafeCastOverflow are arguments or sentinels, not
 * executed. Solidity source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)

static int use_i128 = 0;

static int u_add_ok_wrap(uint64_t a, uint64_t b) {
  uint64_t z;
  if (a > I64MAX || b > I64MAX) return 0;
  z = a + b;
  if (z > I64MAX) return 0;
  return z >= a;
}

static int u_add_ok_i128(uint64_t a, uint64_t b) {
  __int128 z;
  if (a > I64MAX || b > I64MAX) return 0;
  z = (__int128)a + (__int128)b;
  return z >= 0 && z <= (__int128)I64MAX;
}

static int u_add_ok(uint64_t a, uint64_t b) {
  return use_i128 ? u_add_ok_i128(a, b) : u_add_ok_wrap(a, b);
}

static int u_sub_ok(uint64_t a, uint64_t b) {
  if (a > I64MAX || b > I64MAX) return 0;
  return a >= b;
}

static int u_mul_ok_wrap(uint64_t a, uint64_t b) {
  uint64_t z;
  if (a > I64MAX || b > I64MAX) return 0;
  if (b == 0 || a == 0) return 1;
  z = a * b;
  if (z > I64MAX) return 0;
  return z / b == a;
}

static int u_mul_ok_i128(uint64_t a, uint64_t b) {
  __int128 z;
  if (a > I64MAX || b > I64MAX) return 0;
  z = (__int128)a * (__int128)b;
  return z >= 0 && z <= (__int128)I64MAX;
}

static int u_mul_ok(uint64_t a, uint64_t b) {
  return use_i128 ? u_mul_ok_i128(a, b) : u_mul_ok_wrap(a, b);
}

static int64_t u4l_liq_ok(int64_t x) { return x < 0 ? 0 : 1; }

static int64_t u4l_neg_ok(int64_t y) {
  int64_t mag;
  if (y >= 0) return 1;
  if (y == INT64_MIN) return 0;
  mag = -y;
  return mag > 0 ? 1 : 0;
}

static int64_t u4l_add_delta_ok_wrap(int64_t x, int64_t y) {
  if (x < 0) return 0;
  if (y == 0) return 1;
  if (y > 0) return u_add_ok_wrap((uint64_t)x, (uint64_t)y);
  if (!u4l_neg_ok(y)) return 0;
  return u_sub_ok((uint64_t)x, (uint64_t)(-y));
}

static int64_t u4l_add_delta_ok_i128(int64_t x, int64_t y) {
  __int128 z;
  if (x < 0) return 0;
  z = (__int128)x + (__int128)y;
  return z >= 0 && z <= (__int128)I64MAX;
}

static int64_t u4l_add_delta_ok(int64_t x, int64_t y) {
  return use_i128 ? u4l_add_delta_ok_i128(x, y) : u4l_add_delta_ok_wrap(x, y);
}

static int64_t u4l_add_delta_wrap(int64_t x, int64_t y) {
  if (!u4l_add_delta_ok_wrap(x, y)) return 0;
  if (y >= 0) return x + y;
  return x - (-y);
}

static int64_t u4l_add_delta_i128(int64_t x, int64_t y) {
  __int128 z;
  if (!u4l_add_delta_ok_i128(x, y)) return 0;
  z = (__int128)x + (__int128)y;
  return (int64_t)z;
}

static int64_t u4l_add_delta(int64_t x, int64_t y) {
  return use_i128 ? u4l_add_delta_i128(x, y) : u4l_add_delta_wrap(x, y);
}

static int selftest(void) {
  int64_t w;
  use_i128 = 0;
  if (u_add_ok_wrap(7000000000000000000ULL, 3000000000000000000ULL)) return 1;
  if (u_mul_ok_wrap(7000000000000000000ULL, 2ULL)) return 1;
  if (u4l_add_delta(100, 5) != 105) return 1;
  if (u4l_add_delta(100, -5) != 95) return 1;
  if (u4l_add_delta(100, 0) != 100) return 1;
  if (u4l_add_delta(0, 5) != 5) return 1;
  if (u4l_add_delta_ok(0, -1) != 0) return 1;
  if (u4l_add_delta_ok(100, -100) != 1) return 1;
  if (u4l_add_delta(100, -100) != 0) return 1;
  if (u4l_add_delta_ok(100, -101) != 0) return 1;
  if (u4l_add_delta(1000000, 250000) != 1250000) return 1;
  if (u4l_add_delta(1250000, -250000) != 1000000) return 1;
  if (u4l_add_delta_ok(7000000000000000000LL, 3000000000000000000LL) != 0) return 1;
  if (u4l_add_delta_ok(0, INT64_MIN) != 0) return 1;
  if (u4l_add_delta(0, INT64_MIN) != 0) return 1;
  use_i128 = 1;
  if (u_add_ok_i128(7000000000000000000ULL, 3000000000000000000ULL)) return 1;
  if (u4l_add_delta(100, 5) != 105) return 1;
  if (u4l_add_delta(100, -5) != 95) return 1;
  if (u4l_add_delta_ok(100, -100) != 1) return 1;
  if (u4l_add_delta(100, -100) != 0) return 1;
  if (u4l_add_delta_ok(100, -101) != 0) return 1;
  if (u4l_add_delta(1000000, 250000) != 1250000) return 1;
  if (u4l_add_delta_ok(7000000000000000000LL, 3000000000000000000LL) != 0) return 1;
  if (u4l_add_delta_ok(0, INT64_MIN) != 0) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_liqmath_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  add_delta X Y [--i128]\n", stderr);
  fputs("  add_delta_ok X Y [--i128]\n", stderr);
  fputs("  liq_ok X [--i128]\n", stderr);
  fputs("  neg_ok Y [--i128]\n", stderr);
  fputs("  naive_add A B\n", stderr);
}

static int last_i128(int argc, char **argv) {
  int i;
  for (i = 2; i < argc; i++)
    if (strcmp(argv[i], "--i128") == 0) return 1;
  return 0;
}

int main(int argc, char **argv) {
  const char *cmd;
  if (argc < 2) {
    usage();
    return 2;
  }
  use_i128 = last_i128(argc, argv);
  cmd = argv[1];
  if (strcmp(cmd, "selftest") == 0) return selftest();
  if (strcmp(cmd, "add") == 0 && argc >= 4) {
    printf("%d\n", u_add_ok(strtoull(argv[2], NULL, 10), strtoull(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "sub") == 0 && argc >= 4) {
    printf("%d\n", u_sub_ok(strtoull(argv[2], NULL, 10), strtoull(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "mul") == 0 && argc >= 4) {
    printf("%d\n", u_mul_ok(strtoull(argv[2], NULL, 10), strtoull(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "add_delta") == 0 && argc >= 4) {
    printf("%" PRId64 "\n",
           u4l_add_delta(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "add_delta_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n",
           u4l_add_delta_ok(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "liq_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4l_liq_ok(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "neg_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4l_neg_ok(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "naive_add") == 0 && argc >= 4) {
    uint64_t a = strtoull(argv[2], NULL, 10);
    uint64_t b = strtoull(argv[3], NULL, 10);
    printf("%" PRId64 "\n", (int64_t)(a + b));
    return 0;
  }
  usage();
  return 2;
}
