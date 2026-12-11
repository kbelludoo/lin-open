/*
 * Pointer-free C11 kernel of Uniswap v4 LPFeeLibrary (dynamic flag + override).
 * Eligible for lin_from_c (no pointers, no record types, no float, no goto, no wide int).
 * Original C; does not copy LPFeeLibrary.sol (hash-pinned elsewhere).
 * Packed self is an argument; host CustomRevert is not called.
 */
int v4lp_max_fee(void) { return 1000000; }

int v4lp_dynamic_flag(void) { return 8388608; }

int v4lp_override_flag(void) { return 4194304; }

int v4lp_remove_override_mask(void) { return 12582911; }

int v4lp_u_lt(int a, int b) {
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

int v4lp_add_ok(int x, int y) {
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
  if (v4lp_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int v4lp_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (v4lp_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int v4lp_mul_ok(int x, int y) {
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

int v4lp_add(int x, int y) {
  if (v4lp_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int v4lp_sub(int x, int y) {
  if (v4lp_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int v4lp_mul(int x, int y) {
  if (v4lp_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int v4lp_mask(int self) {
  if (self < 0) {
    return 0;
  }
  return self & 16777215;
}

int v4lp_dynamic(int self) {
  if (self < 0) {
    return 0;
  }
  if (v4lp_mask(self) == 8388608) {
    return 1;
  }
  return 0;
}

int v4lp_valid(int self) {
  int f;
  if (self < 0) {
    return 0;
  }
  f = v4lp_mask(self);
  if (f > 1000000) {
    return 0;
  }
  return 1;
}

int v4lp_initial(int self) {
  if (v4lp_dynamic(self) == 1) {
    return 0;
  }
  if (v4lp_valid(self) == 0) {
    return 0;
  }
  return v4lp_mask(self);
}

int v4lp_override(int self) {
  if (self < 0) {
    return 0;
  }
  if ((v4lp_mask(self) & 4194304) != 0) {
    return 1;
  }
  return 0;
}

int v4lp_remove_override(int self) {
  if (self < 0) {
    return 0;
  }
  return v4lp_mask(self) & 12582911;
}

int v4lp_remove_validate(int self) {
  int fee;
  fee = v4lp_remove_override(self);
  if (v4lp_valid(fee) == 0) {
    return 0;
  }
  return fee;
}
