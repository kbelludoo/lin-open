/*
 * Independent C11 oracle for Uniswap v4 ProtocolFeeLibrary (packed + compose).
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/ProtocolFeeLibrary.sol
 * (MIT). Original C11. Yul assembly / uint256 PIPS_DENOMINATOR / PoolManager
 * are arguments or sentinels, not executed.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define PIPS 1000000ULL
#define MASK12 4095ULL
#define MASK24 16777215ULL
#define MASK_HI12 16773120ULL
#define FEE1_THR 4100096ULL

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

static int64_t zero_for_one(int64_t packed) {
  if (packed < 0) return 0;
  return packed & 4095;
}

static int64_t one_for_zero(int64_t packed) {
  if (packed < 0) return 0;
  return (int64_t)((uint64_t)packed >> 12);
}

static int valid_fee(int64_t packed) {
  uint64_t zfo;
  uint64_t ofz_pack;
  if (packed < 0) return 0;
  zfo = (uint64_t)packed & MASK12;
  ofz_pack = (uint64_t)packed & MASK_HI12;
  if (zfo >= 1001ULL) return 0;
  if (ofz_pack >= FEE1_THR) return 0;
  return 1;
}

static int64_t swap_fee(int64_t proto, int64_t lp) {
  uint64_t p;
  uint64_t L;
  uint64_t num;
  uint64_t s;
  uint64_t q;
  if (proto < 0 || lp < 0) return 0;
  p = (uint64_t)proto & MASK12;
  L = (uint64_t)lp & MASK24;
  if (!u_mul_ok(p, L)) return 0;
  num = p * L;
  if (!u_add_ok(p, L)) return 0;
  s = p + L;
  q = num / PIPS;
  if (!u_sub_ok(s, q)) return 0;
  return (int64_t)(s - q);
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
  if (zero_for_one(1000) != 1000) return 1;
  if (one_for_zero(2049000) != 500) return 1;
  if (valid_fee(0) != 1) return 1;
  if (valid_fee(1000) != 1) return 1;
  if (valid_fee(1001) != 0) return 1;
  if (valid_fee(2049000) != 1) return 1;
  if (valid_fee(4100096) != 0) return 1;
  if (valid_fee(4097000) != 1) return 1;
  if (swap_fee(0, 3000) != 3000) return 1;
  if (swap_fee(1000, 3000) != 3997) return 1;
  if (swap_fee(1000, 0) != 1000) return 1;
  if (swap_fee(0, 0) != 0) return 1;
  if (swap_fee(1000, 1000000) != 1000000) return 1;
  if (swap_fee(1000, 500000) != 500500) return 1;
  if (swap_fee(1, 1) != 2) return 1;
  use_i128 = 1;
  if (swap_fee(1000, 3000) != 3997) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_protocolfee_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  zfo PACKED [--i128]\n", stderr);
  fputs("  ofz PACKED [--i128]\n", stderr);
  fputs("  valid PACKED [--i128]\n", stderr);
  fputs("  swap PROTO LP [--i128]\n", stderr);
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
  if (strcmp(cmd, "zfo") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", zero_for_one(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "ofz") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", one_for_zero(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "valid") == 0 && argc >= 3) {
    printf("%d\n", valid_fee(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "swap") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", swap_fee(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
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
