/*
 * Independent C11 oracle for Uniswap v4 SwapMath.computeSwapStep
 * (specified uint64-scale Q16 leftover).
 *
 * Two implementations of floor((a*b)/d) and ceil((a*b)/d):
 *   1. schoolbook overflow check then (a*b)/d (same control flow as LIN)
 *   2. __int128 product XOR the same overflow bound
 * Remainder: restore (a*b)-q*d XOR C11 (a*b)%d.
 * Consensus of (1) XOR (2) is required before any LIN comparison.
 * Not linked into the LIN compiler TCB. Yul mulmod / Q64.96 is not called.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/SwapMath.sol (MIT).
 * Original C11. Assembly, uint160, uint128, uint256, int256, mulmod, Q96,
 * FullMath, SqrtPriceMath and unchecked are sentinels, not executed.
 * Solidity source is not vendored.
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

static int64_t u4ss_uses_uint160(void) {
  return 0;
}

static int64_t u4ss_uses_uint128(void) {
  return 0;
}

static int64_t u4ss_uses_uint256(void) {
  return 0;
}

static int64_t u4ss_uses_int256(void) {
  return 0;
}

static int64_t u4ss_uses_int128(void) {
  return 0;
}

static int64_t u4ss_uses_assembly(void) {
  return 0;
}

static int64_t u4ss_uses_mulmod(void) {
  return 0;
}

static int64_t u4ss_uses_q96(void) {
  return 0;
}

static int64_t u4ss_uses_fullmath(void) {
  return 0;
}

static int64_t u4ss_uses_unchecked(void) {
  return 0;
}

static int64_t u4ss_i64_max(void) {
  return 9223372036854775807;
}

static int64_t u4ss_q(void) {
  return 65536;
}

static int64_t u4ss_max_fee(void) {
  return 1000000;
}

static int64_t u4ss_mul_ok(int64_t a, int64_t b) {
  int64_t q = 0;
  if (a < 0) { return 0; };
  if (b < 0) { return 0; };
  if (a == 0) { return 1; };
  if (b == 0) { return 1; };
  q = 9223372036854775807 / a;
  if (b > q) { return 0; };
  return 1;
}

static int64_t u4ss_lo(int64_t a, int64_t b) {
  if (a < b) { return a; };
  return b;
}

static int64_t u4ss_hi(int64_t a, int64_t b) {
  if (a > b) { return a; };
  return b;
}

static int64_t u4ss_abs_diff(int64_t a, int64_t b) {
  if (a > b) { return a - b; };
  return b - a;
}

static int64_t u4ss_lq_ok(int64_t L) {
  if (L <= 0) { return 0; };
  if (u4ss_mul_ok(L, 65536) == 0) { return 0; };
  return 1;
}

static int64_t u4ss_lq(int64_t L) {
  if (u4ss_lq_ok(L) == 0) { return 0; };
  return L * 65536;
}

static int64_t u4ss_muldiv_floor_ok(int64_t a, int64_t b, int64_t d) {
  if (d <= 0) { return 0; };
  if (u4ss_mul_ok(a, b) == 0) { return 0; };
  return 1;
}

static int64_t u4ss_muldiv_floor_school(int64_t a, int64_t b, int64_t d) {
  if (u4ss_muldiv_floor_ok(a, b, d) == 0) { return 0; };
  return (a * b) / d;
}

static int64_t u4ss_muldiv_floor_i128(int64_t a, int64_t b, int64_t d) {
#if defined(__SIZEOF_INT128__)
  __int128 p;
  if (u4ss_muldiv_floor_ok(a, b, d) == 0) { return 0; };
  p = (__int128)a * (__int128)b;
  if (p > (__int128)I64MAX) return 0;
  return (int64_t)(p / (__int128)d);
#else
  return u4ss_muldiv_floor_school(a, b, d);
#endif
}

static int64_t u4ss_muldiv_floor(int64_t a, int64_t b, int64_t d) {
  return use_i128 ? u4ss_muldiv_floor_i128(a, b, d) : u4ss_muldiv_floor_school(a, b, d);
}


static int64_t u4ss_muldiv_ceil_ok(int64_t a, int64_t b, int64_t d) {
  int64_t q = 0;
  int64_t r = 0;
  int64_t prod;
  if (d <= 0) { return 0; };
  if (u4ss_mul_ok(a, b) == 0) { return 0; };
  prod = a * b;
  q = prod / d;
  r = use_cmod ? (prod % d) : (prod - q * d);
  if (use_cmod && (r < 0 || prod != q * d + r)) return 0;
  if (r > 0) {
    if (q == I64MAX) { return 0; };
  };
  return 1;
}


static int64_t u4ss_muldiv_ceil_school(int64_t a, int64_t b, int64_t d) {
  int64_t q = 0;
  int64_t r = 0;
  int64_t prod;
  if (u4ss_muldiv_ceil_ok(a, b, d) == 0) { return 0; };
  prod = a * b;
  q = prod / d;
  r = use_cmod ? (prod % d) : (prod - q * d);
  if (r > 0) { return q + 1; };
  return q;
}

static int64_t u4ss_muldiv_ceil_i128(int64_t a, int64_t b, int64_t d) {
#if defined(__SIZEOF_INT128__)
  __int128 p;
  int64_t q, r;
  if (d <= 0) return 0;
  if (u4ss_mul_ok(a, b) == 0) return 0;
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
  return u4ss_muldiv_ceil_school(a, b, d);
#endif
}

static int64_t u4ss_muldiv_ceil(int64_t a, int64_t b, int64_t d) {
  return use_i128 ? u4ss_muldiv_ceil_i128(a, b, d) : u4ss_muldiv_ceil_school(a, b, d);
}


static int64_t u4ss_muldiv_ceil_rem(int64_t a, int64_t b, int64_t d) {
  int64_t q = 0;
  int64_t prod;
  if (u4ss_muldiv_ceil_ok(a, b, d) == 0) { return 0; };
  prod = a * b;
  q = prod / d;
  if (use_cmod) {
    int64_t r = prod % d;
    if (r < 0 || prod != q * d + r) return 0;
    return r;
  }
  return prod - q * d;
}


static int64_t u4ss_amount0_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo = 0;
  int64_t hi = 0;
  int64_t num = 0;
  int64_t d = 0;
  if (sa <= 0) { return 0; };
  if (sb <= 0) { return 0; };
  if (u4ss_lq_ok(L) == 0) { return 0; };
  lo = u4ss_lo(sa, sb);
  hi = u4ss_hi(sa, sb);
  num = u4ss_lq(L);
  d = hi - lo;
  if (u4ss_mul_ok(num, d) == 0) { return 0; };
  return 1;
}

static int64_t u4ss_amount0(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo = 0;
  int64_t hi = 0;
  int64_t num = 0;
  int64_t d = 0;
  int64_t st = 0;
  if (u4ss_amount0_ok(sa, sb, L) == 0) { return 0; };
  lo = u4ss_lo(sa, sb);
  hi = u4ss_hi(sa, sb);
  num = u4ss_lq(L);
  d = hi - lo;
  st = (num * d) / hi;
  return st / lo;
}

static int64_t u4ss_amount0_up_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo = 0;
  int64_t hi = 0;
  int64_t num = 0;
  int64_t d = 0;
  int64_t st = 0;
  int64_t r1 = 0;
  int64_t q = 0;
  int64_t r2 = 0;
  if (u4ss_amount0_ok(sa, sb, L) == 0) { return 0; };
  lo = u4ss_lo(sa, sb);
  hi = u4ss_hi(sa, sb);
  num = u4ss_lq(L);
  d = hi - lo;
  st = (num * d) / hi;
  r1 = (num * d) - st * hi;
  if (r1 > 0) {
    if (st == 9223372036854775807) { return 0; };
    st = st + 1;
  };
  q = st / lo;
  r2 = st - q * lo;
  if (r2 > 0) {
    if (q == 9223372036854775807) { return 0; };
  };
  return 1;
}

static int64_t u4ss_amount0_up(int64_t sa, int64_t sb, int64_t L) {
  int64_t lo = 0;
  int64_t hi = 0;
  int64_t num = 0;
  int64_t d = 0;
  int64_t st = 0;
  int64_t r1 = 0;
  int64_t q = 0;
  int64_t r2 = 0;
  if (u4ss_amount0_up_ok(sa, sb, L) == 0) { return 0; };
  lo = u4ss_lo(sa, sb);
  hi = u4ss_hi(sa, sb);
  num = u4ss_lq(L);
  d = hi - lo;
  st = (num * d) / hi;
  r1 = (num * d) - st * hi;
  if (r1 > 0) { st = st + 1; };
  q = st / lo;
  r2 = st - q * lo;
  if (r2 > 0) { return q + 1; };
  return q;
}

static int64_t u4ss_amount1_ok(int64_t sa, int64_t sb, int64_t L) {
  if (sa <= 0) { return 0; };
  if (sb <= 0) { return 0; };
  if (L <= 0) { return 0; };
  if (u4ss_mul_ok(L, u4ss_abs_diff(sa, sb)) == 0) { return 0; };
  return 1;
}

static int64_t u4ss_amount1(int64_t sa, int64_t sb, int64_t L) {
  if (u4ss_amount1_ok(sa, sb, L) == 0) { return 0; };
  return (L * u4ss_abs_diff(sa, sb)) / 65536;
}

static int64_t u4ss_amount1_up_ok(int64_t sa, int64_t sb, int64_t L) {
  int64_t q = 0;
  int64_t r = 0;
  if (u4ss_amount1_ok(sa, sb, L) == 0) { return 0; };
  q = (L * u4ss_abs_diff(sa, sb)) / 65536;
  r = (L * u4ss_abs_diff(sa, sb)) - q * 65536;
  if (r > 0) {
    if (q == 9223372036854775807) { return 0; };
  };
  return 1;
}

static int64_t u4ss_amount1_up(int64_t sa, int64_t sb, int64_t L) {
  int64_t q = 0;
  int64_t r = 0;
  if (u4ss_amount1_up_ok(sa, sb, L) == 0) { return 0; };
  q = (L * u4ss_abs_diff(sa, sb)) / 65536;
  r = (L * u4ss_abs_diff(sa, sb)) - q * 65536;
  if (r > 0) { return q + 1; };
  return q;
}

static int64_t u4ss_a0_add_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num = 0;
  int64_t prod = 0;
  int64_t room = 0;
  int64_t den = 0;
  if (sqrtP <= 0) { return 0; };
  if (amount < 0) { return 0; };
  if (u4ss_lq_ok(L) == 0) { return 0; };
  if (amount == 0) { return 1; };
  num = u4ss_lq(L);
  if (u4ss_mul_ok(amount, sqrtP) == 0) { return 0; };
  prod = amount * sqrtP;
  room = 9223372036854775807 - num;
  if (prod > room) { return 0; };
  den = num + prod;
  if (u4ss_muldiv_ceil_ok(num, sqrtP, den) == 0) { return 0; };
  return 1;
}

static int64_t u4ss_a0_add(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num = 0;
  int64_t prod = 0;
  int64_t den = 0;
  if (u4ss_a0_add_ok(sqrtP, L, amount) == 0) { return 0; };
  if (amount == 0) { return sqrtP; };
  num = u4ss_lq(L);
  prod = amount * sqrtP;
  den = num + prod;
  return u4ss_muldiv_ceil(num, sqrtP, den);
}

static int64_t u4ss_a0_sub_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num = 0;
  int64_t prod = 0;
  int64_t den = 0;
  if (sqrtP <= 0) { return 0; };
  if (amount < 0) { return 0; };
  if (u4ss_lq_ok(L) == 0) { return 0; };
  if (amount == 0) { return 1; };
  num = u4ss_lq(L);
  if (u4ss_mul_ok(amount, sqrtP) == 0) { return 0; };
  prod = amount * sqrtP;
  if (num <= prod) { return 0; };
  den = num - prod;
  if (u4ss_muldiv_ceil_ok(num, sqrtP, den) == 0) { return 0; };
  return 1;
}

static int64_t u4ss_a0_sub(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t num = 0;
  int64_t prod = 0;
  int64_t den = 0;
  if (u4ss_a0_sub_ok(sqrtP, L, amount) == 0) { return 0; };
  if (amount == 0) { return sqrtP; };
  num = u4ss_lq(L);
  prod = amount * sqrtP;
  den = num - prod;
  return u4ss_muldiv_ceil(num, sqrtP, den);
}

static int64_t u4ss_a1_add_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t quo = 0;
  int64_t room = 0;
  if (sqrtP <= 0) { return 0; };
  if (amount < 0) { return 0; };
  if (u4ss_lq_ok(L) == 0) { return 0; };
  if (u4ss_muldiv_floor_ok(amount, 65536, L) == 0) { return 0; };
  quo = u4ss_muldiv_floor(amount, 65536, L);
  room = 9223372036854775807 - sqrtP;
  if (quo > room) { return 0; };
  return 1;
}

static int64_t u4ss_a1_add(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t quo = 0;
  if (u4ss_a1_add_ok(sqrtP, L, amount) == 0) { return 0; };
  quo = u4ss_muldiv_floor(amount, 65536, L);
  return sqrtP + quo;
}

static int64_t u4ss_a1_sub_ok(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t quo = 0;
  if (sqrtP <= 0) { return 0; };
  if (amount < 0) { return 0; };
  if (u4ss_lq_ok(L) == 0) { return 0; };
  if (u4ss_muldiv_ceil_ok(amount, 65536, L) == 0) { return 0; };
  quo = u4ss_muldiv_ceil(amount, 65536, L);
  if (sqrtP <= quo) { return 0; };
  return 1;
}

static int64_t u4ss_a1_sub(int64_t sqrtP, int64_t L, int64_t amount) {
  int64_t quo = 0;
  if (u4ss_a1_sub_ok(sqrtP, L, amount) == 0) { return 0; };
  quo = u4ss_muldiv_ceil(amount, 65536, L);
  return sqrtP - quo;
}

static int64_t u4ss_from_input_ok(int64_t sqrtP, int64_t L, int64_t amount, int64_t zfo) {
  if (sqrtP <= 0) { return 0; };
  if (L <= 0) { return 0; };
  if (amount < 0) { return 0; };
  if (zfo != 0) {
    if (zfo != 1) { return 0; };
  };
  if (zfo == 1) { return u4ss_a0_add_ok(sqrtP, L, amount); };
  return u4ss_a1_add_ok(sqrtP, L, amount);
}

static int64_t u4ss_from_input(int64_t sqrtP, int64_t L, int64_t amount, int64_t zfo) {
  if (u4ss_from_input_ok(sqrtP, L, amount, zfo) == 0) { return 0; };
  if (zfo == 1) { return u4ss_a0_add(sqrtP, L, amount); };
  return u4ss_a1_add(sqrtP, L, amount);
}

static int64_t u4ss_from_output_ok(int64_t sqrtP, int64_t L, int64_t amount, int64_t zfo) {
  if (sqrtP <= 0) { return 0; };
  if (L <= 0) { return 0; };
  if (amount < 0) { return 0; };
  if (zfo != 0) {
    if (zfo != 1) { return 0; };
  };
  if (zfo == 1) { return u4ss_a1_sub_ok(sqrtP, L, amount); };
  return u4ss_a0_sub_ok(sqrtP, L, amount);
}

static int64_t u4ss_from_output(int64_t sqrtP, int64_t L, int64_t amount, int64_t zfo) {
  if (u4ss_from_output_ok(sqrtP, L, amount, zfo) == 0) { return 0; };
  if (zfo == 1) { return u4ss_a1_sub(sqrtP, L, amount); };
  return u4ss_a0_sub(sqrtP, L, amount);
}

static int64_t u4ss_zfo(int64_t sa, int64_t sb) {
  if (sa < sb) { return 0; };
  return 1;
}

static int64_t u4ss_mag_ok(int64_t remaining) {
  if (remaining < 0) {
    if (remaining + 9223372036854775807 < 0) { return 0; };
  };
  return 1;
}

static int64_t u4ss_mag(int64_t remaining) {
  if (u4ss_mag_ok(remaining) == 0) { return 0; };
  if (remaining < 0) { return 0 - remaining; };
  return remaining;
}

static int64_t u4ss_gate_ok(int64_t sa, int64_t sb, int64_t L, int64_t remaining, int64_t fee) {
  if (sa <= 0) { return 0; };
  if (sb <= 0) { return 0; };
  if (L <= 0) { return 0; };
  if (fee < 0) { return 0; };
  if (fee > 1000000) { return 0; };
  if (u4ss_lq_ok(L) == 0) { return 0; };
  if (u4ss_mag_ok(remaining) == 0) { return 0; };
  return 1;
}

static int64_t u4ss_field(int64_t sa, int64_t sb, int64_t L, int64_t remaining, int64_t fee, int64_t which) {
  int64_t zfo = 0;
  int64_t mag = 0;
  int64_t less = 0;
  int64_t ain = 0;
  int64_t aout = 0;
  int64_t nxt = 0;
  int64_t fam = 0;
  int64_t den = 0;
  if (which < 0) { return 0; };
  if (which > 4) { return 0; };
  if (u4ss_gate_ok(sa, sb, L, remaining, fee) == 0) { return 0; };
  zfo = u4ss_zfo(sa, sb);
  mag = u4ss_mag(remaining);
  if (remaining < 0) {
    den = 1000000 - fee;
    if (u4ss_muldiv_floor_ok(mag, den, 1000000) == 0) { return 0; };
    less = u4ss_muldiv_floor(mag, den, 1000000);
    if (zfo == 1) {
      if (u4ss_amount0_up_ok(sb, sa, L) == 0) { return 0; };
      ain = u4ss_amount0_up(sb, sa, L);
    };
    if (zfo == 0) {
      if (u4ss_amount1_up_ok(sa, sb, L) == 0) { return 0; };
      ain = u4ss_amount1_up(sa, sb, L);
    };
    if (less >= ain) {
      nxt = sb;
      if (fee == 1000000) { fam = ain; };
      if (fee != 1000000) {
        if (u4ss_muldiv_ceil_ok(ain, fee, den) == 0) { return 0; };
        fam = u4ss_muldiv_ceil(ain, fee, den);
      };
    };
    if (less < ain) {
      ain = less;
      if (u4ss_from_input_ok(sa, L, less, zfo) == 0) { return 0; };
      nxt = u4ss_from_input(sa, L, less, zfo);
      fam = mag - ain;
    };
    if (zfo == 1) {
      if (u4ss_amount1_ok(nxt, sa, L) == 0) { return 0; };
      aout = u4ss_amount1(nxt, sa, L);
    };
    if (zfo == 0) {
      if (u4ss_amount0_ok(sa, nxt, L) == 0) { return 0; };
      aout = u4ss_amount0(sa, nxt, L);
    };
    if (which == 0) { return 1; };
    if (which == 1) { return nxt; };
    if (which == 2) { return ain; };
    if (which == 3) { return aout; };
    return fam;
  };
  if (fee == 1000000) { return 0; };
  if (zfo == 1) {
    if (u4ss_amount1_ok(sb, sa, L) == 0) { return 0; };
    aout = u4ss_amount1(sb, sa, L);
  };
  if (zfo == 0) {
    if (u4ss_amount0_ok(sa, sb, L) == 0) { return 0; };
    aout = u4ss_amount0(sa, sb, L);
  };
  if (mag >= aout) { nxt = sb; };
  if (mag < aout) {
    aout = mag;
    if (u4ss_from_output_ok(sa, L, aout, zfo) == 0) { return 0; };
    nxt = u4ss_from_output(sa, L, aout, zfo);
  };
  if (zfo == 1) {
    if (u4ss_amount0_up_ok(nxt, sa, L) == 0) { return 0; };
    ain = u4ss_amount0_up(nxt, sa, L);
  };
  if (zfo == 0) {
    if (u4ss_amount1_up_ok(sa, nxt, L) == 0) { return 0; };
    ain = u4ss_amount1_up(sa, nxt, L);
  };
  den = 1000000 - fee;
  if (u4ss_muldiv_ceil_ok(ain, fee, den) == 0) { return 0; };
  fam = u4ss_muldiv_ceil(ain, fee, den);
  if (which == 0) { return 1; };
  if (which == 1) { return nxt; };
  if (which == 2) { return ain; };
  if (which == 3) { return aout; };
  return fam;
}

static int64_t u4ss_ok(int64_t sa, int64_t sb, int64_t L, int64_t remaining, int64_t fee) {
  return u4ss_field(sa, sb, L, remaining, fee, 0);
}

static int64_t u4ss_next(int64_t sa, int64_t sb, int64_t L, int64_t remaining, int64_t fee) {
  return u4ss_field(sa, sb, L, remaining, fee, 1);
}

static int64_t u4ss_in(int64_t sa, int64_t sb, int64_t L, int64_t remaining, int64_t fee) {
  return u4ss_field(sa, sb, L, remaining, fee, 2);
}

static int64_t u4ss_out(int64_t sa, int64_t sb, int64_t L, int64_t remaining, int64_t fee) {
  return u4ss_field(sa, sb, L, remaining, fee, 3);
}

static int64_t u4ss_fee_amt(int64_t sa, int64_t sb, int64_t L, int64_t remaining, int64_t fee) {
  return u4ss_field(sa, sb, L, remaining, fee, 4);
}

static int64_t u4ss_test_suite(void) {
  if (u4ss_uses_uint160() != 0) { return -1; };
  if (u4ss_uses_uint128() != 0) { return -2; };
  if (u4ss_uses_uint256() != 0) { return -3; };
  if (u4ss_uses_int256() != 0) { return -4; };
  if (u4ss_uses_int128() != 0) { return -5; };
  if (u4ss_uses_assembly() != 0) { return -6; };
  if (u4ss_uses_mulmod() != 0) { return -7; };
  if (u4ss_uses_q96() != 0) { return -8; };
  if (u4ss_uses_fullmath() != 0) { return -9; };
  if (u4ss_uses_unchecked() != 0) { return -10; };
  if (u4ss_i64_max() != 9223372036854775807) { return -11; };
  if (u4ss_q() != 65536) { return -12; };
  if (u4ss_max_fee() != 1000000) { return -13; };
  if (u4ss_ok(131072, 65536, 1000, 0 - 500, 0) != 1) { return -14; };
  if (u4ss_next(131072, 65536, 1000, 0 - 500, 0) != 65536) { return -15; };
  if (u4ss_in(131072, 65536, 1000, 0 - 500, 0) != 500) { return -16; };
  if (u4ss_out(131072, 65536, 1000, 0 - 500, 0) != 1000) { return -17; };
  if (u4ss_fee_amt(131072, 65536, 1000, 0 - 500, 0) != 0) { return -18; };
  if (u4ss_next(65536, 131072, 1000, 0 - 1000, 0) != 131072) { return -19; };
  if (u4ss_in(65536, 131072, 1000, 0 - 1000, 0) != 1000) { return -20; };
  if (u4ss_out(65536, 131072, 1000, 0 - 1000, 0) != 500) { return -21; };
  if (u4ss_next(131072, 65536, 1000, 1000, 0) != 65536) { return -22; };
  if (u4ss_out(131072, 65536, 1000, 1000, 0) != 1000) { return -23; };
  if (u4ss_in(131072, 65536, 1000, 1000, 0) != 500) { return -24; };
  if (u4ss_next(65536, 131072, 1000, 500, 0) != 131072) { return -25; };
  if (u4ss_out(65536, 131072, 1000, 500, 0) != 500) { return -26; };
  if (u4ss_in(65536, 131072, 1000, 500, 0) != 1000) { return -27; };
  if (u4ss_next(65536, 131072, 1000, 0 - 1000, 3000) != 130875) { return -28; };
  if (u4ss_in(65536, 131072, 1000, 0 - 1000, 3000) != 997) { return -29; };
  if (u4ss_out(65536, 131072, 1000, 0 - 1000, 3000) != 499) { return -30; };
  if (u4ss_fee_amt(65536, 131072, 1000, 0 - 1000, 3000) != 3) { return -31; };
  if (u4ss_next(65536, 131072, 1000, 0 - 1, 0) != 65601) { return -32; };
  if (u4ss_out(65536, 131072, 1000, 0 - 1, 0) != 0) { return -33; };
  if (u4ss_next(65536, 131072, 1000, 1, 0) != 65602) { return -34; };
  if (u4ss_in(65536, 131072, 1000, 1, 0) != 2) { return -35; };
  if (u4ss_out(65536, 131072, 1000, 1, 0) != 1) { return -36; };
  if (u4ss_next(65536, 131072, 1000, 0, 0) != 65536) { return -37; };
  if (u4ss_in(65536, 131072, 1000, 0, 0) != 0) { return -38; };
  if (u4ss_next(131072, 65536, 1000, 0 - 100, 0) != 109227) { return -39; };
  if (u4ss_in(131072, 65536, 1000, 0 - 100, 0) != 100) { return -40; };
  if (u4ss_out(131072, 65536, 1000, 0 - 100, 0) != 333) { return -41; };
  if (u4ss_ok(65536, 131072, 1000, 500, 1000000) != 0) { return -42; };
  if (u4ss_next(65536, 131072, 1000, 500, 1000000) != 0) { return -43; };
  if (u4ss_ok(0, 65536, 1000, 0 - 500, 0) != 0) { return -44; };
  if (u4ss_ok(65536, 131072, 0, 0 - 500, 0) != 0) { return -45; };
  if (u4ss_ok(65536, 0, 1000, 0 - 500, 0) != 0) { return -46; };
  if (u4ss_amount0(65536, 131072, 1000) != 500) { return -47; };
  if (u4ss_amount1(65536, 131072, 1000) != 1000) { return -48; };
  if (u4ss_mul_ok(4294967296, 4294967296) != 0) { return -49; };
  if (u4ss_muldiv_ceil_rem(1, 65536, 1000) != 536) { return -50; };
  return 1;
}

static int selftest(void) {
  use_cmod = 0;
  use_i128 = 0;
  if (u4ss_test_suite() != 1) return 1;
  use_cmod = 1;
  if (u4ss_muldiv_ceil_rem(1, 65536, 1000) != 536) return 1;
  if (u4ss_next(131072, 65536, 1000, -500, 0) != 65536) return 1;
  if (u4ss_fee_amt(65536, 131072, 1000, -1000, 3000) != 3) return 1;
  use_i128 = 1;
  use_cmod = 0;
  if (u4ss_next(131072, 65536, 1000, -500, 0) != 65536) return 1;
  if (u4ss_next(65536, 131072, 1000, -1000, 0) != 131072) return 1;
  if (u4ss_next(65536, 131072, 1000, -1000, 3000) != 130875) return 1;
  if (u4ss_out(65536, 131072, 1000, -1000, 3000) != 499) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_swapstep_c11 selftest\n", stderr);
  fputs("  i64_max | q | max_fee | mul_ok A B | lq_ok L\n", stderr);
  fputs("  muldiv_floor A B D [--i128] | muldiv_ceil A B D [--cmod|--i128]\n", stderr);
  fputs("  muldiv_ceil_rem A B D [--cmod]\n", stderr);
  fputs("  amount0[_up|_ok] SA SB L | amount1[_up|_ok] SA SB L\n", stderr);
  fputs("  from_input[_ok] SQRTP L AMOUNT ZFO | from_output[_ok] SQRTP L AMOUNT ZFO\n", stderr);
  fputs("  zfo SA SB | mag[_ok] REM | gate_ok SA SB L REM FEE\n", stderr);
  fputs("  field SA SB L REM FEE WHICH | ok|next|in|out|fee_amt SA SB L REM FEE\n", stderr);
  fputs("  test_suite\n", stderr);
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
  if (strcmp(cmd, "i64_max") == 0) { printf("%" PRId64 "\n", u4ss_i64_max()); return 0; }
  if (strcmp(cmd, "q") == 0) { printf("%" PRId64 "\n", u4ss_q()); return 0; }
  if (strcmp(cmd, "max_fee") == 0) { printf("%" PRId64 "\n", u4ss_max_fee()); return 0; }
  if (strcmp(cmd, "mul_ok") == 0 && argc >= 4) { printf("%" PRId64 "\n", u4ss_mul_ok(arg(argv,2), arg(argv,3))); return 0; }
  if (strcmp(cmd, "lq_ok") == 0 && argc >= 3) { printf("%" PRId64 "\n", u4ss_lq_ok(arg(argv,2))); return 0; }
  if (strcmp(cmd, "muldiv_floor") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_muldiv_floor(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "muldiv_ceil") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_muldiv_ceil(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "muldiv_ceil_rem") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_muldiv_ceil_rem(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "amount0_ok") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_amount0_ok(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "amount0") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_amount0(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "amount0_up_ok") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_amount0_up_ok(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "amount0_up") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_amount0_up(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "amount1_ok") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_amount1_ok(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "amount1") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_amount1(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "amount1_up_ok") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_amount1_up_ok(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "amount1_up") == 0 && argc >= 5) { printf("%" PRId64 "\n", u4ss_amount1_up(arg(argv,2), arg(argv,3), arg(argv,4))); return 0; }
  if (strcmp(cmd, "from_input_ok") == 0 && argc >= 6) { printf("%" PRId64 "\n", u4ss_from_input_ok(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5))); return 0; }
  if (strcmp(cmd, "from_input") == 0 && argc >= 6) { printf("%" PRId64 "\n", u4ss_from_input(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5))); return 0; }
  if (strcmp(cmd, "from_output_ok") == 0 && argc >= 6) { printf("%" PRId64 "\n", u4ss_from_output_ok(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5))); return 0; }
  if (strcmp(cmd, "from_output") == 0 && argc >= 6) { printf("%" PRId64 "\n", u4ss_from_output(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5))); return 0; }
  if (strcmp(cmd, "zfo") == 0 && argc >= 4) { printf("%" PRId64 "\n", u4ss_zfo(arg(argv,2), arg(argv,3))); return 0; }
  if (strcmp(cmd, "mag_ok") == 0 && argc >= 3) { printf("%" PRId64 "\n", u4ss_mag_ok(arg(argv,2))); return 0; }
  if (strcmp(cmd, "mag") == 0 && argc >= 3) { printf("%" PRId64 "\n", u4ss_mag(arg(argv,2))); return 0; }
  if (strcmp(cmd, "gate_ok") == 0 && argc >= 7) { printf("%" PRId64 "\n", u4ss_gate_ok(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5), arg(argv,6))); return 0; }
  if (strcmp(cmd, "field") == 0 && argc >= 8) { printf("%" PRId64 "\n", u4ss_field(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5), arg(argv,6), arg(argv,7))); return 0; }
  if (strcmp(cmd, "ok") == 0 && argc >= 7) { printf("%" PRId64 "\n", u4ss_ok(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5), arg(argv,6))); return 0; }
  if (strcmp(cmd, "next") == 0 && argc >= 7) { printf("%" PRId64 "\n", u4ss_next(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5), arg(argv,6))); return 0; }
  if (strcmp(cmd, "in") == 0 && argc >= 7) { printf("%" PRId64 "\n", u4ss_in(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5), arg(argv,6))); return 0; }
  if (strcmp(cmd, "out") == 0 && argc >= 7) { printf("%" PRId64 "\n", u4ss_out(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5), arg(argv,6))); return 0; }
  if (strcmp(cmd, "fee_amt") == 0 && argc >= 7) { printf("%" PRId64 "\n", u4ss_fee_amt(arg(argv,2), arg(argv,3), arg(argv,4), arg(argv,5), arg(argv,6))); return 0; }
  if (strcmp(cmd, "test_suite") == 0) { printf("%" PRId64 "\n", u4ss_test_suite()); return 0; }
  usage();
  return 2;
}
