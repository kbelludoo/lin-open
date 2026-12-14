/*
 * Pointer-free C11 kernel of Uniswap v4 Pool leftover:
 * i64-scale modifyLiquidity leftover of the three-region token
 * demand plus in-range pool liquidity update. check leftover of
 * checkTicks (lo<hi, ticks in [-16,16] leftover of MIN/MAX_TICK);
 * region leftover of tick<lo below / lo<=tick<hi in-range /
 * tick>=hi above; sqrt leftover of 256+tick leftover of
 * TickMath.getSqrtPriceAtTick at uint16-scale ONE=256 leftover of
 * 2^96; amt0 leftover of signed getAmount0Delta Q16 double-ceil
 * mint / floor burn; amt1 leftover of signed getAmount1Delta Q16;
 * a0 leftover of below=full-range amt0 / in-range=current-to-hi
 * amt0 / above=0; a1 leftover of below=0 / in-range=lo-to-current
 * amt1 / above=full-range amt1; liq leftover of in-range addDelta
 * else keep L; apply leftover of toBalanceDelta pack 16+16.
 * Eligible for lin_from_c (no pointers, no record types, no float,
 * no host digest keys or 128-bit types). Original C; does not copy
 * the upstream Solidity (hash-pinned elsewhere). Distinct from
 * updateTick leftover, clearTick leftover, tickliq leftover,
 * Position.update leftover, getFeeGrowthInside leftover,
 * LiquidityMath.addDelta leftover as standalone, signedamt leftover
 * as standalone, and BalanceDelta leftover.
 */
int ml_tick_ok(int t) {
  if (t < (0 - 16)) {
    return 0;
  }
  if (t > 16) {
    return 0;
  }
  return 1;
}

int ml_liq_ok(int L) {
  if (L < 0) {
    return 0;
  }
  if (L > 65535) {
    return 0;
  }
  return 1;
}

int ml_i16_ok(int x) {
  if (x < (0 - 32768)) {
    return 0;
  }
  if (x > 32767) {
    return 0;
  }
  return 1;
}

int ml_delta_ok(int d) {
  int minv;
  minv = 0 - 9223372036854775807;
  minv = minv - 1;
  if (d == minv) {
    return 0;
  }
  if (d > 65535) {
    return 0;
  }
  if (d < (0 - 65535)) {
    return 0;
  }
  return 1;
}

int ml_check(int lo, int hi) {
  if (ml_tick_ok(lo) == 0) {
    return 0;
  }
  if (ml_tick_ok(hi) == 0) {
    return 0;
  }
  if (lo >= hi) {
    return 0;
  }
  return 1;
}

int ml_sqrt(int t) {
  if (ml_tick_ok(t) == 0) {
    return 0;
  }
  return 256 + t;
}

int ml_region(int tick, int lo, int hi) {
  if (ml_check(lo, hi) == 0) {
    return 0;
  }
  if (ml_tick_ok(tick) == 0) {
    return 0;
  }
  if (tick < lo) {
    return 0;
  }
  if (tick < hi) {
    return 1;
  }
  return 2;
}

int ml_mul_ok(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (b == 0) {
    return 1;
  }
  if (a > (9223372036854775807 / b)) {
    return 0;
  }
  return 1;
}

int ml_ceil_div(int n, int d) {
  int q;
  int r;
  if (d <= 0) {
    return 0;
  }
  if (n <= 0) {
    return 0;
  }
  q = n / d;
  r = n - (q * d);
  if (r == 0) {
    return q;
  }
  return q + 1;
}

int ml_amt0_u(int L, int sa, int sb, int up) {
  int a;
  int b;
  int num;
  int inner;
  if (L <= 0) {
    return 0;
  }
  if (sa <= 0) {
    return 0;
  }
  if (sb <= 0) {
    return 0;
  }
  if (sa > sb) {
    a = sb;
    b = sa;
  } else {
    a = sa;
    b = sb;
  }
  if (b <= a) {
    return 0;
  }
  if (ml_mul_ok(L, 256) == 0) {
    return 0;
  }
  num = L * 256;
  if (ml_mul_ok(num, b - a) == 0) {
    return 0;
  }
  num = num * (b - a);
  if (up != 0) {
    inner = ml_ceil_div(num, b);
    return ml_ceil_div(inner, a);
  }
  inner = num / b;
  return inner / a;
}

