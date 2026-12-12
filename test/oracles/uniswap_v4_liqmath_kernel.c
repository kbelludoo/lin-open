/*
 * Pointer-free C11 kernel of Uniswap v4 LiquidityMath.addDelta
 * (uint64-scale). Eligible for lin_from_c (no pointers, no record
 * types, no float, no goto, no wide int, no inline machine code).
 * Original C; does not copy LiquidityMath.sol (hash-pinned elsewhere).
 * Liquidity x and signed delta y are arguments; host Yul
 * add/and/sign-extend/shift, wide integers and custom-error revert are
 * not called.
 */
int u4l_u_lt(int a, int b) {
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

int u4l_add_ok(int x, int y) {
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
  if (u4l_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int u4l_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (u4l_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int u4l_mul_ok(int x, int y) {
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

int u4l_add(int x, int y) {
  if (u4l_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int u4l_sub(int x, int y) {
  if (u4l_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int u4l_liq_ok(int x) {
  if (x < 0) {
    return 0;
  }
  return 1;
}

int u4l_neg_ok(int y) {
  int mag;
  if (y >= 0) {
    return 1;
  }
  mag = 0 - y;
  if (mag <= 0) {
    return 0;
  }
  return 1;
}

int u4l_add_delta_ok(int x, int y) {
  int mag;
  if (u4l_liq_ok(x) == 0) {
    return 0;
  }
  if (y == 0) {
    return 1;
  }
  if (y > 0) {
    return u4l_add_ok(x, y);
  }
  if (u4l_neg_ok(y) == 0) {
    return 0;
  }
  mag = 0 - y;
  return u4l_sub_ok(x, mag);
}

int u4l_add_delta(int x, int y) {
  int mag;
  if (u4l_add_delta_ok(x, y) == 0) {
    return 0;
  }
  if (y >= 0) {
    return x + y;
  }
  mag = 0 - y;
  return x - mag;
}
