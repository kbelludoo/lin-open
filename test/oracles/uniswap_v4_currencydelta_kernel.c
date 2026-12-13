/*
 * Pointer-free C11 kernel of Uniswap v4 unlock-delta leftover:
 * i64-scale 16+16 pack of account|currency leftover of the host slot hash,
 * checked signed apply leftover of previous plus narrow delta that MAY
 * go negative (debt), two-currency get leftover of transient load, settled
 * next==0 leftover of unlock. Eligible for lin_from_c (no pointers, no
 * record types, no float, no host digest keys or 128-bit types). Original
 * C; does not copy the upstream Solidity (hash-pinned elsewhere). Host
 * Yul, transient load/store, slot hashing and wide signed hosts are not
 * called.
 */
int cd_i64_max(void) {
  return 9223372036854775807;
}

int cd_i64_min(void) {
  return (0 - 9223372036854775807) - 1;
}

int cd_mask16(void) {
  return 65535;
}

int cd_add_ok(int prev, int d) {
  int minv;
  minv = (0 - 9223372036854775807) - 1;
  if (d > 0) {
    if (prev > 9223372036854775807 - d) {
      return 0;
    }
    return 1;
  }
  if (d < 0) {
    if (d == minv) {
      if (prev < 0) {
        return 0;
      }
      return 1;
    }
    if (prev < minv - d) {
      return 0;
    }
    return 1;
  }
  return 1;
}

int cd_apply_ok(int prev, int d) {
  return cd_add_ok(prev, d);
}

int cd_apply(int prev, int d) {
  if (cd_add_ok(prev, d) == 0) {
    return 0;
  }
  return prev + d;
}

int cd_apply_prev(int prev, int d) {
  if (cd_add_ok(prev, d) == 0) {
    return 0;
  }
  return prev;
}

int cd_settled(int next) {
  if (next == 0) {
    return 1;
  }
  return 0;
}

int cd_pack_ok(int account, int currency) {
  if (account < 0) {
    return 0;
  }
  if (currency < 0) {
    return 0;
  }
  if (account > 65535) {
    return 0;
  }
  if (currency > 65535) {
    return 0;
  }
  return 1;
}

int cd_pack(int account, int currency) {
  if (cd_pack_ok(account, currency) == 0) {
    return 0;
  }
  return account + (currency * 65536);
}

int cd_unpack_ok(int slot) {
  if (slot < 0) {
    return 0;
  }
  if (slot > 4294967295) {
    return 0;
  }
  return 1;
}

int cd_unpack_account(int slot) {
  if (cd_unpack_ok(slot) == 0) {
    return 0;
  }
  return slot - ((slot / 65536) * 65536);
}

int cd_unpack_currency(int slot) {
  if (cd_unpack_ok(slot) == 0) {
    return 0;
  }
  return slot / 65536;
}

int cd_get(int c0, int d0, int c1, int d1, int currency) {
  if (currency < 0) {
    return 0;
  }
  if (currency == c0) {
    return d0;
  }
  if (currency == c1) {
    return d1;
  }
  return 0;
}

int cd_apply_pair_ok(int c0, int d0, int c1, int d1, int currency, int d) {
  int prev;
  if (currency < 0) {
    return 0;
  }
  if (currency == c0) {
    prev = d0;
  } else {
    if (currency == c1) {
      prev = d1;
    } else {
      prev = 0;
    }
  }
  return cd_add_ok(prev, d);
}

int cd_apply_pair(int c0, int d0, int c1, int d1, int currency, int d) {
  int prev;
  if (cd_apply_pair_ok(c0, d0, c1, d1, currency, d) == 0) {
    return 0;
  }
  if (currency == c0) {
    prev = d0;
  } else {
    if (currency == c1) {
      prev = d1;
    } else {
      prev = 0;
    }
  }
  return prev + d;
}

int cd_recon(int prev, int d) {
  int nxt;
  int back;
  if (cd_add_ok(prev, d) == 0) {
    return 0;
  }
  nxt = prev + d;
  if (cd_add_ok(nxt, 0 - d) == 0) {
    return 0;
  }
  back = nxt + (0 - d);
  if (back != prev) {
    return 0;
  }
  return 1;
}

int cd_recon_pack(int account, int currency) {
  int slot;
  if (cd_pack_ok(account, currency) == 0) {
    return 0;
  }
  slot = account + (currency * 65536);
  if (cd_unpack_account(slot) != account) {
    return 0;
  }
  if (cd_unpack_currency(slot) != currency) {
    return 0;
  }
  return 1;
}
