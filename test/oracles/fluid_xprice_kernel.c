/*
 * Pointer-free C11 kernel of Fluid LiquidityCalcs.calcExchangePrices.
 * Eligible for lin_from_c (no pointers, no record types, no float, no goto, no wide int).
 * Original C; does not copy liquidityCalcs.sol (hash-pinned elsewhere).
 * Prices, borrow rate, fee, utilization, dt and ratios are arguments;
 * packed storage words, host clock and compact-mantissa helpers are not called.
 */
int flx_u_lt(int a, int b) {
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

int flx_add_ok(int x, int y) {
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
  if (flx_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int flx_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (flx_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int flx_mul_ok(int x, int y) {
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

int flx_add(int x, int y) {
  if (flx_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int flx_sub(int x, int y) {
  if (flx_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int flx_mul(int x, int y) {
  if (flx_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int flx_div(int a, int d) {
  if (d <= 0) {
    return 0;
  }
  if (a < 0) {
    return 0;
  }
  return a / d;
}

int flx_ceil_div(int a, int d) {
  int t;
  if (d <= 0) {
    return 0;
  }
  if (a < 0) {
    return 0;
  }
  t = d - 1;
  if (flx_add_ok(a, t) == 0) {
    return 0;
  }
  return (a + t) / d;
}

int flx_four(void) {
  return 10000;
}

int flx_year(void) {
  return 31536000;
}

int flx_den(void) {
  return flx_mul(flx_year(), flx_four());
}

int flx_borrow_xprice(int price, int rate, int dt) {
  int p1;
  int p2;
  int den;
  int inc;
  if (price <= 0) {
    return 0;
  }
  if (rate < 0) {
    return 0;
  }
  if (dt < 0) {
    return 0;
  }
  if (rate == 0) {
    return price;
  }
  if (dt == 0) {
    return price;
  }
  if (flx_mul_ok(price, rate) == 0) {
    return 0;
  }
  p1 = price * rate;
  if (flx_mul_ok(p1, dt) == 0) {
    return 0;
  }
  p2 = p1 * dt;
  den = flx_den();
  if (den == 0) {
    return 0;
  }
  inc = flx_ceil_div(p2, den);
  return flx_add(price, inc);
}

int flx_ratio_yield(int util, int sratio) {
  int inner;
  if (util < 0) {
    return 0;
  }
  if (util > flx_four()) {
    return 0;
  }
  if (sratio < 0) {
    return 0;
  }
  if (sratio >= flx_four()) {
    return 0;
  }
  inner = flx_add(flx_four(), sratio);
  if (flx_mul_ok(util, inner) == 0) {
    return 0;
  }
  return flx_div(util * inner, flx_four());
}

int flx_borrow_paying(int bratio) {
  int den;
  int part;
  if (bratio < 0) {
    return 0;
  }
  if (bratio >= flx_four()) {
    return 0;
  }
  den = flx_add(flx_four(), bratio);
  if (den == 0) {
    return 0;
  }
  if (flx_mul_ok(bratio, flx_four()) == 0) {
    return 0;
  }
  part = flx_div(bratio * flx_four(), den);
  return flx_sub(flx_four(), part);
}

int flx_supply_rate(int rate, int fee, int util, int sratio, int bratio) {
  int ry;
  int bp;
  int t;
  int n;
  int net;
  int n2;
  int n3;
  if (rate < 0) {
    return 0;
  }
  if (fee < 0) {
    return 0;
  }
  if (fee > flx_four()) {
    return 0;
  }
  ry = flx_ratio_yield(util, sratio);
  bp = flx_borrow_paying(bratio);
  if (ry == 0) {
    return 0;
  }
  if (bp == 0) {
    return 0;
  }
  if (flx_mul_ok(ry, bp) == 0) {
    return 0;
  }
  t = flx_div(ry * bp, flx_four());
  if (flx_mul_ok(rate, t) == 0) {
    return 0;
  }
  n = rate * t;
  net = flx_sub(flx_four(), fee);
  if (flx_mul_ok(n, net) == 0) {
    return 0;
  }
  n2 = n * net;
  n3 = flx_div(n2, flx_four());
  return flx_div(n3, flx_four());
}

int flx_supply_xprice(int price, int rate, int fee, int util, int dt, int sratio, int bratio) {
  int sr;
  int p1;
  int p2;
  int den;
  int inc;
  if (price <= 0) {
    return 0;
  }
  if (rate < 0) {
    return 0;
  }
  if (dt < 0) {
    return 0;
  }
  if (sratio < 0) {
    return 0;
  }
  if (bratio < 0) {
    return 0;
  }
  if (sratio >= flx_four()) {
    return 0;
  }
  if (bratio >= flx_four()) {
    return 0;
  }
  if (fee < 0) {
    return 0;
  }
  if (fee > flx_four()) {
    return 0;
  }
  if (rate == 0) {
    return price;
  }
  if (dt == 0) {
    return price;
  }
  sr = flx_supply_rate(rate, fee, util, sratio, bratio);
  if (sr == 0) {
    return price;
  }
  if (flx_mul_ok(price, sr) == 0) {
    return 0;
  }
  p1 = price * sr;
  if (flx_mul_ok(p1, dt) == 0) {
    return 0;
  }
  p2 = p1 * dt;
  den = flx_den();
  if (den == 0) {
    return 0;
  }
  inc = flx_div(p2, den);
  return flx_add(price, inc);
}
