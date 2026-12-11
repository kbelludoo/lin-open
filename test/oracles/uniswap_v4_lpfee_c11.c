/*
 * Independent C11 oracle for Uniswap v4 LPFeeLibrary (dynamic flag + override).
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/LPFeeLibrary.sol (MIT).
 * Original C11. CustomRevert / uint24 / PoolManager are arguments or
 * sentinels, not executed.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define MAX_LP_FEE 1000000ULL
#define DYNAMIC_FEE_FLAG 8388608ULL
#define OVERRIDE_FEE_FLAG 4194304ULL
#define REMOVE_OVERRIDE_MASK 12582911ULL
#define MASK24 16777215ULL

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

static uint64_t mask24(int64_t self) {
  if (self < 0) return 0;
  return (uint64_t)self & MASK24;
}

static int is_dynamic(int64_t self) {
  return mask24(self) == DYNAMIC_FEE_FLAG;
}

static int is_valid(int64_t self) {
  return mask24(self) <= MAX_LP_FEE;
}

static int64_t initial_fee(int64_t self) {
  if (is_dynamic(self)) return 0;
  if (!is_valid(self)) return 0;
  return (int64_t)mask24(self);
}

static int is_override(int64_t self) {
  return (mask24(self) & OVERRIDE_FEE_FLAG) != 0;
}

static int64_t remove_override(int64_t self) {
  return (int64_t)(mask24(self) & REMOVE_OVERRIDE_MASK);
}

static int64_t remove_validate(int64_t self) {
  int64_t fee = remove_override(self);
  if (!is_valid(fee)) return 0;
  return fee;
}

static int selftest(void) {
  int64_t w;
  use_i128 = 0;
  if (u_add_ok_wrap(7000000000000000000ULL, 3000000000000000000ULL)) return 1;
  if (u_mul_ok_wrap(7000000000000000000ULL, 2ULL)) return 1;
  use_i128 = 1;
  if (u_add_ok_i128(7000000000000000000ULL, 3000000000000000000ULL)) return 1;
  if (u_mul_ok_i128(7000000000000000000ULL, 2ULL)) return 1;
  use_i128 = 0;
  if (is_dynamic(0) != 0) return 1;
  if (is_dynamic(3000) != 0) return 1;
  if (is_dynamic(8388608) != 1) return 1;
  if (is_valid(0) != 1) return 1;
  if (is_valid(500) != 1) return 1;
  if (is_valid(3000) != 1) return 1;
  if (is_valid(1000000) != 1) return 1;
  if (is_valid(1000001) != 0) return 1;
  if (is_valid(8388608) != 0) return 1;
  if (initial_fee(8388608) != 0) return 1;
  if (initial_fee(3000) != 3000) return 1;
  if (initial_fee(1000001) != 0) return 1;
  if (initial_fee(500) != 500) return 1;
  if (is_override(3000) != 0) return 1;
  if (is_override(4197304) != 1) return 1;
  if (remove_override(4197304) != 3000) return 1;
  if (remove_validate(4197304) != 3000) return 1;
  if (remove_validate(5194305) != 0) return 1;
  if (remove_override(3000) != 3000) return 1;
  use_i128 = 1;
  if (initial_fee(3000) != 3000) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_lpfee_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  dyn SELF [--i128]\n", stderr);
  fputs("  valid SELF [--i128]\n", stderr);
  fputs("  initial SELF [--i128]\n", stderr);
  fputs("  override SELF [--i128]\n", stderr);
  fputs("  remove SELF [--i128]\n", stderr);
  fputs("  rmval SELF [--i128]\n", stderr);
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
  if (strcmp(cmd, "dyn") == 0 && argc >= 3) {
    printf("%d\n", is_dynamic(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "valid") == 0 && argc >= 3) {
    printf("%d\n", is_valid(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "initial") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", initial_fee(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "override") == 0 && argc >= 3) {
    printf("%d\n", is_override(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "remove") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", remove_override(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "rmval") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", remove_validate(strtoll(argv[2], NULL, 10)));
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
