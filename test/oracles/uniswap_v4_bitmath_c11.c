/*
 * Independent C11 oracle for Uniswap v4 BitMath mostSignificantBit /
 * leastSignificantBit (uint64-scale).
 *
 * Two implementations:
 *   1. binary-search divide (same control flow as the LIN clone)
 *   2. __builtin_clzll / __builtin_ctzll on uint64
 *
 * Consensus of scan XOR clz/ctz is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/BitMath.sol
 * mostSignificantBit / leastSignificantBit (MIT). Original C11. Yul
 * assembly, uint256, De Bruijn tables and byte() lookup are arguments
 * or sentinels, not executed. Solidity source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)

static int use_clz = 0;

static int64_t u4b_word_ok(int64_t x) { return x <= 0 ? 0 : 1; }
static int64_t u4b_msb_ok(int64_t x) { return u4b_word_ok(x); }
static int64_t u4b_lsb_ok(int64_t x) { return u4b_word_ok(x); }

static int64_t u4b_msb_scan(int64_t x) {
  uint64_t w;
  int64_t r;
  if (x <= 0) return 0;
  w = (uint64_t)x;
  r = 0;
  if (w >= 4294967296ULL) {
    w /= 4294967296ULL;
    r += 32;
  }
  if (w >= 65536ULL) {
    w /= 65536ULL;
    r += 16;
  }
  if (w >= 256ULL) {
    w /= 256ULL;
    r += 8;
  }
  if (w >= 16ULL) {
    w /= 16ULL;
    r += 4;
  }
  if (w >= 4ULL) {
    w /= 4ULL;
    r += 2;
  }
  if (w >= 2ULL) r += 1;
  return r;
}

static int64_t u4b_lsb_scan(int64_t x) {
  uint64_t w;
  uint64_t q;
  int64_t r;
  if (x <= 0) return 0;
  w = (uint64_t)x;
  r = 0;
  q = w / 4294967296ULL;
  if (q * 4294967296ULL == w) {
    w = q;
    r += 32;
  }
  q = w / 65536ULL;
  if (q * 65536ULL == w) {
    w = q;
    r += 16;
  }
  q = w / 256ULL;
  if (q * 256ULL == w) {
    w = q;
    r += 8;
  }
  q = w / 16ULL;
  if (q * 16ULL == w) {
    w = q;
    r += 4;
  }
  q = w / 4ULL;
  if (q * 4ULL == w) {
    w = q;
    r += 2;
  }
  q = w / 2ULL;
  if (q * 2ULL == w) r += 1;
  return r;
}

static int64_t u4b_msb_clz(int64_t x) {
  uint64_t w;
  if (x <= 0) return 0;
  w = (uint64_t)x;
  if (w > I64MAX) return 0;
  return (int64_t)(63 - __builtin_clzll(w));
}

static int64_t u4b_lsb_clz(int64_t x) {
  uint64_t w;
  if (x <= 0) return 0;
  w = (uint64_t)x;
  if (w > I64MAX) return 0;
  return (int64_t)__builtin_ctzll(w);
}

static int64_t u4b_msb(int64_t x) { return use_clz ? u4b_msb_clz(x) : u4b_msb_scan(x); }

static int64_t u4b_lsb(int64_t x) { return use_clz ? u4b_lsb_clz(x) : u4b_lsb_scan(x); }

static int64_t u4b_pow2(int64_t r) {
  if (r < 0 || r > 62) return 0;
  return (int64_t)(1ULL << (unsigned)r);
}

static int selftest(void) {
  use_clz = 0;
  if (u4b_msb(1) != 0) return 1;
  if (u4b_lsb(1) != 0) return 1;
  if (u4b_msb(2) != 1) return 1;
  if (u4b_lsb(2) != 1) return 1;
  if (u4b_msb(3) != 1) return 1;
  if (u4b_lsb(3) != 0) return 1;
  if (u4b_msb(8) != 3) return 1;
  if (u4b_lsb(8) != 3) return 1;
  if (u4b_msb(1000000) != 19) return 1;
  if (u4b_lsb(1000000) != 6) return 1;
  if (u4b_msb(524320) != 19) return 1;
  if (u4b_lsb(524320) != 5) return 1;
  if (u4b_msb_ok(0) != 0) return 1;
  if (u4b_msb(0) != 0) return 1;
  if (u4b_lsb(-1) != 0) return 1;
  if (u4b_msb(u4b_pow2(62)) != 62) return 1;
  if (u4b_lsb(u4b_pow2(62)) != 62) return 1;
  if (u4b_msb(INT64_MAX) != 62) return 1;
  if (u4b_lsb(INT64_MAX) != 0) return 1;
  use_clz = 1;
  if (u4b_msb(1) != 0) return 1;
  if (u4b_lsb(1) != 0) return 1;
  if (u4b_msb(1000000) != 19) return 1;
  if (u4b_lsb(1000000) != 6) return 1;
  if (u4b_msb(524320) != 19) return 1;
  if (u4b_lsb(524320) != 5) return 1;
  if (u4b_msb(u4b_pow2(62)) != 62) return 1;
  if (u4b_lsb(INT64_MAX) != 0) return 1;
  if (u4b_msb(0) != 0) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_bitmath_c11 selftest\n", stderr);
  fputs("  msb X [--clz]\n", stderr);
  fputs("  lsb X [--clz]\n", stderr);
  fputs("  msb_ok X\n", stderr);
  fputs("  lsb_ok X\n", stderr);
  fputs("  pow2 R\n", stderr);
}

static int last_clz(int argc, char **argv) {
  int i;
  for (i = 2; i < argc; i++)
    if (strcmp(argv[i], "--clz") == 0) return 1;
  return 0;
}

int main(int argc, char **argv) {
  const char *cmd;
  if (argc < 2) {
    usage();
    return 2;
  }
  use_clz = last_clz(argc, argv);
  cmd = argv[1];
  if (strcmp(cmd, "selftest") == 0) return selftest();
  if (strcmp(cmd, "msb") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4b_msb(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "lsb") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4b_lsb(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "msb_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4b_msb_ok(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "lsb_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4b_lsb_ok(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "pow2") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4b_pow2(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  usage();
  return 2;
}
