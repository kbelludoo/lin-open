/*
 * Independent C11 oracle for DssLitePsm.file tin/tout/buf (uint64-scale).
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: sky-ecosystem/dss-lite-psm src/DssLitePsm.sol
 * (AGPL-3.0-or-later). Original C11. wards / emit File / bytes32 what /
 * type(uint256).max are arguments or sentinels, not executed.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define WAD 1000000000LL
#define HALTED (-1LL)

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

static int fee_in_range(int64_t data) {
  if (data == HALTED) return 1;
  if (data < 0) return 0;
  if (data > WAD) return 0;
  return 1;
}

static int buf_in_range(int64_t data) { return data >= 0; }

static int file_ok(int64_t auth, int64_t what, int64_t data) {
  if (auth != 1) return 0;
  if (what == 1) return fee_in_range(data);
  if (what == 2) return fee_in_range(data);
  if (what == 3) return buf_in_range(data);
  return 0;
}

static int64_t tin_next(int64_t auth, int64_t what, int64_t data,
                        int64_t tin_cur) {
  if (!file_ok(auth, what, data)) return 0;
  if (what == 1) return data;
  return tin_cur;
}

static int64_t tout_next(int64_t auth, int64_t what, int64_t data,
                         int64_t tout_cur) {
  if (!file_ok(auth, what, data)) return 0;
  if (what == 2) return data;
  return tout_cur;
}

static int64_t buf_next(int64_t auth, int64_t what, int64_t data,
                        int64_t buf_cur) {
  if (!file_ok(auth, what, data)) return 0;
  if (what == 3) return data;
  return buf_cur;
}

static int is_halted(int64_t data) { return data == HALTED; }

static int selftest(void) {
  int64_t w;
  use_i128 = 0;
  if (u_add_ok_wrap(7000000000000000000ULL, 3000000000000000000ULL)) return 1;
  if (u_mul_ok_wrap(7000000000000000000ULL, 2ULL)) return 1;
  use_i128 = 1;
  if (u_add_ok_i128(7000000000000000000ULL, 3000000000000000000ULL)) return 1;
  if (u_mul_ok_i128(7000000000000000000ULL, 2ULL)) return 1;
  use_i128 = 0;
  if (fee_in_range(0) != 1) return 1;
  if (fee_in_range(1000000LL) != 1) return 1;
  if (fee_in_range(WAD) != 1) return 1;
  if (fee_in_range(WAD + 1) != 0) return 1;
  if (fee_in_range(HALTED) != 1) return 1;
  if (buf_in_range(50000000000LL) != 1) return 1;
  if (buf_in_range(HALTED) != 0) return 1;
  if (file_ok(1, 1, 1000000LL) != 1) return 1;
  if (file_ok(0, 1, 1000000LL) != 0) return 1;
  if (file_ok(1, 1, WAD + 1) != 0) return 1;
  if (file_ok(1, 1, HALTED) != 1) return 1;
  if (file_ok(1, 3, 50000000000LL) != 1) return 1;
  if (file_ok(1, 99, 0) != 0) return 1;
  if (tin_next(1, 1, 1000000LL, 0) != 1000000LL) return 1;
  if (tin_next(1, 1, HALTED, 0) != HALTED) return 1;
  if (tin_next(1, 2, 1000000LL, 777) != 777) return 1;
  if (tout_next(1, 2, HALTED, 0) != HALTED) return 1;
  if (buf_next(1, 3, 50000000000LL, 0) != 50000000000LL) return 1;
  if (is_halted(HALTED) != 1) return 1;
  use_i128 = 1;
  if (file_ok(1, 1, 1000000LL) != 1) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: maker_litepsm_file_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  fee RANGE_DATA [--i128]\n", stderr);
  fputs("  buf RANGE_DATA [--i128]\n", stderr);
  fputs("  fileok AUTH WHAT DATA [--i128]\n", stderr);
  fputs("  tin AUTH WHAT DATA TIN_CUR [--i128]\n", stderr);
  fputs("  tout AUTH WHAT DATA TOUT_CUR [--i128]\n", stderr);
  fputs("  bufn AUTH WHAT DATA BUF_CUR [--i128]\n", stderr);
  fputs("  halted DATA [--i128]\n", stderr);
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
  if (strcmp(cmd, "fee") == 0 && argc >= 3) {
    printf("%d\n", fee_in_range(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "buf") == 0 && argc >= 3) {
    printf("%d\n", buf_in_range(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "fileok") == 0 && argc >= 5) {
    printf("%d\n",
           file_ok(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                   strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "tin") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           tin_next(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                    strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "tout") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           tout_next(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                     strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "bufn") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           buf_next(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                    strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "halted") == 0 && argc >= 3) {
    printf("%d\n", is_halted(strtoll(argv[2], NULL, 10)));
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
