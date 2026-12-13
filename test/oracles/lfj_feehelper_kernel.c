/*
 * Pointer-free C11 kernel of LFJ Liquidity Book FeeHelper leftover:
 * PRECISION=10000 bps, MAX_FEE=1000 (10%), BASIS_POINT_MAX=10000,
 * MAX_PROTOCOL_SHARE=2500. Eligible for lin_from_c (no pointers, no
 * record types, no float, no host digest keys or 128-bit types). Original
 * C; does not copy the upstream Solidity (hash-pinned elsewhere). Host
 * 128-bit / 256-bit wrapping products and 18-decimal PRECISION are not called.
 */
int lffh_i64_max(void) {
  return 9223372036854775807;
}

int lffh_precision(void) {
  return 10000;
}

int lffh_max_fee(void) {
  return 1000;
}

int lffh_squared_precision(void) {
  return 100000000;
}

int lffh_basis(void) {
  return 10000;
}

int lffh_max_protocol_share(void) {
  return 2500;
}

int lffh_fee_ok(int fee) {
  if (fee < 0) {
    return 0;
  }
  if (fee > lffh_max_fee()) {
    return 0;
  }
  return 1;
}

int lffh_proto_ok(int ps) {
  if (ps < 0) {
    return 0;
  }
  if (ps > lffh_max_protocol_share()) {
    return 0;
  }
  return 1;
}

int lffh_get_from(int amount_with, int fee) {
  int prod;
  if (amount_with < 0) {
    return 0;
  }
  if (lffh_fee_ok(fee) == 0) {
    return 0;
  }
  if (fee == 0) {
    return 0;
  }
  if (amount_with == 0) {
    return 0;
  }
  if (amount_with > lffh_i64_max() / fee) {
    return 0;
  }
  prod = amount_with * fee;
  return (prod + lffh_precision() - 1) / lffh_precision();
}

int lffh_get_from_floor(int amount_with, int fee) {
  int prod;
  if (amount_with < 0) {
    return 0;
  }
  if (lffh_fee_ok(fee) == 0) {
    return 0;
  }
  if (fee == 0) {
    return 0;
  }
  if (amount_with == 0) {
    return 0;
  }
  if (amount_with > lffh_i64_max() / fee) {
    return 0;
  }
  prod = amount_with * fee;
  return prod / lffh_precision();
}

int lffh_get_from_rem(int amount_with, int fee) {
  int prod;
  int q;
  if (amount_with < 0) {
    return 0;
  }
  if (lffh_fee_ok(fee) == 0) {
    return 0;
  }
  if (fee == 0) {
    return 0;
  }
  if (amount_with == 0) {
    return 0;
  }
  if (amount_with > lffh_i64_max() / fee) {
    return 0;
  }
  prod = amount_with * fee;
  q = prod / lffh_precision();
  return prod - q * lffh_precision();
}

int lffh_get_fee(int amount, int fee) {
  int prod;
  int denom;
  if (amount < 0) {
    return 0;
  }
  if (lffh_fee_ok(fee) == 0) {
    return 0;
  }
  if (fee == 0) {
    return 0;
  }
  if (amount == 0) {
    return 0;
  }
  denom = lffh_precision() - fee;
  if (denom <= 0) {
    return 0;
  }
  if (amount > lffh_i64_max() / fee) {
    return 0;
  }
  prod = amount * fee;
  return (prod + denom - 1) / denom;
}

int lffh_get_fee_rem(int amount, int fee) {
  int prod;
  int denom;
  int q;
  if (amount < 0) {
    return 0;
  }
  if (lffh_fee_ok(fee) == 0) {
    return 0;
  }
  if (fee == 0) {
    return 0;
  }
  if (amount == 0) {
    return 0;
  }
  denom = lffh_precision() - fee;
  if (denom <= 0) {
    return 0;
  }
  if (amount > lffh_i64_max() / fee) {
    return 0;
  }
  prod = amount * fee;
  q = prod / denom;
  return prod - q * denom;
}

