/*
 * Independent C11 oracle for MakerDAO End.free leftover ink.
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: makerdao/dss src/end.sol free (AGPL-3.0-or-later).
 * Original C11. vat.urns / vat.grab / emit Free / 2**255 are arguments or
 * sentinels, not executed. Solidity source is not vendored.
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

static int free_ok(int64_t live, int64_t ink, int64_t art) {
  if (live != 0) return 0;
  if (art != 0) return 0;
  if (ink < 0) return 0;
  return 1;
}

static int64_t free_ink(int64_t live, int64_t ink, int64_t art) {
  if (!free_ok(live, ink, art)) return 0;
  return ink;
}

static int64_t free_dink(int64_t live, int64_t ink, int64_t art) {
  if (!free_ok(live, ink, art)) return 0;
  return -ink;
}

static int64_t free_dart(int64_t live, int64_t ink, int64_t art) {
  if (!free_ok(live, ink, art)) return 0;
  return 0;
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
  if (free_ok(0, 50000000, 0) != 1) return 1;
  if (free_ink(0, 50000000, 0) != 50000000) return 1;
  if (free_dink(0, 50000000, 0) != -50000000) return 1;
  if (free_dart(0, 50000000, 0) != 0) return 1;
  if (free_ok(1, 50000000, 0) != 0) return 1;
  if (free_ink(1, 50000000, 0) != 0) return 1;
  if (free_ok(0, 50000000, 1) != 0) return 1;
  if (free_ink(0, 50000000, 1) != 0) return 1;
  if (free_ok(0, 100000000, 0) != 1) return 1;
  if (free_ink(0, 100000000, 0) != 100000000) return 1;
  if (free_ok(0, 0, 0) != 1) return 1;
  if (free_ink(0, 0, 0) != 0) return 1;
  if (free_ok(0, -1, 0) != 0) return 1;
  if (free_ink(0, -1, 0) != 0) return 1;
  if (free_dink(0, 100000000, 0) != -100000000) return 1;
  if (free_dink(1, 100000000, 0) != 0) return 1;
  use_i128 = 1;
  if (free_ink(0, 50000000, 0) != 50000000) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: maker_end_free_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  ok LIVE INK ART [--i128]\n", stderr);
  fputs("  ink LIVE INK ART [--i128]\n", stderr);
  fputs("  dink LIVE INK ART [--i128]\n", stderr);
  fputs("  dart LIVE INK ART [--i128]\n", stderr);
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
  if (strcmp(cmd, "ok") == 0 && argc >= 5) {
    printf("%d\n", free_ok(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10), strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "ink") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", free_ink(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10), strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "dink") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", free_dink(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10), strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "dart") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", free_dart(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10), strtoll(argv[4], NULL, 10)));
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
