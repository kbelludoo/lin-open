/*
 * Pointer-free C11 kernel of LFJ Liquidity Book LiquidityConfigurations leftover:
 * 16+16+16 pack id|distY<<16|distX<<32 and floor(amount*dist/10000). Eligible
 * for lin_from_c (no pointers, no record types, no float, no host digest keys
 * or 128-bit types). Original C; does not copy the upstream Solidity
 * (hash-pinned elsewhere). Host Yul remainder-product, packed config words,
 * and host-scale PRECISION are not called.
 */
int llc_i64_max(void) {
  return 9223372036854775807;
}

int llc_precision(void) {
  return 10000;
}

int llc_off_id(void) {
  return 0;
}

int llc_off_y(void) {
  return 16;
}

int llc_off_x(void) {
  return 32;
}

int llc_mask(void) {
  return 65535;
}

int llc_shift_y(void) {
  return 65536;
}

int llc_shift_x(void) {
  return 4294967296;
}

int llc_max_cfg(void) {
  return 281474976710655;
}

int llc_enc_ok(int dx, int dy, int id) {
  if (dx < 0) {
    return 0;
  }
  if (dy < 0) {
    return 0;
  }
  if (id < 0) {
    return 0;
  }
  if (dx > llc_precision()) {
    return 0;
  }
  if (dy > llc_precision()) {
    return 0;
  }
  if (id > llc_mask()) {
    return 0;
  }
  return 1;
}

int llc_cfg_ok(int c) {
  int dx;
  int dy;
  if (c < 0) {
    return 0;
  }
  if (c > llc_max_cfg()) {
    return 0;
  }
  dx = (c / llc_shift_x()) % llc_shift_y();
  dy = (c / llc_shift_y()) % llc_shift_y();
  if (dx > llc_precision()) {
    return 0;
  }
  if (dy > llc_precision()) {
    return 0;
  }
  return 1;
}

int llc_half_ok(int x) {
  if (x < 0) {
    return 0;
  }
  if (x > llc_mask()) {
    return 0;
  }
  return 1;
}

int llc_pack_ok(int p) {
  if (p < 0) {
    return 0;
  }
  if (p > 4294967295) {
    return 0;
  }
  return 1;
}

int llc_amt_ok(int x, int d) {
  if (x < 0) {
    return 0;
  }
  if (d < 0) {
    return 0;
  }
  if (x > llc_mask()) {
    return 0;
  }
  if (d > llc_precision()) {
    return 0;
  }
  if (d == 0) {
    return 1;
  }
  if (x > llc_i64_max() / d) {
    return 0;
  }
  return 1;
}

int llc_encode(int dx, int dy, int id) {
  if (llc_enc_ok(dx, dy, id) == 0) {
    return 0;
  }
  return id + dy * llc_shift_y() + dx * llc_shift_x();
}

int llc_id(int c) {
  if (llc_cfg_ok(c) == 0) {
    return 0;
  }
  return c % llc_shift_y();
}

int llc_dy(int c) {
  if (llc_cfg_ok(c) == 0) {
    return 0;
  }
  return (c / llc_shift_y()) % llc_shift_y();
}

int llc_dx(int c) {
  if (llc_cfg_ok(c) == 0) {
    return 0;
  }
  return (c / llc_shift_x()) % llc_shift_y();
}

int llc_pack(int x1, int x2) {
  if (llc_half_ok(x1) == 0) {
    return 0;
  }
  if (llc_half_ok(x2) == 0) {
    return 0;
  }
  return x1 + x2 * llc_shift_y();
}

int llc_unpack_x(int p) {
  if (llc_pack_ok(p) == 0) {
    return 0;
  }
  return p % llc_shift_y();
}

int llc_unpack_y(int p) {
  if (llc_pack_ok(p) == 0) {
    return 0;
  }
  return p / llc_shift_y();
}

int llc_amt_x(int c, int x1) {
  int d;
  if (llc_cfg_ok(c) == 0) {
    return 0;
  }
  d = llc_dx(c);
  if (llc_amt_ok(x1, d) == 0) {
    return 0;
  }
  return (x1 * d) / llc_precision();
}

int llc_amt_x_rem(int c, int x1) {
  int d;
  if (llc_cfg_ok(c) == 0) {
    return 0;
  }
  d = llc_dx(c);
  if (llc_amt_ok(x1, d) == 0) {
    return 0;
  }
  return (x1 * d) % llc_precision();
}

int llc_amt_y(int c, int x2) {
  int d;
  if (llc_cfg_ok(c) == 0) {
    return 0;
  }
  d = llc_dy(c);
  if (llc_amt_ok(x2, d) == 0) {
    return 0;
  }
  return (x2 * d) / llc_precision();
}

int llc_amt_y_rem(int c, int x2) {
  int d;
  if (llc_cfg_ok(c) == 0) {
    return 0;
  }
  d = llc_dy(c);
  if (llc_amt_ok(x2, d) == 0) {
    return 0;
  }
  return (x2 * d) % llc_precision();
}

int llc_get_x(int c, int p) {
  if (llc_pack_ok(p) == 0) {
    return 0;
  }
  return llc_amt_x(c, llc_unpack_x(p));
}

int llc_get_y(int c, int p) {
  if (llc_pack_ok(p) == 0) {
    return 0;
  }
  return llc_amt_y(c, llc_unpack_y(p));
}

int llc_recon_enc_ok(int dx, int dy, int id) {
  int c;
  if (llc_enc_ok(dx, dy, id) == 0) {
    return 0;
  }
  c = llc_encode(dx, dy, id);
  if (llc_dx(c) != dx) {
    return 0;
  }
  if (llc_dy(c) != dy) {
    return 0;
  }
  if (llc_id(c) != id) {
    return 0;
  }
  if (llc_cfg_ok(c) == 0) {
    return 0;
  }
  return 1;
}

int llc_recon_amt_ok(int c, int x1, int x2) {
  int dx;
  int dy;
  int qx;
  int rx;
  int qy;
  int ry;
  if (llc_cfg_ok(c) == 0) {
    return 0;
  }
  dx = llc_dx(c);
  dy = llc_dy(c);
  if (llc_amt_ok(x1, dx) == 0) {
    return 0;
  }
  if (llc_amt_ok(x2, dy) == 0) {
    return 0;
  }
  qx = (x1 * dx) / llc_precision();
  rx = (x1 * dx) % llc_precision();
  qy = (x2 * dy) / llc_precision();
  ry = (x2 * dy) % llc_precision();
  if (qx > llc_i64_max() / llc_precision()) {
    return 0;
  }
  if (qy > llc_i64_max() / llc_precision()) {
    return 0;
  }
  if (qx * llc_precision() + rx != x1 * dx) {
    return 0;
  }
  if (qy * llc_precision() + ry != x2 * dy) {
    return 0;
  }
  if (llc_amt_x(c, x1) != qx) {
    return 0;
  }
  if (llc_amt_y(c, x2) != qy) {
    return 0;
  }
  return 1;
}
