/*
 * Pointer-free C11 kernel of LFJ Liquidity Book Uint128x128Math leftover:
 * Q16 SCALE=65536 binary exponent raise and exact-power-of-two binary log.
 * Eligible for lin_from_c (no pointers, no record types, no float, no host
 * digest keys or 128-bit types). Original C; does not copy the upstream
 * Solidity (hash-pinned elsewhere). Host libm power, binary log, Yul shr128
 * mul, BitMath msb and 129.127 conversion are not called.
 */
int lfx_i64_max(void) {
  return 9223372036854775807;
}

int lfx_scale(void) {
  return 65536;
}

int lfx_scale_off(void) {
  return 16;
}

int lfx_log_off(void) {
  return 15;
}

int lfx_ymax(void) {
  return 8;
}

int lfx_xmax(void) {
  return 16777216;
}

int lfx_two(void) {
  return 131072;
}

int lfx_half(void) {
  return 32768;
}

int lfx_x_ok(int x) {
  if (x <= 0) {
    return 0;
  }
  if (x > lfx_xmax()) {
    return 0;
  }
  return 1;
}

int lfx_y_ok(int y) {
  if (y < 0 - lfx_ymax()) {
    return 0;
  }
  if (y > lfx_ymax()) {
    return 0;
  }
  return 1;
}

int lfx_qmul(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b <= 0) {
    return 0;
  }
  if (a > lfx_i64_max() / b) {
    return 0;
  }
  return (a * b) / lfx_scale();
}

int lfx_qdiv(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b <= 0) {
    return 0;
  }
  if (a > lfx_i64_max() / lfx_scale()) {
    return 0;
  }
  return (a * lfx_scale()) / b;
}

int lfx_qdiv_rem(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b <= 0) {
    return 0;
  }
  if (a > lfx_i64_max() / lfx_scale()) {
    return 0;
  }
  return (a * lfx_scale()) % b;
}

int lfx_raise(int x, int y) {
  int absy;
  int invert;
  int result;
  int base;
  int expn;
  if (y == 0) {
    return lfx_scale();
  }
  if (lfx_x_ok(x) == 0) {
    return 0;
  }
  if (lfx_y_ok(y) == 0) {
    return 0;
  }
  invert = 0;
  absy = y;
  if (y < 0) {
    invert = 1;
    absy = 0 - y;
  }
  result = lfx_scale();
  base = x;
  expn = absy;
  while (expn > 0) {
    if (expn % 2 == 1) {
      result = lfx_qmul(result, base);
      if (result == 0) {
        return 0;
      }
    }
    expn = expn / 2;
    if (expn > 0) {
      base = lfx_qmul(base, base);
      if (base == 0) {
        return 0;
      }
    }
  }
  if (invert == 1) {
    if (result <= 0) {
      return 0;
    }
    return lfx_qdiv(lfx_scale(), result);
  }
  return result;
}

int lfx_blog_ok(int x) {
  int p;
  int k;
  if (x <= 1) {
    return 0;
  }
  if (x > lfx_xmax()) {
    return 0;
  }
  p = lfx_scale();
  k = 0;
  if (x == p) {
    return 1;
  }
  if (x > p) {
    while (p < x) {
      if (k >= lfx_ymax()) {
        return 0;
      }
      if (p > lfx_i64_max() / 2) {
        return 0;
      }
      p = p * 2;
      k = k + 1;
    }
    if (p != x) {
      return 0;
    }
    return 1;
  }
  while (p > x) {
    if (k <= 0 - lfx_ymax()) {
      return 0;
    }
    if (p % 2 != 0) {
      return 0;
    }
    p = p / 2;
    k = k - 1;
  }
  if (p != x) {
    return 0;
  }
  return 1;
}

int lfx_blog(int x) {
  int p;
  int k;
  if (lfx_blog_ok(x) == 0) {
    return 0;
  }
  p = lfx_scale();
  k = 0;
  if (x == p) {
    return 0;
  }
  if (x > p) {
    while (p < x) {
      p = p * 2;
      k = k + 1;
    }
    return k * lfx_scale();
  }
  while (p > x) {
    p = p / 2;
    k = k - 1;
  }
  return k * lfx_scale();
}

int lfx_recon_raise_ok(int x, int y) {
  int p;
  int inv;
  int prod;
  if (lfx_x_ok(x) == 0) {
    return 0;
  }
  if (lfx_y_ok(y) == 0) {
    return 0;
  }
  p = lfx_raise(x, y);
  if (p <= 0) {
    return 0;
  }
  inv = lfx_raise(x, 0 - y);
  if (inv <= 0) {
    return 0;
  }
  prod = lfx_qmul(p, inv);
  if (prod != lfx_scale()) {
    return 0;
  }
  return 1;
}

int lfx_recon_blog_ok(int k) {
  int x;
  int lg;
  if (lfx_y_ok(k) == 0) {
    return 0;
  }
  x = lfx_raise(lfx_two(), k);
  if (x <= 0) {
    return 0;
  }
  if (lfx_blog_ok(x) == 0) {
    return 0;
  }
  lg = lfx_blog(x);
  if (lg != k * lfx_scale()) {
    return 0;
  }
  if (lfx_raise(lfx_two(), k) != x) {
    return 0;
  }
  return 1;
}
