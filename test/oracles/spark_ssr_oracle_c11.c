/*
 * Independent C11 oracle for Spark/Sky SSROracleBase APR + linear/binomial chi.
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: sky-ecosystem/xchain-ssr-oracle src/SSROracleBase.sol
 * getAPR / getConversionRateLinearApprox / getConversionRateBinomialApprox
 * (AGPL-3.0-or-later). Original C11. _rpow Yul, 1e27 RAY, 365 days,
 * unchecked wrap, packed uint96/uint120/uint40 and block.timestamp are
 * arguments or sentinels, not executed. Solidity source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define RAY 1000000000ULL
#define YEAR 365ULL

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

static int64_t ssr_apr(int64_t ssr) {
  uint64_t rate;
  if (ssr < 0) return 0;
  if ((uint64_t)ssr < RAY) return 0;
  if (!u_sub_ok((uint64_t)ssr, RAY)) return 0;
  rate = (uint64_t)ssr - RAY;
  if (!u_mul_ok(rate, YEAR)) return 0;
  return (int64_t)(rate * YEAR);
}

static int64_t ssr_linear(int64_t chi, int64_t ssr, int64_t duration) {
  uint64_t rate, acc;
  if (chi <= 0 || ssr < 0 || duration < 0) return 0;
  if ((uint64_t)ssr < RAY) return 0;
  if (!u_sub_ok((uint64_t)ssr, RAY)) return 0;
  rate = (uint64_t)ssr - RAY;
  if (!u_mul_ok(rate, (uint64_t)duration)) return 0;
  acc = rate * (uint64_t)duration;
  if (!u_add_ok(acc, RAY)) return 0;
  acc = acc + RAY;
  if (!u_mul_ok(acc, (uint64_t)chi)) return 0;
  return (int64_t)u_div(acc * (uint64_t)chi, RAY);
}

static int64_t ssr_binomial(int64_t chi, int64_t ssr, int64_t duration) {
  uint64_t rate, exp, exp1, exp2, base2, base3, t2, t3, second, third, acc;
  if (chi <= 0 || ssr < 0 || duration < 0) return 0;
  if ((uint64_t)ssr < RAY) return 0;
  if (duration == 0) return chi;
  if (!u_sub_ok((uint64_t)ssr, RAY)) return 0;
  rate = (uint64_t)ssr - RAY;
  exp = (uint64_t)duration;
  if (!u_sub_ok(exp, 1ULL)) return 0;
  exp1 = exp - 1ULL;
  exp2 = 0;
  if (exp > 2ULL) {
    if (!u_sub_ok(exp, 2ULL)) return 0;
    exp2 = exp - 2ULL;
  }
  if (!u_mul_ok(rate, rate)) return 0;
  base2 = u_div(rate * rate, RAY);
  if (!u_mul_ok(base2, rate)) return 0;
  base3 = u_div(base2 * rate, RAY);
  if (!u_mul_ok(exp, exp1)) return 0;
  t2 = exp * exp1;
  if (!u_mul_ok(t2, base2)) return 0;
  second = u_div(t2 * base2, 2ULL);
  if (!u_mul_ok(t2, exp2)) return 0;
  t3 = t2 * exp2;
  if (!u_mul_ok(t3, base3)) return 0;
  third = u_div(t3 * base3, 6ULL);
  if (!u_mul_ok(rate, exp)) return 0;
  acc = RAY;
  if (!u_add_ok(acc, rate * exp)) return 0;
  acc = acc + rate * exp;
  if (!u_add_ok(acc, second)) return 0;
  acc = acc + second;
  if (!u_add_ok(acc, third)) return 0;
  acc = acc + third;
  if (!u_mul_ok((uint64_t)chi, acc)) return 0;
  return (int64_t)u_div((uint64_t)chi * acc, RAY);
}

static int64_t ssr_conv_linear(int64_t chi, int64_t ssr, int64_t rho, int64_t ts) {
  if (chi <= 0 || rho < 0 || ts < 0) return 0;
  if (ts == rho) return chi;
  if ((uint64_t)ts < (uint64_t)rho) return 0;
  if (!u_sub_ok((uint64_t)ts, (uint64_t)rho)) return 0;
  return ssr_linear(chi, ssr, (int64_t)((uint64_t)ts - (uint64_t)rho));
}

static int64_t ssr_conv_binomial(int64_t chi, int64_t ssr, int64_t rho, int64_t ts) {
  if (chi <= 0 || rho < 0 || ts < 0) return 0;
  if (ts == rho) return chi;
  if ((uint64_t)ts < (uint64_t)rho) return 0;
  if (!u_sub_ok((uint64_t)ts, (uint64_t)rho)) return 0;
  return ssr_binomial(chi, ssr, (int64_t)((uint64_t)ts - (uint64_t)rho));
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
  if (ssr_apr(1000136986) != 49999890) return 1;
  if (ssr_apr(1000000000) != 0) return 1;
  if (ssr_apr(999999999) != 0) return 1;
  if (ssr_linear(1000000000, 1000136986, 365) != 1049999890) return 1;
  if (ssr_binomial(1000000000, 1000136986, 365) != 1051195630) return 1;
  if (ssr_linear(1000000000, 1000136986, 10) != 1001369860) return 1;
  if (ssr_binomial(1000000000, 1000136986, 10) != 1001370670) return 1;
  if (ssr_linear(1000000000, 1000136986, 0) != 1000000000) return 1;
  if (ssr_binomial(1000000000, 1000136986, 0) != 1000000000) return 1;
  if (ssr_linear(1050000000, 1000136986, 365) != 1102499884) return 1;
  if (ssr_binomial(1050000000, 1000136986, 365) != 1103755411) return 1;
  if (ssr_conv_linear(1000000000, 1000136986, 100, 100) != 1000000000) return 1;
  if (ssr_conv_binomial(1000000000, 1000136986, 100, 50) != 0) return 1;
  if (ssr_conv_linear(1000000000, 1000136986, 0, 365) != 1049999890) return 1;
  if (ssr_conv_binomial(1000000000, 1000136986, 0, 365) != 1051195630) return 1;
  if (!u_mul_ok(136986ULL, 365ULL)) return 1;
  use_i128 = 1;
  if (ssr_binomial(1000000000, 1000136986, 365) != 1051195630) return 1;
  if (ssr_apr(1000136986) != 49999890) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: spark_ssr_oracle_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  apr SSR [--i128]\n", stderr);
  fputs("  linear CHI SSR DUR [--i128]\n", stderr);
  fputs("  binomial CHI SSR DUR [--i128]\n", stderr);
  fputs("  conv_linear CHI SSR RHO TS [--i128]\n", stderr);
  fputs("  conv_binomial CHI SSR RHO TS [--i128]\n", stderr);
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
  if (strcmp(cmd, "apr") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", ssr_apr(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "linear") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           ssr_linear(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                      strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "binomial") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           ssr_binomial(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                        strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "conv_linear") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           ssr_conv_linear(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                           strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "conv_binomial") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           ssr_conv_binomial(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                             strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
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