int ml_amt1_u(int L, int sa, int sb, int up) {
  int a;
  int b;
  int n;
  if (L <= 0) {
    return 0;
  }
  if (sa <= 0) {
    return 0;
  }
  if (sb <= 0) {
    return 0;
  }
  if (sa > sb) {
    a = sb;
    b = sa;
  } else {
    a = sa;
    b = sb;
  }
  if (b <= a) {
    return 0;
  }
  if (ml_mul_ok(L, b - a) == 0) {
    return 0;
  }
  n = L * (b - a);
  if (up != 0) {
    return ml_ceil_div(n, 256);
  }
  return n / 256;
}

int ml_amt0(int dL, int sa, int sb) {
  int minv;
  minv = 0 - 9223372036854775807;
  minv = minv - 1;
  if (dL == minv) {
    return 0;
  }
  if (dL > 0) {
    return ml_amt0_u(dL, sa, sb, 1);
  }
  if (dL < 0) {
    return 0 - ml_amt0_u(0 - dL, sa, sb, 0);
  }
  return 0;
}

int ml_amt1(int dL, int sa, int sb) {
  int minv;
  minv = 0 - 9223372036854775807;
  minv = minv - 1;
  if (dL == minv) {
    return 0;
  }
  if (dL > 0) {
    return ml_amt1_u(dL, sa, sb, 1);
  }
  if (dL < 0) {
    return 0 - ml_amt1_u(0 - dL, sa, sb, 0);
  }
  return 0;
}

int ml_add(int L, int d) {
  int n;
  int minv;
  minv = 0 - 9223372036854775807;
  minv = minv - 1;
  if (ml_liq_ok(L) == 0) {
    return 0;
  }
  if (d == minv) {
    return 0;
  }
  if (d == 0) {
    return L;
  }
  if (d > 0) {
    if (ml_liq_ok(d) == 0) {
      return 0;
    }
    n = L + d;
    if (n < L) {
      return 0;
    }
    if (ml_liq_ok(n) == 0) {
      return 0;
    }
    return n;
  }
  if (L < (0 - d)) {
    return 0;
  }
  return L + d;
}

int ml_a0(int tick, int lo, int hi, int dL) {
  int r;
  if (ml_check(lo, hi) == 0) {
    return 0;
  }
  if (ml_tick_ok(tick) == 0) {
    return 0;
  }
  if (ml_delta_ok(dL) == 0) {
    return 0;
  }
  if (dL == 0) {
    return 0;
  }
  r = ml_region(tick, lo, hi);
  if (r == 2) {
    return 0;
  }
  if (r == 0) {
    return ml_amt0(dL, ml_sqrt(lo), ml_sqrt(hi));
  }
  return ml_amt0(dL, ml_sqrt(tick), ml_sqrt(hi));
}

int ml_a1(int tick, int lo, int hi, int dL) {
  int r;
  if (ml_check(lo, hi) == 0) {
    return 0;
  }
  if (ml_tick_ok(tick) == 0) {
    return 0;
  }
  if (ml_delta_ok(dL) == 0) {
    return 0;
  }
  if (dL == 0) {
    return 0;
  }
  r = ml_region(tick, lo, hi);
  if (r == 0) {
    return 0;
  }
  if (r == 2) {
    return ml_amt1(dL, ml_sqrt(lo), ml_sqrt(hi));
  }
  return ml_amt1(dL, ml_sqrt(lo), ml_sqrt(tick));
}

int ml_liq(int tick, int lo, int hi, int L, int dL) {
  if (ml_check(lo, hi) == 0) {
    return 0;
  }
  if (ml_tick_ok(tick) == 0) {
    return 0;
  }
  if (ml_liq_ok(L) == 0) {
    return 0;
  }
  if (ml_delta_ok(dL) == 0) {
    return 0;
  }
  if (dL == 0) {
    return L;
  }
  if (ml_region(tick, lo, hi) != 1) {
    return L;
  }
  return ml_add(L, dL);
}

