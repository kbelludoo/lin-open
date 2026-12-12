/*
 * Pointer-free C11 kernel of Uniswap v4 SqrtPriceMath
 * getNextSqrtPriceFromInput / getNextSqrtPriceFromOutput as a specified
 * uint64-scale leftover: InvalidPriceOrLiquidity (sqrtP<=0 or L<=0)
 * fail-close then zeroForOne dispatch. Input add is amount0
 * ceil((L*Q)*sqrtP/(L*Q+amount*sqrtP)) or amount1 floor(sqrtP+amount*Q/L).
 * Output remove is amount1 ceil-sub or amount0
 * ceil((L*Q)*sqrtP/(L*Q-amount*sqrtP)) with PriceOverflow and
 * NotEnoughLiquidity fail-close.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host 160-bit price or 96-bit fixed point). Original C; does not copy
 * SqrtPriceMath.sol (hash-pinned elsewhere). Host inline machine code
 * and wide host integers are not called.
 */
int u4np_i64_max(void) {
  return 9223372036854775807;
}

int u4np_q(void) {
  return 65536;
}

int u4np_mul_ok(int a, int b) {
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

int u4np_lq_ok(int L) {
  if (L <= 0) {
    return 0;
  }
  if (u4np_mul_ok(L, 65536) == 0) {
    return 0;
  }
  return 1;
}

int u4np_lq(int L) {
  if (u4np_lq_ok(L) == 0) {
    return 0;
  }
  return L * 65536;
}

int u4np_muldiv_floor_ok(int a, int b, int d) {
  if (d <= 0) {
    return 0;
  }
  if (u4np_mul_ok(a, b) == 0) {
    return 0;
  }
  return 1;
}

int u4np_muldiv_floor(int a, int b, int d) {
  if (u4np_muldiv_floor_ok(a, b, d) == 0) {
    return 0;
  }
  return (a * b) / d;
}

int u4np_muldiv_ceil_ok(int a, int b, int d) {
  int q;
  int r;
  if (d <= 0) {
    return 0;
  }
  if (u4np_mul_ok(a, b) == 0) {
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

int u4np_muldiv_ceil(int a, int b, int d) {
  int q;
  int r;
  if (u4np_muldiv_ceil_ok(a, b, d) == 0) {
    return 0;
  }
  q = (a * b) / d;
  r = (a * b) - q * d;
  if (r > 0) {
    return q + 1;
  }
  return q;
}

int u4np_muldiv_ceil_rem(int a, int b, int d) {
  int q;
  if (u4np_muldiv_ceil_ok(a, b, d) == 0) {
    return 0;
  }
  q = (a * b) / d;
  return (a * b) - q * d;
}

int u4np_gate_ok(int sqrtP, int L, int amount, int zfo) {
  if (sqrtP <= 0) {
    return 0;
  }
  if (L <= 0) {
    return 0;
  }
  if (amount < 0) {
    return 0;
  }
  if (zfo != 0) {
    if (zfo != 1) {
      return 0;
    }
  }
  if (u4np_lq_ok(L) == 0) {
    return 0;
  }
  return 1;
}

int u4np_a0_add_ok(int sqrtP, int L, int amount) {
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
  if (u4np_lq_ok(L) == 0) {
    return 0;
  }
  if (amount == 0) {
    return 1;
  }
  num = u4np_lq(L);
  if (u4np_mul_ok(amount, sqrtP) == 0) {
    return 0;
  }
  prod = amount * sqrtP;
  room = 9223372036854775807 - num;
  if (prod > room) {
    return 0;
  }
  den = num + prod;
  if (u4np_muldiv_ceil_ok(num, sqrtP, den) == 0) {
    return 0;
  }
  return 1;
}

int u4np_a0_add(int sqrtP, int L, int amount) {
  int num;
  int prod;
  int den;
  if (u4np_a0_add_ok(sqrtP, L, amount) == 0) {
    return 0;
  }
  if (amount == 0) {
    return sqrtP;
  }
  num = u4np_lq(L);
  prod = amount * sqrtP;
  den = num + prod;
  return u4np_muldiv_ceil(num, sqrtP, den);
}

int u4np_a0_sub_ok(int sqrtP, int L, int amount) {
  int num;
  int prod;
  int den;
  if (sqrtP <= 0) {
    return 0;
  }
  if (amount < 0) {
    return 0;
  }
  if (u4np_lq_ok(L) == 0) {
    return 0;
  }
  if (amount == 0) {
    return 1;
  }
  num = u4np_lq(L);
  if (u4np_mul_ok(amount, sqrtP) == 0) {
    return 0;
  }
  prod = amount * sqrtP;
  if (num <= prod) {
    return 0;
  }
  den = num - prod;
  if (u4np_muldiv_ceil_ok(num, sqrtP, den) == 0) {
    return 0;
  }
  return 1;
}

int u4np_a0_sub(int sqrtP, int L, int amount) {
  int num;
  int prod;
  int den;
  if (u4np_a0_sub_ok(sqrtP, L, amount) == 0) {
    return 0;
  }
  if (amount == 0) {
    return sqrtP;
  }
  num = u4np_lq(L);
  prod = amount * sqrtP;
  den = num - prod;
  return u4np_muldiv_ceil(num, sqrtP, den);
}

int u4np_a1_add_ok(int sqrtP, int L, int amount) {
  int quo;
  int room;
  if (sqrtP <= 0) {
    return 0;
  }
  if (amount < 0) {
    return 0;
  }
  if (u4np_lq_ok(L) == 0) {
    return 0;
  }
  if (u4np_muldiv_floor_ok(amount, 65536, L) == 0) {
    return 0;
  }
  quo = u4np_muldiv_floor(amount, 65536, L);
  room = 9223372036854775807 - sqrtP;
  if (quo > room) {
    return 0;
  }
  return 1;
}

int u4np_a1_add(int sqrtP, int L, int amount) {
  int quo;
  if (u4np_a1_add_ok(sqrtP, L, amount) == 0) {
    return 0;
  }
  quo = u4np_muldiv_floor(amount, 65536, L);
  return sqrtP + quo;
}

int u4np_a1_sub_ok(int sqrtP, int L, int amount) {
  int quo;
  if (sqrtP <= 0) {
    return 0;
  }
  if (amount < 0) {
    return 0;
  }
  if (u4np_lq_ok(L) == 0) {
    return 0;
  }
  if (u4np_muldiv_ceil_ok(amount, 65536, L) == 0) {
    return 0;
  }
  quo = u4np_muldiv_ceil(amount, 65536, L);
  if (sqrtP <= quo) {
    return 0;
  }
  return 1;
}

int u4np_a1_sub(int sqrtP, int L, int amount) {
  int quo;
  if (u4np_a1_sub_ok(sqrtP, L, amount) == 0) {
    return 0;
  }
  quo = u4np_muldiv_ceil(amount, 65536, L);
  return sqrtP - quo;
}

int u4np_from_input_ok(int sqrtP, int L, int amount, int zfo) {
  if (u4np_gate_ok(sqrtP, L, amount, zfo) == 0) {
    return 0;
  }
  if (zfo == 1) {
    return u4np_a0_add_ok(sqrtP, L, amount);
  }
  return u4np_a1_add_ok(sqrtP, L, amount);
}

int u4np_from_input(int sqrtP, int L, int amount, int zfo) {
  if (u4np_from_input_ok(sqrtP, L, amount, zfo) == 0) {
    return 0;
  }
  if (zfo == 1) {
    return u4np_a0_add(sqrtP, L, amount);
  }
  return u4np_a1_add(sqrtP, L, amount);
}

int u4np_from_output_ok(int sqrtP, int L, int amount, int zfo) {
  if (u4np_gate_ok(sqrtP, L, amount, zfo) == 0) {
    return 0;
  }
  if (zfo == 1) {
    return u4np_a1_sub_ok(sqrtP, L, amount);
  }
  return u4np_a0_sub_ok(sqrtP, L, amount);
}

int u4np_from_output(int sqrtP, int L, int amount, int zfo) {
  if (u4np_from_output_ok(sqrtP, L, amount, zfo) == 0) {
    return 0;
  }
  if (zfo == 1) {
    return u4np_a1_sub(sqrtP, L, amount);
  }
  return u4np_a0_sub(sqrtP, L, amount);
}
