/*
 * Pointer-free C11 kernel of Uniswap v4 SwapMath.computeSwapStep as a
 * specified uint64-scale leftover: Q16 amount0 nested floor/ceil, Q16
 * amount1 floor/ceil, Q16 next-from-input/output and 1e6 fee pips.
 * zeroForOne is sa>=sb. remaining<0 is exact-in. exact-out fee==1e6,
 * sa<=0, sb<=0, L<=0, INT64_MIN remaining and product overflow fail-close.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host 160-bit price or 96-bit fixed point). Original C; does not copy
 * SwapMath.sol (hash-pinned elsewhere). Host inline machine code and
 * wide host integers are not called.
 */
int u4ss_uses_uint160(void) {
  return 0;
}

int u4ss_uses_uint128(void) {
  return 0;
}

int u4ss_uses_uint256(void) {
  return 0;
}

int u4ss_uses_int256(void) {
  return 0;
}

int u4ss_uses_int128(void) {
  return 0;
}

int u4ss_uses_assembly(void) {
  return 0;
}

int u4ss_uses_mulmod(void) {
  return 0;
}

int u4ss_uses_q96(void) {
  return 0;
}

int u4ss_uses_fullmath(void) {
  return 0;
}

int u4ss_uses_unchecked(void) {
  return 0;
}

int u4ss_i64_max(void) {
  return 9223372036854775807;
}

int u4ss_q(void) {
  return 65536;
}

int u4ss_max_fee(void) {
  return 1000000;
}

int u4ss_mul_ok(int a, int b) {
  int q = 0;
  if (a < 0) { return 0; };
  if (b < 0) { return 0; };
  if (a == 0) { return 1; };
  if (b == 0) { return 1; };
  q = 9223372036854775807 / a;
  if (b > q) { return 0; };
  return 1;
}

int u4ss_lo(int a, int b) {
  if (a < b) { return a; };
  return b;
}

int u4ss_hi(int a, int b) {
  if (a > b) { return a; };
  return b;
}

int u4ss_abs_diff(int a, int b) {
  if (a > b) { return a - b; };
  return b - a;
}

int u4ss_lq_ok(int L) {
  if (L <= 0) { return 0; };
  if (u4ss_mul_ok(L, 65536) == 0) { return 0; };
  return 1;
}

int u4ss_lq(int L) {
  if (u4ss_lq_ok(L) == 0) { return 0; };
  return L * 65536;
}

int u4ss_muldiv_floor_ok(int a, int b, int d) {
  if (d <= 0) { return 0; };
  if (u4ss_mul_ok(a, b) == 0) { return 0; };
  return 1;
}

int u4ss_muldiv_floor(int a, int b, int d) {
  if (u4ss_muldiv_floor_ok(a, b, d) == 0) { return 0; };
  return (a * b) / d;
}

int u4ss_muldiv_ceil_ok(int a, int b, int d) {
  int q = 0;
  int r = 0;
  if (d <= 0) { return 0; };
  if (u4ss_mul_ok(a, b) == 0) { return 0; };
  q = (a * b) / d;
  r = (a * b) - q * d;
  if (r > 0) {
    if (q == 9223372036854775807) { return 0; };
  };
  return 1;
}

int u4ss_muldiv_ceil(int a, int b, int d) {
  int q = 0;
  int r = 0;
  if (u4ss_muldiv_ceil_ok(a, b, d) == 0) { return 0; };
  q = (a * b) / d;
  r = (a * b) - q * d;
  if (r > 0) { return q + 1; };
  return q;
}

int u4ss_muldiv_ceil_rem(int a, int b, int d) {
  int q = 0;
  if (u4ss_muldiv_ceil_ok(a, b, d) == 0) { return 0; };
  q = (a * b) / d;
  return (a * b) - q * d;
}

