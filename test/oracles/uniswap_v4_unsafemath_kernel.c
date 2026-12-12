/*
 * Pointer-free C11 kernel of Uniswap v4 UnsafeMath.divRoundingUp /
 * simpleMulDiv as a specified uint64-scale leftover: ceil(x/y) via
 * remainder and floor(a*b/d) with int overflow fail-close.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host wrapping product). Original C; does not copy
 * UnsafeMath.sol (hash-pinned elsewhere). Host inline machine code and
 * wide host integers are not called.
 */
int u4um_i64_max(void) {
  return 9223372036854775807;
}

int u4um_fee_scale(void) {
  return 1000000;
}

int u4um_divup_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y <= 0) {
    return 0;
  }
  return 1;
}

int u4um_floor_div(int x, int y) {
  if (u4um_divup_ok(x, y) == 0) {
    return 0;
  }
  return x / y;
}

int u4um_rem(int x, int y) {
  int q;
  if (u4um_divup_ok(x, y) == 0) {
    return 0;
  }
  q = x / y;
  return x - q * y;
}

int u4um_divup(int x, int y) {
  int q;
  int r;
  if (u4um_divup_ok(x, y) == 0) {
    return 0;
  }
  q = x / y;
  r = x - q * y;
  if (r > 0) {
    return q + 1;
  }
  return q;
}

int u4um_mul_ok(int a, int b) {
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

int u4um_muldiv_ok(int a, int b, int d) {
  if (d <= 0) {
    return 0;
  }
  if (u4um_mul_ok(a, b) == 0) {
    return 0;
  }
  return 1;
}

int u4um_muldiv(int a, int b, int d) {
  if (u4um_muldiv_ok(a, b, d) == 0) {
    return 0;
  }
  return (a * b) / d;
}

int u4um_fee(int amount, int pips) {
  return u4um_muldiv(amount, pips, 1000000);
}
