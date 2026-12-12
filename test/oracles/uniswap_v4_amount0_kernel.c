/*
 * Pointer-free C11 kernel of Uniswap v4 SqrtPriceMath.getAmount0Delta
 * / getNextSqrtPriceFromAmount0RoundingUp as a specified uint64-scale
 * leftover: Q16 amount0 = nested floor/ceil((L*Q*|sb-sa|/hi)/lo) and
 * next sqrt from amount0 add/remove = ceil((L*Q)*sqrtP/(L*Q+-amount*sqrtP))
 * with int overflow and PriceOverflow fail-close.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host 160-bit price or 96-bit fixed point). Original C; does not copy
 * SqrtPriceMath.sol (hash-pinned elsewhere). Host inline machine code
 * and wide host integers are not called.
 */
int u4a0_i64_max(void) {
  return 9223372036854775807;
}

int u4a0_q(void) {
  return 65536;
}

int u4a0_mul_ok(int a, int b) {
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

int u4a0_lo(int a, int b) {
  if (a < b) {
    return a;
  }
  return b;
}

int u4a0_hi(int a, int b) {
  if (a > b) {
    return a;
  }
  return b;
}

int u4a0_lq_ok(int L) {
  if (L <= 0) {
    return 0;
  }
  if (u4a0_mul_ok(L, 65536) == 0) {
    return 0;
  }
  return 1;
}

int u4a0_lq(int L) {
  if (u4a0_lq_ok(L) == 0) {
    return 0;
  }
  return L * 65536;
}

int u4a0_amount0_ok(int sa, int sb, int L) {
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
  if (u4a0_lq_ok(L) == 0) {
    return 0;
  }
  lo = u4a0_lo(sa, sb);
  hi = u4a0_hi(sa, sb);
  num = u4a0_lq(L);
  d = hi - lo;
  if (u4a0_mul_ok(num, d) == 0) {
    return 0;
  }
  return 1;
}

int u4a0_step(int sa, int sb, int L) {
  int lo;
  int hi;
  int num;
  int d;
  if (u4a0_amount0_ok(sa, sb, L) == 0) {
    return 0;
  }
  lo = u4a0_lo(sa, sb);
  hi = u4a0_hi(sa, sb);
  num = u4a0_lq(L);
  d = hi - lo;
  return (num * d) / hi;
}

int u4a0_amount0(int sa, int sb, int L) {
  int lo;
  int st;
  if (u4a0_amount0_ok(sa, sb, L) == 0) {
    return 0;
  }
  lo = u4a0_lo(sa, sb);
  st = u4a0_step(sa, sb, L);
  return st / lo;
}

int u4a0_amount0_rem(int sa, int sb, int L) {
  int lo;
  int st;
  int q;
  if (u4a0_amount0_ok(sa, sb, L) == 0) {
    return 0;
  }
  lo = u4a0_lo(sa, sb);
  st = u4a0_step(sa, sb, L);
  q = st / lo;
  return st - q * lo;
}

int u4a0_amount0_up_ok(int sa, int sb, int L) {
  int lo;
  int hi;
  int num;
  int d;
  int st;
  int r1;
  int q;
  int r2;
  if (u4a0_amount0_ok(sa, sb, L) == 0) {
    return 0;
  }
  lo = u4a0_lo(sa, sb);
  hi = u4a0_hi(sa, sb);
  num = u4a0_lq(L);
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

int u4a0_amount0_up(int sa, int sb, int L) {
  int lo;
  int hi;
  int num;
  int d;
  int st;
  int r1;
  int q;
  int r2;
  if (u4a0_amount0_up_ok(sa, sb, L) == 0) {
    return 0;
  }
  lo = u4a0_lo(sa, sb);
  hi = u4a0_hi(sa, sb);
  num = u4a0_lq(L);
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

int u4a0_muldiv_ceil_ok(int a, int b, int d) {
  int q;
  int r;
  if (d <= 0) {
    return 0;
  }
  if (u4a0_mul_ok(a, b) == 0) {
    return 0;
  }
  q = (a * b) / d;
  r = (a * b) - q * d;
  if (r > 0) {
    if (q == 9223372036854775807) {
      return 0;
    }
  }
  return 1;
}

int u4a0_muldiv_ceil(int a, int b, int d) {
  int q;
  int r;
  if (u4a0_muldiv_ceil_ok(a, b, d) == 0) {
    return 0;
  }
  q = (a * b) / d;
  r = (a * b) - q * d;
  if (r > 0) {
    return q + 1;
  }
  return q;
}

int u4a0_next_add_ok(int sqrtP, int L, int amount) {
  int num;
  int prod;
  int room;
  int den;
  if (sqrtP <= 0) {
    return 0;
  }
  if (amount < 0) {
    return 0;
  }
  if (u4a0_lq_ok(L) == 0) {
    return 0;
  }
  num = u4a0_lq(L);
  if (u4a0_mul_ok(amount, sqrtP) == 0) {
    return 0;
  }
  prod = amount * sqrtP;
  room = 9223372036854775807 - num;
  if (prod > room) {
    return 0;
  }
  den = num + prod;
  if (u4a0_muldiv_ceil_ok(num, sqrtP, den) == 0) {
    return 0;
  }
  return 1;
}

int u4a0_next_add(int sqrtP, int L, int amount) {
  int num;
  int prod;
  int den;
  if (u4a0_next_add_ok(sqrtP, L, amount) == 0) {
    return 0;
  }
  num = u4a0_lq(L);
  prod = amount * sqrtP;
  den = num + prod;
  return u4a0_muldiv_ceil(num, sqrtP, den);
}

int u4a0_next_sub_ok(int sqrtP, int L, int amount) {
  int num;
  int prod;
  int den;
  if (sqrtP <= 0) {
    return 0;
  }
  if (amount < 0) {
    return 0;
  }
  if (u4a0_lq_ok(L) == 0) {
    return 0;
  }
  num = u4a0_lq(L);
  if (u4a0_mul_ok(amount, sqrtP) == 0) {
    return 0;
  }
  prod = amount * sqrtP;
  if (num <= prod) {
    return 0;
  }
  den = num - prod;
  if (u4a0_muldiv_ceil_ok(num, sqrtP, den) == 0) {
    return 0;
  }
  return 1;
}

int u4a0_next_sub(int sqrtP, int L, int amount) {
  int num;
  int prod;
  int den;
  if (u4a0_next_sub_ok(sqrtP, L, amount) == 0) {
    return 0;
  }
  num = u4a0_lq(L);
  prod = amount * sqrtP;
  den = num - prod;
  return u4a0_muldiv_ceil(num, sqrtP, den);
}
