/*
 * Pointer-free C11 kernel of LFJ Liquidity Book TreeMath leftover:
 * 3-level 4-child packed tree of ids 0..62 in a non-negative i64 bitmap.
 * Eligible for lin_from_c (no pointers, no record types, no float, no host
 * digest keys or 128-bit shl). Original C; does not copy the upstream
 * Solidity (hash-pinned elsewhere). Host inline machine code, level maps,
 * 24-bit ids and Yul BitMath msb/lsb are not called.
 */
int lftm_i64_max(void) {
  return 9223372036854775807;
}

int lftm_fanout(void) {
  return 4;
}

int lftm_id_max(void) {
  return 62;
}

int lftm_none_right(void) {
  return 63;
}

int lftm_none_left(void) {
  return 0;
}

int lftm_none_bit(void) {
  return 4;
}

int lftm_uint24_max(void) {
  return 16777215;
}

int lftm_pow2(int n) {
  int p;
  int i;
  p = 1;
  i = 0;
  if (n < 0) {
    return 0;
  }
  if (n > 62) {
    return 0;
  }
  while (i < n) {
    if (p > 4611686018427387903) {
      return 0;
    }
    p = p * 2;
    i = i + 1;
  }
  return p;
}

int lftm_id_ok(int id) {
  if (id < 0) {
    return 0;
  }
  if (id > lftm_id_max()) {
    return 0;
  }
  return 1;
}

int lftm_tree_ok(int t) {
  if (t < 0) {
    return 0;
  }
  if (t > lftm_i64_max()) {
    return 0;
  }
  return 1;
}

int lftm_bit(int t, int id) {
  int p;
  if (lftm_tree_ok(t) == 0) {
    return 0;
  }
  if (lftm_id_ok(id) == 0) {
    return 0;
  }
  p = lftm_pow2(id);
  if (p == 0) {
    return 0;
  }
  return (t / p) % 2;
}

int lftm_contains(int t, int id) {
  return lftm_bit(t, id);
}

int lftm_nibble(int t, int key2) {
  int p;
  if (lftm_tree_ok(t) == 0) {
    return 0;
  }
  if (key2 < 0) {
    return 0;
  }
  if (key2 > 15) {
    return 0;
  }
  p = lftm_pow2(key2 * 4);
  if (p == 0) {
    return 0;
  }
  return (t / p) % 16;
}

int lftm_l1(int t) {
  int v;
  int k;
  v = 0;
  k = 0;
  if (lftm_tree_ok(t) == 0) {
    return 0;
  }
  while (k < 16) {
    if (lftm_nibble(t, k) != 0) {
      v = v + lftm_pow2(k);
    }
    k = k + 1;
  }
  return v;
}

int lftm_l1_nibble(int t, int key1) {
  int p;
  int L;
  if (lftm_tree_ok(t) == 0) {
    return 0;
  }
  if (key1 < 0) {
    return 0;
  }
  if (key1 > 3) {
    return 0;
  }
  L = lftm_l1(t);
  p = lftm_pow2(key1 * 4);
  if (p == 0) {
    return 0;
  }
  return (L / p) % 16;
}

int lftm_l0(int t) {
  int v;
  int k;
  v = 0;
  k = 0;
  if (lftm_tree_ok(t) == 0) {
    return 0;
  }
  while (k < 4) {
    if (lftm_l1_nibble(t, k) != 0) {
      v = v + lftm_pow2(k);
    }
    k = k + 1;
  }
  return v;
}

int lftm_msb4(int x) {
  if (x >= 8) {
    return 3;
  }
  if (x >= 4) {
    return 2;
  }
  if (x >= 2) {
    return 1;
  }
  if (x >= 1) {
    return 0;
  }
  return 0;
}

int lftm_lsb4(int x) {
  if (x < 1) {
    return 0;
  }
  if (x % 2 == 1) {
    return 0;
  }
  if ((x / 2) % 2 == 1) {
    return 1;
  }
  if ((x / 4) % 2 == 1) {
    return 2;
  }
  if ((x / 8) % 2 == 1) {
    return 3;
  }
  return 0;
}

int lftm_closest_right(int leaves, int bit) {
  int masked;
  int p;
  if (leaves < 0) {
    return lftm_none_bit();
  }
  if (leaves > 15) {
    return lftm_none_bit();
  }
  if (bit <= 0) {
    return lftm_none_bit();
  }
  if (bit > 4) {
    return lftm_none_bit();
  }
  p = lftm_pow2(bit);
  if (p == 0) {
    return lftm_none_bit();
  }
  masked = leaves % p;
  if (masked == 0) {
    return lftm_none_bit();
  }
  return lftm_msb4(masked);
}

int lftm_closest_left(int leaves, int bit) {
  int shifted;
  int p;
  if (leaves < 0) {
    return lftm_none_bit();
  }
  if (leaves > 15) {
    return lftm_none_bit();
  }
  if (bit < 0) {
    return lftm_none_bit();
  }
  if (bit >= 3) {
    return lftm_none_bit();
  }
  p = lftm_pow2(bit + 1);
  if (p == 0) {
    return lftm_none_bit();
  }
  shifted = leaves / p;
  if (shifted == 0) {
    return lftm_none_bit();
  }
  return lftm_lsb4(shifted) + bit + 1;
}

