/*
 * Pointer-free C11 kernel of Uniswap v4 CurrencyReserves leftover:
 * i64-scale currency id leftover of Currency (0 = native ETH),
 * reserves leftover of the synced snapshot slot, sync leftover of
 * syncCurrencyAndReserves, get leftover of getSyncedCurrency /
 * TransientStateLibrary.getSyncedReserves (native returns 0), raw
 * leftover of CurrencyReserves slot read, reset leftover of resetCurrency
 * (currency becomes 0, raw reserves unchanged), paid leftover of settle
 * ERC20 checked current-synced, settle_native leftover of msg.value.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host digest keys or 128-bit types). Original C; does not copy the
 * upstream Solidity (hash-pinned elsewhere). Host transient load/store,
 * wide ints, packed slots and wrapping sub are not called. Distinct
 * from CurrencyDelta leftover (pack plus signed apply) and
 * NonzeroDeltaCount leftover (open-delta count).
 */
int cr_u16_max(void) {
  return 65535;
}

int cr_currency_ok(int currency) {
  if (currency < 0) {
    return 0;
  }
  if (currency > 65535) {
    return 0;
  }
  return 1;
}

int cr_reserves_ok(int reserves) {
  if (reserves < 0) {
    return 0;
  }
  return 1;
}

int cr_is_native(int currency) {
  if (cr_currency_ok(currency) == 0) {
    return 0;
  }
  if (currency == 0) {
    return 1;
  }
  return 0;
}

int cr_sync_ok(int currency, int reserves) {
  if (cr_currency_ok(currency) == 0) {
    return 0;
  }
  if (cr_reserves_ok(reserves) == 0) {
    return 0;
  }
  return 1;
}

int cr_get_currency(int currency, int reserves) {
  if (cr_sync_ok(currency, reserves) == 0) {
    return 0;
  }
  return currency;
}

int cr_get_reserves_raw(int currency, int reserves) {
  if (cr_sync_ok(currency, reserves) == 0) {
    return 0;
  }
  return reserves;
}

int cr_get_reserves(int currency, int reserves) {
  if (cr_sync_ok(currency, reserves) == 0) {
    return 0;
  }
  if (cr_is_native(currency) == 1) {
    return 0;
  }
  return reserves;
}

int cr_reset_currency(int currency, int reserves) {
  if (cr_sync_ok(currency, reserves) == 0) {
    return 0;
  }
  return 0;
}

int cr_reset_reserves(int currency, int reserves) {
  if (cr_sync_ok(currency, reserves) == 0) {
    return 0;
  }
  return reserves;
}

int cr_sync_currency(int currency, int balance) {
  if (cr_sync_ok(currency, balance) == 0) {
    return 0;
  }
  if (cr_is_native(currency) == 1) {
    return 0;
  }
  return currency;
}

int cr_sync_reserves(int currency, int balance) {
  if (cr_sync_ok(currency, balance) == 0) {
    return 0;
  }
  if (cr_is_native(currency) == 1) {
    return 0;
  }
  return balance;
}

int cr_paid_ok(int current, int synced) {
  if (current < 0) {
    return 0;
  }
  if (synced < 0) {
    return 0;
  }
  if (current < synced) {
    return 0;
  }
  return 1;
}

int cr_paid(int current, int synced) {
  if (cr_paid_ok(current, synced) == 0) {
    return 0;
  }
  return current - synced;
}

int cr_settle_native(int msg_value) {
  if (msg_value < 0) {
    return 0;
  }
  return msg_value;
}

int cr_recon_paid(int synced, int x) {
  int current;
  if (cr_reserves_ok(synced) == 0) {
    return 0;
  }
  if (x < 0) {
    return 0;
  }
  current = synced + x;
  if (current < synced) {
    return 0;
  }
  if (cr_paid(current, synced) != x) {
    return 0;
  }
  return 1;
}

int cr_swap_settle(void) {
  int p0;
  int p1;
  p0 = cr_paid(11000, 10000);
  if (p0 != 1000) {
    return 0;
  }
  p1 = cr_paid(20997, 20000);
  if (p1 != 997) {
    return 0;
  }
  if (cr_get_reserves(1, 10000) != 10000) {
    return 0;
  }
  if (cr_get_reserves(0, 10000) != 0) {
    return 0;
  }
  if (cr_reset_currency(1, 10000) != 0) {
    return 0;
  }
  if (cr_reset_reserves(1, 10000) != 10000) {
    return 0;
  }
  if (cr_settle_native(1000) != 1000) {
    return 0;
  }
  return 1;
}
