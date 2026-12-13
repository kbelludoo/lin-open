/*
 * Pointer-free C11 kernel of Uniswap v4 packed pool-state leftover:
 * i64-scale 16+16+16+15 pack of sqrtPrice|tick|protocolFee|lpFee leftover
 * of the host 160+24+24+24 packed slot, getters leftover of price/tick/
 * protocol/lp extract, setters leftover of field replace, signed tick
 * leftover of arithmetic high extract. Eligible for lin_from_c (no
 * pointers, no record types, no float, no host digest keys or 128-bit
 * types). Original C; does not copy the upstream Solidity (hash-pinned
 * elsewhere). Host Yul, wide hosts, and host overflow builtins are not
 * called. lpFee is 15-bit because 16-bit at offset 48 overflows i64.
 */
int s0_mask16(void) {
  return 65535;
}

int s0_mask15(void) {
  return 32767;
}

int s0_i16_max(void) {
  return 32767;
}

int s0_i16_min(void) {
  return 0 - 32768;
}

int s0_pow16(void) {
  return 65536;
}

int s0_pow32(void) {
  return 4294967296;
}

int s0_pow48(void) {
  return 281474976710656;
}

int s0_lp_max(void) {
  return 32767;
}

int s0_u16_ok(int x) {
  if (x < 0) {
    return 0;
  }
  if (x > 65535) {
    return 0;
  }
  return 1;
}

int s0_u15_ok(int x) {
  if (x < 0) {
    return 0;
  }
  if (x > 32767) {
    return 0;
  }
  return 1;
}

int s0_i16_ok(int x) {
  if (x < (0 - 32768)) {
    return 0;
  }
  if (x > 32767) {
    return 0;
  }
  return 1;
}

int s0_pack_ok(int sp, int t, int pf, int lp) {
  if (s0_u16_ok(sp) == 0) {
    return 0;
  }
  if (s0_i16_ok(t) == 0) {
    return 0;
  }
  if (s0_u16_ok(pf) == 0) {
    return 0;
  }
  if (s0_u15_ok(lp) == 0) {
    return 0;
  }
  return 1;
}

int s0_pack(int sp, int t, int pf, int lp) {
  int tu;
  if (s0_pack_ok(sp, t, pf, lp) == 0) {
    return 0;
  }
  if (t >= 0) {
    tu = t;
  } else {
    tu = t + 65536;
  }
  return sp + (tu * 65536) + (pf * 4294967296) + (lp * 281474976710656);
}

int s0_unpack_ok(int slot) {
  if (slot < 0) {
    return 0;
  }
  return 1;
}

int s0_sqrt_price(int slot) {
  if (s0_unpack_ok(slot) == 0) {
    return 0;
  }
  return slot - ((slot / 65536) * 65536);
}

int s0_tick(int slot) {
  int u;
  if (s0_unpack_ok(slot) == 0) {
    return 0;
  }
  u = (slot / 65536) - ((slot / 4294967296) * 65536);
  if (u < 32768) {
    return u;
  }
  return u - 65536;
}

int s0_protocol_fee(int slot) {
  if (s0_unpack_ok(slot) == 0) {
    return 0;
  }
  return (slot / 4294967296) - ((slot / 281474976710656) * 65536);
}

int s0_lp_fee(int slot) {
  if (s0_unpack_ok(slot) == 0) {
    return 0;
  }
  return slot / 281474976710656;
}

int s0_set_sqrt(int slot, int sp) {
  int lo;
  if (s0_unpack_ok(slot) == 0) {
    return 0;
  }
  if (s0_u16_ok(sp) == 0) {
    return 0;
  }
  lo = slot - ((slot / 65536) * 65536);
  return (slot - lo) + sp;
}

int s0_set_tick(int slot, int t) {
  int old;
  int tu;
  if (s0_unpack_ok(slot) == 0) {
    return 0;
  }
  if (s0_i16_ok(t) == 0) {
    return 0;
  }
  old = (slot / 65536) - ((slot / 4294967296) * 65536);
  if (t >= 0) {
    tu = t;
  } else {
    tu = t + 65536;
  }
  return (slot - (old * 65536)) + (tu * 65536);
}

int s0_set_protocol_fee(int slot, int pf) {
  int old;
  if (s0_unpack_ok(slot) == 0) {
    return 0;
  }
  if (s0_u16_ok(pf) == 0) {
    return 0;
  }
  old = (slot / 4294967296) - ((slot / 281474976710656) * 65536);
  return (slot - (old * 4294967296)) + (pf * 4294967296);
}

int s0_set_lp_fee(int slot, int lp) {
  int old;
  if (s0_unpack_ok(slot) == 0) {
    return 0;
  }
  if (s0_u15_ok(lp) == 0) {
    return 0;
  }
  old = slot / 281474976710656;
  return (slot - (old * 281474976710656)) + (lp * 281474976710656);
}

int s0_recon_pack(int sp, int t, int pf, int lp) {
  int s;
  if (s0_pack_ok(sp, t, pf, lp) == 0) {
    return 0;
  }
  s = s0_pack(sp, t, pf, lp);
  if (s0_sqrt_price(s) != sp) {
    return 0;
  }
  if (s0_tick(s) != t) {
    return 0;
  }
  if (s0_protocol_fee(s) != pf) {
    return 0;
  }
  if (s0_lp_fee(s) != lp) {
    return 0;
  }
  return 1;
}

int s0_recon_set(int sp, int t, int pf, int lp) {
  int s;
  int n;
  if (s0_pack_ok(sp, t, pf, lp) == 0) {
    return 0;
  }
  s = s0_pack(sp, t, pf, lp);
  n = s0_set_sqrt(s, 9);
  if (s0_sqrt_price(n) != 9) {
    return 0;
  }
  if (s0_tick(n) != t) {
    return 0;
  }
  if (s0_protocol_fee(n) != pf) {
    return 0;
  }
  if (s0_lp_fee(n) != lp) {
    return 0;
  }
  n = s0_set_tick(s, 0 - 5);
  if (s0_sqrt_price(n) != sp) {
    return 0;
  }
  if (s0_tick(n) != (0 - 5)) {
    return 0;
  }
  if (s0_protocol_fee(n) != pf) {
    return 0;
  }
  if (s0_lp_fee(n) != lp) {
    return 0;
  }
  n = s0_set_protocol_fee(s, 1000);
  if (s0_sqrt_price(n) != sp) {
    return 0;
  }
  if (s0_tick(n) != t) {
    return 0;
  }
  if (s0_protocol_fee(n) != 1000) {
    return 0;
  }
  if (s0_lp_fee(n) != lp) {
    return 0;
  }
  n = s0_set_lp_fee(s, 3000);
  if (s0_sqrt_price(n) != sp) {
    return 0;
  }
  if (s0_tick(n) != t) {
    return 0;
  }
  if (s0_protocol_fee(n) != pf) {
    return 0;
  }
  if (s0_lp_fee(n) != 3000) {
    return 0;
  }
  return 1;
}
