/*
 * Pointer-free C11 kernel of LFJ Liquidity Book Uint256x256Math leftover:
 * Q16 SCALE=65536 floor/ceil(x*y/2^16) and floor/ceil(x*2^16/d) plus integer
 * sqrt. Eligible for lin_from_c (no pointers, no record types, no float, no
 * host digest keys or 128-bit types). Original C; does not copy the upstream
 * Solidity (hash-pinned elsewhere). Host Yul remainder-product CRT, not(0),
 * BitMath msb and offset 128 are not called.
 */
int lx2_i64_max(void) {
  return 9223372036854775807;
}

int lx2_scale(void) {
  return 65536;
}

int lx2_scale_off(void) {
  return 16;
}

int lx2_xmax(void) {
  return 16777216;
}

int lx2_xy_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (x > lx2_xmax()) {
    return 0;
  }
  if (y > lx2_xmax()) {
    return 0;
  }
  if (y == 0) {
    return 1;
  }
  if (x > lx2_i64_max() / y) {
    return 0;
  }
  return 1;
}

int lx2_sd_ok(int x, int d) {
  if (x < 0) {
    return 0;
  }
  if (d <= 0) {
    return 0;
  }
  if (x > lx2_xmax()) {
    return 0;
  }
  if (x > lx2_i64_max() / lx2_scale()) {
    return 0;
  }
  return 1;
}

int lx2_mul_shift_down(int x, int y) {
  if (lx2_xy_ok(x, y) == 0) {
    return 0;
  }
  return (x * y) / lx2_scale();
}

int lx2_mul_shift_rem(int x, int y) {
  if (lx2_xy_ok(x, y) == 0) {
    return 0;
  }
  return (x * y) % lx2_scale();
}

int lx2_mul_shift_up(int x, int y) {
  int d;
  int r;
  if (lx2_xy_ok(x, y) == 0) {
    return 0;
  }
  d = (x * y) / lx2_scale();
  r = (x * y) % lx2_scale();
  if (r == 0) {
    return d;
  }
  if (d == lx2_i64_max()) {
    return 0;
  }
  return d + 1;
}

int lx2_shift_div_down(int x, int d) {
  if (lx2_sd_ok(x, d) == 0) {
    return 0;
  }
  return (x * lx2_scale()) / d;
}

int lx2_shift_div_rem(int x, int d) {
  if (lx2_sd_ok(x, d) == 0) {
    return 0;
  }
  return (x * lx2_scale()) % d;
}

int lx2_shift_div_up(int x, int d) {
  int q;
  int r;
  if (lx2_sd_ok(x, d) == 0) {
    return 0;
  }
  q = (x * lx2_scale()) / d;
  r = (x * lx2_scale()) % d;
  if (r == 0) {
    return q;
  }
  if (q == lx2_i64_max()) {
    return 0;
  }
  return q + 1;
}

int lx2_sqrt(int x) {
  int z;
  int y;
  if (x < 0) {
    return 0;
  }
  if (x > lx2_xmax()) {
    return 0;
  }
  if (x == 0) {
    return 0;
  }
  z = x;
  y = (x + 1) / 2;
  while (y < z) {
    z = y;
    if (z == 0) {
      return 0;
    }
    y = (x / z + z) / 2;
  }
  return z;
}

int lx2_recon_ms_ok(int x, int y) {
  int d;
  int r;
  int u;
  if (lx2_xy_ok(x, y) == 0) {
    return 0;
  }
  d = lx2_mul_shift_down(x, y);
  r = lx2_mul_shift_rem(x, y);
  if (d > lx2_i64_max() / lx2_scale()) {
    return 0;
  }
  if (d * lx2_scale() + r != x * y) {
    return 0;
  }
  u = lx2_mul_shift_up(x, y);
  if (r == 0) {
    if (u != d) {
      return 0;
    }
  }
  if (r != 0) {
    if (u != d + 1) {
      return 0;
    }
  }
  return 1;
}

int lx2_recon_sd_ok(int x, int d) {
  int q;
  int r;
  int u;
  if (lx2_sd_ok(x, d) == 0) {
    return 0;
  }
  q = lx2_shift_div_down(x, d);
  r = lx2_shift_div_rem(x, d);
  if (q > lx2_i64_max() / d) {
    return 0;
  }
  if (q * d + r != x * lx2_scale()) {
    return 0;
  }
  u = lx2_shift_div_up(x, d);
  if (r == 0) {
    if (u != q) {
      return 0;
    }
  }
  if (r != 0) {
    if (u != q + 1) {
      return 0;
    }
  }
  return 1;
}

int lx2_recon_sqrt_ok(int x) {
  int s;
  int np;
  if (x < 0) {
    return 0;
  }
  if (x > lx2_xmax()) {
    return 0;
  }
  s = lx2_sqrt(x);
  if (x == 0) {
    if (s != 0) {
      return 0;
    }
    return 1;
  }
  if (s <= 0) {
    return 0;
  }
  if (s > lx2_i64_max() / s) {
    return 0;
  }
  if (s * s > x) {
    return 0;
  }
  np = s + 1;
  if (np > 0) {
    if (np <= lx2_i64_max() / np) {
      if (np * np <= x) {
        return 0;
      }
    }
  }
  return 1;
}
