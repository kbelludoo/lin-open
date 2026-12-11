/*
 * Independent C11 oracle for EthenaMinting route split, block cap, nonce bit.
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: code-423n4/2023-10-ethena contracts/EthenaMinting.sol
 * verifyRoute / _transferCollateral / belowMaxMintPerBlock / verifyNonce
 * (GPL-3.0). Original C11. ECDSA, EIP712, keccak, EnumerableSet, mapping,
 * SafeERC20, block.number and uint256 nonce truncation are arguments or
 * sentinels, not executed. Solidity source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define BPS 10000ULL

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

static int64_t emq_route2_ok(int64_t r0, int64_t r1) {
  if (r0 <= 0 || r1 <= 0) return 0;
  if (!u_add_ok((uint64_t)r0, (uint64_t)r1)) return 0;
  return ((uint64_t)r0 + (uint64_t)r1) == BPS ? 1 : 0;
}

static int64_t emq_route3_ok(int64_t r0, int64_t r1, int64_t r2) {
  uint64_t s;
  if (r0 <= 0 || r1 <= 0 || r2 <= 0) return 0;
  if (!u_add_ok((uint64_t)r0, (uint64_t)r1)) return 0;
  s = (uint64_t)r0 + (uint64_t)r1;
  if (!u_add_ok(s, (uint64_t)r2)) return 0;
  return (s + (uint64_t)r2) == BPS ? 1 : 0;
}

static int64_t emq_leg(int64_t amount, int64_t ratio) {
  if (amount <= 0 || ratio <= 0) return 0;
  if ((uint64_t)ratio > BPS) return 0;
  if (!u_mul_ok((uint64_t)amount, (uint64_t)ratio)) return 0;
  return (int64_t)u_div((uint64_t)amount * (uint64_t)ratio, BPS);
}

static int64_t emq_last2(int64_t amount, int64_t r0) {
  int64_t a0;
  if (r0 <= 0 || !u_sub_ok(BPS, (uint64_t)r0)) return 0;
  if (!emq_route2_ok(r0, (int64_t)(BPS - (uint64_t)r0))) return 0;
  a0 = emq_leg(amount, r0);
  if (a0 < 0) return 0;
  if (!u_sub_ok((uint64_t)amount, (uint64_t)a0)) return 0;
  return amount - a0;
}

static int64_t emq_last3(int64_t amount, int64_t r0, int64_t r1) {
  int64_t a0, a1, r2;
  uint64_t s;
  if (r0 <= 0 || r1 <= 0) return 0;
  if (!u_add_ok((uint64_t)r0, (uint64_t)r1)) return 0;
  s = (uint64_t)r0 + (uint64_t)r1;
  if (!u_sub_ok(BPS, s)) return 0;
  r2 = (int64_t)(BPS - s);
  if (!emq_route3_ok(r0, r1, r2)) return 0;
  a0 = emq_leg(amount, r0);
  a1 = emq_leg(amount, r1);
  if (!u_add_ok((uint64_t)a0, (uint64_t)a1)) return 0;
  if (!u_sub_ok((uint64_t)amount, (uint64_t)a0 + (uint64_t)a1)) return 0;
  return amount - a0 - a1;
}

static int64_t emq_cap_ok(int64_t used, int64_t add, int64_t cap) {
  uint64_t nxt;
  if (used < 0 || add <= 0 || cap < 0) return 0;
  if (!u_add_ok((uint64_t)used, (uint64_t)add)) return 0;
  nxt = (uint64_t)used + (uint64_t)add;
  if (nxt > (uint64_t)cap) return 0;
  return 1;
}

static int64_t emq_mint_next(int64_t used, int64_t add, int64_t cap) {
  if (!emq_cap_ok(used, add, cap)) return 0;
  return used + add;
}

static int64_t emq_nonce_slot(int64_t nonce) {
  if (nonce <= 0) return 0;
  return (int64_t)u_div((uint64_t)nonce, 256ULL);
}

static int64_t emq_nonce_bit(int64_t nonce) {
  uint64_t k;
  if (nonce <= 0) return 0;
  k = (uint64_t)nonce % 256ULL;
  if (k > 62ULL) return 0;
  return (int64_t)(1ULL << k);
}

static int64_t emq_nonce_seen(int64_t bitmap, int64_t nonce) {
  int64_t bit;
  if (bitmap < 0) return 0;
  bit = emq_nonce_bit(nonce);
  if (bit == 0) return 0;
  return ((uint64_t)bitmap & (uint64_t)bit) != 0ULL ? 1 : 0;
}

static int64_t emq_nonce_mark(int64_t bitmap, int64_t nonce) {
  int64_t bit;
  if (emq_nonce_seen(bitmap, nonce)) return 0;
  bit = emq_nonce_bit(nonce);
  if (bit == 0 || bitmap < 0) return 0;
  return (int64_t)((uint64_t)bitmap | (uint64_t)bit);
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
  if (emq_route2_ok(7000, 3000) != 1) return 1;
  if (emq_route2_ok(7000, 2999) != 0) return 1;
  if (emq_route3_ok(3333, 3333, 3334) != 1) return 1;
  if (emq_leg(1000000, 7000) != 700000) return 1;
  if (emq_last2(1000000, 7000) != 300000) return 1;
  if (emq_leg(100, 3333) != 33) return 1;
  if (emq_last3(100, 3333, 3333) != 34) return 1;
  if (emq_last2(1, 1) != 1) return 1;
  if (emq_cap_ok(800, 200, 1000) != 1) return 1;
  if (emq_cap_ok(900, 200, 1000) != 0) return 1;
  if (emq_mint_next(800, 200, 1000) != 1000) return 1;
  if (emq_nonce_slot(1) != 0) return 1;
  if (emq_nonce_bit(1) != 2) return 1;
  if (emq_nonce_slot(256) != 1) return 1;
  if (emq_nonce_bit(256) != 1) return 1;
  if (emq_nonce_mark(0, 1) != 2) return 1;
  if (emq_nonce_seen(2, 1) != 1) return 1;
  if (emq_leg(7000000000000000000LL, 7000) != 0) return 1;
  use_i128 = 1;
  if (emq_last3(100, 3333, 3333) != 34) return 1;
  if (emq_leg(1000000, 7000) != 700000) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: ethena_mint_quote_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  route2 R0 R1 [--i128]\n", stderr);
  fputs("  route3 R0 R1 R2 [--i128]\n", stderr);
  fputs("  leg AMT RATIO [--i128]\n", stderr);
  fputs("  last2 AMT R0 [--i128]\n", stderr);
  fputs("  last3 AMT R0 R1 [--i128]\n", stderr);
  fputs("  cap USED ADD CAP [--i128]\n", stderr);
  fputs("  mint_next USED ADD CAP [--i128]\n", stderr);
  fputs("  nonce_slot N [--i128]\n", stderr);
  fputs("  nonce_bit N [--i128]\n", stderr);
  fputs("  nonce_seen BM N [--i128]\n", stderr);
  fputs("  nonce_mark BM N [--i128]\n", stderr);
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
  if (strcmp(cmd, "route2") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", emq_route2_ok(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "route3") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           emq_route3_ok(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                         strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "leg") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", emq_leg(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "last2") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", emq_last2(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "last3") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           emq_last3(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                     strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "cap") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           emq_cap_ok(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                      strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "mint_next") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           emq_mint_next(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                         strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "nonce_slot") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", emq_nonce_slot(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "nonce_bit") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", emq_nonce_bit(strtoll(argv[2], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "nonce_seen") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", emq_nonce_seen(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "nonce_mark") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", emq_nonce_mark(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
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
