/*
 * Pointer-free C11 kernel of Uniswap v4 Pool leftover:
 * i64-scale updateTick leftover of liquidityGross addDelta,
 * flipped leftover of (after==0)!=(before==0), first-init copy_fo
 * leftover of feeGrowthOutside=feeGrowthGlobal when before==0 and
 * tick<=current, net leftover of upper? net-delta : net+delta.
 * Eligible for lin_from_c (no pointers, no record types, no float,
 * no host digest keys or 128-bit types). Original C; does not copy
 * the upstream Solidity (hash-pinned elsewhere). Host Yul packed
 * store of gross|net, wide ids and wrapping add are not called.
 * Distinct from tickliq leftover, standalone addDelta leftover,
 * cross leftover, fee-inside leftover and position leftover.
 */
int ut_add_ok(int x, int y) {
  int mag;
  if (x < 0) {
    return 0;
  }
  if (y < (0 - 9223372036854775807)) {
    return 0;
  }
  if (y >= 0) {
    if (x > (9223372036854775807 - y)) {
      return 0;
    }
    return 1;
  }
  mag = 0 - y;
  if (mag > x) {
    return 0;
  }
  return 1;
}

int ut_after(int x, int y) {
  if (ut_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int ut_flipped(int x, int y) {
  int after;
  int a0;
  int x0;
  if (ut_add_ok(x, y) == 0) {
    return 0;
  }
  after = ut_after(x, y);
  a0 = 0;
  x0 = 0;
  if (after == 0) {
    a0 = 1;
  }
  if (x == 0) {
    x0 = 1;
  }
  if (a0 == x0) {
    return 0;
  }
  return 1;
}

int ut_copy_fo(int before, int tick, int current, int glo, int prev) {
  if (before < 0) {
    return 0;
  }
  if (glo < 0) {
    return 0;
  }
  if (prev < 0) {
    return 0;
  }
  if (before == 0) {
    if (tick <= current) {
      return glo;
    }
    return 0;
  }
  return prev;
}

int ut_net_ok(int nb, int delta, int upper) {
  int mag;
  if (upper != 0) {
    if (upper != 1) {
      return 0;
    }
  }
  if (delta < (0 - 9223372036854775807)) {
    return 0;
  }
  if (upper == 1) {
    if (delta >= 0) {
      if (nb < ((0 - 9223372036854775807) + delta)) {
        return 0;
      }
      return 1;
    }
    mag = 0 - delta;
    if (nb > (9223372036854775807 - mag)) {
      return 0;
    }
    return 1;
  }
  if (delta >= 0) {
    if (nb > (9223372036854775807 - delta)) {
      return 0;
    }
    return 1;
  }
  mag = 0 - delta;
  if (nb < ((0 - 9223372036854775807) + mag)) {
    return 0;
  }
  return 1;
}

int ut_net(int nb, int delta, int upper) {
  if (ut_net_ok(nb, delta, upper) == 0) {
    return 0;
  }
  if (upper == 1) {
    return nb - delta;
  }
  return nb + delta;
}

int ut_recon(void) {
  if (ut_after(0, 1000) != 1000) {
    return 0;
  }
  if (ut_flipped(0, 1000) != 1) {
    return 0;
  }
  if (ut_after(1000, -1000) != 0) {
    return 0;
  }
  if (ut_flipped(1000, -1000) != 1) {
    return 0;
  }
  if (ut_after(1000, 500) != 1500) {
    return 0;
  }
  if (ut_flipped(1000, 500) != 0) {
    return 0;
  }
  if ((ut_net(0, 1000, 0) + ut_net(0, 1000, 1)) != 0) {
    return 0;
  }
  if (ut_copy_fo(0, 0, 0, 100, 0) != 100) {
    return 0;
  }
  if (ut_copy_fo(0, 10, 0, 100, 0) != 0) {
    return 0;
  }
  if (ut_add_ok(0, 0 - 1) != 0) {
    return 0;
  }
  return 1;
}

int ut_swap_gate(void) {
  if (ut_after(0, 1000) != 1000) {
    return 0;
  }
  if (ut_flipped(0, 1000) != 1) {
    return 0;
  }
  if (ut_copy_fo(0, 0, 0, 100, 0) != 100) {
    return 0;
  }
  if (ut_net(0, 1000, 0) != 1000) {
    return 0;
  }
  if (ut_net(0, 1000, 1) != (0 - 1000)) {
    return 0;
  }
  if (ut_add_ok(0, 0 - 1) != 0) {
    return 0;
  }
  return 1;
}
