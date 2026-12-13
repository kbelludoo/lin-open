/*
 * Pointer-free C11 kernel of Uniswap v4 Pool leftover:
 * i64-scale setLPFee leftover of writing packed lpFee after
 * PoolManager.updateDynamicLPFee gates. is_dynamic leftover of
 * LPFeeLibrary.isDynamicFee (key.fee == DYNAMIC_FEE_FLAG);
 * validate leftover of fee<=MAX_LP_FEE; auth leftover of
 * caller==hooks; check leftover of checkPoolInitialized
 * (sqrtPrice!=0); apply leftover of those gates then packed setLpFee.
 * Pack is 16+16+16+15 of sqrt|tick|protocol|lp leftover of
 * host wide packed fields. DYNAMIC leftover of 32768 leftover of
 * 0x800000. MAX leftover of 32767 leftover of 1_000_000.
 * Eligible for lin_from_c (no pointers, no record types, no float,
 * no host digest keys or 128-bit types). Original C; does not copy
 * the upstream Solidity (hash-pinned elsewhere). Host packed store
 * and wide ids are not called. Distinct from LPFeeLibrary leftover,
 * initialize leftover, packed-slot leftover and ProtocolFeeLibrary leftover.
 */
int slf_price_ok(int p) {
  if (p < 1) {
    return 0;
  }
  if (p > 65535) {
    return 0;
  }
  return 1;
}

int slf_tick_ok(int t) {
  if (t < (0 - 32768)) {
    return 0;
  }
  if (t > 32767) {
    return 0;
  }
  return 1;
}

int slf_proto_ok(int f) {
  if (f < 0) {
    return 0;
  }
  if (f > 65535) {
    return 0;
  }
  return 1;
}

int slf_lp_ok(int f) {
  if (f < 0) {
    return 0;
  }
  if (f > 32767) {
    return 0;
  }
  return 1;
}

int slf_key_ok(int fee) {
  if (fee < 0) {
    return 0;
  }
  if (fee > 32768) {
    return 0;
  }
  return 1;
}

int slf_id_ok(int x) {
  if (x < 1) {
    return 0;
  }
  if (x > 65535) {
    return 0;
  }
  return 1;
}

int slf_pack_ok(int sqrtp, int tick, int proto, int lp) {
  if (slf_price_ok(sqrtp) == 0) {
    return 0;
  }
  if (slf_tick_ok(tick) == 0) {
    return 0;
  }
  if (slf_proto_ok(proto) == 0) {
    return 0;
  }
  if (slf_lp_ok(lp) == 0) {
    return 0;
  }
  return 1;
}

int slf_pack(int sqrtp, int tick, int proto, int lp) {
  int tu;
  if (slf_pack_ok(sqrtp, tick, proto, lp) == 0) {
    return 0;
  }
  if (tick >= 0) {
    tu = tick;
  } else {
    tu = tick + 65536;
  }
  return sqrtp + (tu * 65536) + (proto * 4294967296) + (lp * 281474976710656);
}

int slf_unpack_ok(int slot) {
  if (slot < 0) {
    return 0;
  }
  return 1;
}

int slf_sqrt(int slot) {
  if (slf_unpack_ok(slot) == 0) {
    return 0;
  }
  return slot - ((slot / 65536) * 65536);
}

int slf_tick(int slot) {
  int u;
  if (slf_unpack_ok(slot) == 0) {
    return 0;
  }
  u = (slot / 65536) - ((slot / 4294967296) * 65536);
  if (u < 32768) {
    return u;
  }
  return u - 65536;
}

int slf_proto(int slot) {
  if (slf_unpack_ok(slot) == 0) {
    return 0;
  }
  return (slot / 4294967296) - ((slot / 281474976710656) * 65536);
}

int slf_lp(int slot) {
  if (slf_unpack_ok(slot) == 0) {
    return 0;
  }
  return slot / 281474976710656;
}

int slf_is_init(int price) {
  if (price == 0) {
    return 0;
  }
  if (slf_price_ok(price) == 0) {
    return 0;
  }
  return 1;
}

