/*
 * Pointer-free C11 kernel of LFJ Liquidity Book SampleMath leftover:
 * four small fields packed as length + cid*256 + vol*16777216 +
 * life*1099511627776 on non-negative i64, floor weighted average of two
 * cumulatives, and checked cum+value*dt. Eligible for lin_from_c (no
 * pointers, no record types, no float, no host digest keys or 128-bit
 * shl). Original C; does not copy the upstream Solidity (hash-pinned
 * elsewhere). Host inline machine code and wide host integers are not
 * called.
 */
int lfsamp_i64_max(void) {
  return 9223372036854775807;
}

int lfsamp_pow_id(void) {
  return 256;
}

int lfsamp_pow_vol(void) {
  return 16777216;
}

int lfsamp_pow_life(void) {
  return 1099511627776;
}

int lfsamp_mask_len(void) {
  return 255;
}

int lfsamp_mask_id(void) {
  return 65535;
}

int lfsamp_mask_life(void) {
  return 255;
}

int lfsamp_packed_max(void) {
  return 281474976710655;
}

int lfsamp_mul_ok(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (b == 0) {
    return 1;
  }
  if (a > lfsamp_i64_max() / b) {
    return 0;
  }
  return 1;
}

int lfsamp_len_ok(int x) {
  if (x < 0) {
    return 0;
  }
  if (x > lfsamp_mask_len()) {
    return 0;
  }
  return 1;
}

int lfsamp_id_ok(int x) {
  if (x < 0) {
    return 0;
  }
  if (x > lfsamp_mask_id()) {
    return 0;
  }
  return 1;
}

int lfsamp_encode_ok(int length, int cid, int vol, int life) {
  if (lfsamp_len_ok(length) == 0) {
    return 0;
  }
  if (lfsamp_id_ok(cid) == 0) {
    return 0;
  }
  if (lfsamp_id_ok(vol) == 0) {
    return 0;
  }
  if (lfsamp_len_ok(life) == 0) {
    return 0;
  }
  return 1;
}

int lfsamp_encode(int length, int cid, int vol, int life) {
  if (lfsamp_encode_ok(length, cid, vol, life) == 0) {
    return 0;
  }
  return length + (cid * lfsamp_pow_id()) + (vol * lfsamp_pow_vol()) + (life * lfsamp_pow_life());
}

int lfsamp_packed_ok(int z) {
  if (z < 0) {
    return 0;
  }
  if (z > lfsamp_packed_max()) {
    return 0;
  }
  return 1;
}

int lfsamp_life(int z) {
  if (lfsamp_packed_ok(z) == 0) {
    return 0;
  }
  return z / lfsamp_pow_life();
}

int lfsamp_vol(int z) {
  int rest;
  if (lfsamp_packed_ok(z) == 0) {
    return 0;
  }
  rest = z - (lfsamp_life(z) * lfsamp_pow_life());
  return rest / lfsamp_pow_vol();
}

int lfsamp_cid(int z) {
  int rest;
  if (lfsamp_packed_ok(z) == 0) {
    return 0;
  }
  rest = z - (lfsamp_life(z) * lfsamp_pow_life());
  rest = rest - (lfsamp_vol(z) * lfsamp_pow_vol());
  return rest / lfsamp_pow_id();
}

int lfsamp_length(int z) {
  int rest;
  if (lfsamp_packed_ok(z) == 0) {
    return 0;
  }
  rest = z - (lfsamp_life(z) * lfsamp_pow_life());
  rest = rest - (lfsamp_vol(z) * lfsamp_pow_vol());
  rest = rest - (lfsamp_cid(z) * lfsamp_pow_id());
  return rest;
}

int lfsamp_recon_ok(int length, int cid, int vol, int life) {
  int z;
  if (lfsamp_encode_ok(length, cid, vol, life) == 0) {
    return 0;
  }
  z = lfsamp_encode(length, cid, vol, life);
  if (lfsamp_length(z) != length) {
    return 0;
  }
  if (lfsamp_cid(z) != cid) {
    return 0;
  }
  if (lfsamp_vol(z) != vol) {
    return 0;
  }
  if (lfsamp_life(z) != life) {
    return 0;
  }
  return 1;
}

