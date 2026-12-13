/*
 * Pointer-free C11 kernel of Uniswap v4 Pool leftover:
 * i64-scale donate leftover of fee-growth += amount * Q / L
 * (floor), NoLiquidityToReceiveFees when L<=0, negative delta leftover
 * of toBalanceDelta of a positive amount, collect leftover of
 * floor(L*growth/Q) for reconstruction. SCALE leftover of host Q as
 * 65536. Eligible for lin_from_c (no pointers, no record types, no
 * float, no host digest keys or 128-bit types). Original C; does not
 * copy the upstream Solidity (hash-pinned elsewhere). Host Yul, wide
 * ids, wrapping add and host Q are not called. Distinct from fee-inside
 * leftover, position-update leftover, wrapping muldiv leftover and
 * FullMath leftover.
 */
int dn_liq_ok(int liq) {
  if (liq <= 0) {
    return 0;
  }
  return 1;
}

int dn_amount_ok(int amount) {
  if (amount < 0) {
    return 0;
  }
  if (amount > 140737488355327) {
    return 0;
  }
  return 1;
}

int dn_growth_ok(int amount, int liq) {
  if (dn_amount_ok(amount) == 0) {
    return 0;
  }
  if (dn_liq_ok(liq) == 0) {
    return 0;
  }
  return 1;
}

int dn_growth(int amount, int liq) {
  if (dn_growth_ok(amount, liq) == 0) {
    return 0;
  }
  return (amount * 65536) / liq;
}

int dn_rem(int amount, int liq) {
  if (dn_growth_ok(amount, liq) == 0) {
    return 0;
  }
  return (amount * 65536) - dn_growth(amount, liq) * liq;
}

int dn_delta_ok(int amount) {
  if (dn_amount_ok(amount) == 0) {
    return 0;
  }
  return 1;
}

int dn_delta(int amount) {
  if (dn_delta_ok(amount) == 0) {
    return 0;
  }
  return 0 - amount;
}

int dn_collect(int liq, int g) {
  if (liq <= 0) {
    return 0;
  }
  if (g <= 0) {
    return 0;
  }
  if (g > 140737488355327) {
    return 0;
  }
  if (liq > (9223372036854775807 / g)) {
    return 0;
  }
  return (liq * g) / 65536;
}

int dn_apply_ok(int fg, int amount, int liq) {
  int g;
  if (dn_growth_ok(amount, liq) == 0) {
    return 0;
  }
  if (fg < 0) {
    return 0;
  }
  g = dn_growth(amount, liq);
  if (g > 0) {
    if (fg > (9223372036854775807 - g)) {
      return 0;
    }
  }
  return 1;
}

int dn_apply(int fg, int amount, int liq) {
  int g;
  if (dn_apply_ok(fg, amount, liq) == 0) {
    return 0;
  }
  g = dn_growth(amount, liq);
  return fg + g;
}

int dn_recon(void) {
  if (dn_growth(1000, 1000) != 65536) {
    return 0;
  }
  if (dn_rem(1000, 1000) != 0) {
    return 0;
  }
  if (dn_collect(1000, 65536) != 1000) {
    return 0;
  }
  if ((dn_growth(1000, 1000) * 1000 + dn_rem(1000, 1000)) != (1000 * 65536)) {
    return 0;
  }
  if (dn_growth(1, 1000) != 65) {
    return 0;
  }
  if (dn_rem(1, 1000) != 536) {
    return 0;
  }
  if (dn_collect(1000, 65) != 0) {
    return 0;
  }
  if (dn_growth(10000, 10000) != 65536) {
    return 0;
  }
  if (dn_collect(10000, 65536) != 10000) {
    return 0;
  }
  if (dn_liq_ok(0) != 0) {
    return 0;
  }
  return 1;
}

int dn_swap_gate(void) {
  if (dn_growth(997, 1000) != 65339) {
    return 0;
  }
  if (dn_rem(997, 1000) != 392) {
    return 0;
  }
  if (dn_collect(1000, 65339) != 996) {
    return 0;
  }
  if (dn_delta(997) != (0 - 997)) {
    return 0;
  }
  if (dn_apply(0, 997, 1000) != 65339) {
    return 0;
  }
  if (dn_liq_ok(0) != 0) {
    return 0;
  }
  return 1;
}
