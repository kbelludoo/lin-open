/*
 * Pointer-free C11 kernel of LFJ Liquidity Book SafeCast leftover:
 * checked downcast of a non-negative integer into 8/16/24/32/40/48/56 bits.
 * Eligible for lin_from_c (no pointers, no record types, no float, no host
 * digest keys or 128-bit types). Original C; does not copy the upstream
 * Solidity (hash-pinned elsewhere). Host assignment-in-condition truncation
 * and host-width integers above 56 bits are not called.
 */
int lsc_i64_max(void) {
  return 9223372036854775807;
}

int lsc_host_uint248(void) {
  return 248;
}

int lsc_host_uint256(void) {
  return 256;
}

int lsc_host_uint64(void) {
  return 64;
}

int lsc_bits_ok(int bits) {
  if (bits == 8) {
    return 1;
  }
  if (bits == 16) {
    return 1;
  }
  if (bits == 24) {
    return 1;
  }
  if (bits == 32) {
    return 1;
  }
  if (bits == 40) {
    return 1;
  }
  if (bits == 48) {
    return 1;
  }
  if (bits == 56) {
    return 1;
  }
  return 0;
}

int lsc_pow2(int bits) {
  if (bits == 8) {
    return 256;
  }
  if (bits == 16) {
    return 65536;
  }
  if (bits == 24) {
    return 16777216;
  }
  if (bits == 32) {
    return 4294967296;
  }
  if (bits == 40) {
    return 1099511627776;
  }
  if (bits == 48) {
    return 281474976710656;
  }
  if (bits == 56) {
    return 72057594037927936;
  }
  return 0;
}

int lsc_max(int bits) {
  int p;
  if (lsc_bits_ok(bits) == 0) {
    return 0;
  }
  p = lsc_pow2(bits);
  if (p <= 0) {
    return 0;
  }
  return p - 1;
}

int lsc_ok(int x, int bits) {
  int m;
  if (lsc_bits_ok(bits) == 0) {
    return 0;
  }
  if (x < 0) {
    return 0;
  }
  m = lsc_max(bits);
  if (x > m) {
    return 0;
  }
  return 1;
}

int lsc_safe(int x, int bits) {
  if (lsc_ok(x, bits) == 0) {
    return 0;
  }
  return x;
}

int lsc_safe8(int x) {
  return lsc_safe(x, 8);
}

int lsc_safe16(int x) {
  return lsc_safe(x, 16);
}

int lsc_safe24(int x) {
  return lsc_safe(x, 24);
}

int lsc_safe32(int x) {
  return lsc_safe(x, 32);
}

int lsc_safe40(int x) {
  return lsc_safe(x, 40);
}

int lsc_safe48(int x) {
  return lsc_safe(x, 48);
}

int lsc_safe56(int x) {
  return lsc_safe(x, 56);
}

int lsc_recon_ok(int x, int bits) {
  if (lsc_ok(x, bits) == 0) {
    return 0;
  }
  if (lsc_safe(x, bits) != x) {
    return 0;
  }
  if (x > lsc_max(bits)) {
    return 0;
  }
  return 1;
}