int lfsamp_wavg_ok(int c1, int c2, int w1, int w2) {
  if (lfsamp_id_ok(c1) == 0) {
    return 0;
  }
  if (lfsamp_id_ok(c2) == 0) {
    return 0;
  }
  if (lfsamp_id_ok(w1) == 0) {
    return 0;
  }
  if (lfsamp_id_ok(w2) == 0) {
    return 0;
  }
  if (lfsamp_mul_ok(c1, w1) == 0) {
    return 0;
  }
  if (lfsamp_mul_ok(c2, w2) == 0) {
    return 0;
  }
  if (w1 > lfsamp_i64_max() - w2) {
    return 0;
  }
  return 1;
}

int lfsamp_wavg(int c1, int c2, int w1, int w2) {
  int p1;
  int p2;
  int tw;
  if (lfsamp_wavg_ok(c1, c2, w1, w2) == 0) {
    return 0;
  }
  if (w2 == 0) {
    return c1;
  }
  if (w1 == 0) {
    return c2;
  }
  p1 = c1 * w1;
  p2 = c2 * w2;
  tw = w1 + w2;
  if (p1 > lfsamp_i64_max() - p2) {
    return 0;
  }
  return (p1 + p2) / tw;
}

int lfsamp_wavg_rem(int c1, int c2, int w1, int w2) {
  int p1;
  int p2;
  int tw;
  int avg;
  if (lfsamp_wavg_ok(c1, c2, w1, w2) == 0) {
    return 0;
  }
  if (w2 == 0) {
    return 0;
  }
  if (w1 == 0) {
    return 0;
  }
  p1 = c1 * w1;
  p2 = c2 * w2;
  tw = w1 + w2;
  if (p1 > lfsamp_i64_max() - p2) {
    return 0;
  }
  avg = (p1 + p2) / tw;
  return (p1 + p2) - (avg * tw);
}

int lfsamp_wavg_recon_ok(int c1, int c2, int w1, int w2) {
  int avg;
  int rem;
  int tw;
  if (lfsamp_wavg_ok(c1, c2, w1, w2) == 0) {
    return 0;
  }
  if (w1 == 0) {
    return 1;
  }
  if (w2 == 0) {
    return 1;
  }
  avg = lfsamp_wavg(c1, c2, w1, w2);
  rem = lfsamp_wavg_rem(c1, c2, w1, w2);
  tw = w1 + w2;
  if ((avg * tw) + rem != (c1 * w1) + (c2 * w2)) {
    return 0;
  }
  if (rem < 0) {
    return 0;
  }
  if (rem >= tw) {
    return 0;
  }
  return 1;
}

int lfsamp_update_ok(int cum, int value, int dt) {
  int delta;
  if (lfsamp_id_ok(cum) == 0) {
    return 0;
  }
  if (lfsamp_id_ok(value) == 0) {
    return 0;
  }
  if (lfsamp_id_ok(dt) == 0) {
    return 0;
  }
  if (lfsamp_mul_ok(value, dt) == 0) {
    return 0;
  }
  delta = value * dt;
  if (cum > lfsamp_mask_id() - delta) {
    return 0;
  }
  return 1;
}

int lfsamp_update(int cum, int value, int dt) {
  if (lfsamp_update_ok(cum, value, dt) == 0) {
    return 0;
  }
  return cum + (value * dt);
}

int lfsamp_last_ok(int life, int created) {
  if (lfsamp_len_ok(life) == 0) {
    return 0;
  }
  if (lfsamp_len_ok(created) == 0) {
    return 0;
  }
  if (life > lfsamp_i64_max() - created) {
    return 0;
  }
  return 1;
}

int lfsamp_last(int life, int created) {
  if (lfsamp_last_ok(life, created) == 0) {
    return 0;
  }
  return life + created;
}
