/*
 * Pointer-free C11 kernel of Uniswap v4 SwapMath getSqrtPriceTarget
 * plus computeSwapStep exact-in/out fee split (uint64-scale,
 * MAX_SWAP_FEE=1e6). Eligible for lin_from_c (no pointers, no record
 * types, no float, no goto, no wide int, no inline machine code).
 * Original C; does not copy SwapMath.sol (hash-pinned elsewhere).
 * Prices, remaining amounts and fee pips are arguments; host Yul,
 * 512-bit mul, next-sqrt-price and wide host integers are not called.
 * Wide restoring-div lives in the LIN module; this kernel fail-closes
 * when a*b does not fit signed int64.
 */
int u4s_u_lt(int a, int b) {
  if (a < 0) {
    if (b >= 0) {
      return 0;
    }
  }
  if (a >= 0) {
    if (b < 0) {
      return 1;
    }
  }
  if (a < b) {
    return 1;
  }
  return 0;
}

int u4s_add_ok(int x, int y) {
  int z;
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  z = x + y;
  if (z < 0) {
    return 0;
  }
  if (u4s_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int u4s_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (u4s_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int u4s_mul_ok(int x, int y) {
  int z;
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (y == 0) {
    return 1;
  }
  if (x == 0) {
    return 1;
  }
  z = x * y;
  if (z < 0) {
    return 0;
  }
  if (z / y != x) {
    return 0;
  }
  return 1;
}

int u4s_add(int x, int y) {
  if (u4s_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int u4s_sub(int x, int y) {
  if (u4s_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int u4s_mul(int x, int y) {
  if (u4s_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int u4s_max_swap_fee(void) {
  return 1000000;
}

int u4s_fee_ok(int fee) {
  if (fee < 0) {
    return 0;
  }
  if (u4s_u_lt(u4s_max_swap_fee(), fee) == 1) {
    return 0;
  }
  return 1;
}

int u4s_price_ok(int p) {
  if (p < 0) {
    return 0;
  }
  return 1;
}

int u4s_dir_ok(int zfo) {
  if (zfo == 0) {
    return 1;
  }
  if (zfo == 1) {
    return 1;
  }
  return 0;
}

int u4s_max(int a, int b) {
  if (u4s_price_ok(a) == 0) {
    return 0;
  }
  if (u4s_price_ok(b) == 0) {
    return 0;
  }
  if (u4s_u_lt(a, b) == 1) {
    return b;
  }
  return a;
}

int u4s_min(int a, int b) {
  if (u4s_price_ok(a) == 0) {
    return 0;
  }
  if (u4s_price_ok(b) == 0) {
    return 0;
  }
  if (u4s_u_lt(a, b) == 1) {
    return a;
  }
  return b;
}

int u4s_sqrt_price_target(int zfo, int nxt, int lim) {
  if (u4s_dir_ok(zfo) == 0) {
    return 0;
  }
  if (u4s_price_ok(nxt) == 0) {
    return 0;
  }
  if (u4s_price_ok(lim) == 0) {
    return 0;
  }
  if (zfo == 1) {
    return u4s_max(nxt, lim);
  }
  return u4s_min(nxt, lim);
}

int u4s_zero_for_one(int cur, int tgt) {
  if (u4s_price_ok(cur) == 0) {
    return 0;
  }
  if (u4s_price_ok(tgt) == 0) {
    return 0;
  }
  if (u4s_u_lt(cur, tgt) == 1) {
    return 0;
  }
  return 1;
}

int u4s_muldiv(int a, int b, int d) {
  int p;
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (d <= 0) {
    return 0;
  }
  if (u4s_mul_ok(a, b) == 0) {
    return 0;
  }
  p = a * b;
  return p / d;
}

int u4s_muldiv_rem(int a, int b, int d) {
  int p;
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (d <= 0) {
    return 0;
  }
  if (u4s_mul_ok(a, b) == 0) {
    return 0;
  }
  p = a * b;
  return p - (p / d) * d;
}

int u4s_muldiv_up(int a, int b, int d) {
  int q;
  int r;
  q = u4s_muldiv(a, b, d);
  r = u4s_muldiv_rem(a, b, d);
  if (d <= 0) {
    return 0;
  }
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (r == 0) {
    return q;
  }
  if (u4s_add_ok(q, 1) == 0) {
    return 0;
  }
  return q + 1;
}

int u4s_exact_in_less_fee(int remaining, int fee) {
  if (remaining < 0) {
    return 0;
  }
  if (u4s_fee_ok(fee) == 0) {
    return 0;
  }
  return u4s_muldiv(remaining, u4s_max_swap_fee() - fee, u4s_max_swap_fee());
}

int u4s_reached(int remaining_less, int amount_in_to_target) {
  if (remaining_less < 0) {
    return 0;
  }
  if (amount_in_to_target < 0) {
    return 0;
  }
  if (u4s_u_lt(remaining_less, amount_in_to_target) == 1) {
    return 0;
  }
  return 1;
}

int u4s_exact_in_fee(int amount_in, int fee, int remaining, int reached) {
  if (amount_in < 0) {
    return 0;
  }
  if (remaining < 0) {
    return 0;
  }
  if (u4s_fee_ok(fee) == 0) {
    return 0;
  }
  if (reached != 0) {
    if (reached != 1) {
      return 0;
    }
    if (fee == u4s_max_swap_fee()) {
      return amount_in;
    }
    return u4s_muldiv_up(amount_in, fee, u4s_max_swap_fee() - fee);
  }
  if (u4s_sub_ok(remaining, amount_in) == 0) {
    return 0;
  }
  return remaining - amount_in;
}

int u4s_exact_out_fee(int amount_in, int fee) {
  if (amount_in < 0) {
    return 0;
  }
  if (u4s_fee_ok(fee) == 0) {
    return 0;
  }
  if (fee == u4s_max_swap_fee()) {
    return 0;
  }
  return u4s_muldiv_up(amount_in, fee, u4s_max_swap_fee() - fee);
}
