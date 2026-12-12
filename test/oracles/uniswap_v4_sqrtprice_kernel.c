/*
 * Pointer-free C11 kernel of Uniswap v4 SqrtPriceMath.getAmount1Delta
 * / getNextSqrtPriceFromAmount1RoundingDown as a specified uint64-scale
 * leftover: Q16 amount1 = floor/ceil(L*|sb-sa|/Q) and next sqrt from
 * amount1 add=floor(amount*Q/L) remove=ceil(amount*Q/L) with int
 * overflow and NotEnoughLiquidity fail-close.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host 160-bit price or 96-bit fixed point). Original C; does not copy
 * SqrtPriceMath.sol (hash-pinned elsewhere). Host inline machine code
 * and wide host integers are not called.
 */
int u4sp_i64_max(void) {
  return 9223372036854775807;
}

int u4sp_q(void) {
  return 65536;
}

int u4sp_mul_ok(int a, int b) {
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

int u4sp_abs_diff(int a, int b) {
  if (a > b) {
    return a - b;
  }
  return b - a;
}

int u4sp_amount1_ok(int sa, int sb, int L) {
  if (sa <= 0) {
    return 0;
  }
  if (sb <= 0) {
    return 0;
  }
  if (L <= 0) {
    return 0;
  }
  if (u4sp_mul_ok(L, u4sp_abs_diff(sa, sb)) == 0) {
    return 0;
  }
  return 1;
}

int u4sp_amount1(int sa, int sb, int L) {
  if (u4sp_amount1_ok(sa, sb, L) == 0) {
    return 0;
  }
  return (L * u4sp_abs_diff(sa, sb)) / 65536;
}

int u4sp_amount1_rem(int sa, int sb, int L) {
  int q;
  if (u4sp_amount1_ok(sa, sb, L) == 0) {
    return 0;
  }
  q = (L * u4sp_abs_diff(sa, sb)) / 65536;
  return (L * u4sp_abs_diff(sa, sb)) - q * 65536;
}

int u4sp_amount1_up_ok(int sa, int sb, int L) {
  int q;
  int r;
  if (u4sp_amount1_ok(sa, sb, L) == 0) {
    return 0;
  }
  q = (L * u4sp_abs_diff(sa, sb)) / 65536;
  r = (L * u4sp_abs_diff(sa, sb)) - q * 65536;
  if (r > 0) {
    if (q == 9223372036854775807) {
      return 0;
    }
  }
  return 1;
}

int u4sp_amount1_up(int sa, int sb, int L) {
  int q;
  int r;
  if (u4sp_amount1_up_ok(sa, sb, L) == 0) {
    return 0;
  }
  q = (L * u4sp_abs_diff(sa, sb)) / 65536;
  r = (L * u4sp_abs_diff(sa, sb)) - q * 65536;
  if (r > 0) {
    return q + 1;
  }
  return q;
}

int u4sp_quot_ok(int amount, int L) {
  if (amount < 0) {
    return 0;
  }
  if (L <= 0) {
    return 0;
  }
  if (u4sp_mul_ok(amount, 65536) == 0) {
    return 0;
  }
  return 1;
}

int u4sp_quot_floor(int amount, int L) {
  if (u4sp_quot_ok(amount, L) == 0) {
    return 0;
  }
  return (amount * 65536) / L;
}

int u4sp_quot_rem(int amount, int L) {
  int q;
  if (u4sp_quot_ok(amount, L) == 0) {
    return 0;
  }
  q = (amount * 65536) / L;
  return (amount * 65536) - q * L;
}

int u4sp_quot_ceil_ok(int amount, int L) {
  int q;
  int r;
  if (u4sp_quot_ok(amount, L) == 0) {
    return 0;
  }
  q = (amount * 65536) / L;
  r = (amount * 65536) - q * L;
  if (r > 0) {
    if (q == 9223372036854775807) {
      return 0;
    }
  }
  return 1;
}

int u4sp_quot_ceil(int amount, int L) {
  int q;
  int r;
  if (u4sp_quot_ceil_ok(amount, L) == 0) {
    return 0;
  }
  q = (amount * 65536) / L;
  r = (amount * 65536) - q * L;
  if (r > 0) {
    return q + 1;
  }
  return q;
}

int u4sp_next_add_ok(int sqrtP, int L, int amount) {
  int q;
  int room;
  if (sqrtP <= 0) {
    return 0;
  }
  if (u4sp_quot_ok(amount, L) == 0) {
    return 0;
  }
  q = (amount * 65536) / L;
  room = 9223372036854775807 - sqrtP;
  if (q > room) {
    return 0;
  }
  return 1;
}

int u4sp_next_add(int sqrtP, int L, int amount) {
  int q;
  if (u4sp_next_add_ok(sqrtP, L, amount) == 0) {
    return 0;
  }
  q = (amount * 65536) / L;
  return sqrtP + q;
}

int u4sp_next_sub_ok(int sqrtP, int L, int amount) {
  int q;
  if (sqrtP <= 0) {
    return 0;
  }
  if (u4sp_quot_ceil_ok(amount, L) == 0) {
    return 0;
  }
  q = u4sp_quot_ceil(amount, L);
  if (sqrtP <= q) {
    return 0;
  }
  return 1;
}

int u4sp_next_sub(int sqrtP, int L, int amount) {
  int q;
  if (u4sp_next_sub_ok(sqrtP, L, amount) == 0) {
    return 0;
  }
  q = u4sp_quot_ceil(amount, L);
  return sqrtP - q;
}
