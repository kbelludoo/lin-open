/*
 * Pointer-free C11 kernel of EthenaMinting route 10000-bps split, block cap,
 * and nonce slot/bit. Eligible for lin_from_c (no pointers, no record types,
 * no float, no goto, no wide int). Original C; does not copy EthenaMinting.sol
 * (hash-pinned elsewhere). Amounts, ratios, used/add/cap and nonce are
 * arguments; host signature recovery, typed-data hash, set membership,
 * storage maps and block index are not called.
 */
int emq_u_lt(int a, int b) {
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

int emq_add_ok(int x, int y) {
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
  if (emq_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int emq_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (emq_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int emq_mul_ok(int x, int y) {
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

int emq_add(int x, int y) {
  if (emq_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int emq_sub(int x, int y) {
  if (emq_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int emq_mul(int x, int y) {
  if (emq_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int emq_div(int a, int d) {
  if (d <= 0) {
    return 0;
  }
  if (a < 0) {
    return 0;
  }
  return a / d;
}

int emq_bps(void) {
  return 10000;
}

int emq_route2_ok(int r0, int r1) {
  if (r0 <= 0) {
    return 0;
  }
  if (r1 <= 0) {
    return 0;
  }
  if (emq_add_ok(r0, r1) == 0) {
    return 0;
  }
  if (r0 + r1 != emq_bps()) {
    return 0;
  }
  return 1;
}

int emq_route3_ok(int r0, int r1, int r2) {
  int s;
  if (r0 <= 0) {
    return 0;
  }
  if (r1 <= 0) {
    return 0;
  }
  if (r2 <= 0) {
    return 0;
  }
  if (emq_add_ok(r0, r1) == 0) {
    return 0;
  }
  s = r0 + r1;
  if (emq_add_ok(s, r2) == 0) {
    return 0;
  }
  if (s + r2 != emq_bps()) {
    return 0;
  }
  return 1;
}

int emq_leg(int amount, int ratio) {
  if (amount <= 0) {
    return 0;
  }
  if (ratio <= 0) {
    return 0;
  }
  if (emq_u_lt(emq_bps(), ratio) == 1) {
    return 0;
  }
  if (emq_mul_ok(amount, ratio) == 0) {
    return 0;
  }
  return emq_div(amount * ratio, emq_bps());
}

int emq_last2(int amount, int r0) {
  int a0;
  if (emq_route2_ok(r0, emq_sub(emq_bps(), r0)) == 0) {
    return 0;
  }
  a0 = emq_leg(amount, r0);
  return emq_sub(amount, a0);
}

int emq_last3(int amount, int r0, int r1) {
  int r2;
  int a0;
  int a1;
  r2 = emq_sub(emq_bps(), emq_add(r0, r1));
  if (emq_route3_ok(r0, r1, r2) == 0) {
    return 0;
  }
  a0 = emq_leg(amount, r0);
  a1 = emq_leg(amount, r1);
  if (emq_add_ok(a0, a1) == 0) {
    return 0;
  }
  return emq_sub(amount, a0 + a1);
}

int emq_cap_ok(int used, int add, int cap) {
  int nxt;
  if (used < 0) {
    return 0;
  }
  if (add <= 0) {
    return 0;
  }
  if (cap < 0) {
    return 0;
  }
  if (emq_add_ok(used, add) == 0) {
    return 0;
  }
  nxt = used + add;
  if (emq_u_lt(cap, nxt) == 1) {
    return 0;
  }
  return 1;
}

int emq_mint_next(int used, int add, int cap) {
  if (emq_cap_ok(used, add, cap) == 0) {
    return 0;
  }
  return used + add;
}

int emq_nonce_slot(int nonce) {
  if (nonce <= 0) {
    return 0;
  }
  return emq_div(nonce, 256);
}

int emq_nonce_bit(int nonce) {
  int k;
  int bit;
  int i;
  if (nonce <= 0) {
    return 0;
  }
  k = nonce - emq_mul(emq_div(nonce, 256), 256);
  if (k < 0) {
    return 0;
  }
  if (emq_u_lt(62, k) == 1) {
    return 0;
  }
  bit = 1;
  i = 0;
  while (i < k) {
    if (emq_mul_ok(bit, 2) == 0) {
      return 0;
    }
    bit = bit * 2;
    i = i + 1;
  }
  return bit;
}

int emq_nonce_seen(int bitmap, int nonce) {
  int bit;
  if (bitmap < 0) {
    return 0;
  }
  bit = emq_nonce_bit(nonce);
  if (bit == 0) {
    return 0;
  }
  if ((bitmap & bit) != 0) {
    return 1;
  }
  return 0;
}

int emq_nonce_mark(int bitmap, int nonce) {
  int bit;
  if (emq_nonce_seen(bitmap, nonce) == 1) {
    return 0;
  }
  bit = emq_nonce_bit(nonce);
  if (bit == 0) {
    return 0;
  }
  if (bitmap < 0) {
    return 0;
  }
  return bitmap | bit;
}
