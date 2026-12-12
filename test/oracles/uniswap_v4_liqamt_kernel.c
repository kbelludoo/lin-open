/*
 * Pointer-free C11 kernel of Uniswap v4 LiquidityAmounts
 * getLiquidityForAmount0 / getLiquidityForAmount1 / getLiquidityForAmounts
 * as a specified uint64-scale leftover:
 * L0 = amount0 * sa * sb / (Q * (sb - sa)); L1 = amount1 * Q / (sb - sa);
 * in-range takes min(L0 from current to upper, L1 from lower to current).
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host 160-bit price or 96-bit fixed point). Original C; does not copy
 * LiquidityAmounts.sol (hash-pinned elsewhere). Host inline machine code
 * and wide host integers are not called.
 */
int u4la_i64_max(void) {
  return 9223372036854775807;
}

int u4la_q(void) {
  return 65536;
}

int u4la_mul_ok(int a, int b) {
  int q;
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (a == 0) {
    return 1;
  }
  if (b == 0) {
    return 1;
  }
  q = 9223372036854775807 / a;
  if (b > q) {
    return 0;
  }
  return 1;
}

int u4la_lo(int a, int b) {
  if (a < b) {
    return a;
  }
  return b;
}

int u4la_hi(int a, int b) {
  if (a > b) {
    return a;
  }
  return b;
}

int u4la_liq0_ok(int sa, int sb, int a0) {
  int lo;
  int hi;
  int prod;
  int inter;
  int d;
  if (sa <= 0) {
    return 0;
  }
  if (sb <= 0) {
    return 0;
  }
  if (a0 < 0) {
    return 0;
  }
  if (sa == sb) {
    return 0;
  }
  lo = u4la_lo(sa, sb);
  hi = u4la_hi(sa, sb);
  if (u4la_mul_ok(lo, hi) == 0) {
    return 0;
  }
  prod = lo * hi;
  inter = prod / 65536;
  d = hi - lo;
  if (u4la_mul_ok(a0, inter) == 0) {
    return 0;
  }
  return 1;
}

int u4la_liq0_inter(int sa, int sb) {
  int lo;
  int hi;
  int prod;
  if (u4la_liq0_ok(sa, sb, 0) == 0) {
    return 0;
  }
  lo = u4la_lo(sa, sb);
  hi = u4la_hi(sa, sb);
  prod = lo * hi;
  return prod / 65536;
}

int u4la_liq0_inter_rem(int sa, int sb) {
  int lo;
  int hi;
  int prod;
  int q;
  if (u4la_liq0_ok(sa, sb, 0) == 0) {
    return 0;
  }
  lo = u4la_lo(sa, sb);
  hi = u4la_hi(sa, sb);
  prod = lo * hi;
  q = prod / 65536;
  return prod - q * 65536;
}

int u4la_liq0(int sa, int sb, int a0) {
  int lo;
  int hi;
  int prod;
  int inter;
  int d;
  if (u4la_liq0_ok(sa, sb, a0) == 0) {
    return 0;
  }
  lo = u4la_lo(sa, sb);
  hi = u4la_hi(sa, sb);
  prod = lo * hi;
  inter = prod / 65536;
  d = hi - lo;
  return (a0 * inter) / d;
}

int u4la_liq0_rem(int sa, int sb, int a0) {
  int lo;
  int hi;
  int prod;
  int inter;
  int d;
  int num;
  int q;
  if (u4la_liq0_ok(sa, sb, a0) == 0) {
    return 0;
  }
  lo = u4la_lo(sa, sb);
  hi = u4la_hi(sa, sb);
  prod = lo * hi;
  inter = prod / 65536;
  d = hi - lo;
  num = a0 * inter;
  q = num / d;
  return num - q * d;
}

int u4la_liq1_ok(int sa, int sb, int a1) {
  int d;
  if (sa <= 0) {
    return 0;
  }
  if (sb <= 0) {
    return 0;
  }
  if (a1 < 0) {
    return 0;
  }
  if (sa == sb) {
    return 0;
  }
  d = u4la_hi(sa, sb) - u4la_lo(sa, sb);
  if (u4la_mul_ok(a1, 65536) == 0) {
    return 0;
  }
  return 1;
}

int u4la_liq1(int sa, int sb, int a1) {
  int d;
  if (u4la_liq1_ok(sa, sb, a1) == 0) {
    return 0;
  }
  d = u4la_hi(sa, sb) - u4la_lo(sa, sb);
  return (a1 * 65536) / d;
}

int u4la_liq1_rem(int sa, int sb, int a1) {
  int d;
  int prod;
  int q;
  if (u4la_liq1_ok(sa, sb, a1) == 0) {
    return 0;
  }
  d = u4la_hi(sa, sb) - u4la_lo(sa, sb);
  prod = a1 * 65536;
  q = prod / d;
  return prod - q * d;
}

int u4la_liqs_ok(int sp, int sa, int sb, int a0, int a1) {
  int lo;
  int hi;
  if (sp <= 0) {
    return 0;
  }
  if (sa <= 0) {
    return 0;
  }
  if (sb <= 0) {
    return 0;
  }
  if (a0 < 0) {
    return 0;
  }
  if (a1 < 0) {
    return 0;
  }
  lo = u4la_lo(sa, sb);
  hi = u4la_hi(sa, sb);
  if (sp <= lo) {
    return u4la_liq0_ok(lo, hi, a0);
  }
  if (sp < hi) {
    if (u4la_liq0_ok(sp, hi, a0) == 0) {
      return 0;
    }
    if (u4la_liq1_ok(lo, sp, a1) == 0) {
      return 0;
    }
    return 1;
  }
  return u4la_liq1_ok(lo, hi, a1);
}

int u4la_liqs(int sp, int sa, int sb, int a0, int a1) {
  int lo;
  int hi;
  int L0;
  int L1;
  if (u4la_liqs_ok(sp, sa, sb, a0, a1) == 0) {
    return 0;
  }
  lo = u4la_lo(sa, sb);
  hi = u4la_hi(sa, sb);
  if (sp <= lo) {
    return u4la_liq0(lo, hi, a0);
  }
  if (sp < hi) {
    L0 = u4la_liq0(sp, hi, a0);
    L1 = u4la_liq1(lo, sp, a1);
    if (L0 < L1) {
      return L0;
    }
    return L1;
  }
  return u4la_liq1(lo, hi, a1);
}
