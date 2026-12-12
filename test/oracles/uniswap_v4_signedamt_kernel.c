/*
 * Pointer-free C11 kernel of Uniswap v4 SqrtPriceMath signed
 * getAmount0Delta / getAmount1Delta as a specified uint64-scale leftover:
 * L>0 (add) returns -ceil(unsigned Q16 amount); L<0 (remove) returns
 * +floor(unsigned Q16 amount); INT64_MIN and L==0 fail-close.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host 160-bit price or 96-bit fixed point). Original C; does not copy
 * SqrtPriceMath.sol (hash-pinned elsewhere). Host inline machine code
 * and wide host integers are not called.
 */
int u4sa_i64_max(void) {
  return 9223372036854775807;
}

int u4sa_q(void) {
  return 65536;
}

int u4sa_mul_ok(int a, int b) {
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

int u4sa_lo(int a, int b) {
  if (a < b) {
    return a;
  }
  return b;
}

int u4sa_hi(int a, int b) {
  if (a > b) {
    return a;
  }
  return b;
}

int u4sa_mag_ok(int L) {
  if (L == 0) {
    return 0;
  }
  if (L < 0) {
    if (L + 9223372036854775807 < 0) {
      return 0;
    }
  }
  return 1;
}

int u4sa_mag(int L) {
  if (u4sa_mag_ok(L) == 0) {
    return 0;
  }
  if (L < 0) {
    return 0 - L;
  }
  return L;
}

int u4sa_lq_ok(int L) {
  if (L <= 0) {
    return 0;
  }
  if (u4sa_mul_ok(L, 65536) == 0) {
    return 0;
  }
  return 1;
}

int u4sa_lq(int L) {
  if (u4sa_lq_ok(L) == 0) {
    return 0;
  }
  return L * 65536;
}

int u4sa_amount0_ok(int sa, int sb, int L) {
  int lo;
  int hi;
  int num;
  int d;
  if (sa <= 0) {
    return 0;
  }
  if (sb <= 0) {
    return 0;
  }
  if (u4sa_lq_ok(L) == 0) {
    return 0;
  }
  lo = u4sa_lo(sa, sb);
  hi = u4sa_hi(sa, sb);
  num = u4sa_lq(L);
  d = hi - lo;
  if (u4sa_mul_ok(num, d) == 0) {
    return 0;
  }
  return 1;
}

int u4sa_step(int sa, int sb, int L) {
  int lo;
  int hi;
  int num;
  int d;
  if (u4sa_amount0_ok(sa, sb, L) == 0) {
    return 0;
  }
  lo = u4sa_lo(sa, sb);
  hi = u4sa_hi(sa, sb);
  num = u4sa_lq(L);
  d = hi - lo;
  return (num * d) / hi;
}

int u4sa_amount0(int sa, int sb, int L) {
  int lo;
  int st;
  if (u4sa_amount0_ok(sa, sb, L) == 0) {
    return 0;
  }
  lo = u4sa_lo(sa, sb);
  st = u4sa_step(sa, sb, L);
  return st / lo;
}

int u4sa_amount0_rem(int sa, int sb, int L) {
  int lo;
  int st;
  int q;
  if (u4sa_amount0_ok(sa, sb, L) == 0) {
    return 0;
  }
  lo = u4sa_lo(sa, sb);
  st = u4sa_step(sa, sb, L);
  q = st / lo;
  return st - q * lo;
}

int u4sa_amount0_up_ok(int sa, int sb, int L) {
  int lo;
  int hi;
  int num;
  int d;
  int st;
  int r1;
  int q;
  int r2;
  if (u4sa_amount0_ok(sa, sb, L) == 0) {
    return 0;
  }
  lo = u4sa_lo(sa, sb);
  hi = u4sa_hi(sa, sb);
  num = u4sa_lq(L);
  d = hi - lo;
  st = (num * d) / hi;
  r1 = (num * d) - st * hi;
  if (r1 > 0) {
    if (st == 9223372036854775807) {
      return 0;
    }
    st = st + 1;
  }
  q = st / lo;
  r2 = st - q * lo;
  if (r2 > 0) {
    if (q == 9223372036854775807) {
      return 0;
    }
  }
  return 1;
}

int u4sa_amount0_up(int sa, int sb, int L) {
  int lo;
  int hi;
  int num;
  int d;
  int st;
  int r1;
  int q;
  int r2;
  if (u4sa_amount0_up_ok(sa, sb, L) == 0) {
    return 0;
  }
  lo = u4sa_lo(sa, sb);
  hi = u4sa_hi(sa, sb);
  num = u4sa_lq(L);
  d = hi - lo;
  st = (num * d) / hi;
  r1 = (num * d) - st * hi;
  if (r1 > 0) {
    st = st + 1;
  }
  q = st / lo;
  r2 = st - q * lo;
  if (r2 > 0) {
    return q + 1;
  }
  return q;
}

int u4sa_amount1_ok(int sa, int sb, int L) {
  int d;
  if (sa <= 0) {
    return 0;
  }
  if (sb <= 0) {
    return 0;
  }
  if (u4sa_lq_ok(L) == 0) {
    return 0;
  }
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  if (u4sa_mul_ok(L, d) == 0) {
    return 0;
  }
  return 1;
}

int u4sa_amount1(int sa, int sb, int L) {
  int d;
  if (u4sa_amount1_ok(sa, sb, L) == 0) {
    return 0;
  }
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  return (L * d) / 65536;
}

int u4sa_amount1_rem(int sa, int sb, int L) {
  int d;
  int prod;
  int q;
  if (u4sa_amount1_ok(sa, sb, L) == 0) {
    return 0;
  }
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  prod = L * d;
  q = prod / 65536;
  return prod - q * 65536;
}

int u4sa_amount1_up_ok(int sa, int sb, int L) {
  int d;
  int prod;
  int q;
  int r;
  if (u4sa_amount1_ok(sa, sb, L) == 0) {
    return 0;
  }
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  prod = L * d;
  q = prod / 65536;
  r = prod - q * 65536;
  if (r > 0) {
    if (q == 9223372036854775807) {
      return 0;
    }
  }
  return 1;
}

int u4sa_amount1_up(int sa, int sb, int L) {
  int d;
  int prod;
  int q;
  int r;
  if (u4sa_amount1_up_ok(sa, sb, L) == 0) {
    return 0;
  }
  d = u4sa_hi(sa, sb) - u4sa_lo(sa, sb);
  prod = L * d;
  q = prod / 65536;
  r = prod - q * 65536;
  if (r > 0) {
    return q + 1;
  }
  return q;
}

int u4sa_amount0_signed_ok(int sa, int sb, int L) {
  int mag;
  if (u4sa_mag_ok(L) == 0) {
    return 0;
  }
  mag = u4sa_mag(L);
  if (L < 0) {
    return u4sa_amount0_ok(sa, sb, mag);
  }
  return u4sa_amount0_up_ok(sa, sb, mag);
}

int u4sa_amount0_signed(int sa, int sb, int L) {
  int mag;
  int a;
  if (u4sa_amount0_signed_ok(sa, sb, L) == 0) {
    return 0;
  }
  mag = u4sa_mag(L);
  if (L < 0) {
    a = u4sa_amount0(sa, sb, mag);
    return a;
  }
  a = u4sa_amount0_up(sa, sb, mag);
  return 0 - a;
}

int u4sa_amount1_signed_ok(int sa, int sb, int L) {
  int mag;
  if (u4sa_mag_ok(L) == 0) {
    return 0;
  }
  mag = u4sa_mag(L);
  if (L < 0) {
    return u4sa_amount1_ok(sa, sb, mag);
  }
  return u4sa_amount1_up_ok(sa, sb, mag);
}

int u4sa_amount1_signed(int sa, int sb, int L) {
  int mag;
  int a;
  if (u4sa_amount1_signed_ok(sa, sb, L) == 0) {
    return 0;
  }
  mag = u4sa_mag(L);
  if (L < 0) {
    a = u4sa_amount1(sa, sb, mag);
    return a;
  }
  a = u4sa_amount1_up(sa, sb, mag);
  return 0 - a;
}
