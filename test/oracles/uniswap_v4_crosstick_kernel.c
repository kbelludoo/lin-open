/*
 * Pointer-free C11 kernel of Uniswap v4 Pool.crossTick leftover:
 * checked (not wrapping) feeGrowthOutside flip fo' = glo - fo with
 * double-flip identity fo'' = fo, then signed liquidityNet (negated
 * iff zeroForOne) applied with checked addDelta.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host digest keys or 256-bit growth). Original C; does not copy the
 * upstream Solidity (hash-pinned elsewhere). Host inline machine code
 * and wide host integers are not called.
 */
int u4xt_i64_max(void) {
  return 9223372036854775807;
}

int u4xt_i64_min(void) {
  return 0 - 9223372036854775807 - 1;
}

int u4xt_growth_ok(int x) {
  if (x < 0) {
    return 0;
  }
  return 1;
}

int u4xt_sub_ok(int a, int b) {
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

int u4xt_flip_ok(int glo, int fo) {
  return u4xt_sub_ok(glo, fo);
}

int u4xt_flip(int glo, int fo) {
  if (u4xt_flip_ok(glo, fo) == 0) {
    return 0;
  }
  return glo - fo;
}

int u4xt_recon(int glo, int fo) {
  int z;
  if (u4xt_flip_ok(glo, fo) == 0) {
    return 0;
  }
  z = u4xt_flip(glo, fo);
  if (u4xt_flip_ok(glo, z) == 0) {
    return 0;
  }
  return u4xt_flip(glo, z);
}

int u4xt_dir_ok(int zfo) {
  if (zfo == 0) {
    return 1;
  }
  if (zfo == 1) {
    return 1;
  }
  return 0;
}

int u4xt_neg_ok(int net, int zfo) {
  if (u4xt_dir_ok(zfo) == 0) {
    return 0;
  }
  if (zfo == 1) {
    if (net == u4xt_i64_min()) {
      return 0;
    }
  }
  return 1;
}

int u4xt_signed_net(int net, int zfo) {
  if (u4xt_neg_ok(net, zfo) == 0) {
    return 0;
  }
  if (zfo == 0) {
    return net;
  }
  return 0 - net;
}

int u4xt_add_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y == u4xt_i64_min()) {
    return 0;
  }
  if (y > 0) {
    if (x > u4xt_i64_max() - y) {
      return 0;
    }
    return 1;
  }
  if (x + y < 0) {
    return 0;
  }
  return 1;
}

int u4xt_add(int x, int y) {
  if (u4xt_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int u4xt_cross_ok(int glo0, int fo0, int glo1, int fo1, int liq, int net, int zfo) {
  int y;
  if (u4xt_flip_ok(glo0, fo0) == 0) {
    return 0;
  }
  if (u4xt_flip_ok(glo1, fo1) == 0) {
    return 0;
  }
  if (u4xt_neg_ok(net, zfo) == 0) {
    return 0;
  }
  y = u4xt_signed_net(net, zfo);
  return u4xt_add_ok(liq, y);
}

int u4xt_cross_fo0(int glo0, int fo0, int glo1, int fo1, int liq, int net, int zfo) {
  if (u4xt_cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo) == 0) {
    return 0;
  }
  return u4xt_flip(glo0, fo0);
}

int u4xt_cross_fo1(int glo0, int fo0, int glo1, int fo1, int liq, int net, int zfo) {
  if (u4xt_cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo) == 0) {
    return 0;
  }
  return u4xt_flip(glo1, fo1);
}

int u4xt_cross_net(int glo0, int fo0, int glo1, int fo1, int liq, int net, int zfo) {
  if (u4xt_cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo) == 0) {
    return 0;
  }
  return u4xt_signed_net(net, zfo);
}

int u4xt_cross_liq(int glo0, int fo0, int glo1, int fo1, int liq, int net, int zfo) {
  int y;
  if (u4xt_cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo) == 0) {
    return 0;
  }
  y = u4xt_signed_net(net, zfo);
  return u4xt_add(liq, y);
}
