/*
 * Pointer-free C11 kernel of Uniswap v4 Pool.getFeeGrowthInside leftover:
 * checked (not wrapping) feeGrowthInside from global vs lower/upper outside.
 * Below range inside = lo - uo; above range inside = uo - lo; in range
 * inside = glo - lo - uo. Reconstruction identity: below lo = inside + uo;
 * above uo = inside + lo; in-range glo = inside + lo + uo.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host digest keys or 256-bit growth). Original C; does not copy the
 * upstream Solidity (hash-pinned elsewhere). Host inline machine code
 * and wide host integers are not called.
 */
int u4fg_i64_max(void) {
  return 9223372036854775807;
}

int u4fg_i64_min(void) {
  return 0 - 9223372036854775807 - 1;
}

int u4fg_ticks_ok(int tl, int tu) {
  if (tl >= tu) {
    return 0;
  }
  return 1;
}

int u4fg_growth_ok(int x) {
  if (x < 0) {
    return 0;
  }
  return 1;
}

int u4fg_sub_ok(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (a < b) {
    return 0;
  }
  return 1;
}

int u4fg_region(int tick, int tl, int tu) {
  if (u4fg_ticks_ok(tl, tu) == 0) {
    return 0 - 1;
  }
  if (tick < tl) {
    return 0;
  }
  if (tick >= tu) {
    return 2;
  }
  return 1;
}

int u4fg_inside_ok(int tick, int tl, int tu, int glo, int lo, int uo) {
  int d;
  if (u4fg_ticks_ok(tl, tu) == 0) {
    return 0;
  }
  if (u4fg_growth_ok(glo) == 0) {
    return 0;
  }
  if (u4fg_growth_ok(lo) == 0) {
    return 0;
  }
  if (u4fg_growth_ok(uo) == 0) {
    return 0;
  }
  if (tick < tl) {
    return u4fg_sub_ok(lo, uo);
  }
  if (tick >= tu) {
    return u4fg_sub_ok(uo, lo);
  }
  if (u4fg_sub_ok(glo, lo) == 0) {
    return 0;
  }
  d = glo - lo;
  return u4fg_sub_ok(d, uo);
}

int u4fg_inside(int tick, int tl, int tu, int glo, int lo, int uo) {
  int d;
  if (u4fg_inside_ok(tick, tl, tu, glo, lo, uo) == 0) {
    return 0;
  }
  if (tick < tl) {
    return lo - uo;
  }
  if (tick >= tu) {
    return uo - lo;
  }
  d = glo - lo;
  return d - uo;
}

int u4fg_recon(int tick, int tl, int tu, int glo, int lo, int uo) {
  int z;
  if (u4fg_inside_ok(tick, tl, tu, glo, lo, uo) == 0) {
    return 0;
  }
  z = u4fg_inside(tick, tl, tu, glo, lo, uo);
  if (tick < tl) {
    return z + uo;
  }
  if (tick >= tu) {
    return z + lo;
  }
  return z + lo + uo;
}

int u4fg_pair_ok(int tick, int tl, int tu, int glo0, int lo0, int uo0, int glo1, int lo1, int uo1) {
  if (u4fg_inside_ok(tick, tl, tu, glo0, lo0, uo0) == 0) {
    return 0;
  }
  if (u4fg_inside_ok(tick, tl, tu, glo1, lo1, uo1) == 0) {
    return 0;
  }
  return 1;
}

int u4fg_inside0(int tick, int tl, int tu, int glo0, int lo0, int uo0, int glo1, int lo1, int uo1) {
  if (u4fg_pair_ok(tick, tl, tu, glo0, lo0, uo0, glo1, lo1, uo1) == 0) {
    return 0;
  }
  return u4fg_inside(tick, tl, tu, glo0, lo0, uo0);
}

int u4fg_inside1(int tick, int tl, int tu, int glo0, int lo0, int uo0, int glo1, int lo1, int uo1) {
  if (u4fg_pair_ok(tick, tl, tu, glo0, lo0, uo0, glo1, lo1, uo1) == 0) {
    return 0;
  }
  return u4fg_inside(tick, tl, tu, glo1, lo1, uo1);
}