int u4ss_amount0_ok(int sa, int sb, int L) {
  int lo = 0;
  int hi = 0;
  int num = 0;
  int d = 0;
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

int u4ss_amount0(int sa, int sb, int L) {
  int lo = 0;
  int hi = 0;
  int num = 0;
  int d = 0;
  int st = 0;
  if (u4ss_amount0_ok(sa, sb, L) == 0) { return 0; };
  lo = u4ss_lo(sa, sb);
  hi = u4ss_hi(sa, sb);
  num = u4ss_lq(L);
  d = hi - lo;
  st = (num * d) / hi;
  return st / lo;
}

int u4ss_amount0_up_ok(int sa, int sb, int L) {
  int lo = 0;
  int hi = 0;
  int num = 0;
  int d = 0;
  int st = 0;
  int r1 = 0;
  int q = 0;
  int r2 = 0;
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

int u4ss_amount0_up(int sa, int sb, int L) {
  int lo = 0;
  int hi = 0;
  int num = 0;
  int d = 0;
  int st = 0;
  int r1 = 0;
  int q = 0;
  int r2 = 0;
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

int u4ss_amount1_ok(int sa, int sb, int L) {
  if (sa <= 0) { return 0; };
  if (sb <= 0) { return 0; };
  if (L <= 0) { return 0; };
  if (u4ss_mul_ok(L, u4ss_abs_diff(sa, sb)) == 0) { return 0; };
  return 1;
}

int u4ss_amount1(int sa, int sb, int L) {
  if (u4ss_amount1_ok(sa, sb, L) == 0) { return 0; };
  return (L * u4ss_abs_diff(sa, sb)) / 65536;
}

int u4ss_amount1_up_ok(int sa, int sb, int L) {
  int q = 0;
  int r = 0;
  if (u4ss_amount1_ok(sa, sb, L) == 0) { return 0; };
  q = (L * u4ss_abs_diff(sa, sb)) / 65536;
  r = (L * u4ss_abs_diff(sa, sb)) - q * 65536;
  if (r > 0) {
    if (q == 9223372036854775807) { return 0; };
  };
  return 1;
}

int u4ss_amount1_up(int sa, int sb, int L) {
  int q = 0;
  int r = 0;
  if (u4ss_amount1_up_ok(sa, sb, L) == 0) { return 0; };
  q = (L * u4ss_abs_diff(sa, sb)) / 65536;
  r = (L * u4ss_abs_diff(sa, sb)) - q * 65536;
  if (r > 0) { return q + 1; };
  return q;
}

int u4ss_a0_add_ok(int sqrtP, int L, int amount) {
  int num = 0;
  int prod = 0;
  int room = 0;
  int den = 0;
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

int u4ss_a0_add(int sqrtP, int L, int amount) {
  int num = 0;
  int prod = 0;
  int den = 0;
  if (u4ss_a0_add_ok(sqrtP, L, amount) == 0) { return 0; };
  if (amount == 0) { return sqrtP; };
  num = u4ss_lq(L);
  prod = amount * sqrtP;
  den = num + prod;
  return u4ss_muldiv_ceil(num, sqrtP, den);
}

int u4ss_a0_sub_ok(int sqrtP, int L, int amount) {
  int num = 0;
  int prod = 0;
  int den = 0;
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

int u4ss_a0_sub(int sqrtP, int L, int amount) {
  int num = 0;
  int prod = 0;
  int den = 0;
  if (u4ss_a0_sub_ok(sqrtP, L, amount) == 0) { return 0; };
  if (amount == 0) { return sqrtP; };
  num = u4ss_lq(L);
  prod = amount * sqrtP;
  den = num - prod;
  return u4ss_muldiv_ceil(num, sqrtP, den);
}

int u4ss_a1_add_ok(int sqrtP, int L, int amount) {
  int quo = 0;
  int room = 0;
  if (sqrtP <= 0) { return 0; };
  if (amount < 0) { return 0; };
  if (u4ss_lq_ok(L) == 0) { return 0; };
  if (u4ss_muldiv_floor_ok(amount, 65536, L) == 0) { return 0; };
  quo = u4ss_muldiv_floor(amount, 65536, L);
  room = 9223372036854775807 - sqrtP;
  if (quo > room) { return 0; };
  return 1;
}

int u4ss_a1_add(int sqrtP, int L, int amount) {
  int quo = 0;
  if (u4ss_a1_add_ok(sqrtP, L, amount) == 0) { return 0; };
  quo = u4ss_muldiv_floor(amount, 65536, L);
  return sqrtP + quo;
}

int u4ss_a1_sub_ok(int sqrtP, int L, int amount) {
  int quo = 0;
  if (sqrtP <= 0) { return 0; };
  if (amount < 0) { return 0; };
  if (u4ss_lq_ok(L) == 0) { return 0; };
  if (u4ss_muldiv_ceil_ok(amount, 65536, L) == 0) { return 0; };
  quo = u4ss_muldiv_ceil(amount, 65536, L);
  if (sqrtP <= quo) { return 0; };
  return 1;
}

int u4ss_a1_sub(int sqrtP, int L, int amount) {
  int quo = 0;
  if (u4ss_a1_sub_ok(sqrtP, L, amount) == 0) { return 0; };
  quo = u4ss_muldiv_ceil(amount, 65536, L);
  return sqrtP - quo;
}

int u4ss_from_input_ok(int sqrtP, int L, int amount, int zfo) {
  if (sqrtP <= 0) { return 0; };
  if (L <= 0) { return 0; };
  if (amount < 0) { return 0; };
  if (zfo != 0) {
    if (zfo != 1) { return 0; };
  };
  if (zfo == 1) { return u4ss_a0_add_ok(sqrtP, L, amount); };
  return u4ss_a1_add_ok(sqrtP, L, amount);
}

int u4ss_from_input(int sqrtP, int L, int amount, int zfo) {
  if (u4ss_from_input_ok(sqrtP, L, amount, zfo) == 0) { return 0; };
  if (zfo == 1) { return u4ss_a0_add(sqrtP, L, amount); };
  return u4ss_a1_add(sqrtP, L, amount);
}

int u4ss_from_output_ok(int sqrtP, int L, int amount, int zfo) {
  if (sqrtP <= 0) { return 0; };
  if (L <= 0) { return 0; };
  if (amount < 0) { return 0; };
  if (zfo != 0) {
    if (zfo != 1) { return 0; };
  };
  if (zfo == 1) { return u4ss_a1_sub_ok(sqrtP, L, amount); };
  return u4ss_a0_sub_ok(sqrtP, L, amount);
}

int u4ss_from_output(int sqrtP, int L, int amount, int zfo) {
  if (u4ss_from_output_ok(sqrtP, L, amount, zfo) == 0) { return 0; };
  if (zfo == 1) { return u4ss_a1_sub(sqrtP, L, amount); };
  return u4ss_a0_sub(sqrtP, L, amount);
}

int u4ss_zfo(int sa, int sb) {
  if (sa < sb) { return 0; };
  return 1;
}

int u4ss_mag_ok(int remaining) {
  if (remaining < 0) {
    if (remaining + 9223372036854775807 < 0) { return 0; };
  };
  return 1;
}

int u4ss_mag(int remaining) {
  if (u4ss_mag_ok(remaining) == 0) { return 0; };
  if (remaining < 0) { return 0 - remaining; };
  return remaining;
}

int u4ss_gate_ok(int sa, int sb, int L, int remaining, int fee) {
  if (sa <= 0) { return 0; };
  if (sb <= 0) { return 0; };
  if (L <= 0) { return 0; };
  if (fee < 0) { return 0; };
  if (fee > 1000000) { return 0; };
  if (u4ss_lq_ok(L) == 0) { return 0; };
  if (u4ss_mag_ok(remaining) == 0) { return 0; };
  return 1;
}

int u4ss_field(int sa, int sb, int L, int remaining, int fee, int which) {
  int zfo = 0;
  int mag = 0;
  int less = 0;
  int ain = 0;
  int aout = 0;
  int nxt = 0;
  int fam = 0;
  int den = 0;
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

int u4ss_ok(int sa, int sb, int L, int remaining, int fee) {
  return u4ss_field(sa, sb, L, remaining, fee, 0);
}

int u4ss_next(int sa, int sb, int L, int remaining, int fee) {
  return u4ss_field(sa, sb, L, remaining, fee, 1);
}

int u4ss_in(int sa, int sb, int L, int remaining, int fee) {
  return u4ss_field(sa, sb, L, remaining, fee, 2);
}

int u4ss_out(int sa, int sb, int L, int remaining, int fee) {
  return u4ss_field(sa, sb, L, remaining, fee, 3);
}

int u4ss_fee_amt(int sa, int sb, int L, int remaining, int fee) {
  return u4ss_field(sa, sb, L, remaining, fee, 4);
}

int u4ss_test_suite(void) {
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
