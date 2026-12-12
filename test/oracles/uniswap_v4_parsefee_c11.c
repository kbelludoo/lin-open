/*
 * Independent C11 oracle for Uniswap v4 ParseBytes hook leftover +
 * BeforeSwapDelta specified/unspecified (uint64-scale HALF=2^32).
 *
 * Two implementations:
 *   1. wrapping-detect unsigned add/mul + gcc arithmetic >> 32
 *   2. __int128 add/mul + software SAR32 / sign-extend32
 *
 * Consensus of wrap-detect XOR __int128/software is required before any
 * LIN comparison. Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/ParseBytes.sol
 * parseFee / parseSelector / parseReturnDelta and
 * src/types/BeforeSwapDelta.sol toBeforeSwapDelta / getSpecifiedDelta /
 * getUnspecifiedDelta (MIT). Original C11. Yul assembly, abi.decode,
 * bytes memory, int128 and uint256 are arguments or sentinels, not
 * executed. Solidity source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define FEE_MASK 16777215ULL
#define OVERRIDE_FLAG 4194304ULL
#define DYNAMIC_FLAG 8388608ULL
#define HALF 4294967296ULL
#define MASK32 4294967295ULL
#define SIGN32 2147483648ULL
#define I32_MAX 2147483647LL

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

static int64_t tdiv(int64_t x, int64_t y) {
  if (y == 0) return 0;
  if (x == INT64_MIN && y == -1) return INT64_MIN;
  return x / y;
}

static int64_t sar32_soft(int64_t x) {
  int64_t q;
  int64_t r;
  q = tdiv(x, (int64_t)HALF);
  r = x - q * (int64_t)HALF;
  if (x < 0 && r != 0) return q - 1;
  return q;
}

static int64_t sar32_gcc(int64_t x) {
  return x >> 32;
}

static int64_t sar32(int64_t x) {
  return use_i128 ? sar32_soft(x) : sar32_gcc(x);
}

static uint64_t low32_soft(int64_t x) {
  int64_t q;
  int64_t r;
  q = tdiv(x, (int64_t)HALF);
  r = x - q * (int64_t)HALF;
  if (r < 0) return (uint64_t)(r + (int64_t)HALF);
  return (uint64_t)r;
}

static int64_t sext32_soft(int64_t x) {
  uint64_t low = low32_soft(x);
  if (low >= SIGN32) return (int64_t)low - (int64_t)HALF;
  return (int64_t)low;
}

static int64_t sext32_gcc(int64_t x) {
  return (int64_t)((uint64_t)x << 32) >> 32;
}

static int64_t sext32(int64_t x) {
  return use_i128 ? sext32_soft(x) : sext32_gcc(x);
}

static int64_t u4h_parse_selector(int64_t word0) {
  if (word0 < 0) return 0;
  if ((uint64_t)word0 > MASK32) return 0;
  return word0;
}

static int64_t u4h_parse_delta(int64_t word1) {
  return word1;
}

static int64_t u4h_parse_fee(int64_t word2) {
  if (word2 < 0) return 0;
  return (int64_t)((uint64_t)word2 & FEE_MASK);
}

static int64_t u4h_has_override(int64_t fee) {
  int64_t f = u4h_parse_fee(fee);
  return (((uint64_t)f & OVERRIDE_FLAG) != 0ULL) ? 1 : 0;
}

static int64_t u4h_has_dynamic(int64_t fee) {
  int64_t f = u4h_parse_fee(fee);
  return (((uint64_t)f & DYNAMIC_FLAG) != 0ULL) ? 1 : 0;
}

static int64_t u4h_strip_override(int64_t fee) {
  int64_t f = u4h_parse_fee(fee);
  return (int64_t)((uint64_t)f & (FEE_MASK - OVERRIDE_FLAG));
}

static int64_t u4h_i32_ok(int64_t x) {
  if (x < -I32_MAX) return 0;
  if (x > I32_MAX) return 0;
  return 1;
}

static int64_t u4h_to_u32(int64_t x) {
  if (!u4h_i32_ok(x)) return 0;
  if (x >= 0) return x;
  return x + (int64_t)HALF;
}

static int64_t u4h_pack(int64_t spec, int64_t unspec) {
  int64_t uu;
  if (!u4h_i32_ok(spec) || !u4h_i32_ok(unspec)) return 0;
  uu = u4h_to_u32(unspec);
  return spec * (int64_t)HALF + uu;
}

static int64_t u4h_specified(int64_t packed) {
  return sar32(packed);
}

static int64_t u4h_unspecified(int64_t packed) {
  return sext32(packed);
}

static int64_t u4h_leftover_spec(int64_t word1) {
  return u4h_specified(u4h_parse_delta(word1));
}

static int64_t u4h_leftover_unspec(int64_t word1) {
  return u4h_unspecified(u4h_parse_delta(word1));
}

static int selftest(void) {
  int64_t w;
  int64_t p;
  use_i128 = 0;
  if (u_add_ok_wrap(7000000000000000000ULL, 3000000000000000000ULL)) return 1;
  if (u_mul_ok_wrap(7000000000000000000ULL, 2ULL)) return 1;
  use_i128 = 1;
  if (u_add_ok_i128(7000000000000000000ULL, 3000000000000000000ULL)) return 1;
  if (u_mul_ok_i128(7000000000000000000ULL, 2ULL)) return 1;
  use_i128 = 0;
  if (u4h_parse_fee(3000) != 3000) return 1;
  if (u4h_parse_fee(4197304) != 4197304) return 1;
  if (u4h_parse_fee(8388608) != 8388608) return 1;
  if (u4h_parse_fee(16777216) != 0) return 1;
  if (u4h_has_override(4197304) != 1) return 1;
  if (u4h_strip_override(4197304) != 3000) return 1;
  if (u4h_parse_selector(305419896) != 305419896) return 1;
  p = u4h_pack(1000000, -3000);
  if (u4h_specified(p) != 1000000) return 1;
  if (u4h_unspecified(p) != -3000) return 1;
  p = u4h_pack(-50, 25);
  if (u4h_specified(p) != -50) return 1;
  if (u4h_unspecified(p) != 25) return 1;
  if (u4h_pack(0, 0) != 0) return 1;
  if (u4h_i32_ok(2147483648LL) != 0) return 1;
  if (u4h_pack(2147483648LL, 0) != 0) return 1;
  use_i128 = 1;
  p = u4h_pack(1000000, -3000);
  if (u4h_specified(p) != 1000000) return 1;
  if (u4h_unspecified(p) != -3000) return 1;
  if (sar32_soft(-1) != -1) return 1;
  if (sext32_soft(-1) != -1) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_parsefee_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  parse_selector W [--i128]\n", stderr);
  fputs("  parse_delta W [--i128]\n", stderr);
  fputs("  parse_fee W [--i128]\n", stderr);
  fputs("  has_override F [--i128]\n", stderr);
  fputs("  has_dynamic F [--i128]\n", stderr);
  fputs("  strip_override F [--i128]\n", stderr);
  fputs("  i32_ok X [--i128]\n", stderr);
  fputs("  pack SPEC UNSPEC [--i128]\n", stderr);
  fputs("  specified P [--i128]\n", stderr);
  fputs("  unspecified P [--i128]\n", stderr);
  fputs("  leftover_spec W [--i128]\n", stderr);
  fputs("  leftover_unspec W [--i128]\n", stderr);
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
  if (strcmp(cmd, "parse_selector") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_parse_selector(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "parse_delta") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_parse_delta(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "parse_fee") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_parse_fee(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "has_override") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_has_override(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "has_dynamic") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_has_dynamic(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "strip_override") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_strip_override(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "i32_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_i32_ok(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "pack") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4h_pack(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "specified") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_specified(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "unspecified") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_unspecified(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "leftover_spec") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_leftover_spec(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "leftover_unspec") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4h_leftover_unspec(strtoll(argv[2], NULL, 10)));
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
