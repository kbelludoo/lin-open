/*
 * Pointer-free C11 kernel of Uniswap v4 two-token delta leftover:
 * i64-scale 16+16 two's-complement pack of amount0|amount1 leftover of
 * the host wide pair packing, checked signed component add leftover of
 * pair add that MAY go negative, checked signed component sub leftover
 * of pair sub, unpack leftover of arithmetic high/low extract, zero
 * leftover of wrap(0). Eligible for lin_from_c (no pointers, no
 * record types, no float, no host digest keys or 128-bit types). Original
 * C; does not copy the upstream Solidity (hash-pinned elsewhere). Host
 * Yul, wide signed hosts, and host overflow builtins are not called.
 */
int bd_i16_max(void) {
  return 32767;
}

int bd_i16_min(void) {
  return 0 - 32768;
}

int bd_mask16(void) {
  return 65535;
}

int bd_zero(void) {
  return 0;
}

int bd_i16_ok(int x) {
  if (x < (0 - 32768)) {
    return 0;
  }
  if (x > 32767) {
    return 0;
  }
  return 1;
}

int bd_to_u16(int x) {
  if (bd_i16_ok(x) == 0) {
    return 0;
  }
  if (x >= 0) {
    return x;
  }
  return x + 65536;
}

int bd_from_u16(int u) {
  if (u < 0) {
    return 0;
  }
  if (u > 65535) {
    return 0;
  }
  if (u < 32768) {
    return u;
  }
  return u - 65536;
}

int bd_pack_ok(int a0, int a1) {
  if (bd_i16_ok(a0) == 0) {
    return 0;
  }
  if (bd_i16_ok(a1) == 0) {
    return 0;
  }
  return 1;
}

int bd_pack(int a0, int a1) {
  int lo;
  int hi;
  if (bd_pack_ok(a0, a1) == 0) {
    return 0;
  }
  if (a1 >= 0) {
    lo = a1;
  } else {
    lo = a1 + 65536;
  }
  if (a0 >= 0) {
    hi = a0;
  } else {
    hi = a0 + 65536;
  }
  return lo + (hi * 65536);
}

int bd_to_delta(int a0, int a1) {
  return bd_pack(a0, a1);
}

int bd_unpack_ok(int slot) {
  if (slot < 0) {
    return 0;
  }
  if (slot > 4294967295) {
    return 0;
  }
  return 1;
}

int bd_amount0(int slot) {
  int u;
  if (bd_unpack_ok(slot) == 0) {
    return 0;
  }
  u = slot / 65536;
  if (u < 32768) {
    return u;
  }
  return u - 65536;
}

int bd_amount1(int slot) {
  int u;
  if (bd_unpack_ok(slot) == 0) {
    return 0;
  }
  u = slot - ((slot / 65536) * 65536);
  if (u < 32768) {
    return u;
  }
  return u - 65536;
}

int bd_is_zero(int slot) {
  if (slot == 0) {
    return 1;
  }
  return 0;
}

int bd_eq(int a, int b) {
  if (a == b) {
    return 1;
  }
  return 0;
}

int bd_neq(int a, int b) {
  if (a != b) {
    return 1;
  }
  return 0;
}

int bd_add_comp_ok(int a, int b) {
  int minv;
  minv = 0 - 32768;
  if (bd_i16_ok(a) == 0) {
    return 0;
  }
  if (bd_i16_ok(b) == 0) {
    return 0;
  }
  if (b > 0) {
    if (a > 32767 - b) {
      return 0;
    }
    return 1;
  }
  if (b < 0) {
    if (b == minv) {
      if (a < 0) {
        return 0;
      }
      return 1;
    }
    if (a < minv - b) {
      return 0;
    }
    return 1;
  }
  return 1;
}

int bd_add_ok(int a0, int a1, int b0, int b1) {
  if (bd_add_comp_ok(a0, b0) == 0) {
    return 0;
  }
  if (bd_add_comp_ok(a1, b1) == 0) {
    return 0;
  }
  return 1;
}

int bd_add_a0(int a0, int a1, int b0, int b1) {
  if (bd_add_ok(a0, a1, b0, b1) == 0) {
    return 0;
  }
  return a0 + b0;
}

int bd_add_a1(int a0, int a1, int b0, int b1) {
  if (bd_add_ok(a0, a1, b0, b1) == 0) {
    return 0;
  }
  return a1 + b1;
}

int bd_add(int a0, int a1, int b0, int b1) {
  if (bd_add_ok(a0, a1, b0, b1) == 0) {
    return 0;
  }
  return bd_pack(a0 + b0, a1 + b1);
}

int bd_sub_ok(int a0, int a1, int b0, int b1) {
  int minv;
  minv = 0 - 32768;
  if (bd_i16_ok(a0) == 0) {
    return 0;
  }
  if (bd_i16_ok(a1) == 0) {
    return 0;
  }
  if (bd_i16_ok(b0) == 0) {
    return 0;
  }
  if (bd_i16_ok(b1) == 0) {
    return 0;
  }
  if (b0 == minv) {
    return 0;
  }
  if (b1 == minv) {
    return 0;
  }
  if (bd_add_comp_ok(a0, 0 - b0) == 0) {
    return 0;
  }
  if (bd_add_comp_ok(a1, 0 - b1) == 0) {
    return 0;
  }
  return 1;
}

int bd_sub_a0(int a0, int a1, int b0, int b1) {
  if (bd_sub_ok(a0, a1, b0, b1) == 0) {
    return 0;
  }
  return a0 - b0;
}

int bd_sub_a1(int a0, int a1, int b0, int b1) {
  if (bd_sub_ok(a0, a1, b0, b1) == 0) {
    return 0;
  }
  return a1 - b1;
}

int bd_sub(int a0, int a1, int b0, int b1) {
  if (bd_sub_ok(a0, a1, b0, b1) == 0) {
    return 0;
  }
  return bd_pack(a0 - b0, a1 - b1);
}

int bd_recon_pack(int a0, int a1) {
  int slot;
  if (bd_pack_ok(a0, a1) == 0) {
    return 0;
  }
  slot = bd_pack(a0, a1);
  if (bd_amount0(slot) != a0) {
    return 0;
  }
  if (bd_amount1(slot) != a1) {
    return 0;
  }
  return 1;
}

int bd_recon_add_sub(int a0, int a1, int b0, int b1) {
  int s;
  int back0;
  int back1;
  if (bd_add_ok(a0, a1, b0, b1) == 0) {
    return 0;
  }
  if (bd_sub_ok(a0 + b0, a1 + b1, b0, b1) == 0) {
    return 0;
  }
  s = bd_add(a0, a1, b0, b1);
  back0 = bd_sub_a0(a0 + b0, a1 + b1, b0, b1);
  back1 = bd_sub_a1(a0 + b0, a1 + b1, b0, b1);
  if (back0 != a0) {
    return 0;
  }
  if (back1 != a1) {
    return 0;
  }
  if (bd_amount0(s) != a0 + b0) {
    return 0;
  }
  if (bd_amount1(s) != a1 + b1) {
    return 0;
  }
  return 1;
}
