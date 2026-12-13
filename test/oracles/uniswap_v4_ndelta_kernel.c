/*
 * Pointer-free C11 kernel of Uniswap v4 NonzeroDeltaCount leftover:
 * i64-scale checked increment leftover of host transient add-one,
 * checked decrement leftover of host wrapping sub (underflow fail-closed),
 * read leftover of TransientStateLibrary.getNonzeroDeltaCount,
 * lock_ok leftover of unlock requiring count==0, apply leftover of
 * PoolManager._accountDelta (zero-to-nonzero inc, nonzero-to-zero dec, delta==0)
 * no-op). Eligible for lin_from_c (no pointers, no record types, no
 * float, no host digest keys or 128-bit types). Original C; does not
 * copy the upstream Solidity (hash-pinned elsewhere). Host transient
 * load/store, wide ints, packed slots and wrapping sub are not
 * called. Distinct from CurrencyDelta leftover (pack+signed apply).
 */
int ndc_u16_max(void) {
  return 65535;
}

int ndc_count_ok(int count) {
  if (count < 0) {
    return 0;
  }
  if (count > 65535) {
    return 0;
  }
  return 1;
}

int ndc_read(int count) {
  if (ndc_count_ok(count) == 0) {
    return 0;
  }
  return count;
}

int ndc_inc_ok(int count) {
  if (ndc_count_ok(count) == 0) {
    return 0;
  }
  if (count >= 65535) {
    return 0;
  }
  return 1;
}

int ndc_inc(int count) {
  if (ndc_inc_ok(count) == 0) {
    return 0;
  }
  return count + 1;
}

int ndc_dec_ok(int count) {
  if (ndc_count_ok(count) == 0) {
    return 0;
  }
  if (count <= 0) {
    return 0;
  }
  return 1;
}

int ndc_dec(int count) {
  if (ndc_dec_ok(count) == 0) {
    return 0;
  }
  return count - 1;
}

int ndc_lock_ok(int count) {
  if (ndc_count_ok(count) == 0) {
    return 0;
  }
  if (count == 0) {
    return 1;
  }
  return 0;
}

int ndc_add_ok(int a, int b) {
  if (b > 0) {
    if (a > 0) {
      if (a > (2147483647 - b)) {
        return 0;
      }
    }
  }
  if (b < 0) {
    if (a < 0) {
      if (a < ((0 - 2147483647) - b)) {
        return 0;
      }
    }
  }
  return 1;
}

int ndc_next_ok(int prev, int delta) {
  if (ndc_add_ok(prev, delta) == 0) {
    return 0;
  }
  return 1;
}

int ndc_next(int prev, int delta) {
  if (ndc_next_ok(prev, delta) == 0) {
    return 0;
  }
  return prev + delta;
}

int ndc_apply_ok(int count, int prev, int delta) {
  int next;
  if (ndc_count_ok(count) == 0) {
    return 0;
  }
  if (delta == 0) {
    return 1;
  }
  if (ndc_next_ok(prev, delta) == 0) {
    return 0;
  }
  next = prev + delta;
  if (next == 0) {
    if (ndc_dec_ok(count) == 0) {
      return 0;
    }
    return 1;
  }
  if (prev == 0) {
    if (ndc_inc_ok(count) == 0) {
      return 0;
    }
    return 1;
  }
  return 1;
}

int ndc_apply_count(int count, int prev, int delta) {
  int next;
  if (ndc_apply_ok(count, prev, delta) == 0) {
    return 0;
  }
  if (delta == 0) {
    return count;
  }
  next = prev + delta;
  if (next == 0) {
    return ndc_dec(count);
  }
  if (prev == 0) {
    return ndc_inc(count);
  }
  return count;
}

int ndc_recon_inc_dec(int n) {
  int c;
  int i;
  if (n < 0) {
    return 0;
  }
  if (n > 65535) {
    return 0;
  }
  c = 0;
  i = 0;
  while (i < n) {
    if (ndc_inc_ok(c) == 0) {
      return 0;
    }
    c = ndc_inc(c);
    i = i + 1;
  }
  i = 0;
  while (i < n) {
    if (ndc_dec_ok(c) == 0) {
      return 0;
    }
    c = ndc_dec(c);
    i = i + 1;
  }
  if (c != 0) {
    return 0;
  }
  if (ndc_lock_ok(c) != 1) {
    return 0;
  }
  return 1;
}

int ndc_swap_settle(void) {
  int c;
  c = ndc_apply_count(0, 0, 1000);
  if (c != 1) {
    return 0;
  }
  c = ndc_apply_count(c, 0, 0 - 997);
  if (c != 2) {
    return 0;
  }
  c = ndc_apply_count(c, 1000, 0 - 1000);
  if (c != 1) {
    return 0;
  }
  c = ndc_apply_count(c, 0 - 997, 997);
  if (c != 0) {
    return 0;
  }
  if (ndc_lock_ok(c) != 1) {
    return 0;
  }
  return 1;
}
