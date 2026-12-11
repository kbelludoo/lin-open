/*
 * Independent C11 oracle for Fluid LiquidityCalcs.calcExchangePrices.
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: Instadapp/fluid-contracts-public
 * contracts/libraries/liquidityCalcs.sol calcExchangePrices (BUSL-1.1).
 * Original C11. Packed uint256 / block.timestamp / BigMathMinified / 1e12 /
 * 1e27 inverted ratios are arguments or sentinels, not executed. Solidity
 * source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define FOUR 10000ULL
#define YEAR 31536000ULL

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

static uint64_t u_add(uint64_t a, uint64_t b) {
  if (!u_add_ok(a, b)) return 0;
  return a + b;
}

static uint64_t u_sub(uint64_t a, uint64_t b) {
  if (!u_sub_ok(a, b)) return 0;
  return a - b;
}

static uint64_t u_mul(uint64_t a, uint64_t b) {
  if (!u_mul_ok(a, b)) return 0;
  return a * b;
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

static int64_t borrow_xprice(int64_t price, int64_t rate, int64_t dt) {
  uint64_t p1, p2, den, inc;
  if (price <= 0 || rate < 0 || dt < 0) return 0;
  if (rate == 0 || dt == 0) return price;
  if (!u_mul_ok((uint64_t)price, (uint64_t)rate)) return 0;
  p1 = (uint64_t)price * (uint64_t)rate;
  if (!u_mul_ok(p1, (uint64_t)dt)) return 0;
  p2 = p1 * (uint64_t)dt;
  den = YEAR * FOUR;
  inc = u_ceil_div(p2, den);
  if (!u_add_ok((uint64_t)price, inc)) return 0;
  return (int64_t)((uint64_t)price + inc);
}

static int64_t ratio_yield(int64_t util, int64_t sratio) {
  uint64_t inner;
  if (util < 0 || util > (int64_t)FOUR) return 0;
  if (sratio < 0 || sratio >= (int64_t)FOUR) return 0;
  inner = FOUR + (uint64_t)sratio;
  if (!u_mul_ok((uint64_t)util, inner)) return 0;
  return (int64_t)u_div((uint64_t)util * inner, FOUR);
}

static int64_t borrow_paying(int64_t bratio) {
  uint64_t den, part;
  if (bratio < 0 || bratio >= (int64_t)FOUR) return 0;
  den = FOUR + (uint64_t)bratio;
  if (!u_mul_ok((uint64_t)bratio, FOUR)) return 0;
  part = u_div((uint64_t)bratio * FOUR, den);
  return (int64_t)u_sub(FOUR, part);
}

static int64_t supply_rate(int64_t rate, int64_t fee, int64_t util, int64_t sratio, int64_t bratio) {
  int64_t ry, bp;
  uint64_t t, n, net, n2, n3;
  if (rate < 0 || fee < 0 || fee > (int64_t)FOUR) return 0;
  ry = ratio_yield(util, sratio);
  bp = borrow_paying(bratio);
  if (ry == 0 || bp == 0) return 0;
  if (!u_mul_ok((uint64_t)ry, (uint64_t)bp)) return 0;
  t = u_div((uint64_t)ry * (uint64_t)bp, FOUR);
  if (!u_mul_ok((uint64_t)rate, t)) return 0;
  n = (uint64_t)rate * t;
  net = u_sub(FOUR, (uint64_t)fee);
  if (!u_mul_ok(n, net)) return 0;
  n2 = n * net;
  n3 = u_div(n2, FOUR);
  return (int64_t)u_div(n3, FOUR);
}

static int64_t supply_xprice(int64_t price, int64_t rate, int64_t fee, int64_t util, int64_t dt,
                             int64_t sratio, int64_t bratio) {
  int64_t sr;
  uint64_t p1, p2, den, inc;
  if (price <= 0 || rate < 0 || dt < 0) return 0;
  if (sratio < 0 || bratio < 0) return 0;
  if (sratio >= (int64_t)FOUR || bratio >= (int64_t)FOUR) return 0;
  if (fee < 0 || fee > (int64_t)FOUR) return 0;
  if (rate == 0 || dt == 0) return price;
  sr = supply_rate(rate, fee, util, sratio, bratio);
  if (sr == 0) return price;
  if (!u_mul_ok((uint64_t)price, (uint64_t)sr)) return 0;
  p1 = (uint64_t)price * (uint64_t)sr;
  if (!u_mul_ok(p1, (uint64_t)dt)) return 0;
  p2 = p1 * (uint64_t)dt;
  den = YEAR * FOUR;
  inc = u_div(p2, den);
  if (!u_add_ok((uint64_t)price, inc)) return 0;
  return (int64_t)((uint64_t)price + inc);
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
  if (borrow_xprice(1000000, 4000, 15768000) != 1200000) return 1;
  if (borrow_xprice(1000000, 4000, 0) != 1000000) return 1;
  if (borrow_xprice(1000000, 0, 15768000) != 1000000) return 1;
  if (borrow_xprice(0, 4000, 15768000) != 0) return 1;
  if (supply_xprice(1000000, 4000, 0, 10000, 15768000, 0, 0) != 1200000) return 1;
  if (supply_xprice(1000000, 4000, 1000, 6000, 15768000, 0, 0) != 1108000) return 1;
  if (supply_xprice(1000000, 4000, 1000, 6000, 15768000, 2500, 2000) != 1112500) return 1;
  if (supply_xprice(1000000, 4000, 1000, 6000, 0, 0, 0) != 1000000) return 1;
  if (supply_xprice(0, 4000, 1000, 6000, 15768000, 0, 0) != 0) return 1;
  if (supply_xprice(1000000, 4000, 1000, 6000, 15768000, -1, 0) != 0) return 1;
  if (supply_rate(4000, 1000, 6000, 0, 0) != 2160) return 1;
  if (supply_rate(4000, 1000, 6000, 2500, 2000) != 2250) return 1;
  if (ratio_yield(6000, 2500) != 7500) return 1;
  if (borrow_paying(2000) != 8334) return 1;
  if (borrow_xprice(100, 4000, 15768000) != 120) return 1;
  if (supply_xprice(100, 4000, 1000, 6000, 15768000, 0, 0) != 110) return 1;
  use_i128 = 1;
  if (borrow_xprice(1000000, 4000, 15768000) != 1200000) return 1;
  if (supply_xprice(1000000, 4000, 1000, 6000, 15768000, 0, 0) != 1108000) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: fluid_xprice_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  borrow_xprice PRICE RATE DT [--i128]\n", stderr);
  fputs("  ratio_yield UTIL SRATIO [--i128]\n", stderr);
  fputs("  borrow_paying BRATIO [--i128]\n", stderr);
  fputs("  supply_rate RATE FEE UTIL SRATIO BRATIO [--i128]\n", stderr);
  fputs("  supply_xprice PRICE RATE FEE UTIL DT SRATIO BRATIO [--i128]\n", stderr);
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
  if (strcmp(cmd, "borrow_xprice") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           borrow_xprice(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                         strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "ratio_yield") == 0 && argc >= 4) {
    printf("%" PRId64 "\n",
           ratio_yield(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "borrow_paying") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", borrow_paying(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "supply_rate") == 0 && argc >= 7) {
    printf("%" PRId64 "\n",
           supply_rate(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                       strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                       strtoll(argv[6], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "supply_xprice") == 0 && argc >= 9) {
    printf("%" PRId64 "\n",
           supply_xprice(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                         strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                         strtoll(argv[6], NULL, 10), strtoll(argv[7], NULL, 10),
                         strtoll(argv[8], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "naive_add") == 0 && argc >= 4) {
    uint64_t a = strtoull(argv[2], NULL, 10);
    uint64_t b = strtoull(argv[3], NULL, 10);
    printf("%" PRId64 "\n", (int64_t)(a + b));
    return 0;
  }
  (void)u_add;
  (void)u_mul;
  usage();
  return 2;
}