int lffh_get_comp(int amount_with, int fee) {
  int p1;
  int t2;
  if (amount_with < 0) {
    return 0;
  }
  if (lffh_fee_ok(fee) == 0) {
    return 0;
  }
  if (fee == 0) {
    return 0;
  }
  if (amount_with == 0) {
    return 0;
  }
  if (amount_with > lffh_i64_max() / fee) {
    return 0;
  }
  p1 = amount_with * fee;
  t2 = fee + lffh_precision();
  if (p1 > 0) {
    if (t2 > lffh_i64_max() / p1) {
      return 0;
    }
  }
  return (p1 * t2) / lffh_squared_precision();
}

int lffh_get_proto(int fee_amount, int ps) {
  if (fee_amount < 0) {
    return 0;
  }
  if (lffh_proto_ok(ps) == 0) {
    return 0;
  }
  if (fee_amount == 0) {
    return 0;
  }
  if (ps == 0) {
    return 0;
  }
  if (fee_amount > lffh_i64_max() / ps) {
    return 0;
  }
  return (fee_amount * ps) / lffh_basis();
}

int lffh_get_proto_rem(int fee_amount, int ps) {
  int prod;
  int q;
  if (fee_amount < 0) {
    return 0;
  }
  if (lffh_proto_ok(ps) == 0) {
    return 0;
  }
  if (fee_amount == 0) {
    return 0;
  }
  if (ps == 0) {
    return 0;
  }
  if (fee_amount > lffh_i64_max() / ps) {
    return 0;
  }
  prod = fee_amount * ps;
  q = prod / lffh_basis();
  return prod - q * lffh_basis();
}

int lffh_recon_from_ok(int amount_with, int fee) {
  int ceilq;
  int floorq;
  int rem;
  int prod;
  if (amount_with <= 0) {
    return 0;
  }
  if (lffh_fee_ok(fee) == 0) {
    return 0;
  }
  if (fee == 0) {
    return 0;
  }
  if (amount_with > lffh_i64_max() / fee) {
    return 0;
  }
  prod = amount_with * fee;
  ceilq = lffh_get_from(amount_with, fee);
  floorq = lffh_get_from_floor(amount_with, fee);
  rem = lffh_get_from_rem(amount_with, fee);
  if (floorq * lffh_precision() + rem != prod) {
    return 0;
  }
  if (rem == 0) {
    if (ceilq != floorq) {
      return 0;
    }
  }
  if (rem != 0) {
    if (ceilq != floorq + 1) {
      return 0;
    }
  }
  return 1;
}

int lffh_recon_roundtrip_ok(int amount, int fee) {
  int fa;
  int aw;
  if (amount < 0) {
    return 0;
  }
  if (lffh_fee_ok(fee) == 0) {
    return 0;
  }
  if (fee == 0) {
    if (lffh_get_fee(amount, 0) != 0) {
      return 0;
    }
    return 1;
  }
  fa = lffh_get_fee(amount, fee);
  if (amount > lffh_i64_max() - fa) {
    return 0;
  }
  aw = amount + fa;
  if (lffh_get_from(aw, fee) != fa) {
    return 0;
  }
  return 1;
}

int lffh_recon_proto_ok(int fee_amount, int ps) {
  int q;
  int rem;
  if (fee_amount <= 0) {
    return 0;
  }
  if (lffh_proto_ok(ps) == 0) {
    return 0;
  }
  if (ps == 0) {
    return 0;
  }
  if (fee_amount > lffh_i64_max() / ps) {
    return 0;
  }
  q = lffh_get_proto(fee_amount, ps);
  rem = lffh_get_proto_rem(fee_amount, ps);
  if (q * lffh_basis() + rem != fee_amount * ps) {
    return 0;
  }
  return 1;
}
