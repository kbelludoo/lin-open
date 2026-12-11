/*
 * Pointer-free C11 kernel of Uniswap v4 ProtocolFeeLibrary (packed fees + compose).
 * Eligible for lin_from_c (no pointers, no record types, no float, no goto, no wide int).
 * Original C; does not copy ProtocolFeeLibrary.sol (hash-pinned elsewhere).
 * Packed self / protocolFee / lpFee are arguments; host Yul is not called.
 */
int v4pf_pips(void) { return 1000000; }

int v4pf_max_protocol_fee(void) { return 1000; }

int v4pf_u_lt(int a, int b) {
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

int v4pf_add_ok(int x, int y) {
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
  if (v4pf_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int v4pf_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (v4pf_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int v4pf_mul_ok(int x, int y) {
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

int v4pf_add(int x, int y) {
  if (v4pf_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int v4pf_sub(int x, int y) {
  if (v4pf_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int v4pf_mul(int x, int y) {
  if (v4pf_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int v4pf_zero_for_one(int packed) {
  if (packed < 0) {
    return 0;
  }
  return packed & 4095;
}

int v4pf_one_for_zero(int packed) {
  if (packed < 0) {
    return 0;
  }
  return packed >> 12;
}

int v4pf_valid(int packed) {
  int zfo;
  int ofz_pack;
  if (packed < 0) {
    return 0;
  }
  zfo = packed & 4095;
  ofz_pack = packed & 16773120;
  if (zfo >= 1001) {
    return 0;
  }
  if (ofz_pack >= 4100096) {
    return 0;
  }
  return 1;
}

int v4pf_proto_mask(int proto) {
  if (proto < 0) {
    return 0;
  }
  return proto & 4095;
}

int v4pf_lp_mask(int lp) {
  if (lp < 0) {
    return 0;
  }
  return lp & 16777215;
}

int v4pf_swap_fee(int proto, int lp) {
  int p;
  int L;
  int num;
  int s;
  int q;
  p = v4pf_proto_mask(proto);
  L = v4pf_lp_mask(lp);
  if (v4pf_mul_ok(p, L) == 0) {
    return 0;
  }
  num = p * L;
  if (v4pf_add_ok(p, L) == 0) {
    return 0;
  }
  s = p + L;
  q = num / 1000000;
  if (v4pf_sub_ok(s, q) == 0) {
    return 0;
  }
  return s - q;
}
