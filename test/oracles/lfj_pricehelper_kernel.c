/*
 * Pointer-free C11 kernel of LFJ Liquidity Book PriceHelper leftover:
 * Q16 SCALE=65536, PRECISION=10000, CENTER=8, floor decimal to Q16 and
 * floor getIdFromPrice (largest id with getPrice(id)<=price).
 * Eligible for lin_from_c (no pointers, no record types, no float, no host
 * digest keys or 128-bit types). Original C; does not copy the upstream
 * Solidity (hash-pinned elsewhere). Host power, binary log, shift-div and
 * mul-shift are not called.
 */
int lfph_i64_max(void) {
  return 9223372036854775807;
}

int lfph_scale(void) {
  return 65536;
}

int lfph_scale_off(void) {
  return 16;
}

int lfph_precision(void) {
  return 10000;
}

int lfph_basis(void) {
  return 10000;
}

int lfph_center(void) {
  return 8;
}

int lfph_id_max(void) {
  return 16;
}

int lfph_none_id(void) {
  return 17;
}

int lfph_uint24_max(void) {
  return 16777215;
}

int lfph_uint16_max(void) {
  return 65535;
}

int lfph_id_ok(int id) {
  if (id < 0) {
    return 0;
  }
  if (id > lfph_id_max()) {
    return 0;
  }
  return 1;
}

int lfph_binstep_ok(int bs) {
  if (bs < 0) {
    return 0;
  }
  if (bs > lfph_basis()) {
    return 0;
  }
  return 1;
}

int lfph_dec_ok(int price) {
  if (price < 0) {
    return 0;
  }
  if (price > lfph_i64_max() / lfph_scale()) {
    return 0;
  }
  return 1;
}

int lfph_q16_ok(int q) {
  if (q < 0) {
    return 0;
  }
  if (q > lfph_i64_max() / lfph_precision()) {
    return 0;
  }
  return 1;
}

int lfph_get_base(int bs) {
  int prod;
  if (lfph_binstep_ok(bs) == 0) {
    return 0;
  }
  if (bs == 0) {
    return lfph_scale();
  }
  if (bs > lfph_i64_max() / lfph_scale()) {
    return 0;
  }
  prod = bs * lfph_scale();
  return lfph_scale() + (prod / lfph_basis());
}

int lfph_get_exponent(int id) {
  if (lfph_id_ok(id) == 0) {
    return 0;
  }
  return id - lfph_center();
}

int lfph_qmul(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b <= 0) {
    return 0;
  }
  if (a > lfph_i64_max() / b) {
    return 0;
  }
  return (a * b) / lfph_scale();
}

int lfph_qdiv(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b <= 0) {
    return 0;
  }
  if (a > lfph_i64_max() / lfph_scale()) {
    return 0;
  }
  return (a * lfph_scale()) / b;
}

int lfph_get_price(int id, int bs) {
  int base;
  int expn;
  int p;
  int i;
  int n;
  if (lfph_id_ok(id) == 0) {
    return 0;
  }
  if (lfph_binstep_ok(bs) == 0) {
    return 0;
  }
  base = lfph_get_base(bs);
  if (base <= 0) {
    return 0;
  }
  expn = id - lfph_center();
  p = lfph_scale();
  i = 0;
  if (expn > 0) {
    n = expn;
    while (i < n) {
      p = lfph_qmul(p, base);
      if (p == 0) {
        return 0;
      }
      i = i + 1;
    }
  }
  if (expn < 0) {
    n = 0 - expn;
    while (i < n) {
      p = lfph_qdiv(p, base);
      if (p == 0) {
        return 0;
      }
      i = i + 1;
    }
  }
  return p;
}

int lfph_get_id(int p, int bs) {
  int i;
  int pi;
  int best;
  int pmax;
  if (p <= 0) {
    return lfph_none_id();
  }
  if (bs <= 0) {
    return lfph_none_id();
  }
  if (lfph_binstep_ok(bs) == 0) {
    return lfph_none_id();
  }
  best = lfph_none_id();
  i = 0;
  while (i <= lfph_id_max()) {
    pi = lfph_get_price(i, bs);
    if (pi > 0) {
      if (pi <= p) {
        best = i;
      }
    }
    i = i + 1;
  }
  if (best == lfph_none_id()) {
    return lfph_none_id();
  }
  pmax = lfph_get_price(lfph_id_max(), bs);
  if (p > pmax) {
    return lfph_none_id();
  }
  return best;
}

int lfph_get_id_rem(int p, int bs) {
  int i;
  int pi;
  if (p <= 0) {
    return 0;
  }
  i = lfph_get_id(p, bs);
  if (i == lfph_none_id()) {
    return 0;
  }
  pi = lfph_get_price(i, bs);
  if (p < pi) {
    return 0;
  }
  return p - pi;
}

int lfph_dec_to_q16(int price) {
  if (lfph_dec_ok(price) == 0) {
    return 0;
  }
  return (price * lfph_scale()) / lfph_precision();
}

int lfph_dec_to_q16_rem(int price) {
  if (lfph_dec_ok(price) == 0) {
    return 0;
  }
  return (price * lfph_scale()) % lfph_precision();
}

int lfph_q16_to_dec(int q) {
  if (lfph_q16_ok(q) == 0) {
    return 0;
  }
  return (q * lfph_precision()) / lfph_scale();
}

int lfph_q16_to_dec_rem(int q) {
  if (lfph_q16_ok(q) == 0) {
    return 0;
  }
  return (q * lfph_precision()) % lfph_scale();
}

int lfph_recon_dec_ok(int d) {
  int q;
  int back;
  if (lfph_dec_ok(d) == 0) {
    return 0;
  }
  if (d == 0) {
    return 0;
  }
  q = lfph_dec_to_q16(d);
  back = lfph_q16_to_dec(q);
  if (back > d) {
    return 0;
  }
  if (d == lfph_precision()) {
    if (q != lfph_scale()) {
      return 0;
    }
    if (back != lfph_precision()) {
      return 0;
    }
  }
  return 1;
}

int lfph_recon_q16_ok(int q) {
  int d;
  int back;
  if (lfph_q16_ok(q) == 0) {
    return 0;
  }
  if (q == 0) {
    return 0;
  }
  d = lfph_q16_to_dec(q);
  back = lfph_dec_to_q16(d);
  if (back > q) {
    return 0;
  }
  if (q == lfph_scale()) {
    if (d != lfph_precision()) {
      return 0;
    }
    if (back != lfph_scale()) {
      return 0;
    }
  }
  return 1;
}

int lfph_recon_id_ok(int id, int bs) {
  int p;
  if (lfph_id_ok(id) == 0) {
    return 0;
  }
  if (bs <= 0) {
    return 0;
  }
  if (lfph_binstep_ok(bs) == 0) {
    return 0;
  }
  p = lfph_get_price(id, bs);
  if (p <= 0) {
    return 0;
  }
  if (lfph_get_id(p, bs) != id) {
    return 0;
  }
  if (lfph_get_id_rem(p, bs) != 0) {
    return 0;
  }
  return 1;
}
