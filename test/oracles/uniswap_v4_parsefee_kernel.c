/*
 * Pointer-free C11 kernel of Uniswap v4 hook leftover:
 * ParseBytes parseFee/parseSelector/parseReturnDelta and BeforeSwapDelta
 * specified/unspecified pack (uint64-scale HALF=2^32). Eligible for
 * lin_from_c (no pointers, no record types, no float, no goto, no wide
 * int, no inline machine code). Original C; does not copy ParseBytes.sol
 * or BeforeSwapDelta.sol (hash-pinned elsewhere). Selector/fee/delta
 * words and specified/unspecified amounts are arguments; host ABI
 * decode, dynamic buffers, Yul, and 128-bit host types are not called.
 */
int u4h_u_lt(int a, int b) {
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

int u4h_add_ok(int x, int y) {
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
  if (u4h_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int u4h_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (u4h_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int u4h_mul_ok(int x, int y) {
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

int u4h_add(int x, int y) {
  if (u4h_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int u4h_sub(int x, int y) {
  if (u4h_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int u4h_mul(int x, int y) {
  if (u4h_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int u4h_fee_mask(void) {
  return 16777215;
}

int u4h_override_flag(void) {
  return 4194304;
}

int u4h_dynamic_flag(void) {
  return 8388608;
}

int u4h_half(void) {
  return 4294967296;
}

int u4h_mask32(void) {
  return 4294967295;
}

int u4h_i32_max(void) {
  return 2147483647;
}

int u4h_i32_ok(int x) {
  if (x < 0 - u4h_i32_max()) {
    return 0;
  }
  if (x > u4h_i32_max()) {
    return 0;
  }
  return 1;
}

int u4h_to_u32(int x) {
  if (u4h_i32_ok(x) == 0) {
    return 0;
  }
  if (x >= 0) {
    return x;
  }
  return x + u4h_half();
}

int u4h_parse_selector(int word0) {
  if (word0 < 0) {
    return 0;
  }
  if (u4h_u_lt(u4h_mask32(), word0) == 1) {
    return 0;
  }
  return word0;
}

int u4h_parse_delta(int word1) {
  return word1;
}

int u4h_parse_fee(int word2) {
  if (word2 < 0) {
    return 0;
  }
  return word2 & u4h_fee_mask();
}

int u4h_has_override(int fee) {
  int f;
  f = u4h_parse_fee(fee);
  if ((f & u4h_override_flag()) != 0) {
    return 1;
  }
  return 0;
}

int u4h_has_dynamic(int fee) {
  int f;
  f = u4h_parse_fee(fee);
  if ((f & u4h_dynamic_flag()) != 0) {
    return 1;
  }
  return 0;
}

int u4h_strip_override(int fee) {
  int f;
  f = u4h_parse_fee(fee);
  return f & (u4h_fee_mask() - u4h_override_flag());
}

int u4h_pack(int spec, int unspec) {
  int uu;
  if (u4h_i32_ok(spec) == 0) {
    return 0;
  }
  if (u4h_i32_ok(unspec) == 0) {
    return 0;
  }
  uu = u4h_to_u32(unspec);
  return spec * u4h_half() + uu;
}

int u4h_specified(int packed) {
  int q;
  int r;
  q = packed / 4294967296;
  r = packed - q * 4294967296;
  if (packed < 0) {
    if (r != 0) {
      return q - 1;
    }
  }
  return q;
}

int u4h_low32(int x) {
  int q;
  int r;
  q = x / 4294967296;
  r = x - q * 4294967296;
  if (r < 0) {
    return r + 4294967296;
  }
  return r;
}

int u4h_unspecified(int packed) {
  int low;
  low = u4h_low32(packed);
  if (low >= 2147483648) {
    return low - 4294967296;
  }
  return low;
}

int u4h_leftover_spec(int word1) {
  return u4h_specified(u4h_parse_delta(word1));
}

int u4h_leftover_unspec(int word1) {
  return u4h_unspecified(u4h_parse_delta(word1));
}
