/*
 * Pointer-free C11 kernel of Uniswap v4 SlippageCheck leftover:
 * i64-scale min_out leftover of validateMinOut (both legs >= min leftover
 * of the unsigned downcast then < min revert MinimumAmountInsufficient;
 * negative delta fail-closes leftover of the signed-to-unsigned downcast),
 * max_in leftover of validateMaxIn (only negative legs checked,
 * paid=0-amount leftover of the unsigned magnitude, positive leg skipped
 * leftover of hook credit), uint_ok leftover of unsigned min/max,
 * to_u_ok leftover of the signed-to-unsigned downcast x>=0.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host digest keys or 128-bit types). Original C; does not copy the
 * upstream Solidity (hash-pinned elsewhere). Host wide ints, downcast
 * helpers and wrapping are not called. Distinct from the packed signed
 * pair leftover and BipsLibrary leftover floor(amount*bips/10000).
 */
int sl_uint_ok(int x) {
  if (x < 0) {
    return 0;
  }
  return 1;
}

int sl_to_u_ok(int x) {
  if (x < 0) {
    return 0;
  }
  return 1;
}

int sl_neg_ok(int x) {
  int m;
  m = 2147483647;
  if (x >= 0) {
    return 0;
  }
  if (x + m < 0) {
    return 0;
  }
  return 1;
}

int sl_min_out(int a0, int a1, int min0, int min1) {
  if (sl_uint_ok(min0) == 0) {
    return 0;
  }
  if (sl_uint_ok(min1) == 0) {
    return 0;
  }
  if (sl_to_u_ok(a0) == 0) {
    return 0;
  }
  if (sl_to_u_ok(a1) == 0) {
    return 0;
  }
  if (a0 < min0) {
    return 0;
  }
  if (a1 < min1) {
    return 0;
  }
  return 1;
}

int sl_max_in(int a0, int a1, int max0, int max1) {
  int paid;
  if (sl_uint_ok(max0) == 0) {
    return 0;
  }
  if (sl_uint_ok(max1) == 0) {
    return 0;
  }
  if (a0 < 0) {
    if (sl_neg_ok(a0) == 0) {
      return 0;
    }
    paid = 0 - a0;
    if (max0 < paid) {
      return 0;
    }
  }
  if (a1 < 0) {
    if (sl_neg_ok(a1) == 0) {
      return 0;
    }
    paid = 0 - a1;
    if (max1 < paid) {
      return 0;
    }
  }
  return 1;
}

int sl_recon(void) {
  if (sl_max_in(0 - 1000, 0 - 400, 1000, 400) != 1) {
    return 0;
  }
  if (sl_min_out(1000, 400, 1000, 400) != 1) {
    return 0;
  }
  if (sl_max_in(100, 0 - 400, 0, 400) != 1) {
    return 0;
  }
  if (sl_min_out(1000, 500, 1000, 500) != 1) {
    return 0;
  }
  if (sl_min_out(1000, 500, 1001, 500) != 0) {
    return 0;
  }
  if (sl_max_in(0 - 1000, 0 - 400, 999, 400) != 0) {
    return 0;
  }
  return 1;
}

int sl_mint_burn(void) {
  if (sl_max_in(0 - 1000, 0 - 400, 1000, 400) != 1) {
    return 0;
  }
  if (sl_min_out(1000, 400, 1000, 400) != 1) {
    return 0;
  }
  if (sl_max_in(0, 0, 0, 0) != 1) {
    return 0;
  }
  if (sl_min_out(0, 0, 0, 0) != 1) {
    return 0;
  }
  if (sl_min_out(0 - 1, 500, 0, 0) != 0) {
    return 0;
  }
  if (sl_max_in(100, 0 - 400, 0, 399) != 0) {
    return 0;
  }
  return 1;
}
