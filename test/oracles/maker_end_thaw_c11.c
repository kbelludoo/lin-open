/*
 * Independent C11 oracle for Maker End thaw/pack/cash-bag (uint64-scale).
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: makerdao/dss src/end.sol (AGPL-3.0-or-later).
 * Original C11. vat.dai / vat.debt / cure.tell / vat.move / vat.flux /
 * block.timestamp are arguments or not executed.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define RAY ((uint64_t)1000000000ULL)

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

static uint64_t u_mul(uint64_t x, uint64_t y) {
  if (!u_mul_ok(x, y)) return 0;
  return use_i128 ? (uint64_t)((__int128)x * (__int128)y) : x * y;
}

static uint64_t u_add(uint64_t x, uint64_t y) {
  if (!u_add_ok(x, y)) return 0;
  return use_i128 ? (uint64_t)((__int128)x + (__int128)y) : x + y;
}

static uint64_t u_sub(uint64_t x, uint64_t y) {
  if (!u_sub_ok(x, y)) return 0;
  return x - y;
}

static uint64_t rmul(uint64_t x, uint64_t y) {
  return u_mul(x, y) / RAY;
}

static int64_t wait_ready(int64_t when, int64_t wait, int64_t now) {
  uint64_t deadline;
  if (when < 0 || wait < 0 || now < 0) return 0;
  if (!u_add_ok((uint64_t)when, (uint64_t)wait)) return 0;
  deadline = u_add((uint64_t)when, (uint64_t)wait);
  return (uint64_t)now >= deadline ? 1 : 0;
}

static int thaw_ok(int64_t live, int64_t debt_prev, int64_t vow_dai,
                   int64_t ready, int64_t sys_debt, int64_t cure) {
  if (live != 0 || debt_prev != 0 || vow_dai != 0 || ready != 1) return 0;
  if (sys_debt < 0 || cure < 0) return 0;
  return u_sub_ok((uint64_t)sys_debt, (uint64_t)cure);
}

static int64_t thaw_debt(int64_t live, int64_t debt_prev, int64_t vow_dai,
                         int64_t ready, int64_t sys_debt, int64_t cure) {
  if (!thaw_ok(live, debt_prev, vow_dai, ready, sys_debt, cure)) return 0;
  return (int64_t)u_sub((uint64_t)sys_debt, (uint64_t)cure);
}

static int64_t pack_bag(int64_t debt, int64_t bag, int64_t wad) {
  if (debt <= 0 || wad < 0 || bag < 0) return 0;
  return (int64_t)u_add((uint64_t)bag, (uint64_t)wad);
}

static int64_t pack_rad(int64_t debt, int64_t wad) {
  if (debt <= 0 || wad < 0) return 0;
  return (int64_t)u_mul((uint64_t)wad, RAY);
}

static int64_t cash_ok(int64_t fix, int64_t bag, int64_t out, int64_t wad) {
  uint64_t nxt;
  if (fix <= 0 || wad < 0 || bag < 0 || out < 0) return 0;
  if (!u_add_ok((uint64_t)out, (uint64_t)wad)) return 0;
  nxt = u_add((uint64_t)out, (uint64_t)wad);
  return (uint64_t)bag >= nxt ? 1 : 0;
}

static int64_t cash_out_next(int64_t fix, int64_t bag, int64_t out, int64_t wad) {
  if (!cash_ok(fix, bag, out, wad)) return 0;
  return (int64_t)u_add((uint64_t)out, (uint64_t)wad);
}

static int64_t cash_gems(int64_t wad, int64_t fix) {
  if (wad < 0 || fix <= 0) return 0;
  return (int64_t)rmul((uint64_t)wad, (uint64_t)fix);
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
  if (wait_ready(1000, 3600, 5000) != 1) return 1;
  if (wait_ready(1000, 3600, 2000) != 0) return 1;
  if (thaw_debt(0, 0, 0, 1, 100000000000000000LL, 0) != 100000000000000000LL)
    return 1;
  if (thaw_debt(1, 0, 0, 1, 100000000000000000LL, 0) != 0) return 1;
  if (thaw_debt(0, 0, 1, 1, 100000000000000000LL, 0) != 0) return 1;
  if (pack_bag(100000000000000000LL, 0, 100000000LL) != 100000000LL) return 1;
  if (pack_bag(0, 0, 100000000LL) != 0) return 1;
  if (pack_rad(100000000000000000LL, 100000000LL) != 100000000000000000LL)
    return 1;
  if (cash_ok(500000, 100000000, 0, 100000000) != 1) return 1;
  if (cash_ok(500000, 100000000, 50000000, 60000000) != 0) return 1;
  if (cash_gems(100000000, 500000) != 50000) return 1;
  use_i128 = 1;
  if (pack_rad(100000000000000000LL, 100000000LL) != 100000000000000000LL)
    return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: maker_end_thaw_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  rmul X Y [--i128]\n", stderr);
  fputs("  wait WHEN WAIT NOW [--i128]\n", stderr);
  fputs("  thaw LIVE DEBTPREV VOWDAI READY SYSDEBT CURE [--i128]\n", stderr);
  fputs("  bag DEBT BAG WAD [--i128]\n", stderr);
  fputs("  rad DEBT WAD [--i128]\n", stderr);
  fputs("  cashok FIX BAG OUT WAD [--i128]\n", stderr);
  fputs("  cashout FIX BAG OUT WAD [--i128]\n", stderr);
  fputs("  gems WAD FIX [--i128]\n", stderr);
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
  if (strcmp(cmd, "rmul") == 0 && argc >= 4) {
    printf("%" PRIu64 "\n", rmul(strtoull(argv[2], NULL, 10), strtoull(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "wait") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           wait_ready(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                      strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "thaw") == 0 && argc >= 8) {
    printf("%" PRId64 "\n",
           thaw_debt(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                     strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                     strtoll(argv[6], NULL, 10), strtoll(argv[7], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "bag") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           pack_bag(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                    strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "rad") == 0 && argc >= 4) {
    printf("%" PRId64 "\n",
           pack_rad(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "cashok") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           cash_ok(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                   strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "cashout") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           cash_out_next(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                         strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "gems") == 0 && argc >= 4) {
    printf("%" PRId64 "\n",
           cash_gems(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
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
