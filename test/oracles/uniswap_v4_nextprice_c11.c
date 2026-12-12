/*
 * Independent C11 oracle for Uniswap v4 SqrtPriceMath
 * getNextSqrtPriceFromInput / getNextSqrtPriceFromOutput (specified
 * uint64-scale Q16 leftover).
 *
 * Two implementations of floor((a*b)/d) and ceil((a*b)/d):
 *   1. schoolbook overflow check then (a*b)/d
 *      (same control flow as the LIN clone)
 *   2. __int128 product XOR the same overflow bound
 *
 * Two implementations of remainder:
 *   1. restore remainder  (a*b) - q*d
 *   2. C11 (a*b)%d remainder identity  prod == q*d + r with 0<=r<d
 *
 * Input wrapper: InvalidPriceOrLiquidity then zeroForOne
 *   amount0 add ceil vs amount1 add floor.
 * Output wrapper: InvalidPriceOrLiquidity then zeroForOne
 *   amount1 ceil-sub vs amount0 remove ceil.
 * Consensus of (1) XOR (2) is required before any LIN comparison.
 * Not linked into the LIN compiler TCB. Yul mulmod / Q64.96 is
 * not called.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/SqrtPriceMath.sol (MIT).
 * Original C11. Assembly, uint160, uint128, uint256, int128, mulmod, Q96,
 * FullMath, UnsafeMath, unchecked, SafeCast, getAmount0Delta and
 * getAmount1Delta are sentinels, not executed. Solidity source is
 * not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((int64_t)9223372036854775807LL)
#define Q16 ((int64_t)65536)

static int use_cmod = 0;
static int use_i128 = 0;

static int64_t u4np_i64_max(void) { return I64MAX; }
static int64_t u4np_q(void) { return Q16; }

static int64_t u4np_mul_ok(int64_t a, int64_t b) {
  int64_t q;
  if (a < 0 || b < 0) return 0;
  if (a == 0 || b == 0) return 1;
  q = I64MAX / a;
  if (b > q) return 0;
  return 1;
}

static int64_t u4np_lq_ok(int64_t L) {
  if (L <= 0) return 0;
  if (!u4np_mul_ok(L, Q16)) return 0;
  return 1;
}

static int64_t u4np_lq(int64_t L) {
  if (!u4np_lq_ok(L)) return 0;
  return L * Q16;
}

static int64_t u4np_muldiv_floor_ok(int64_t a, int64_t b, int64_t d) {
  if (d <= 0) return 0;
  if (!u4np_mul_ok(a, b)) return 0;
  return 1;
}

static int64_t u4np_muldiv_floor_school(int64_t a, int64_t b, int64_t d) {
  if (!u4np_muldiv_floor_ok(a, b, d)) return 0;
  return (a * b) / d;
}

static int64_t u4np_muldiv_floor_i128(int64_t a, int64_t b, int64_t d) {
#if defined(__SIZEOF_INT128__)
  __int128 p;
  if (!u4np_muldiv_floor_ok(a, b, d)) return 0;
  p = (__int128)a * (__int128)b;
  if (p > (__int128)I64MAX) return 0;
  return (int64_t)(p / (__int128)d);
#else
  return u4np_muldiv_floor_school(a, b, d);
#endif
}

static int64_t u4np_muldiv_floor(int64_t a, int64_t b, int64_t d) {
  return use_i128 ? u4np_muldiv_floor_i128(a, b, d) : u4np_muldiv_floor_school(a, b, d);
}

static int64_t u4np_muldiv_ceil_ok(int64_t a, int64_t b, int64_t d) {
  int64_t q, r, prod;
  if (d <= 0) return 0;
  if (!u4np_mul_ok(a, b)) return 0;
  prod = a * b;
  q = prod / d;
  r = use_cmod ? (prod % d) : (prod - q * d);
  if (use_cmod && (r < 0 || prod != q * d + r)) return 0;
  if (r > 0 && q == I64MAX) return 0;
  return 1;
}

static int64_t u4np_muldiv_ceil_school(int64_t a, int64_t b, int64_t d) {
  int64_t q, r, prod;
  if (!u4np_muldiv_ceil_ok(a, b, d)) return 0;
  prod = a * b;
  q = prod / d;
  r = use_cmod ? (prod % d) : (prod - q * d);
  if (r > 0) return q + 1;
  return q;
}

static int64_t u4np_muldiv_ceil_i128(int64_t a, int64_t b, int64_t d) {
#if defined(__SIZEOF_INT128__)
  __int128 p;
  int64_t q, r;
  if (d <= 0) return 0;
  if (!u4np_mul_ok(a, b)) return 0;
  p = (__int128)a * (__int128)b;
  if (p > (__int128)I64MAX) return 0;
  q = (int64_t)(p / (__int128)d);
  r = (int64_t)(p - (__int128)q * (__int128)d);
  if (r > 0) {
    if (q == I64MAX) return 0;
    return q + 1;
  }
  return q;
#else
  return u4np_muldiv_ceil_school(a, b, d);
#endif
}

static int64_t u4np_muldiv_ceil(int64_t a, int64_t b, int64_t d) {
  return use_i128 ? u4np_muldiv_ceil_i128(a, b, d) : u4np_muldiv_ceil_school(a, b, d);
}

static int64_t u4np_muldiv_ceil_rem(int64_t a, int64_t b, int64_t d) {
  int64_t q, prod;
  if (!u4np_muldiv_ceil_ok(a, b, d)) return 0;
  prod = a * b;
  q = prod / d;
  if (use_cmod) {
    int64_t r = prod % d;
    if (r < 0 || prod != q * d + r) return 0;
    return r;
  }
  return prod - q * d;
}

static int64_t u4np_gate_ok(int64_t sqrtP, int64_t L, int64_t amount, int64_t zfo) {
  if (sqrtP <= 0 || L <= 0 || amount < 0) return 0;
  if (zfo != 0 && zfo != 1) return 0;
  if (!u4np_lq_ok(L)) return 0;
  return 1;
}

static int64_t u4np_a0_add_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num, prod, room, den;
  if (sqrtP <= 0 || amount < 0) return 0;
  if (!u4np_lq_ok(L)) return 0;
  if (amount == 0) return 1;
  num = u4np_lq(L);
  if (!u4np_mul_ok(amount, sqrtP)) return 0;
  prod = amount * sqrtP;
  room = I64MAX - num;
  if (prod > room) return 0;
  den = num + prod;
  if (!u4np_muldiv_ceil_ok(num, sqrtP, den)) return 0;
  return 1;
}

static int64_t u4np_a0_add(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num, prod, den;
  if (!u4np_a0_add_ok(sqrtP, L, amount)) return 0;
  if (amount == 0) return sqrtP;
  num = u4np_lq(L);
  prod = amount * sqrtP;
  den = num + prod;
  return u4np_muldiv_ceil(num, sqrtP, den);
}

static int64_t u4np_a0_sub_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num, prod, den;
  if (sqrtP <= 0 || amount < 0) return 0;
  if (!u4np_lq_ok(L)) return 0;
  if (amount == 0) return 1;
  num = u4np_lq(L);
  if (!u4np_mul_ok(amount, sqrtP)) return 0;
  prod = amount * sqrtP;
  if (num <= prod) return 0;
  den = num - prod;
  if (!u4np_muldiv_ceil_ok(num, sqrtP, den)) return 0;
  return 1;
}

static int64_t u4np_a0_sub(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num, prod, den;
  if (!u4np_a0_sub_ok(sqrtP, L, amount)) return 0;
  if (amount == 0) return sqrtP;
  num = u4np_lq(L);
  prod = amount * sqrtP;
  den = num - prod;
  return u4np_muldiv_ceil(num, sqrtP, den);
}

static int64_t u4np_a1_add_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t quo, room;
  if (sqrtP <= 0 || amount < 0) return 0;
  if (!u4np_lq_ok(L)) return 0;
  if (!u4np_muldiv_floor_ok(amount, Q16, L)) return 0;
  quo = u4np_muldiv_floor(amount, Q16, L);
  room = I64MAX - sqrtP;
  if (quo > room) return 0;
  return 1;
}

static int64_t u4np_a1_add(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t quo;
  if (!u4np_a1_add_ok(sqrtP, L, amount)) return 0;
  quo = u4np_muldiv_floor(amount, Q16, L);
  return sqrtP + quo;
}

static int64_t u4np_a1_sub_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t quo;
  if (sqrtP <= 0 || amount < 0) return 0;
  if (!u4np_lq_ok(L)) return 0;
  if (!u4np_muldiv_ceil_ok(amount, Q16, L)) return 0;
  quo = u4np_muldiv_ceil(amount, Q16, L);
  if (sqrtP <= quo) return 0;
  return 1;
}

static int64_t u4np_a1_sub(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t quo;
  if (!u4np_a1_sub_ok(sqrtP, L, amount)) return 0;
  quo = u4np_muldiv_ceil(amount, Q16, L);
  return sqrtP - quo;
}

static int64_t u4np_from_input_ok(int64_t sqrtP, int64_t L, int64_t amount, int64_t zfo) {
  if (!u4np_gate_ok(sqrtP, L, amount, zfo)) return 0;
  if (zfo == 1) return u4np_a0_add_ok(sqrtP, L, amount);
  return u4np_a1_add_ok(sqrtP, L, amount);
}

static int64_t u4np_from_input(int64_t sqrtP, int64_t L, int64_t amount, int64_t zfo) {
  if (!u4np_from_input_ok(sqrtP, L, amount, zfo)) return 0;
  if (zfo == 1) return u4np_a0_add(sqrtP, L, amount);
  return u4np_a1_add(sqrtP, L, amount);
}

static int64_t u4np_from_output_ok(int64_t sqrtP, int64_t L, int64_t amount, int64_t zfo) {
  if (!u4np_gate_ok(sqrtP, L, amount, zfo)) return 0;
  if (zfo == 1) return u4np_a1_sub_ok(sqrtP, L, amount);
  return u4np_a0_sub_ok(sqrtP, L, amount);
}

static int64_t u4np_from_output(int64_t sqrtP, int64_t L, int64_t amount, int64_t zfo) {
  if (!u4np_from_output_ok(sqrtP, L, amount, zfo)) return 0;
  if (zfo == 1) return u4np_a1_sub(sqrtP, L, amount);
  return u4np_a0_sub(sqrtP, L, amount);
}

static int selftest(void) {
  use_cmod = 0;
  use_i128 = 0;
  if (u4np_from_input(131072, 1000, 500, 1) != 65536) return 1;
  if (u4np_from_input(65536, 1000, 1000, 0) != 131072) return 1;
  if (u4np_from_output(131072, 1000, 1000, 1) != 65536) return 1;
  if (u4np_from_output(65536, 1000, 500, 0) != 131072) return 1;
  if (u4np_from_input(65536, 1000, 0, 1) != 65536) return 1;
  if (u4np_from_input(131072, 1000, 1, 1) != 130811) return 1;
  if (u4np_from_output(65536, 1000, 1, 0) != 65602) return 1;
  if (u4np_from_input(65536, 1000, 1, 0) != 65601) return 1;
  if (u4np_from_output(65536, 1000, 1, 1) != 65470) return 1;
  if (u4np_from_input_ok(0, 1000, 500, 1) != 0) return 1;
  if (u4np_from_input_ok(65536, 0, 500, 1) != 0) return 1;
  if (u4np_from_output_ok(65536, 1000, 1000, 0) != 0) return 1;
  if (u4np_from_output(65536, 1000, 1000, 0) != 0) return 1;
  if (u4np_from_output_ok(65536, 1000, 1000, 1) != 0) return 1;
  if (u4np_from_output(65536, 1000, 1000, 1) != 0) return 1;
  if (u4np_from_input_ok(65536, 1000, 1, 2) != 0) return 1;
  if (u4np_mul_ok(4294967296LL, 4294967296LL) != 0) return 1;
  if (u4np_muldiv_ceil_rem(1, 65536, 1000) != 536) return 1;
  if (u4np_a0_add(131072, 1000, 500) != 65536) return 1;
  if (u4np_a1_add(65536, 1000, 1000) != 131072) return 1;
  use_cmod = 1;
  if (u4np_muldiv_ceil_rem(1, 65536, 1000) != 536) return 1;
  if (u4np_from_input(131072, 1000, 1, 1) != 130811) return 1;
  if (u4np_from_output(65536, 1000, 1, 1) != 65470) return 1;
  use_i128 = 1;
  use_cmod = 0;
  if (u4np_from_input(131072, 1000, 500, 1) != 65536) return 1;
  if (u4np_from_input(65536, 1000, 1000, 0) != 131072) return 1;
  if (u4np_from_output(131072, 1000, 1000, 1) != 65536) return 1;
  if (u4np_from_output(65536, 1000, 500, 0) != 131072) return 1;
  if (u4np_from_input(65536, 1000, 1, 0) != 65601) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_nextprice_c11 selftest\n", stderr);
  fputs("  i64_max | q | mul_ok A B | lq_ok L\n", stderr);
  fputs("  muldiv_floor A B D [--i128] | muldiv_ceil A B D [--cmod|--i128]\n", stderr);
  fputs("  muldiv_ceil_rem A B D [--cmod]\n", stderr);
  fputs("  gate_ok SQRTP L AMOUNT ZFO\n", stderr);
  fputs("  a0_add[_ok] SQRTP L AMOUNT [--i128|--cmod]\n", stderr);
  fputs("  a0_sub[_ok] SQRTP L AMOUNT [--i128|--cmod]\n", stderr);
  fputs("  a1_add[_ok] SQRTP L AMOUNT [--i128]\n", stderr);
  fputs("  a1_sub[_ok] SQRTP L AMOUNT [--i128|--cmod]\n", stderr);
  fputs("  from_input[_ok] SQRTP L AMOUNT ZFO [--i128|--cmod]\n", stderr);
  fputs("  from_output[_ok] SQRTP L AMOUNT ZFO [--i128|--cmod]\n", stderr);
}

static int has_flag(int argc, char **argv, const char *flag) {
  int i;
  for (i = 2; i < argc; i++)
    if (strcmp(argv[i], flag) == 0) return 1;
  return 0;
}

static int64_t arg(char **argv, int i) { return strtoll(argv[i], NULL, 10); }

int main(int argc, char **argv) {
  const char *cmd;
  if (argc < 2) {
    usage();
    return 2;
  }
  use_cmod = has_flag(argc, argv, "--cmod");
  use_i128 = has_flag(argc, argv, "--i128");
  cmd = argv[1];
  if (strcmp(cmd, "selftest") == 0) return selftest();
  if (strcmp(cmd, "i64_max") == 0) {
    printf("%" PRId64 "\n", u4np_i64_max());
    return 0;
  }
  if (strcmp(cmd, "q") == 0) {
    printf("%" PRId64 "\n", u4np_q());
    return 0;
  }
  if (strcmp(cmd, "mul_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4np_mul_ok(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "lq_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4np_lq_ok(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "muldiv_floor") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_muldiv_floor(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "muldiv_ceil") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_muldiv_ceil(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "muldiv_ceil_rem") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_muldiv_ceil_rem(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "gate_ok") == 0 && argc >= 6) {
    printf("%" PRId64 "\n", u4np_gate_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4), arg(argv, 5)));
    return 0;
  }
  if (strcmp(cmd, "a0_add_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_a0_add_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "a0_add") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_a0_add(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "a0_sub_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_a0_sub_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "a0_sub") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_a0_sub(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "a1_add_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_a1_add_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "a1_add") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_a1_add(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "a1_sub_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_a1_sub_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "a1_sub") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4np_a1_sub(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "from_input_ok") == 0 && argc >= 6) {
    printf("%" PRId64 "\n", u4np_from_input_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4), arg(argv, 5)));
    return 0;
  }
  if (strcmp(cmd, "from_input") == 0 && argc >= 6) {
    printf("%" PRId64 "\n", u4np_from_input(arg(argv, 2), arg(argv, 3), arg(argv, 4), arg(argv, 5)));
    return 0;
  }
  if (strcmp(cmd, "from_output_ok") == 0 && argc >= 6) {
    printf("%" PRId64 "\n", u4np_from_output_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4), arg(argv, 5)));
    return 0;
  }
  if (strcmp(cmd, "from_output") == 0 && argc >= 6) {
    printf("%" PRId64 "\n", u4np_from_output(arg(argv, 2), arg(argv, 3), arg(argv, 4), arg(argv, 5)));
    return 0;
  }
  usage();
  return 2;
}
