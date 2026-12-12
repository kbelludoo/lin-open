/*
 * Pointer-free C11 kernel of Uniswap v4 TickBitmap compress / position /
 * flipTick / nextInitializedTickWithinOneWord (uint64-scale, 63-bit words).
 * Eligible for lin_from_c (no pointers, no record types, no float, no goto,
 * no wide int, no inline machine code, no host count-leading-zeros builtins).
 * Original C; does not copy TickBitmap.sol (hash-pinned elsewhere). Word is
 * an argument; host inline machine code, contract storage and hash slots
 * are not called.
 */
int u4tb_pow2(int r) {
  int v;
  int k;
  if (r < 0) {
    return 0;
  }
  if (r > 62) {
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

int u4tb_msb(int x) {
  int w;
  int r;
  if (x <= 0) {
    return 0;
  }
  w = x;
  r = 0;
  if (w >= 4294967296) {
    w = w / 4294967296;
    r = r + 32;
  }
  if (w >= 65536) {
    w = w / 65536;
    r = r + 16;
  }
  if (w >= 256) {
    w = w / 256;
    r = r + 8;
  }
  if (w >= 16) {
    w = w / 16;
    r = r + 4;
  }
  if (w >= 4) {
    w = w / 4;
    r = r + 2;
  }
  if (w >= 2) {
    r = r + 1;
  }
  return r;
}

int u4tb_lsb(int x) {
  int w;
  int r;
  int q;
  if (x <= 0) {
    return 0;
  }
  w = x;
  r = 0;
  q = w / 4294967296;
  if (q * 4294967296 == w) {
    w = q;
    r = r + 32;
  }
  q = w / 65536;
  if (q * 65536 == w) {
    w = q;
    r = r + 16;
  }
  q = w / 256;
  if (q * 256 == w) {
    w = q;
    r = r + 8;
  }
  q = w / 16;
  if (q * 16 == w) {
    w = q;
    r = r + 4;
  }
  q = w / 4;
  if (q * 4 == w) {
    w = q;
    r = r + 2;
  }
  q = w / 2;
  if (q * 2 == w) {
    r = r + 1;
  }
  return r;
}

int u4tb_word_ok(int word) {
  if (word < 0) {
    return 0;
  }
  return 1;
}

int u4tb_spacing_ok(int spacing) {
  if (spacing <= 0) {
    return 0;
  }
  return 1;
}

int u4tb_tick_ok(int tick) {
  if (tick < 0 - 9223372036854775807) {
    return 0;
  }
  return 1;
}

int u4tb_floor_div(int a, int b) {
  int q;
  if (u4tb_spacing_ok(b) == 0) {
    return 0;
  }
  if (u4tb_tick_ok(a) == 0) {
    return 0;
  }
  if (a >= 0) {
    return a / b;
  }
  q = 0 - ((0 - a) / b);
  if (q * b == a) {
    return q;
  }
  return q - 1;
}

int u4tb_floor_mod(int a, int b) {
  int q;
  if (u4tb_spacing_ok(b) == 0) {
    return 0;
  }
  if (u4tb_tick_ok(a) == 0) {
    return 0;
  }
  q = u4tb_floor_div(a, b);
  return a - q * b;
}

int u4tb_compress_ok(int tick, int spacing) {
  if (u4tb_spacing_ok(spacing) == 0) {
    return 0;
  }
  if (u4tb_tick_ok(tick) == 0) {
    return 0;
  }
  return 1;
}

int u4tb_compress(int tick, int spacing) {
  if (u4tb_compress_ok(tick, spacing) == 0) {
    return 0;
  }
  return u4tb_floor_div(tick, spacing);
}

int u4tb_word_pos(int compressed) {
  if (u4tb_tick_ok(compressed) == 0) {
    return 0;
  }
  return u4tb_floor_div(compressed, 63);
}

int u4tb_bit_pos(int compressed) {
  int wp;
  if (u4tb_tick_ok(compressed) == 0) {
    return 0;
  }
  wp = u4tb_floor_div(compressed, 63);
  return compressed - wp * 63;
}

int u4tb_mask_lte(int bit_pos) {
  if (bit_pos < 0) {
    return 0;
  }
  if (bit_pos > 62) {
    return 0;
  }
  if (bit_pos == 62) {
    return 9223372036854775807;
  }
  return u4tb_pow2(bit_pos + 1) - 1;
}

int u4tb_mask_gt(int bit_pos) {
  if (bit_pos < 0) {
    return 0;
  }
  if (bit_pos > 62) {
    return 0;
  }
  return 9223372036854775807 - u4tb_pow2(bit_pos) + 1;
}

int u4tb_mul_ok(int a, int b) {
  int lim;
  int nlim;
  if (b <= 0) {
    return 0;
  }
  if (a == 0) {
    return 1;
  }
  lim = 9223372036854775807 / b;
  if (a > lim) {
    return 0;
  }
  nlim = 0 - lim;
  if (a < nlim) {
    return 0;
  }
  return 1;
}

int u4tb_flip_ok(int word, int tick, int spacing) {
  if (u4tb_word_ok(word) == 0) {
    return 0;
  }
  if (u4tb_compress_ok(tick, spacing) == 0) {
    return 0;
  }
  if (u4tb_floor_mod(tick, spacing) != 0) {
    return 0;
  }
  return 1;
}

int u4tb_flip(int word, int tick, int spacing) {
  int c;
  int bp;
  int mask;
  if (u4tb_flip_ok(word, tick, spacing) == 0) {
    return 0;
  }
  c = u4tb_floor_div(tick, spacing);
  bp = u4tb_bit_pos(c);
  mask = u4tb_pow2(bp);
  return word ^ mask;
}

int u4tb_next_ok(int word, int tick, int spacing, int lte) {
  int c;
  int bp;
  int masked;
  int nc;
  int c2;
  int bp2;
  int masked2;
  int nc3;
  int nc4;
  if (u4tb_word_ok(word) == 0) {
    return 0;
  }
  if (u4tb_compress_ok(tick, spacing) == 0) {
    return 0;
  }
  if (lte != 0) {
    if (lte != 1) {
      return 0;
    }
  }
  c = u4tb_floor_div(tick, spacing);
  if (lte == 1) {
    bp = u4tb_bit_pos(c);
    masked = word & u4tb_mask_lte(bp);
    if (masked != 0) {
      nc = c - (bp - u4tb_msb(masked));
      return u4tb_mul_ok(nc, spacing);
    }
    return u4tb_mul_ok(c - bp, spacing);
  }
  if (c == 9223372036854775807) {
    return 0;
  }
  c2 = c + 1;
  bp2 = u4tb_bit_pos(c2);
  masked2 = word & u4tb_mask_gt(bp2);
  if (masked2 != 0) {
    nc3 = c2 + (u4tb_lsb(masked2) - bp2);
    return u4tb_mul_ok(nc3, spacing);
  }
  nc4 = c2 + (62 - bp2);
  return u4tb_mul_ok(nc4, spacing);
}

int u4tb_next(int word, int tick, int spacing, int lte) {
  int c;
  int bp;
  int masked;
  int nc;
  int c2;
  int bp2;
  int masked2;
  int nc3;
  if (u4tb_next_ok(word, tick, spacing, lte) == 0) {
    return 0;
  }
  c = u4tb_floor_div(tick, spacing);
  if (lte == 1) {
    bp = u4tb_bit_pos(c);
    masked = word & u4tb_mask_lte(bp);
    if (masked != 0) {
      nc = c - (bp - u4tb_msb(masked));
      return nc * spacing;
    }
    return (c - bp) * spacing;
  }
  c2 = c + 1;
  bp2 = u4tb_bit_pos(c2);
  masked2 = word & u4tb_mask_gt(bp2);
  if (masked2 != 0) {
    nc3 = c2 + (u4tb_lsb(masked2) - bp2);
    return nc3 * spacing;
  }
  return (c2 + (62 - bp2)) * spacing;
}

int u4tb_next_init(int word, int tick, int spacing, int lte) {
  int c;
  int bp;
  int masked;
  int c2;
  int bp2;
  int masked2;
  if (u4tb_next_ok(word, tick, spacing, lte) == 0) {
    return 0;
  }
  c = u4tb_floor_div(tick, spacing);
  if (lte == 1) {
    bp = u4tb_bit_pos(c);
    masked = word & u4tb_mask_lte(bp);
    if (masked != 0) {
      return 1;
    }
    return 0;
  }
  c2 = c + 1;
  bp2 = u4tb_bit_pos(c2);
  masked2 = word & u4tb_mask_gt(bp2);
  if (masked2 != 0) {
    return 1;
  }
  return 0;
}
