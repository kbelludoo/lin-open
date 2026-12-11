/*
 * Pointer-free C11 kernel of uint64-scale Maker End thaw/pack/cash-bag.
 * Eligible for lin_from_c (no pointers, struct, union, float, goto, wide int).
 * Original C; does not copy end.sol (hash-pinned elsewhere).
 * Parameter names avoid host Vat/Cure SLOADs; those stay arguments.
 */
int leth_u_lt(int a, int b) {
  if (a < 0) {
    if (b >= 0) {
      return 0;
    }
  }
  if (a >= 0) {
    if (b < 0) {
      return 1;
    }
  }
  if (a < b) {
    return 1;
  }
  return 0;
}

int leth_add_ok(int x, int y) {
  int z;
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  z = x + y;
  if (z < 0) {
    return 0;
  }
  if (leth_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int leth_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (leth_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int leth_mul_ok(int x, int y) {
  int z;
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (y == 0) {
    return 1;
  }
  if (x == 0) {
    return 1;
  }
  z = x * y;
  if (z < 0) {
    return 0;
  }
  if (z / y != x) {
    return 0;
  }
  return 1;
}

int leth_add(int x, int y) {
  if (leth_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int leth_sub(int x, int y) {
  if (leth_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int leth_mul(int x, int y) {
  if (leth_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int leth_rmul(int x, int y) {
  if (leth_mul_ok(x, y) == 0) {
    return 0;
  }
  return (x * y) / 1000000000;
}

int leth_wait_ready(int when, int wait, int now) {
  int deadline;
  if (when < 0) {
    return 0;
  }
  if (wait < 0) {
    return 0;
  }
  if (now < 0) {
    return 0;
  }
  if (leth_add_ok(when, wait) == 0) {
    return 0;
  }
  deadline = when + wait;
  if (leth_u_lt(now, deadline) == 1) {
    return 0;
  }
  return 1;
}

int leth_thaw_ok(int live, int debt_prev, int vow_dai, int wait_ready, int sys_debt, int cure) {
  if (live != 0) {
    return 0;
  }
  if (debt_prev != 0) {
    return 0;
  }
  if (vow_dai != 0) {
    return 0;
  }
  if (wait_ready != 1) {
    return 0;
  }
  if (leth_sub_ok(sys_debt, cure) == 0) {
    return 0;
  }
  return 1;
}

int leth_thaw_debt(int live, int debt_prev, int vow_dai, int wait_ready, int sys_debt, int cure) {
  if (leth_thaw_ok(live, debt_prev, vow_dai, wait_ready, sys_debt, cure) == 0) {
    return 0;
  }
  return leth_sub(sys_debt, cure);
}

int leth_pack_bag(int debt, int bag, int wad) {
  if (debt <= 0) {
    return 0;
  }
  if (wad < 0) {
    return 0;
  }
  return leth_add(bag, wad);
}

int leth_pack_rad(int debt, int wad) {
  if (debt <= 0) {
    return 0;
  }
  if (wad < 0) {
    return 0;
  }
  return leth_mul(wad, 1000000000);
}

int leth_cash_ok(int fix, int bag, int out, int wad) {
  int nxt;
  if (fix <= 0) {
    return 0;
  }
  if (wad < 0) {
    return 0;
  }
  if (bag < 0) {
    return 0;
  }
  if (out < 0) {
    return 0;
  }
  if (leth_add_ok(out, wad) == 0) {
    return 0;
  }
  nxt = out + wad;
  if (leth_u_lt(bag, nxt) == 1) {
    return 0;
  }
  return 1;
}

int leth_cash_out_next(int fix, int bag, int out, int wad) {
  if (leth_cash_ok(fix, bag, out, wad) == 0) {
    return 0;
  }
  return out + wad;
}

int leth_cash_gems(int wad, int fix) {
  if (wad < 0) {
    return 0;
  }
  if (fix <= 0) {
    return 0;
  }
  return leth_rmul(wad, fix);
}