int lftm_add_ok(int t, int id) {
  if (lftm_tree_ok(t) == 0) {
    return 0;
  }
  if (lftm_id_ok(id) == 0) {
    return 0;
  }
  return 1;
}

int lftm_add_fresh(int t, int id) {
  if (lftm_add_ok(t, id) == 0) {
    return 0;
  }
  if (lftm_bit(t, id) == 1) {
    return 0;
  }
  return 1;
}

int lftm_add(int t, int id) {
  int p;
  if (lftm_add_ok(t, id) == 0) {
    return 0;
  }
  if (lftm_bit(t, id) == 1) {
    return t;
  }
  p = lftm_pow2(id);
  if (p == 0) {
    return 0;
  }
  if (t > lftm_i64_max() - p) {
    return 0;
  }
  return t + p;
}

int lftm_remove_ok(int t, int id) {
  return lftm_add_ok(t, id);
}

int lftm_remove_fresh(int t, int id) {
  if (lftm_remove_ok(t, id) == 0) {
    return 0;
  }
  if (lftm_bit(t, id) == 0) {
    return 0;
  }
  return 1;
}

int lftm_remove(int t, int id) {
  int p;
  if (lftm_remove_ok(t, id) == 0) {
    return 0;
  }
  if (lftm_bit(t, id) == 0) {
    return t;
  }
  p = lftm_pow2(id);
  if (p == 0) {
    return 0;
  }
  return t - p;
}

int lftm_find_right(int t, int id) {
  int bit;
  int key2;
  int key1;
  int leaves;
  int c;
  int key2p;
  if (lftm_tree_ok(t) == 0) {
    return lftm_none_right();
  }
  if (lftm_id_ok(id) == 0) {
    return lftm_none_right();
  }
  bit = id % 4;
  key2 = id / 4;
  key1 = key2 / 4;
  if (bit != 0) {
    leaves = lftm_nibble(t, key2);
    c = lftm_closest_right(leaves, bit);
    if (c != 4) {
      return key2 * 4 + c;
    }
  }
  bit = key2 % 4;
  if (bit != 0) {
    leaves = lftm_l1_nibble(t, key1);
    c = lftm_closest_right(leaves, bit);
    if (c != 4) {
      key2p = key1 * 4 + c;
      return key2p * 4 + lftm_msb4(lftm_nibble(t, key2p));
    }
  }
  bit = key1 % 4;
  if (bit != 0) {
    leaves = lftm_l0(t);
    c = lftm_closest_right(leaves, bit);
    if (c != 4) {
      key2p = c * 4 + lftm_msb4(lftm_l1_nibble(t, c));
      return key2p * 4 + lftm_msb4(lftm_nibble(t, key2p));
    }
  }
  return lftm_none_right();
}

int lftm_find_left(int t, int id) {
  int bit;
  int key2;
  int key1;
  int leaves;
  int c;
  int key2p;
  if (lftm_tree_ok(t) == 0) {
    return lftm_none_left();
  }
  if (lftm_id_ok(id) == 0) {
    return lftm_none_left();
  }
  bit = id % 4;
  key2 = id / 4;
  key1 = key2 / 4;
  if (bit != 3) {
    leaves = lftm_nibble(t, key2);
    c = lftm_closest_left(leaves, bit);
    if (c != 4) {
      return key2 * 4 + c;
    }
  }
  bit = key2 % 4;
  if (bit != 3) {
    leaves = lftm_l1_nibble(t, key1);
    c = lftm_closest_left(leaves, bit);
    if (c != 4) {
      key2p = key1 * 4 + c;
      return key2p * 4 + lftm_lsb4(lftm_nibble(t, key2p));
    }
  }
  bit = key1 % 4;
  if (bit != 3) {
    leaves = lftm_l0(t);
    c = lftm_closest_left(leaves, bit);
    if (c != 4) {
      key2p = c * 4 + lftm_lsb4(lftm_l1_nibble(t, c));
      return key2p * 4 + lftm_lsb4(lftm_nibble(t, key2p));
    }
  }
  return lftm_none_left();
}

int lftm_recon_ok(int t, int id) {
  int z;
  if (lftm_add_ok(t, id) == 0) {
    return 0;
  }
  z = lftm_add(t, id);
  if (lftm_contains(z, id) != 1) {
    return 0;
  }
  if (lftm_add_fresh(t, id) == 1) {
    if (lftm_remove(z, id) != t) {
      return 0;
    }
  }
  return 1;
}

int lftm_parent_ok(int t, int id) {
  int z;
  int k2;
  int after;
  int p;
  if (lftm_add_ok(t, id) == 0) {
    return 0;
  }
  k2 = id / 4;
  z = lftm_add(t, id);
  if (lftm_contains(z, id) != 1) {
    return 0;
  }
  p = lftm_pow2(k2);
  if ((lftm_l1(z) / p) % 2 != 1) {
    return 0;
  }
  after = lftm_remove(z, id);
  if (lftm_contains(after, id) != 0) {
    return 0;
  }
  if (lftm_nibble(after, k2) == 0) {
    if ((lftm_l1(after) / p) % 2 != 0) {
      return 0;
    }
  }
  return 1;
}
