/*
 * Pointer-free C11 kernel of Uniswap v4 Position.update leftover:
 * feesOwed = floor(L * (feeGrowthInside - feeGrowthLast) / Q) on OLD liquidity;
 * newL = addDelta(L, y). Q=65536 uint64-scale leftover of 128-bit fixed point.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host digest keys or 128-bit growth). Original C; does not copy the
 * upstream Solidity (hash-pinned elsewhere). Host inline machine code
 * and wide host integers are not called.
 */
int u4pos_i64_max(void) {
  return 9223372036854775807;
}

int u4pos_i64_min(void) {
  return 0 - 9223372036854775807 - 1;
}

int u4pos_q(void) {
  return 65536;
}

int u4pos_mul_ok(int a, int b) {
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

int u4pos_add_ok(int x, int y) {
  int lim;
  if (x < 0) {
    return 0;
  }
  if (y == u4pos_i64_min()) {
    return 0;
  }
  if (y > 0) {
    lim = 9223372036854775807 - y;
    if (x > lim) {
      return 0;
    }
    return 1;
  }
  if (y < 0) {
    if (x < (0 - y)) {
      return 0;
    }
    return 1;
  }
  return 1;
}

int u4pos_new_liq(int x, int y) {
  if (u4pos_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int u4pos_fees_ok(int L, int fg, int last) {
  int d;
  if (L < 0) {
    return 0;
  }
  if (fg < 0) {
    return 0;
  }
  if (last < 0) {
    return 0;
  }
  if (fg < last) {
    return 0;
  }
  d = fg - last;
  if (u4pos_mul_ok(L, d) == 0) {
    return 0;
  }
  return 1;
}

int u4pos_fees(int L, int fg, int last) {
  int d;
  if (u4pos_fees_ok(L, fg, last) == 0) {
    return 0;
  }
  d = fg - last;
  return (L * d) / 65536;
}

int u4pos_fees_rem(int L, int fg, int last) {
  int d;
  int num;
  int q;
  if (u4pos_fees_ok(L, fg, last) == 0) {
    return 0;
  }
  d = fg - last;
  num = L * d;
  q = num / 65536;
  return num - q * 65536;
}

int u4pos_update_ok(int L, int y, int fg0, int last0, int fg1, int last1) {
  if (L < 0) {
    return 0;
  }
  if (y == 0) {
    if (L == 0) {
      return 0;
    }
  } else {
    if (u4pos_add_ok(L, y) == 0) {
      return 0;
    }
  }
  if (u4pos_fees_ok(L, fg0, last0) == 0) {
    return 0;
  }
  if (u4pos_fees_ok(L, fg1, last1) == 0) {
    return 0;
  }
  return 1;
}

int u4pos_fees0(int L, int y, int fg0, int last0, int fg1, int last1) {
  if (u4pos_update_ok(L, y, fg0, last0, fg1, last1) == 0) {
    return 0;
  }
  return u4pos_fees(L, fg0, last0);
}

int u4pos_fees1(int L, int y, int fg0, int last0, int fg1, int last1) {
  if (u4pos_update_ok(L, y, fg0, last0, fg1, last1) == 0) {
    return 0;
  }
  return u4pos_fees(L, fg1, last1);
}

int u4pos_liq_after(int L, int y, int fg0, int last0, int fg1, int last1) {
  if (u4pos_update_ok(L, y, fg0, last0, fg1, last1) == 0) {
    return 0;
  }
  return u4pos_new_liq(L, y);
}
