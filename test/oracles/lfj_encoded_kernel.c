/*
 * Pointer-free C11 kernel of LFJ Liquidity Book generic pack leftover:
 * byte-aligned generic set/decode of leftover masks 1/255/4095/16383/65535
 * at offsets 0/8/16/24/32/40/48 on non-negative i64. Eligible for lin_from_c
 * (no pointers, no record types, no float, no host digest keys or 128-bit
 * shl). Original C; does not copy the upstream Solidity (hash-pinned
 * elsewhere). Host inline machine code and wide host integers are not
 * called.
 */
int lfenc_i64_max(void) {
  return 9223372036854775807;
}

int lfenc_mask1(void) {
  return 1;
}

int lfenc_mask8(void) {
  return 255;
}

int lfenc_mask12(void) {
  return 4095;
}

int lfenc_mask14(void) {
  return 16383;
}

int lfenc_mask16(void) {
  return 65535;
}

int lfenc_mask40(void) {
  return 1099511627775;
}

int lfenc_pow2(int n) {
  if (n == 0) {
    return 1;
  }
  if (n == 8) {
    return 256;
  }
  if (n == 16) {
    return 65536;
  }
  if (n == 24) {
    return 16777216;
  }
  if (n == 32) {
    return 4294967296;
  }
  if (n == 40) {
    return 1099511627776;
  }
  if (n == 48) {
    return 281474976710656;
  }
  return 0;
}

int lfenc_mul_ok(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (b == 0) {
    return 1;
  }
  if (a > lfenc_i64_max() / b) {
    return 0;
  }
  return 1;
}

int lfenc_mask_ok(int mask) {
  if (mask == lfenc_mask1()) {
    return 1;
  }
  if (mask == lfenc_mask8()) {
    return 1;
  }
  if (mask == lfenc_mask12()) {
    return 1;
  }
  if (mask == lfenc_mask14()) {
    return 1;
  }
  if (mask == lfenc_mask16()) {
    return 1;
  }
  return 0;
}

int lfenc_offset_ok(int offset) {
  if (lfenc_pow2(offset) == 0) {
    return 0;
  }
  return 1;
}

int lfenc_decode_ok(int encoded, int mask, int offset) {
  int pow;
  if (encoded < 0) {
    return 0;
  }
  if (lfenc_mask_ok(mask) == 0) {
    return 0;
  }
  if (lfenc_offset_ok(offset) == 0) {
    return 0;
  }
  pow = lfenc_pow2(offset);
  if (lfenc_mul_ok(mask, pow) == 0) {
    return 0;
  }
  return 1;
}

int lfenc_decode(int encoded, int mask, int offset) {
  int pow;
  int q;
  int width;
  if (lfenc_decode_ok(encoded, mask, offset) == 0) {
    return 0;
  }
  pow = lfenc_pow2(offset);
  q = encoded / pow;
  width = mask + 1;
  return q % width;
}

int lfenc_set_ok(int encoded, int value, int mask, int offset) {
  int pow;
  int old;
  int add;
  if (encoded < 0) {
    return 0;
  }
  if (value < 0) {
    return 0;
  }
  if (value > mask) {
    return 0;
  }
  if (lfenc_decode_ok(encoded, mask, offset) == 0) {
    return 0;
  }
  pow = lfenc_pow2(offset);
  old = lfenc_decode(encoded, mask, offset);
  if (lfenc_mul_ok(value, pow) == 0) {
    return 0;
  }
  if (lfenc_mul_ok(old, pow) == 0) {
    return 0;
  }
  if (value >= old) {
    add = (value - old) * pow;
    if (encoded > lfenc_i64_max() - add) {
      return 0;
    }
    return 1;
  }
  return 1;
}

int lfenc_set(int encoded, int value, int mask, int offset) {
  int pow;
  int old;
  if (lfenc_set_ok(encoded, value, mask, offset) == 0) {
    return 0;
  }
  pow = lfenc_pow2(offset);
  old = lfenc_decode(encoded, mask, offset);
  return encoded - (old * pow) + (value * pow);
}

int lfenc_set_bool_ok(int encoded, int boolean, int offset) {
  if (boolean != 0) {
    if (boolean != 1) {
      return 0;
    }
  }
  return lfenc_set_ok(encoded, boolean, lfenc_mask1(), offset);
}

int lfenc_set_bool(int encoded, int boolean, int offset) {
  if (lfenc_set_bool_ok(encoded, boolean, offset) == 0) {
    return 0;
  }
  return lfenc_set(encoded, boolean, lfenc_mask1(), offset);
}

int lfenc_decode_bool(int encoded, int offset) {
  return lfenc_decode(encoded, lfenc_mask1(), offset);
}

int lfenc_recon_ok(int encoded, int value, int mask, int offset) {
  int z;
  if (lfenc_set_ok(encoded, value, mask, offset) == 0) {
    return 0;
  }
  z = lfenc_set(encoded, value, mask, offset);
  if (lfenc_decode(z, mask, offset) != value) {
    return 0;
  }
  return 1;
}

int lfenc_other_ok(int encoded, int value, int mask, int offset, int mask2, int offset2) {
  int z;
  if (offset == offset2) {
    return 0;
  }
  if (lfenc_set_ok(encoded, value, mask, offset) == 0) {
    return 0;
  }
  if (lfenc_decode_ok(encoded, mask2, offset2) == 0) {
    return 0;
  }
  z = lfenc_set(encoded, value, mask, offset);
  if (lfenc_decode(z, mask2, offset2) != lfenc_decode(encoded, mask2, offset2)) {
    return 0;
  }
  return 1;
}