int ml_pack(int a0, int a1) {
  int t0;
  int t1;
  if (ml_i16_ok(a0) == 0) {
    return 0;
  }
  if (ml_i16_ok(a1) == 0) {
    return 0;
  }
  if (a0 >= 0) {
    t0 = a0;
  } else {
    t0 = a0 + 65536;
  }
  if (a1 >= 0) {
    t1 = a1;
  } else {
    t1 = a1 + 65536;
  }
  return (t0 * 65536) + t1;
}

int ml_unpack_a0(int p) {
  int u;
  if (p < 0) {
    return 0;
  }
  u = p / 65536;
  if (u < 32768) {
    return u;
  }
  return u - 65536;
}

int ml_unpack_a1(int p) {
  int u;
  if (p < 0) {
    return 0;
  }
  u = p - ((p / 65536) * 65536);
  if (u < 32768) {
    return u;
  }
  return u - 65536;
}

int ml_apply(int tick, int lo, int hi, int L, int dL) {
  if (ml_check(lo, hi) == 0) {
    return 0;
  }
  if (ml_tick_ok(tick) == 0) {
    return 0;
  }
  if (ml_liq_ok(L) == 0) {
    return 0;
  }
  if (ml_delta_ok(dL) == 0) {
    return 0;
  }
  return ml_pack(ml_a0(tick, lo, hi, dL), ml_a1(tick, lo, hi, dL));
}

int ml_recon(void) {
  int p;
  if (ml_check(0 - 8, 8) != 1) {
    return 0;
  }
  if (ml_check(8, 0 - 8) != 0) {
    return 0;
  }
  if (ml_region(0, 0 - 8, 8) != 1) {
    return 0;
  }
  if (ml_region(0 - 16, 0 - 8, 8) != 0) {
    return 0;
  }
  if (ml_region(16, 0 - 8, 8) != 2) {
    return 0;
  }
  if (ml_sqrt(0) != 256) {
    return 0;
  }
  if (ml_sqrt(0 - 8) != 248) {
    return 0;
  }
  if (ml_sqrt(8) != 264) {
    return 0;
  }
  if (ml_a0(0, 0 - 8, 8, 1000) != 31) {
    return 0;
  }
  if (ml_a1(0, 0 - 8, 8, 1000) != 32) {
    return 0;
  }
  if (ml_liq(0, 0 - 8, 8, 1000, 500) != 1500) {
    return 0;
  }
  if (ml_liq(0 - 16, 0 - 8, 8, 1000, 500) != 1000) {
    return 0;
  }
  p = ml_pack(31, 32);
  if (p != 2031648) {
    return 0;
  }
  if (ml_unpack_a0(p) != 31) {
    return 0;
  }
  if (ml_unpack_a1(p) != 32) {
    return 0;
  }
  if (ml_apply(0, 0 - 8, 8, 1000, 1000) != p) {
    return 0;
  }
  return 1;
}

int ml_swap_gate(void) {
  int p_mint;
  int p_burn;
  int L1;
  int L2;
  p_mint = ml_apply(0, 0 - 8, 8, 1000, 1000);
  if (ml_unpack_a0(p_mint) != 31) {
    return 0;
  }
  if (ml_unpack_a1(p_mint) != 32) {
    return 0;
  }
  L1 = ml_liq(0, 0 - 8, 8, 1000, 1000);
  if (L1 != 2000) {
    return 0;
  }
  p_burn = ml_apply(0, 0 - 8, 8, L1, 0 - 1000);
  if (ml_unpack_a0(p_burn) != (0 - 30)) {
    return 0;
  }
  if (ml_unpack_a1(p_burn) != (0 - 31)) {
    return 0;
  }
  L2 = ml_liq(0, 0 - 8, 8, L1, 0 - 1000);
  if (L2 != 1000) {
    return 0;
  }
  if (ml_apply(0 - 16, 0 - 8, 8, 1000, 1000) != 4128768) {
    return 0;
  }
  if (ml_liq(0 - 16, 0 - 8, 8, 1000, 1000) != 1000) {
    return 0;
  }
  if (ml_apply(16, 0 - 8, 8, 1000, 1000) != 63) {
    return 0;
  }
  if (ml_liq(16, 0 - 8, 8, 1000, 1000) != 1000) {
    return 0;
  }
  return 1;
}
