/*
 * Independent C11 oracle for Chainlink OCR OffchainAggregator median.
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: smartcontractkit/libocr contract/OffchainAggregator.sol
 * transmit (MIT). Original C11. ecrecover / keccak256 / assembly / int192
 * / configDigest are arguments or sentinels, not executed. Solidity source
 * is not vendored.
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

static int sorted5(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e) {
  if (a > b) return 0;
  if (b > c) return 0;
  if (c > d) return 0;
  if (d > e) return 0;
  return 1;
}

static int sorted4(int64_t a, int64_t b, int64_t c, int64_t d) {
  if (a > b) return 0;
  if (b > c) return 0;
  if (c > d) return 0;
  return 1;
}

static int sorted3(int64_t a, int64_t b, int64_t c) {
  if (a > b) return 0;
  if (b > c) return 0;
  return 1;
}

static int64_t median5(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e) {
  if (!sorted5(a, b, c, d, e)) return 0;
  return c;
}

static int64_t median4(int64_t a, int64_t b, int64_t c, int64_t d) {
  if (!sorted4(a, b, c, d)) return 0;
  return c;
}

static int64_t median3(int64_t a, int64_t b, int64_t c) {
  if (!sorted3(a, b, c)) return 0;
  return b;
}

static int too_few(int64_t n, int64_t f) {
  uint64_t two_f;
  if (n < 0 || f < 0) return 1;
  if (!u_mul_ok(2, (uint64_t)f)) return 1;
  two_f = 2ULL * (uint64_t)f;
  if ((uint64_t)n > two_f) return 0;
  return 1;
}

static int in_range(int64_t median, int64_t min_a, int64_t max_a) {
  if (min_a > max_a) return 0;
  if (median < min_a) return 0;
  if (median > max_a) return 0;
  return 1;
}

static int oag_ok(int64_t n, int64_t f, int64_t median, int64_t min_a, int64_t max_a) {
  if (f <= 0) return 0;
  if (too_few(n, f)) return 0;
  if (!in_range(median, min_a, max_a)) return 0;
  return 1;
}

static int64_t transmit5(int64_t a, int64_t b, int64_t c, int64_t d, int64_t e,
                         int64_t f, int64_t min_a, int64_t max_a) {
  if (!sorted5(a, b, c, d, e)) return 0;
  if (!oag_ok(5, f, c, min_a, max_a)) return 0;
  return c;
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
  if (sorted5(8, 9, 10, 11, 12) != 1) return 1;
  if (median5(8, 9, 10, 11, 12) != 10) return 1;
  if (sorted5(12, 9, 10, 11, 8) != 0) return 1;
  if (median5(12, 9, 10, 11, 8) != 0) return 1;
  if (median4(8, 9, 10, 11) != 10) return 1;
  if (median3(8, 10, 12) != 10) return 1;
  if (too_few(5, 2) != 0) return 1;
  if (too_few(5, 3) != 1) return 1;
  if (in_range(10, 1, 100) != 1) return 1;
  if (in_range(10, 20, 100) != 0) return 1;
  if (in_range(10, 1, 9) != 0) return 1;
  if (oag_ok(5, 2, 10, 1, 100) != 1) return 1;
  if (oag_ok(5, 3, 10, 1, 100) != 0) return 1;
  if (oag_ok(5, 2, 10, 20, 100) != 0) return 1;
  if (oag_ok(5, 0, 10, 1, 100) != 0) return 1;
  if (transmit5(8, 9, 10, 11, 12, 2, 1, 100) != 10) return 1;
  if (transmit5(8, 9, 10, 11, 12, 3, 1, 100) != 0) return 1;
  if (transmit5(8, 9, 10, 11, 12, 2, 20, 100) != 0) return 1;
  if (transmit5(12, 9, 10, 11, 8, 2, 1, 100) != 0) return 1;
  if (median5(10, 10, 10, 10, 10) != 10) return 1;
  if (median5(-2, -1, 0, 1, 2) != 0) return 1;
  if (transmit5(199900000000LL, 200000000000LL, 200100000000LL,
                200200000000LL, 200300000000LL, 2, 1, 400000000000LL) != 200100000000LL)
    return 1;
  use_i128 = 1;
  if (median5(8, 9, 10, 11, 12) != 10) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: chainlink_ocr_median_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  sorted5 A B C D E [--i128]\n", stderr);
  fputs("  median5 A B C D E [--i128]\n", stderr);
  fputs("  sorted4 A B C D [--i128]\n", stderr);
  fputs("  median4 A B C D [--i128]\n", stderr);
  fputs("  sorted3 A B C [--i128]\n", stderr);
  fputs("  median3 A B C [--i128]\n", stderr);
  fputs("  too_few N F [--i128]\n", stderr);
  fputs("  in_range MED MIN MAX [--i128]\n", stderr);
  fputs("  ok N F MED MIN MAX [--i128]\n", stderr);
  fputs("  transmit5 A B C D E F MIN MAX [--i128]\n", stderr);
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
  if (strcmp(cmd, "sorted5") == 0 && argc >= 7) {
    printf("%d\n", sorted5(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                           strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                           strtoll(argv[6], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "median5") == 0 && argc >= 7) {
    printf("%" PRId64 "\n",
           median5(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                   strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                   strtoll(argv[6], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "sorted4") == 0 && argc >= 6) {
    printf("%d\n", sorted4(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                           strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "median4") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           median4(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                   strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "sorted3") == 0 && argc >= 5) {
    printf("%d\n", sorted3(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                           strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "median3") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           median3(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                   strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "too_few") == 0 && argc >= 4) {
    printf("%d\n", too_few(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "in_range") == 0 && argc >= 5) {
    printf("%d\n", in_range(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                            strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "ok") == 0 && argc >= 7) {
    printf("%d\n", oag_ok(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                          strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                          strtoll(argv[6], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "transmit5") == 0 && argc >= 10) {
    printf("%" PRId64 "\n",
           transmit5(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                     strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                     strtoll(argv[6], NULL, 10), strtoll(argv[7], NULL, 10),
                     strtoll(argv[8], NULL, 10), strtoll(argv[9], NULL, 10)));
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
