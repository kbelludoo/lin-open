/*
 * Pointer-free C11 kernel of Uniswap v4 overflow-gate leftover:
 * i64-scale 16-bit unsigned downcast leftover of host price/liquidity casts,
 * signed-to-unsigned leftover that rejects x<0, signed downcast leftover,
 * unsigned-to-signed same-width leftover, unsigned-to-signed downcast
 * leftover with bound 32768 leftover of host 1 shifted 127. Eligible
 * for lin_from_c (no pointers, no record types, no float, no host digest
 * keys or 128-bit types). Original C; does not copy the upstream
 * Solidity (hash-pinned elsewhere). Host wide ints, revert helpers and
 * wide shifts are not called. Distinct from LFJ unsigned-only leftover
 * (n in {8,16,24,32,40,48,56}).
 */
int sc_u16_max(void) {
  return 65535;
}

int sc_i16_max(void) {
  return 32767;
}

int sc_i16_min(void) {
  return 0 - 32768;
}

int sc_i16_bound(void) {
  return 32768;
}

int sc_to_u16_ok(int x) {
  if (x < 0) {
    return 0;
  }
  if (x > 65535) {
    return 0;
  }
  return 1;
}

int sc_to_u16(int x) {
  if (sc_to_u16_ok(x) == 0) {
    return 0;
  }
  return x;
}

int sc_to_u16_from_i_ok(int x) {
  if (x < 0) {
    return 0;
  }
  if (sc_to_u16_ok(x) == 0) {
    return 0;
  }
  return 1;
}

int sc_to_u16_from_i(int x) {
  if (sc_to_u16_from_i_ok(x) == 0) {
    return 0;
  }
  return x;
}

int sc_to_i16_ok(int x) {
  if (x < (0 - 32768)) {
    return 0;
  }
  if (x > 32767) {
    return 0;
  }
  return 1;
}

int sc_to_i16(int x) {
  if (sc_to_i16_ok(x) == 0) {
    return 0;
  }
  return x;
}

int sc_to_i64_from_u_ok(int x) {
  if (x < 0) {
    return 0;
  }
  return 1;
}

int sc_to_i64_from_u(int x) {
  if (sc_to_i64_from_u_ok(x) == 0) {
    return 0;
  }
  return x;
}

int sc_to_i16_from_u_ok(int x) {
  if (x < 0) {
    return 0;
  }
  if (x >= 32768) {
    return 0;
  }
  return 1;
}

int sc_to_i16_from_u(int x) {
  if (sc_to_i16_from_u_ok(x) == 0) {
    return 0;
  }
  return x;
}

int sc_recon_u16(int x) {
  if (sc_to_u16_ok(x) == 0) {
    return 0;
  }
  if (sc_to_u16(x) != x) {
    return 0;
  }
  return 1;
}

int sc_recon_i16(int x) {
  if (sc_to_i16_ok(x) == 0) {
    return 0;
  }
  if (sc_to_i16(x) != x) {
    return 0;
  }
  return 1;
}

int sc_recon_signed_unsigned(int x) {
  if (x < 0) {
    return 0;
  }
  if (sc_to_i16_ok(x) == 0) {
    return 0;
  }
  if (sc_to_u16_from_i(sc_to_i16(x)) != x) {
    return 0;
  }
  if (sc_to_i16(sc_to_u16_from_i(x)) != x) {
    return 0;
  }
  return 1;
}

int sc_recon_u_to_i(int x) {
  if (sc_to_i16_from_u_ok(x) == 0) {
    return 0;
  }
  if (sc_to_i16_from_u(x) != x) {
    return 0;
  }
  if (sc_to_i64_from_u(x) != x) {
    return 0;
  }
  if (sc_to_i16(x) != x) {
    return 0;
  }
  return 1;
}
