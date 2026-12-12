/*
 * Pointer-free C11 kernel of Uniswap v4 TickMath maxUsableTick /
 * minUsableTick plus specified Q16 leftover sqrt-price for |tick|<=16.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host count-leading-zeros, no libm). Original C; does not copy
 * TickMath.sol (hash-pinned elsewhere). Host inline machine code and
 * wide host integers are not called.
 */
int u4tm_min_tick(void) {
  return 0 - 887272;
}

int u4tm_max_tick(void) {
  return 887272;
}

int u4tm_min_spacing(void) {
  return 1;
}

int u4tm_max_spacing(void) {
  return 32767;
}

int u4tm_q16_one(void) {
  return 65536;
}

int u4tm_leftover_abs(void) {
  return 16;
}

int u4tm_spacing_ok(int spacing) {
  if (spacing < 1) {
    return 0;
  }
  if (spacing > 32767) {
    return 0;
  }
  return 1;
}

int u4tm_tick_ok(int tick) {
  if (tick < 0 - 887272) {
    return 0;
  }
  if (tick > 887272) {
    return 0;
  }
  return 1;
}

int u4tm_abs_tick(int tick) {
  if (u4tm_tick_ok(tick) == 0) {
    return 0;
  }
  if (tick >= 0) {
    return tick;
  }
  return 0 - tick;
}

int u4tm_trunc_div(int a, int b) {
  if (b <= 0) {
    return 0;
  }
  if (a >= 0) {
    return a / b;
  }
  return 0 - ((0 - a) / b);
}

int u4tm_max_usable_ok(int spacing) {
  return u4tm_spacing_ok(spacing);
}

int u4tm_max_usable(int spacing) {
  int q;
  if (u4tm_max_usable_ok(spacing) == 0) {
    return 0;
  }
  q = u4tm_trunc_div(887272, spacing);
  return q * spacing;
}

int u4tm_min_usable_ok(int spacing) {
  return u4tm_spacing_ok(spacing);
}

int u4tm_min_usable(int spacing) {
  int q;
  if (u4tm_min_usable_ok(spacing) == 0) {
    return 0;
  }
  q = u4tm_trunc_div(0 - 887272, spacing);
  return q * spacing;
}

int u4tm_pow2(int r) {
  int v;
  int k;
  if (r < 0) {
    return 0;
  }
  if (r > 4) {
    return 0;
  }
  v = 1;
  k = 0;
  while (k < r) {
    v = v * 2;
    k = k + 1;
  }
  return v;
}

int u4tm_bit(int x, int i) {
  int d;
  int q;
  if (x < 0) {
    return 0;
  }
  d = u4tm_pow2(i);
  if (d == 0) {
    return 0;
  }
  q = x / d;
  return q - (q / 2) * 2;
}

int u4tm_magic(int i) {
  if (i == 0) {
    return 65533;
  }
  if (i == 1) {
    return 65529;
  }
  if (i == 2) {
    return 65523;
  }
  if (i == 3) {
    return 65510;
  }
  if (i == 4) {
    return 65484;
  }
  return 0;
}

int u4tm_sqrt_ok(int tick) {
  int a;
  if (u4tm_tick_ok(tick) == 0) {
    return 0;
  }
  a = tick;
  if (a < 0) {
    a = 0 - a;
  }
  if (a > 16) {
    return 0;
  }
  return 1;
}

int u4tm_sqrt_price(int tick) {
  int a;
  int price;
  int i;
  if (u4tm_sqrt_ok(tick) == 0) {
    return 0;
  }
  a = tick;
  if (a < 0) {
    a = 0 - a;
  }
  price = 65536;
  if (u4tm_bit(a, 0) == 1) {
    price = 65533;
  }
  i = 1;
  while (i <= 4) {
    if (u4tm_bit(a, i) == 1) {
      price = (price * u4tm_magic(i)) / 65536;
    }
    i = i + 1;
  }
  if (tick > 0) {
    price = (65536 * 65536 + price - 1) / price;
  }
  return price;
}

int u4tm_tick_at_ok(int price) {
  int lo;
  int hi;
  if (price <= 0) {
    return 0;
  }
  lo = u4tm_sqrt_price(0 - 16);
  hi = u4tm_sqrt_price(16);
  if (price < lo) {
    return 0;
  }
  if (price >= hi) {
    return 0;
  }
  return 1;
}

int u4tm_tick_at_sqrt(int price) {
  int t;
  if (u4tm_tick_at_ok(price) == 0) {
    return 0;
  }
  t = 16;
  while (t >= 0 - 16) {
    if (u4tm_sqrt_price(t) <= price) {
      return t;
    }
    t = t - 1;
  }
  return 0;
}