int slf_is_dynamic(int key_fee) {
  if (slf_key_ok(key_fee) == 0) {
    return 0;
  }
  if (key_fee == 32768) {
    return 1;
  }
  return 0;
}

int slf_validate(int fee) {
  if (slf_lp_ok(fee) == 0) {
    return 0;
  }
  return 1;
}

int slf_auth(int sender, int hooks) {
  if (slf_id_ok(sender) == 0) {
    return 0;
  }
  if (slf_id_ok(hooks) == 0) {
    return 0;
  }
  if (sender == hooks) {
    return 1;
  }
  return 0;
}

int slf_set_lp(int slot, int new_fee) {
  if (slf_unpack_ok(slot) == 0) {
    return 0;
  }
  if (slf_lp_ok(new_fee) == 0) {
    return 0;
  }
  return slf_pack(slf_sqrt(slot), slf_tick(slot), slf_proto(slot), new_fee);
}

int slf_gate_ok(int key_fee, int sender, int hooks, int slot, int new_fee) {
  if (slf_unpack_ok(slot) == 0) {
    return 0;
  }
  if (slf_is_init(slf_sqrt(slot)) == 0) {
    return 0;
  }
  if (slf_is_dynamic(key_fee) == 0) {
    return 0;
  }
  if (slf_auth(sender, hooks) == 0) {
    return 0;
  }
  if (slf_validate(new_fee) == 0) {
    return 0;
  }
  return 1;
}

int slf_apply(int key_fee, int sender, int hooks, int slot, int new_fee) {
  if (slf_gate_ok(key_fee, sender, hooks, slot, new_fee) == 0) {
    return 0;
  }
  return slf_set_lp(slot, new_fee);
}

int slf_recon(void) {
  int s;
  int n;
  if (slf_pack_ok(256, 0, 1000, 0) != 1) {
    return 0;
  }
  s = slf_pack(256, 0, 1000, 0);
  if (slf_sqrt(s) != 256) {
    return 0;
  }
  if (slf_tick(s) != 0) {
    return 0;
  }
  if (slf_proto(s) != 1000) {
    return 0;
  }
  if (slf_lp(s) != 0) {
    return 0;
  }
  if (slf_is_init(256) != 1) {
    return 0;
  }
  if (slf_is_dynamic(32768) != 1) {
    return 0;
  }
  if (slf_is_dynamic(3000) != 0) {
    return 0;
  }
  if (slf_validate(32767) != 1) {
    return 0;
  }
  if (slf_validate(32768) != 0) {
    return 0;
  }
  n = slf_set_lp(s, 3000);
  if (slf_sqrt(n) != 256) {
    return 0;
  }
  if (slf_tick(n) != 0) {
    return 0;
  }
  if (slf_proto(n) != 1000) {
    return 0;
  }
  if (slf_lp(n) != 3000) {
    return 0;
  }
  if (slf_apply(32768, 1, 1, s, 3000) != n) {
    return 0;
  }
  if (slf_apply(3000, 1, 1, s, 3000) != 0) {
    return 0;
  }
  if (slf_apply(32768, 2, 1, s, 3000) != 0) {
    return 0;
  }
  if (slf_apply(32768, 1, 1, 0, 3000) != 0) {
    return 0;
  }
  return 1;
}

int slf_swap_gate(void) {
  int s0;
  int s1;
  int s2;
  s0 = slf_pack(256, 0, 0, 0);
  if (slf_lp(s0) != 0) {
    return 0;
  }
  s1 = slf_apply(32768, 1, 1, s0, 3000);
  if (slf_lp(s1) != 3000) {
    return 0;
  }
  if (slf_sqrt(s1) != 256) {
    return 0;
  }
  if (slf_apply(3000, 1, 1, s1, 1000) != 0) {
    return 0;
  }
  if (slf_apply(32768, 2, 1, s1, 1000) != 0) {
    return 0;
  }
  if (slf_apply(0, 1, 1, s0, 3000) != 0) {
    return 0;
  }
  s2 = slf_apply(32768, 1, 1, s1, 1000);
  if (slf_lp(s2) != 1000) {
    return 0;
  }
  if (slf_proto(s2) != 0) {
    return 0;
  }
  return 1;
}
