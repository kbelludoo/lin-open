/*
 * Independent C11 oracle for Uniswap v4 SwapMath getSqrtPriceTarget
 * plus computeSwapStep exact-in/out fee split (uint64-scale,
 * MAX_SWAP_FEE=1e6).
 *
 * Two implementations:
 *   1. wrapping-detect unsigned add/mul + 64x64->128 restoring-div
 *   2. __int128 add/mul/div/mod
 *
 * Consensus of restoring-div XOR __int128 is required before any LIN
 * comparison. Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/SwapMath.sol
 * getSqrtPriceTarget and computeSwapStep fee split (MIT). Original
 * C11. Yul assembly, FullMath, SqrtPriceMath, uint160, uint128 and
 * uint256 are arguments or sentinels, not executed. Solidity source
 * is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define MAX_FEE 1000000ULL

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

static int muldiv_restoring(uint64_t a, uint64_t b, uint64_t d, int want_rem, uint64_t *out) {
  uint64_t a0, a1, b0, b1, p0, p1, p2, p3;
  uint64_t mid, mid_lo, mid_hi, t, lo, hi;
  uint64_t lo_carry, mid_carry;
  uint64_t r_hi, r_lo, q;
  int ov;
  int i;
  if (d == 0 || a > I64MAX || b > I64MAX) return 0;
  a0 = a & 0xffffffffULL;
  a1 = a >> 32;
  b0 = b & 0xffffffffULL;
  b1 = b >> 32;
  p0 = a0 * b0;
  p1 = a0 * b1;
  p2 = a1 * b0;
  p3 = a1 * b1;
  mid = p1 + p2;
  mid_carry = mid < p1 ? 1ULL : 0ULL;
  mid_lo = mid & 0xffffffffULL;
  mid_hi = mid >> 32;
  t = mid_lo << 32;
  lo = p0 + t;
  lo_carry = lo < p0 ? 1ULL : 0ULL;
  hi = p3 + mid_hi + (mid_carry << 32) + lo_carry;
  r_hi = 0;
  r_lo = 0;
  q = 0;
  ov = 0;
  for (i = 127; i >= 0; i--) {
    uint64_t bit;
    uint64_t new_hi;
    uint64_t new_lo;
    int ge;
    if (i >= 64)
      bit = (hi >> (unsigned)(i - 64)) & 1ULL;
    else
      bit = (lo >> (unsigned)i) & 1ULL;
    new_hi = (r_hi << 1) | (r_lo >> 63);
    new_lo = (r_lo << 1) | bit;
    r_hi = new_hi;
    r_lo = new_lo;
    ge = (r_hi != 0) || (r_lo >= d);
    if (ge) {
      int need_borrow = r_lo < d;
      r_lo = r_lo - d;
      if (need_borrow) r_hi = r_hi - 1;
      if (i >= 64)
        ov = 1;
      else
        q = q | (1ULL << (unsigned)i);
    }
  }
  if (want_rem) {
    *out = r_lo;
    return 1;
  }
  if (ov || q > I64MAX) return 0;
  *out = q;
  return 1;
}

static int muldiv_i128(uint64_t a, uint64_t b, uint64_t d, int want_rem, uint64_t *out) {
  __int128 p;
  __int128 q;
  __int128 r;
  if (d == 0 || a > I64MAX || b > I64MAX) return 0;
  p = (__int128)a * (__int128)b;
  q = p / (__int128)d;
  r = p % (__int128)d;
  if (want_rem) {
    if (r < 0 || r > (__int128)I64MAX) return 0;
    *out = (uint64_t)r;
    return 1;
  }
  if (q < 0 || q > (__int128)I64MAX) return 0;
  *out = (uint64_t)q;
  return 1;
}

static int64_t u4s_muldiv(int64_t a, int64_t b, int64_t d) {
  uint64_t out;
  int ok;
  if (a < 0 || b < 0 || d <= 0) return 0;
  ok = use_i128 ? muldiv_i128((uint64_t)a, (uint64_t)b, (uint64_t)d, 0, &out)
                : muldiv_restoring((uint64_t)a, (uint64_t)b, (uint64_t)d, 0, &out);
  if (!ok) return 0;
  return (int64_t)out;
}

static int64_t u4s_muldiv_rem(int64_t a, int64_t b, int64_t d) {
  uint64_t out;
  int ok;
  if (a < 0 || b < 0 || d <= 0) return 0;
  ok = use_i128 ? muldiv_i128((uint64_t)a, (uint64_t)b, (uint64_t)d, 1, &out)
                : muldiv_restoring((uint64_t)a, (uint64_t)b, (uint64_t)d, 1, &out);
  if (!ok) return 0;
  return (int64_t)out;
}

static int64_t u4s_muldiv_up(int64_t a, int64_t b, int64_t d) {
  int64_t q;
  int64_t r;
  if (a < 0 || b < 0 || d <= 0) return 0;
  q = u4s_muldiv(a, b, d);
  r = u4s_muldiv_rem(a, b, d);
  if (r == 0) return q;
  if (!u_add_ok((uint64_t)q, 1ULL)) return 0;
  return q + 1;
}

static int64_t u4s_fee_ok(int64_t fee) {
  if (fee < 0) return 0;
  if ((uint64_t)fee > MAX_FEE) return 0;
  return 1;
}

static int64_t u4s_price_ok(int64_t p) {
  return p < 0 ? 0 : 1;
}

static int64_t u4s_dir_ok(int64_t zfo) {
  return (zfo == 0 || zfo == 1) ? 1 : 0;
}

static int64_t u4s_max(int64_t a, int64_t b) {
  if (!u4s_price_ok(a) || !u4s_price_ok(b)) return 0;
  return a < b ? b : a;
}

static int64_t u4s_min(int64_t a, int64_t b) {
  if (!u4s_price_ok(a) || !u4s_price_ok(b)) return 0;
  return a < b ? a : b;
}

static int64_t u4s_sqrt_price_target(int64_t zfo, int64_t nxt, int64_t lim) {
  if (!u4s_dir_ok(zfo) || !u4s_price_ok(nxt) || !u4s_price_ok(lim)) return 0;
  return zfo == 1 ? u4s_max(nxt, lim) : u4s_min(nxt, lim);
}

static int64_t u4s_zero_for_one(int64_t cur, int64_t tgt) {
  if (!u4s_price_ok(cur) || !u4s_price_ok(tgt)) return 0;
  return cur < tgt ? 0 : 1;
}

static int64_t u4s_exact_in_less_fee(int64_t remaining, int64_t fee) {
  if (remaining < 0 || !u4s_fee_ok(fee)) return 0;
  return u4s_muldiv(remaining, (int64_t)MAX_FEE - fee, (int64_t)MAX_FEE);
}

static int64_t u4s_reached(int64_t remaining_less, int64_t amount_in_to_target) {
  if (remaining_less < 0 || amount_in_to_target < 0) return 0;
  return remaining_less < amount_in_to_target ? 0 : 1;
}

static int64_t u4s_exact_in_fee(int64_t amount_in, int64_t fee, int64_t remaining, int64_t reached) {
  if (amount_in < 0 || remaining < 0 || !u4s_fee_ok(fee)) return 0;
  if (reached != 0) {
    if (reached != 1) return 0;
    if (fee == (int64_t)MAX_FEE) return amount_in;
    return u4s_muldiv_up(amount_in, fee, (int64_t)MAX_FEE - fee);
  }
  if (!u_sub_ok((uint64_t)remaining, (uint64_t)amount_in)) return 0;
  return remaining - amount_in;
}

static int64_t u4s_exact_out_fee(int64_t amount_in, int64_t fee) {
  if (amount_in < 0 || !u4s_fee_ok(fee)) return 0;
  if (fee == (int64_t)MAX_FEE) return 0;
  return u4s_muldiv_up(amount_in, fee, (int64_t)MAX_FEE - fee);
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
  if (u4s_sqrt_price_target(1, 100, 50) != 100) return 1;
  if (u4s_sqrt_price_target(1, 50, 100) != 100) return 1;
  if (u4s_sqrt_price_target(0, 100, 50) != 50) return 1;
  if (u4s_sqrt_price_target(0, 50, 100) != 50) return 1;
  if (u4s_sqrt_price_target(1, 80, 80) != 80) return 1;
  if (u4s_zero_for_one(100, 50) != 1) return 1;
  if (u4s_zero_for_one(50, 100) != 0) return 1;
  if (u4s_muldiv(1000000, 997000, 1000000) != 997000) return 1;
  if (u4s_muldiv(7, 997000, 1000000) != 6) return 1;
  if (u4s_muldiv_up(7, 997000, 1000000) != 7) return 1;
  if (u4s_exact_in_less_fee(1000000, 3000) != 997000) return 1;
  if (u4s_exact_in_less_fee(1000000000000000000LL, 3000) != 997000000000000000LL) return 1;
  if (u4s_exact_in_fee(997000, 3000, 1000000, 1) != 3000) return 1;
  if (u4s_exact_in_fee(997000, 3000, 1000000, 0) != 3000) return 1;
  if (u4s_exact_out_fee(997000, 3000) != 3000) return 1;
  if (u4s_exact_out_fee(100, 1000000) != 0) return 1;
  use_i128 = 1;
  if (u4s_muldiv(1000000, 997000, 1000000) != 997000) return 1;
  if (u4s_exact_in_less_fee(1000000000000000000LL, 3000) != 997000000000000000LL) return 1;
  if (u4s_muldiv_up(7, 997000, 1000000) != 7) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_swapmath_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  sqrt_price_target ZFO NXT LIM [--i128]\n", stderr);
  fputs("  zero_for_one CUR TGT [--i128]\n", stderr);
  fputs("  muldiv A B D [--i128]\n", stderr);
  fputs("  muldiv_up A B D [--i128]\n", stderr);
  fputs("  exact_in_less_fee REM FEE [--i128]\n", stderr);
  fputs("  reached LESS AMT [--i128]\n", stderr);
  fputs("  exact_in_fee AMT FEE REM REACHED [--i128]\n", stderr);
  fputs("  exact_out_fee AMT FEE [--i128]\n", stderr);
  fputs("  fee_ok FEE [--i128]\n", stderr);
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
  if (strcmp(cmd, "sqrt_price_target") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           u4s_sqrt_price_target(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                                 strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "zero_for_one") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4s_zero_for_one(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "muldiv") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           u4s_muldiv(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10), strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "muldiv_up") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           u4s_muldiv_up(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10), strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "exact_in_less_fee") == 0 && argc >= 4) {
    printf("%" PRId64 "\n",
           u4s_exact_in_less_fee(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "reached") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4s_reached(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "exact_in_fee") == 0 && argc >= 6) {
    printf("%" PRId64 "\n",
           u4s_exact_in_fee(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                            strtoll(argv[4], NULL, 10), strtoll(argv[5], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "exact_out_fee") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4s_exact_out_fee(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "fee_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4s_fee_ok(strtoll(argv[2], NULL, 10)));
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
