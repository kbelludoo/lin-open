/*
 * Pointer-free C11 kernel of LFJ Liquidity Book packed-half leftover:
 * two uint16 halves packed as x1 + x2*65536 on non-negative i64, per-half
 * checked add/sub, and floor(half*m/10000) with m<=10000. Eligible for
 * lin_from_c (no pointers, no record types, no float, no host digest keys
 * or 128-bit shl). Original C; does not copy the upstream Solidity
 * (hash-pinned elsewhere). Host inline machine code and wide host integers
 * are not called.
 */
int lfjpack_i64_max(void) {
  return 9223372036854775807;
}

int lfjpack_offset(void) {
  return 65536;
}

int lfjpack_mask(void) {
  return 65535;
}

int lfjpack_bps(void) {
  return 10000;
}

int lfjpack_packed_max(void) {
  return 4294967295;
}

int lfjpack_mul_ok(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (b == 0) {
    return 1;
  }
  if (a > lfjpack_i64_max() / b) {
    return 0;
  }
  return 1;
}

int lfjpack_half_ok(int x) {
  if (x < 0) {
    return 0;
  }
  if (x > lfjpack_mask()) {
    return 0;
  }
  return 1;
}

int lfjpack_encode_ok(int x1, int x2) {
  if (lfjpack_half_ok(x1) == 0) {
    return 0;
  }
  if (lfjpack_half_ok(x2) == 0) {
    return 0;
  }
  return 1;
}

int lfjpack_encode(int x1, int x2) {
  if (lfjpack_encode_ok(x1, x2) == 0) {
    return 0;
  }
  return x1 + (x2 * lfjpack_offset());
}

int lfjpack_packed_ok(int z) {
  if (z < 0) {
    return 0;
  }
  if (z > lfjpack_packed_max()) {
    return 0;
  }
  return 1;
}

int lfjpack_decode_y(int z) {
  if (lfjpack_packed_ok(z) == 0) {
    return 0;
  }
  return z / lfjpack_offset();
}

int lfjpack_decode_x(int z) {
  int y;
  if (lfjpack_packed_ok(z) == 0) {
    return 0;
  }
  y = lfjpack_decode_y(z);
  return z - (y * lfjpack_offset());
}

int lfjpack_recon_ok(int x1, int x2) {
  int z;
  if (lfjpack_encode_ok(x1, x2) == 0) {
    return 0;
  }
  z = lfjpack_encode(x1, x2);
  if (lfjpack_decode_x(z) != x1) {
    return 0;
  }
  if (lfjpack_decode_y(z) != x2) {
    return 0;
  }
  return 1;
}

int lfjpack_add_ok(int x1, int x2, int y1, int y2) {
  if (lfjpack_encode_ok(x1, x2) == 0) {
    return 0;
  }
  if (lfjpack_encode_ok(y1, y2) == 0) {
    return 0;
  }
  if (x1 > lfjpack_mask() - y1) {
    return 0;
  }
  if (x2 > lfjpack_mask() - y2) {
    return 0;
  }
  return 1;
}

int lfjpack_add(int x1, int x2, int y1, int y2) {
  if (lfjpack_add_ok(x1, x2, y1, y2) == 0) {
    return 0;
  }
  return lfjpack_encode(x1 + y1, x2 + y2);
}

int lfjpack_sub_ok(int x1, int x2, int y1, int y2) {
  if (lfjpack_encode_ok(x1, x2) == 0) {
    return 0;
  }
  if (lfjpack_encode_ok(y1, y2) == 0) {
    return 0;
  }
  if (x1 < y1) {
    return 0;
  }
  if (x2 < y2) {
    return 0;
  }
  return 1;
}

int lfjpack_sub(int x1, int x2, int y1, int y2) {
  if (lfjpack_sub_ok(x1, x2, y1, y2) == 0) {
    return 0;
  }
  return lfjpack_encode(x1 - y1, x2 - y2);
}

int lfjpack_lt(int x1, int x2, int y1, int y2) {
  if (lfjpack_encode_ok(x1, x2) == 0) {
    return 0;
  }
  if (lfjpack_encode_ok(y1, y2) == 0) {
    return 0;
  }
  if (x1 < y1) {
    return 1;
  }
  if (x2 < y2) {
    return 1;
  }
  return 0;
}

int lfjpack_gt(int x1, int x2, int y1, int y2) {
  if (lfjpack_encode_ok(x1, x2) == 0) {
    return 0;
  }
  if (lfjpack_encode_ok(y1, y2) == 0) {
    return 0;
  }
  if (x1 > y1) {
    return 1;
  }
  if (x2 > y2) {
    return 1;
  }
  return 0;
}

int lfjpack_scalar_ok(int x1, int x2, int m) {
  if (lfjpack_encode_ok(x1, x2) == 0) {
    return 0;
  }
  if (m < 0) {
    return 0;
  }
  if (m > lfjpack_bps()) {
    return 0;
  }
  if (lfjpack_mul_ok(x1, m) == 0) {
    return 0;
  }
  if (lfjpack_mul_ok(x2, m) == 0) {
    return 0;
  }
  return 1;
}

int lfjpack_scalar(int x1, int x2, int m) {
  int p1;
  int p2;
  if (lfjpack_scalar_ok(x1, x2, m) == 0) {
    return 0;
  }
  if (m == 0) {
    return 0;
  }
  p1 = (x1 * m) / lfjpack_bps();
  p2 = (x2 * m) / lfjpack_bps();
  return lfjpack_encode(p1, p2);
}

int lfjpack_scalar_rem(int x1, int x2, int m) {
  int p1;
  int p2;
  int r1;
  int r2;
  if (lfjpack_scalar_ok(x1, x2, m) == 0) {
    return 0;
  }
  p1 = (x1 * m) / lfjpack_bps();
  p2 = (x2 * m) / lfjpack_bps();
  r1 = (x1 * m) - (p1 * lfjpack_bps());
  r2 = (x2 * m) - (p2 * lfjpack_bps());
  return lfjpack_encode(r1, r2);
}

int lfjpack_scalar_recon_ok(int x1, int x2, int m) {
  int p1;
  int p2;
  int r1;
  int r2;
  int z;
  int rz;
  if (lfjpack_scalar_ok(x1, x2, m) == 0) {
    return 0;
  }
  z = lfjpack_scalar(x1, x2, m);
  rz = lfjpack_scalar_rem(x1, x2, m);
  p1 = lfjpack_decode_x(z);
  p2 = lfjpack_decode_y(z);
  r1 = lfjpack_decode_x(rz);
  r2 = lfjpack_decode_y(rz);
  if ((p1 * lfjpack_bps()) + r1 != x1 * m) {
    return 0;
  }
  if ((p2 * lfjpack_bps()) + r2 != x2 * m) {
    return 0;
  }
  if (r1 < 0) {
    return 0;
  }
  if (r1 >= lfjpack_bps()) {
    return 0;
  }
  if (r2 < 0) {
    return 0;
  }
  if (r2 >= lfjpack_bps()) {
    return 0;
  }
  return 1;
}
