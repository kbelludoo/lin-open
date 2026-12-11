/*
 * Independent C11 oracle for Maker End snip/skip (uint64-scale).
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: makerdao/dss src/end.sol (AGPL-3.0-or-later).
 * Original C11. vat.suck / clip.yank / flip.yank / vat.hope / vat.grab /
 * dog.ilks / cat.ilks / clip.sales / flip.bids are arguments or not executed.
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

static int64_t lesn_art(int64_t tab, int64_t rate) {
  if (tab < 0 || rate <= 0) return 0;
  return tab / rate;
}

static int snip_ok(int64_t tag, int64_t rate, int64_t tab, int64_t lot,
                   int64_t art_tot) {
  int64_t art;
  if (tag <= 0 || rate <= 0 || tab < 0 || lot < 0 || art_tot < 0) return 0;
  art = tab / rate;
  if (art < 0) return 0;
  return u_add_ok((uint64_t)art_tot, (uint64_t)art);
}

static int64_t snip_art(int64_t tag, int64_t rate, int64_t tab, int64_t lot,
                        int64_t art_tot) {
  if (!snip_ok(tag, rate, tab, lot, art_tot)) return 0;
  return tab / rate;
}

static int64_t snip_art_next(int64_t tag, int64_t rate, int64_t tab, int64_t lot,
                             int64_t art_tot) {
  if (!snip_ok(tag, rate, tab, lot, art_tot)) return 0;
  return (int64_t)u_add((uint64_t)art_tot, (uint64_t)(tab / rate));
}

static int skip_ok(int64_t tag, int64_t rate, int64_t tab, int64_t lot,
                   int64_t art_tot, int64_t bid) {
  if (bid < 0) return 0;
  return snip_ok(tag, rate, tab, lot, art_tot);
}

static int64_t skip_art(int64_t tag, int64_t rate, int64_t tab, int64_t lot,
                        int64_t art_tot, int64_t bid) {
  if (!skip_ok(tag, rate, tab, lot, art_tot, bid)) return 0;
  return tab / rate;
}

static int64_t skip_art_next(int64_t tag, int64_t rate, int64_t tab, int64_t lot,
                             int64_t art_tot, int64_t bid) {
  if (!skip_ok(tag, rate, tab, lot, art_tot, bid)) return 0;
  return (int64_t)u_add((uint64_t)art_tot, (uint64_t)(tab / rate));
}

static int64_t skip_bid(int64_t tag, int64_t rate, int64_t tab, int64_t lot,
                        int64_t art_tot, int64_t bid) {
  if (!skip_ok(tag, rate, tab, lot, art_tot, bid)) return 0;
  return bid;
}

static int64_t skip_tab(int64_t tag, int64_t rate, int64_t tab, int64_t lot,
                        int64_t art_tot, int64_t bid) {
  if (!skip_ok(tag, rate, tab, lot, art_tot, bid)) return 0;
  return tab;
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
  if (lesn_art(110000000000000000LL, 1000000000LL) != 110000000LL) return 1;
  if (lesn_art(110000000000000000LL, 1100000000LL) != 100000000LL) return 1;
  if (lesn_art(100000000000000001LL, 1000000000LL) != 100000000LL) return 1;
  if (lesn_art(100, 0) != 0) return 1;
  if (snip_art(1, 1000000000LL, 110000000000000000LL, 50000000LL, 1000000000LL) !=
      110000000LL)
    return 1;
  if (snip_art(0, 1000000000LL, 110000000000000000LL, 50000000LL, 1000000000LL) !=
      0)
    return 1;
  if (snip_art_next(1, 1000000000LL, 110000000000000000LL, 50000000LL,
                    1000000000LL) != 1110000000LL)
    return 1;
  if (snip_ok(1, 1000000000LL, 110000000000000000LL, -1, 1000000000LL) != 0)
    return 1;
  if (snip_art_next(1, 1, 3000000000000000000LL, 1, 7000000000000000000LL) != 0)
    return 1;
  if (skip_ok(1, 1000000000LL, 110000000000000000LL, 50000000LL, 1000000000LL,
              80000000000000000LL) != 1)
    return 1;
  if (skip_bid(1, 1000000000LL, 110000000000000000LL, 50000000LL, 1000000000LL,
               80000000000000000LL) != 80000000000000000LL)
    return 1;
  if (skip_bid(0, 1000000000LL, 110000000000000000LL, 50000000LL, 1000000000LL,
               80000000000000000LL) != 0)
    return 1;
  use_i128 = 1;
  if (snip_art(1, 1000000000LL, 110000000000000000LL, 50000000LL, 1000000000LL) !=
      110000000LL)
    return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: maker_end_snip_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  art TAB RATE [--i128]\n", stderr);
  fputs("  snipok TAG RATE TAB LOT ART [--i128]\n", stderr);
  fputs("  snipart TAG RATE TAB LOT ART [--i128]\n", stderr);
  fputs("  snipnext TAG RATE TAB LOT ART [--i128]\n", stderr);
  fputs("  skipok TAG RATE TAB LOT ART BID [--i128]\n", stderr);
  fputs("  skipart TAG RATE TAB LOT ART BID [--i128]\n", stderr);
  fputs("  skipnext TAG RATE TAB LOT ART BID [--i128]\n", stderr);
  fputs("  skipbid TAG RATE TAB LOT ART BID [--i128]\n", stderr);
  fputs("  skiptab TAG RATE TAB LOT ART BID [--i128]\n", stderr);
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
  if (strcmp(cmd, "art") == 0 && argc >= 4) {
    printf("%" PRId64 "\n",
           lesn_art(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "snipok") == 0 && argc >= 7) {
    printf("%d\n",
           snip_ok(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                   strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                   strtoll(argv[6], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "snipart") == 0 && argc >= 7) {
    printf("%" PRId64 "\n",
           snip_art(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                    strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                    strtoll(argv[6], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "snipnext") == 0 && argc >= 7) {
    printf("%" PRId64 "\n",
           snip_art_next(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                         strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                         strtoll(argv[6], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "skipok") == 0 && argc >= 8) {
    printf("%d\n",
           skip_ok(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                   strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                   strtoll(argv[6], NULL, 10), strtoll(argv[7], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "skipart") == 0 && argc >= 8) {
    printf("%" PRId64 "\n",
           skip_art(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                    strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                    strtoll(argv[6], NULL, 10), strtoll(argv[7], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "skipnext") == 0 && argc >= 8) {
    printf("%" PRId64 "\n",
           skip_art_next(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                         strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                         strtoll(argv[6], NULL, 10), strtoll(argv[7], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "skipbid") == 0 && argc >= 8) {
    printf("%" PRId64 "\n",
           skip_bid(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                    strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                    strtoll(argv[6], NULL, 10), strtoll(argv[7], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "skiptab") == 0 && argc >= 8) {
    printf("%" PRId64 "\n",
           skip_tab(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                    strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10),
                    strtoll(argv[6], NULL, 10), strtoll(argv[7], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "naive_add") == 0 && argc >= 4) {
    uint64_t a = strtoull(argv[2], NULL, 10);
    uint64_t b = strtoull(argv[3], NULL, 10);
    printf("%" PRId64 "\n", (int64_t)(a + b));
    return 0;
  }
  (void)u_mul;
  (void)u_sub;
  usage();
  return 2;
}
