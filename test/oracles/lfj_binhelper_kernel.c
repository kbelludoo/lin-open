/*
 * Pointer-free C11 kernel of LFJ Liquidity Book BinHelper leftover:
 * Q16 geometric getPriceFromId (CENTER=8, BASIS=10000) plus constant-sum
 * L = price * x + y * SCALE. Eligible for lin_from_c (no pointers, no
 * record types, no float, no host digest keys or 128-bit shl). Original C;
 * does not copy the upstream Solidity (hash-pinned elsewhere). Host
 * Q128 fixed-point exponentiation, 24-bit ids, 16-bit bin steps, token
 * transfers and REAL_ID_SHIFT=2^23 are not called.
 */
int lfbh_i64_max(void) {
  return 9223372036854775807;
}

int lfbh_scale(void) {
  return 65536;
}

int lfbh_center(void) {
  return 8;
}

int lfbh_basis(void) {
  return 10000;
}

int lfbh_id_max(void) {
  return 16;
}

int lfbh_binstep_max(void) {
  return 10000;
}

int lfbh_none_id(void) {
  return 17;
}

int lfbh_uint24_max(void) {
  return 16777215;
}

int lfbh_uint16_max(void) {
  return 65535;
}

int lfbh_real_id_shift(void) {
  return 8388608;
}

int lfbh_id_ok(int id) {
  if (id < 0) {
    return 0;
  }
  if (id > lfbh_id_max()) {
    return 0;
  }
  return 1;
}

int lfbh_binstep_ok(int bs) {
  if (bs < 0) {
    return 0;
  }
  if (bs > lfbh_binstep_max()) {
    return 0;
  }
  return 1;
}

int lfbh_get_base(int bs) {
  int prod;
  if (lfbh_binstep_ok(bs) == 0) {
    return 0;
  }
  if (bs == 0) {
    return lfbh_scale();
  }
  if (bs > lfbh_i64_max() / lfbh_scale()) {
    return 0;
  }
  prod = bs * lfbh_scale();
  return lfbh_scale() + (prod / lfbh_basis());
}

int lfbh_get_exponent(int id) {
  if (lfbh_id_ok(id) == 0) {
    return 0;
  }
  return id - lfbh_center();
}

int lfbh_qmul(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (b == 0) {
    return 0;
  }
  if (a > lfbh_i64_max() / b) {
    return 0;
  }
  return (a * b) / lfbh_scale();
}

int lfbh_qdiv(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b <= 0) {
    return 0;
  }
  if (a > lfbh_i64_max() / lfbh_scale()) {
    return 0;
  }
  return (a * lfbh_scale()) / b;
}

int lfbh_get_price(int id, int bs) {
  int base;
  int expn;
  int p;
  int i;
  int n;
  if (lfbh_id_ok(id) == 0) {
    return 0;
  }
  if (lfbh_binstep_ok(bs) == 0) {
    return 0;
  }
  base = lfbh_get_base(bs);
  if (base <= 0) {
    return 0;
  }
  expn = id - lfbh_center();
  p = lfbh_scale();
  i = 0;
  if (expn > 0) {
    n = expn;
    while (i < n) {
      p = lfbh_qmul(p, base);
      if (p == 0) {
        return 0;
      }
      i = i + 1;
    }
  }
  if (expn < 0) {
    n = 0 - expn;
    while (i < n) {
      p = lfbh_qdiv(p, base);
      if (p == 0) {
        return 0;
      }
      i = i + 1;
    }
  }
  return p;
}

int lfbh_get_id(int p, int bs) {
  int i;
  if (p <= 0) {
    return lfbh_none_id();
  }
  if (lfbh_binstep_ok(bs) == 0) {
    return lfbh_none_id();
  }
  i = 0;
  while (i <= lfbh_id_max()) {
    if (lfbh_get_price(i, bs) == p) {
      return i;
    }
    i = i + 1;
  }
  return lfbh_none_id();
}

int lfbh_get_liquidity(int x, int y, int price) {
  int px;
  int ys;
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (price <= 0) {
    return 0;
  }
  px = 0;
  ys = 0;
  if (x > 0) {
    if (price > lfbh_i64_max() / x) {
      return 0;
    }
    px = price * x;
  }
  if (y > 0) {
    if (y > lfbh_i64_max() / lfbh_scale()) {
      return 0;
    }
    ys = y * lfbh_scale();
    if (px > lfbh_i64_max() - ys) {
      return 0;
    }
  }
  return px + ys;
}

int lfbh_recon_ok(int id, int bs) {
  int p;
  int q;
  if (lfbh_id_ok(id) == 0) {
    return 0;
  }
  if (lfbh_binstep_ok(bs) == 0) {
    return 0;
  }
  p = lfbh_get_price(id, bs);
  if (p <= 0) {
    return 0;
  }
  if (lfbh_get_liquidity(1, 0, p) != p) {
    return 0;
  }
  if (lfbh_get_liquidity(0, 1, p) != lfbh_scale()) {
    return 0;
  }
  if (id == lfbh_center()) {
    if (p != lfbh_scale()) {
      return 0;
    }
  }
  if (bs == 10000) {
    q = lfbh_get_price(lfbh_center() + lfbh_center() - id, bs);
    if (lfbh_qmul(p, q) != lfbh_scale()) {
      return 0;
    }
  }
  return 1;
}
