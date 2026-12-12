/*
 * Pointer-free C11 kernel of Uniswap v4 FullMath.mulDiv /
 * mulDivRoundingUp as a specified uint64-scale leftover: floor(a*b/d)
 * and ceil(a*b/d) with int overflow fail-close.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host 512-bit CRT). Original C; does not copy FullMath.sol
 * (hash-pinned elsewhere). Host inline machine code and wide
 * host integers are not called.
 */
int u4fm_i64_max(void) {
  return 9223372036854775807;
}

int u4fm_fee_scale(void) {
  return 1000000;
}

int u4fm_mul_ok(int a, int b) {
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

int u4fm_muldiv_ok(int a, int b, int d) {
  if (d <= 0) {
    return 0;
  }
  if (u4fm_mul_ok(a, b) == 0) {
    return 0;
  }
  return 1;
}

int u4fm_muldiv(int a, int b, int d) {
  if (u4fm_muldiv_ok(a, b, d) == 0) {
    return 0;
  }
  return (a * b) / d;
}

int u4fm_prod_rem(int a, int b, int d) {
  int q;
  if (u4fm_muldiv_ok(a, b, d) == 0) {
    return 0;
  }
  q = (a * b) / d;
  return (a * b) - q * d;
}

int u4fm_muldiv_up_ok(int a, int b, int d) {
  int q;
  int r;
  if (u4fm_muldiv_ok(a, b, d) == 0) {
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

int u4fm_muldiv_up(int a, int b, int d) {
  int q;
  int r;
  if (u4fm_muldiv_up_ok(a, b, d) == 0) {
    return 0;
  }
  q = (a * b) / d;
  r = (a * b) - q * d;
  if (r > 0) {
    return q + 1;
  }
  return q;
}

int u4fm_fee_floor(int amount, int pips) {
  return u4fm_muldiv(amount, pips, 1000000);
}

int u4fm_fee_ceil(int amount, int pips) {
  return u4fm_muldiv_up(amount, pips, 1000000);
}
