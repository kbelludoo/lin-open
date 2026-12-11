/*
 * Independent C11 oracle for Spark PSM3 swap quotes.
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: sparkdotfi/spark-psm src/PSM3.sol
 * _getSwapQuote / _convertOneToOne / _convertToSUsds / _convertFromSUsds
 * (AGPL-3.0-or-later). Original C11. IERC20 / SafeERC20 / pocket /
 * getConversionRate / Math.ceilDiv / 1e27 RAY / 1e18 decimals are arguments
 * or sentinels, not executed. Solidity source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define USDC 1000000ULL
#define USDS 1000000000ULL
#define SUSDS 1000000000ULL
#define RAY 1000000000ULL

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

static uint64_t u_div(uint64_t a, uint64_t d) {
  if (d == 0) return 0;
  return a / d;
}

static uint64_t u_ceil_div(uint64_t a, uint64_t d) {
  if (d == 0) return 0;
  if (!u_add_ok(a, d - 1)) return 0;
  return (a + (d - 1)) / d;
}

static int64_t convert_one(int64_t amount, int64_t src_prec, int64_t dst_prec, int round_up) {
  uint64_t p;
  if (amount < 0 || src_prec <= 0 || dst_prec <= 0) return 0;
  if (!u_mul_ok((uint64_t)amount, (uint64_t)dst_prec)) return 0;
  p = (uint64_t)amount * (uint64_t)dst_prec;
  if (round_up) return (int64_t)u_ceil_div(p, (uint64_t)src_prec);
  return (int64_t)u_div(p, (uint64_t)src_prec);
}

static int64_t to_susds(int64_t amount, int64_t asset_prec, int64_t rate, int round_up) {
  uint64_t p1, inner;
  if (amount < 0 || asset_prec <= 0 || rate <= 0) return 0;
  if (!u_mul_ok((uint64_t)amount, RAY)) return 0;
  p1 = (uint64_t)amount * RAY;
  if (round_up) {
    inner = u_ceil_div(p1, (uint64_t)rate);
    if (!u_mul_ok(inner, SUSDS)) return 0;
    return (int64_t)u_ceil_div(inner * SUSDS, (uint64_t)asset_prec);
  }
  inner = u_div(p1, (uint64_t)rate);
  if (!u_mul_ok(inner, SUSDS)) return 0;
  return (int64_t)u_div(inner * SUSDS, (uint64_t)asset_prec);
}

static int64_t from_susds(int64_t amount, int64_t asset_prec, int64_t rate, int round_up) {
  uint64_t p1, inner;
  if (amount < 0 || asset_prec <= 0 || rate <= 0) return 0;
  if (!u_mul_ok((uint64_t)amount, (uint64_t)rate)) return 0;
  p1 = (uint64_t)amount * (uint64_t)rate;
  if (round_up) {
    inner = u_ceil_div(p1, RAY);
    if (!u_mul_ok(inner, (uint64_t)asset_prec)) return 0;
    return (int64_t)u_ceil_div(inner * (uint64_t)asset_prec, SUSDS);
  }
  inner = u_div(p1, RAY);
  if (!u_mul_ok(inner, (uint64_t)asset_prec)) return 0;
  return (int64_t)u_div(inner * (uint64_t)asset_prec, SUSDS);
}

static int64_t quote(int64_t asset, int64_t q, int64_t amount, int64_t rate, int round_up) {
  if (amount < 0 || rate <= 0) return 0;
  if (asset == q) return 0;
  if (asset == 0 && q == 1) return convert_one(amount, (int64_t)USDC, (int64_t)USDS, round_up);
  if (asset == 0 && q == 2) return to_susds(amount, (int64_t)USDC, rate, round_up);
  if (asset == 1 && q == 0) return convert_one(amount, (int64_t)USDS, (int64_t)USDC, round_up);
  if (asset == 1 && q == 2) return to_susds(amount, (int64_t)USDS, rate, round_up);
  if (asset == 2 && q == 0) return from_susds(amount, (int64_t)USDC, rate, round_up);
  if (asset == 2 && q == 1) return from_susds(amount, (int64_t)USDS, rate, round_up);
  return 0;
}

static int64_t exact_in(int64_t asset_in, int64_t asset_out, int64_t amount_in, int64_t rate) {
  if (amount_in <= 0) return 0;
  return quote(asset_in, asset_out, amount_in, rate, 0);
}

static int64_t exact_out(int64_t asset_in, int64_t asset_out, int64_t amount_out, int64_t rate) {
  if (amount_out <= 0) return 0;
  return quote(asset_out, asset_in, amount_out, rate, 1);
}

static int64_t to_shares(int64_t asset_value, int64_t total_shares, int64_t total_assets) {
  if (asset_value < 0 || total_shares < 0 || total_assets < 0) return 0;
  if (total_assets == 0) return asset_value;
  if (!u_mul_ok((uint64_t)asset_value, (uint64_t)total_shares)) return 0;
  return (int64_t)u_div((uint64_t)asset_value * (uint64_t)total_shares, (uint64_t)total_assets);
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
  if (exact_in(0, 1, 1000000, 1000000000) != 1000000000) return 1;
  if (exact_in(1, 0, 1000000000, 1000000000) != 1000000) return 1;
  if (convert_one(1500, 1000000000, 1000000, 0) != 1) return 1;
  if (convert_one(1500, 1000000000, 1000000, 1) != 2) return 1;
  if (exact_in(1, 2, 1000000000, 1050000000) != 952380952) return 1;
  if (to_susds(1000000000, 1000000000, 1050000000, 1) != 952380953) return 1;
  if (exact_in(2, 1, 1000000000, 1050000000) != 1050000000) return 1;
  if (exact_in(0, 2, 1000000, 1000000000) != 1000000000) return 1;
  if (exact_in(2, 0, 1000000000, 1000000000) != 1000000) return 1;
  if (exact_in(0, 2, 1000000, 1050000000) != 952380000) return 1;
  if (exact_out(0, 2, 1000000000, 1050000000) != 1050000) return 1;
  if (exact_in(0, 1, 0, 1000000000) != 0) return 1;
  if (exact_in(0, 1, 1000000, 0) != 0) return 1;
  if (quote(0, 0, 1000000, 1000000000, 0) != 0) return 1;
  if (quote(9, 1, 1000000, 1000000000, 0) != 0) return 1;
  if (to_shares(100, 200, 400) != 50) return 1;
  if (to_shares(100, 200, 0) != 100) return 1;
  if (u_mul_ok(10000000000ULL, 1000000000ULL)) return 1;
  if (to_susds(10000000000LL, 1000000000, 1000000000, 0) != 0) return 1;
  use_i128 = 1;
  if (exact_in(1, 2, 1000000000, 1050000000) != 952380952) return 1;
  if (exact_out(0, 2, 1000000000, 1050000000) != 1050000) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: spark_psm_quote_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  convert_one AMOUNT SRC DST ROUND_UP [--i128]\n", stderr);
  fputs("  to_susds AMOUNT PREC RATE ROUND_UP [--i128]\n", stderr);
  fputs("  from_susds AMOUNT PREC RATE ROUND_UP [--i128]\n", stderr);
  fputs("  quote ASSET QUOTE AMOUNT RATE ROUND_UP [--i128]\n", stderr);
  fputs("  exact_in IN OUT AMOUNT RATE [--i128]\n", stderr);
  fputs("  exact_out IN OUT AMOUNT RATE [--i128]\n", stderr);
  fputs("  to_shares VALUE SHARES ASSETS [--i128]\n", stderr);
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
  if (strcmp(cmd, "convert_one") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           convert_one(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                       strtoll(argv[4], NULL, 10), (int)strtol(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "to_susds") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           to_susds(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                    strtoll(argv[4], NULL, 10), (int)strtol(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "from_susds") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           from_susds(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                      strtoll(argv[4], NULL, 10), (int)strtol(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "quote") == 0 && argc >= 7) {
    printf("%" PRId64 "\n",
           quote(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                 strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                 (int)strtol(argv[6], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "exact_in") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           exact_in(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                    strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "exact_out") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           exact_out(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                     strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "to_shares") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           to_shares(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                     strtoll(argv[4], NULL, 10)));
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
