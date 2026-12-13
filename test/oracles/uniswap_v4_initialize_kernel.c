/*
 * Pointer-free C11 kernel of Uniswap v4 Pool leftover:
 * i64-scale initialize leftover of PoolAlreadyInitialized /
 * PoolNotInitialized, tick_at leftover of getTickAtSqrtPrice at
 * 16-bit-scale ONE=256 leftover of Q96 one, empty-pack leftover of
 * packed sqrt/tick/lp with protocolFee=0, set_protocol leftover of
 * setProtocolFee after checkPoolInitialized.
 * Eligible for lin_from_c (no pointers, no record types, no float,
 * no host digest keys or 128-bit types). Original C; does not copy
 * the upstream Solidity (hash-pinned elsewhere). Host Yul packed
 * store, wide ids and wrapping add are not called. Distinct from
 * packed-slot leftover, TickMath leftover, updateTick leftover,
 * donate leftover and tickliq leftover.
 */
int ini_already(int before) {
  if (before == 0) {
    return 0;
  }
  return 1;
}

int ini_not_init(int before) {
  if (before == 0) {
    return 1;
  }
  return 0;
}

int ini_check(int before) {
  if (before == 0) {
    return 0;
  }
  return 1;
}

int ini_lp_ok(int lp) {
  if (lp < 0) {
    return 0;
  }
  if (lp > 32767) {
    return 0;
  }
  return 1;
}

int ini_tick_at_ok(int price) {
  if (price == 256) {
    return 1;
  }
  if (price == 257) {
    return 1;
  }
  if (price == 255) {
    return 1;
  }
  if (price == 240) {
    return 1;
  }
  if (price == 272) {
    return 1;
  }
  return 0;
}

int ini_tick_at(int price) {
  if (ini_tick_at_ok(price) == 0) {
    return 0;
  }
  if (price == 256) {
    return 0;
  }
  if (price == 257) {
    return 1;
  }
  if (price == 255) {
    return 0 - 1;
  }
  if (price == 240) {
    return 0 - 16;
  }
  if (price == 272) {
    return 16;
  }
  return 0;
}

int ini_pack_ok(int sp, int t, int lp) {
  if (sp < 0) {
    return 0;
  }
  if (sp > 65535) {
    return 0;
  }
  if (t < (0 - 32768)) {
    return 0;
  }
  if (t > 32767) {
    return 0;
  }
  if (ini_lp_ok(lp) == 0) {
    return 0;
  }
  return 1;
}

int ini_pack(int sp, int t, int lp) {
  int tu;
  if (ini_pack_ok(sp, t, lp) == 0) {
    return 0;
  }
  if (t >= 0) {
    tu = t;
  } else {
    tu = t + 65536;
  }
  return sp + (tu * 65536) + (lp * 281474976710656);
}

int ini_unpack_ok(int slot) {
  if (slot < 0) {
    return 0;
  }
  return 1;
}

int ini_sqrt(int slot) {
  if (ini_unpack_ok(slot) == 0) {
    return 0;
  }
  return slot - ((slot / 65536) * 65536);
}

int ini_tick(int slot) {
  int u;
  if (ini_unpack_ok(slot) == 0) {
    return 0;
  }
  u = (slot / 65536) - ((slot / 4294967296) * 65536);
  if (u < 32768) {
    return u;
  }
  return u - 65536;
}

int ini_protocol(int slot) {
  if (ini_unpack_ok(slot) == 0) {
    return 0;
  }
  return (slot / 4294967296) - ((slot / 281474976710656) * 65536);
}

int ini_lp(int slot) {
  if (ini_unpack_ok(slot) == 0) {
    return 0;
  }
  return slot / 281474976710656;
}

int ini_init_ok(int before, int price, int lp) {
  int t;
  if (ini_already(before) == 1) {
    return 0;
  }
  if (ini_tick_at_ok(price) == 0) {
    return 0;
  }
  if (ini_lp_ok(lp) == 0) {
    return 0;
  }
  t = ini_tick_at(price);
  if (ini_pack_ok(price, t, lp) == 0) {
    return 0;
  }
  return 1;
}

int ini_init_slot(int before, int price, int lp) {
  int t;
  if (ini_init_ok(before, price, lp) == 0) {
    return 0;
  }
  t = ini_tick_at(price);
  return ini_pack(price, t, lp);
}

int ini_init_tick(int before, int price, int lp) {
  if (ini_init_ok(before, price, lp) == 0) {
    return 0;
  }
  return ini_tick_at(price);
}

int ini_pf_ok(int pf) {
  if (pf < 0) {
    return 0;
  }
  if (pf > 65535) {
    return 0;
  }
  return 1;
}

int ini_set_protocol(int before, int slot, int pf) {
  int old;
  if (ini_check(before) == 0) {
    return 0;
  }
  if (ini_unpack_ok(slot) == 0) {
    return 0;
  }
  if (ini_pf_ok(pf) == 0) {
    return 0;
  }
  old = ini_protocol(slot);
  return (slot - (old * 4294967296)) + (pf * 4294967296);
}

int ini_set_lp(int before, int slot, int lp) {
  int old;
  if (ini_check(before) == 0) {
    return 0;
  }
  if (ini_unpack_ok(slot) == 0) {
    return 0;
  }
  if (ini_lp_ok(lp) == 0) {
    return 0;
  }
  old = ini_lp(slot);
  return (slot - (old * 281474976710656)) + (lp * 281474976710656);
}

int ini_recon(void) {
  int s;
  int n;
  if (ini_init_ok(0, 256, 3000) != 1) {
    return 0;
  }
  s = ini_init_slot(0, 256, 3000);
  if (ini_sqrt(s) != 256) {
    return 0;
  }
  if (ini_tick(s) != 0) {
    return 0;
  }
  if (ini_protocol(s) != 0) {
    return 0;
  }
  if (ini_lp(s) != 3000) {
    return 0;
  }
  if (ini_init_tick(0, 256, 3000) != 0) {
    return 0;
  }
  n = ini_set_protocol(256, s, 1000);
  if (n != 844429225099264256) {
    return 0;
  }
  if (ini_protocol(n) != 1000) {
    return 0;
  }
  if (ini_sqrt(n) != 256) {
    return 0;
  }
  if (ini_lp(n) != 3000) {
    return 0;
  }
  if (ini_already(256) != 1) {
    return 0;
  }
  if (ini_init_slot(256, 256, 3000) != 0) {
    return 0;
  }
  if (ini_check(0) != 0) {
    return 0;
  }
  if (ini_not_init(0) != 1) {
    return 0;
  }
  return 1;
}

int ini_swap_gate(void) {
  int s;
  if (ini_check(0) != 0) {
    return 0;
  }
  if (ini_not_init(0) != 1) {
    return 0;
  }
  s = ini_init_slot(0, 256, 3000);
  if (ini_sqrt(s) != 256) {
    return 0;
  }
  if (ini_check(256) != 1) {
    return 0;
  }
  if (ini_already(256) != 1) {
    return 0;
  }
  if (ini_init_ok(256, 256, 3000) != 0) {
    return 0;
  }
  if (ini_set_protocol(0, s, 1000) != 0) {
    return 0;
  }
  return 1;
}
