/*
 * Pointer-free C11 kernel of Uniswap v4 periphery packed-position leftover:
 * pack truncated poolId (23 bits) | tickUpper (16-bit two's complement) |
 * tickLower (16-bit two's complement) | hasSubscriber (8 bits) into a
 * non-negative i64, with subscribe/unsubscribe of bit 0.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host digest keys or 256-bit packing). Original C; does not copy the
 * upstream Solidity (hash-pinned elsewhere). Host inline machine code
 * and wide host integers are not called.
 */
int u4pi_i64_max(void) {
  return 9223372036854775807;
}

int u4pi_mask8(void) {
  return 255;
}

int u4pi_mask16(void) {
  return 65535;
}

int u4pi_mask_pool(void) {
  return 8388607;
}

int u4pi_tick_lo_off(void) {
  return 8;
}

int u4pi_tick_hi_off(void) {
  return 24;
}

int u4pi_pool_off(void) {
  return 40;
}

int u4pi_tick_min(void) {
  return 0 - 32768;
}

int u4pi_tick_max(void) {
  return 32767;
}

int u4pi_info_ok(int info) {
  if (info < 0) {
    return 0;
  }
  return 1;
}

int u4pi_tick_ok(int t) {
  if (t < u4pi_tick_min()) {
    return 0;
  }
  if (t > u4pi_tick_max()) {
    return 0;
  }
  return 1;
}

int u4pi_pool_ok(int pid) {
  if (pid < 0) {
    return 0;
  }
  if (pid > u4pi_mask_pool()) {
    return 0;
  }
  return 1;
}

int u4pi_init_ok(int pid, int lo, int hi) {
  if (u4pi_pool_ok(pid) == 0) {
    return 0;
  }
  if (u4pi_tick_ok(lo) == 0) {
    return 0;
  }
  if (u4pi_tick_ok(hi) == 0) {
    return 0;
  }
  return 1;
}

int u4pi_pack16(int t) {
  if (u4pi_tick_ok(t) == 0) {
    return 0;
  }
  if (t < 0) {
    return 65536 + t;
  }
  return t;
}

int u4pi_sx16(int w) {
  int b;
  b = w & 65535;
  if (b >= 32768) {
    return b - 65536;
  }
  return b;
}

int u4pi_initialize(int pid, int lo, int hi) {
  int z;
  if (u4pi_init_ok(pid, lo, hi) == 0) {
    return 0;
  }
  z = pid << 40;
  z = z | (u4pi_pack16(hi) << 24);
  z = z | (u4pi_pack16(lo) << 8);
  return z;
}

int u4pi_pool_id(int info) {
  if (u4pi_info_ok(info) == 0) {
    return 0;
  }
  return (info >> 40) & 8388607;
}

int u4pi_tick_lower(int info) {
  if (u4pi_info_ok(info) == 0) {
    return 0;
  }
  return u4pi_sx16(info >> 8);
}

int u4pi_tick_upper(int info) {
  if (u4pi_info_ok(info) == 0) {
    return 0;
  }
  return u4pi_sx16(info >> 24);
}

int u4pi_has_subscriber(int info) {
  if (u4pi_info_ok(info) == 0) {
    return 0;
  }
  if ((info & 255) == 0) {
    return 0;
  }
  return 1;
}

int u4pi_set_subscribe(int info) {
  if (u4pi_info_ok(info) == 0) {
    return 0;
  }
  return info | 1;
}

int u4pi_set_unsubscribe(int info) {
  if (u4pi_info_ok(info) == 0) {
    return 0;
  }
  return (info / 256) * 256;
}

int u4pi_roundtrip_ok(int pid, int lo, int hi) {
  int z;
  if (u4pi_init_ok(pid, lo, hi) == 0) {
    return 0;
  }
  z = u4pi_initialize(pid, lo, hi);
  if (u4pi_pool_id(z) != pid) {
    return 0;
  }
  if (u4pi_tick_lower(z) != lo) {
    return 0;
  }
  if (u4pi_tick_upper(z) != hi) {
    return 0;
  }
  if (u4pi_has_subscriber(z) != 0) {
    return 0;
  }
  return 1;
}
