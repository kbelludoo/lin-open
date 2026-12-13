/*
 * Pointer-free C11 kernel of Uniswap v4 Pool leftover:
 * i64-scale clearTick leftover of wiping a tick slot after
 * drain flip in modifyLiquidity. should leftover of
 * liquidityDelta<0 AND flipped; apply leftover of should? 0 : keep
 * packed TickInfo; is_empty leftover of Echidna gross==0 before
 * clearTick. Pack is 16+16+16+15 of gross|net|fo0|fo1 leftover of
 * host wide TickInfo fields.
 * Eligible for lin_from_c (no pointers, no record types, no float,
 * no host digest keys or 128-bit types). Original C; does not copy
 * the upstream Solidity (hash-pinned elsewhere). Host storage wipe,
 * packed store, and wide ids are not called. Distinct from
 * updateTick leftover, tickliq leftover, crossTick leftover,
 * getFeeGrowthInside leftover and Position.update leftover.
 */
int ct_tick_ok(int tick) {
  if (tick < (0 - 32768)) {
    return 0;
  }
  if (tick > 32767) {
    return 0;
  }
  return 1;
}

int ct_gross_ok(int g) {
  if (g < 0) {
    return 0;
  }
  if (g > 65535) {
    return 0;
  }
  return 1;
}

int ct_net_ok(int n) {
  if (n < (0 - 32768)) {
    return 0;
  }
  if (n > 32767) {
    return 0;
  }
  return 1;
}

int ct_fo0_ok(int f0) {
  if (f0 < 0) {
    return 0;
  }
  if (f0 > 65535) {
    return 0;
  }
  return 1;
}

int ct_fo1_ok(int f1) {
  if (f1 < 0) {
    return 0;
  }
  if (f1 > 32767) {
    return 0;
  }
  return 1;
}

int ct_pack_ok(int g, int n, int f0, int f1) {
  if (ct_gross_ok(g) == 0) {
    return 0;
  }
  if (ct_net_ok(n) == 0) {
    return 0;
  }
  if (ct_fo0_ok(f0) == 0) {
    return 0;
  }
  if (ct_fo1_ok(f1) == 0) {
    return 0;
  }
  return 1;
}

int ct_pack(int g, int n, int f0, int f1) {
  int tu;
  if (ct_pack_ok(g, n, f0, f1) == 0) {
    return 0;
  }
  if (n >= 0) {
    tu = n;
  } else {
    tu = n + 65536;
  }
  return g + (tu * 65536) + (f0 * 4294967296) + (f1 * 281474976710656);
}

int ct_unpack_ok(int slot) {
  if (slot < 0) {
    return 0;
  }
  return 1;
}

int ct_gross(int slot) {
  if (ct_unpack_ok(slot) == 0) {
    return 0;
  }
  return slot - ((slot / 65536) * 65536);
}

int ct_net(int slot) {
  int u;
  if (ct_unpack_ok(slot) == 0) {
    return 0;
  }
  u = (slot / 65536) - ((slot / 4294967296) * 65536);
  if (u < 32768) {
    return u;
  }
  return u - 65536;
}

int ct_fo0(int slot) {
  if (ct_unpack_ok(slot) == 0) {
    return 0;
  }
  return (slot / 4294967296) - ((slot / 281474976710656) * 65536);
}

int ct_fo1(int slot) {
  if (ct_unpack_ok(slot) == 0) {
    return 0;
  }
  return slot / 281474976710656;
}

int ct_is_empty(int slot) {
  if (ct_unpack_ok(slot) == 0) {
    return 0;
  }
  if (slot == 0) {
    return 1;
  }
  return 0;
}

int ct_should_ok(int delta, int flipped) {
  if (flipped != 0) {
    if (flipped != 1) {
      return 0;
    }
  }
  if (delta < (0 - 9223372036854775807)) {
    return 0;
  }
  return 1;
}

int ct_should(int delta, int flipped) {
  if (ct_should_ok(delta, flipped) == 0) {
    return 0;
  }
  if (delta < 0) {
    if (flipped == 1) {
      return 1;
    }
  }
  return 0;
}

int ct_clear(int slot) {
  if (ct_unpack_ok(slot) == 0) {
    return 0;
  }
  return 0;
}

int ct_apply(int delta, int flipped, int slot) {
  if (ct_should_ok(delta, flipped) == 0) {
    return 0;
  }
  if (ct_unpack_ok(slot) == 0) {
    return 0;
  }
  if (ct_should(delta, flipped) == 1) {
    return 0;
  }
  return slot;
}

int ct_echidna_ok(int delta, int flipped, int after) {
  if (ct_should_ok(delta, flipped) == 0) {
    return 0;
  }
  if (after < 0) {
    return 0;
  }
  if (flipped == 0) {
    return 1;
  }
  if (delta < 0) {
    if (after == 0) {
      return 1;
    }
    return 0;
  }
  if (after > 0) {
    return 1;
  }
  return 0;
}

int ct_recon(void) {
  int s;
  int n;
  if (ct_pack_ok(1000, 0 - 1000, 40, 20) != 1) {
    return 0;
  }
  s = ct_pack(1000, 0 - 1000, 40, 20);
  if (ct_gross(s) != 1000) {
    return 0;
  }
  if (ct_net(s) != (0 - 1000)) {
    return 0;
  }
  if (ct_fo0(s) != 40) {
    return 0;
  }
  if (ct_fo1(s) != 20) {
    return 0;
  }
  if (ct_is_empty(s) != 0) {
    return 0;
  }
  if (ct_should(0 - 1000, 1) != 1) {
    return 0;
  }
  n = ct_apply(0 - 1000, 1, s);
  if (n != 0) {
    return 0;
  }
  if (ct_is_empty(n) != 1) {
    return 0;
  }
  if (ct_clear(s) != 0) {
    return 0;
  }
  if (ct_apply(0 - 500, 0, s) != s) {
    return 0;
  }
  if (ct_apply(1000, 1, s) != s) {
    return 0;
  }
  if (ct_echidna_ok(0 - 1000, 1, 0) != 1) {
    return 0;
  }
  if (ct_echidna_ok(1000, 1, 1000) != 1) {
    return 0;
  }
  return 1;
}

int ct_swap_gate(void) {
  int s;
  int n;
  s = ct_pack(1000, 1000, 40, 20);
  if (ct_should(1000, 1) != 0) {
    return 0;
  }
  if (ct_apply(1000, 1, s) != s) {
    return 0;
  }
  if (ct_should(0 - 1000, 1) != 1) {
    return 0;
  }
  n = ct_apply(0 - 1000, 1, s);
  if (ct_is_empty(n) != 1) {
    return 0;
  }
  if (ct_apply(0 - 500, 0, s) != s) {
    return 0;
  }
  if (ct_echidna_ok(0 - 1000, 1, 0) != 1) {
    return 0;
  }
  return 1;
}
