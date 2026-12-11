/*
 * Pointer-free C11 kernel of Spark PSM3 swap quotes.
 * Eligible for lin_from_c (no pointers, no record types, no float, no goto, no wide int).
 * Original C; does not copy PSM3.sol (hash-pinned elsewhere).
 * Amounts, rate and asset tags (0=USDC, 1=USDS, 2=sUSDS) are arguments;
 * token-balance reads, pocket transfers, chi oracle calls and host ceil helpers are not called.
 */
int sps_u_lt(int a, int b) {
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

int sps_add_ok(int x, int y) {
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
  if (sps_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int sps_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (sps_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int sps_mul_ok(int x, int y) {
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

int sps_add(int x, int y) {
  if (sps_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int sps_sub(int x, int y) {
  if (sps_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int sps_mul(int x, int y) {
  if (sps_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int sps_div(int a, int d) {
  if (d <= 0) {
    return 0;
  }
  if (a < 0) {
    return 0;
  }
  return a / d;
}

int sps_ceil_div(int a, int d) {
  int t;
  if (d <= 0) {
    return 0;
  }
  if (a < 0) {
    return 0;
  }
  t = d - 1;
  if (sps_add_ok(a, t) == 0) {
    return 0;
  }
  return (a + t) / d;
}

int sps_usdc(void) {
  return 1000000;
}

int sps_usds(void) {
  return 1000000000;
}

int sps_susds(void) {
  return 1000000000;
}

int sps_ray(void) {
  return 1000000000;
}

int sps_convert_one(int amount, int src_prec, int dst_prec, int round_up) {
  int p;
  if (amount < 0) {
    return 0;
  }
  if (src_prec <= 0) {
    return 0;
  }
  if (dst_prec <= 0) {
    return 0;
  }
  if (sps_mul_ok(amount, dst_prec) == 0) {
    return 0;
  }
  p = amount * dst_prec;
  if (round_up != 0) {
    return sps_ceil_div(p, src_prec);
  }
  return sps_div(p, src_prec);
}

int sps_to_susds(int amount, int asset_prec, int rate, int round_up) {
  int p1;
  int inner;
  int inner2;
  if (amount < 0) {
    return 0;
  }
  if (asset_prec <= 0) {
    return 0;
  }
  if (rate <= 0) {
    return 0;
  }
  if (sps_mul_ok(amount, sps_ray()) == 0) {
    return 0;
  }
  p1 = amount * sps_ray();
  if (round_up != 0) {
    inner = sps_ceil_div(p1, rate);
    if (sps_mul_ok(inner, sps_susds()) == 0) {
      return 0;
    }
    return sps_ceil_div(inner * sps_susds(), asset_prec);
  }
  inner2 = sps_div(p1, rate);
  if (sps_mul_ok(inner2, sps_susds()) == 0) {
    return 0;
  }
  return sps_div(inner2 * sps_susds(), asset_prec);
}

int sps_from_susds(int amount, int asset_prec, int rate, int round_up) {
  int p1;
  int inner;
  int inner2;
  if (amount < 0) {
    return 0;
  }
  if (asset_prec <= 0) {
    return 0;
  }
  if (rate <= 0) {
    return 0;
  }
  if (sps_mul_ok(amount, rate) == 0) {
    return 0;
  }
  p1 = amount * rate;
  if (round_up != 0) {
    inner = sps_ceil_div(p1, sps_ray());
    if (sps_mul_ok(inner, asset_prec) == 0) {
      return 0;
    }
    return sps_ceil_div(inner * asset_prec, sps_susds());
  }
  inner2 = sps_div(p1, sps_ray());
  if (sps_mul_ok(inner2, asset_prec) == 0) {
    return 0;
  }
  return sps_div(inner2 * asset_prec, sps_susds());
}

int sps_quote(int asset, int quote, int amount, int rate, int round_up) {
  if (amount < 0) {
    return 0;
  }
  if (rate <= 0) {
    return 0;
  }
  if (asset == quote) {
    return 0;
  }
  if (asset == 0) {
    if (quote == 1) {
      return sps_convert_one(amount, sps_usdc(), sps_usds(), round_up);
    }
    if (quote == 2) {
      return sps_to_susds(amount, sps_usdc(), rate, round_up);
    }
    return 0;
  }
  if (asset == 1) {
    if (quote == 0) {
      return sps_convert_one(amount, sps_usds(), sps_usdc(), round_up);
    }
    if (quote == 2) {
      return sps_to_susds(amount, sps_usds(), rate, round_up);
    }
    return 0;
  }
  if (asset == 2) {
    if (quote == 0) {
      return sps_from_susds(amount, sps_usdc(), rate, round_up);
    }
    if (quote == 1) {
      return sps_from_susds(amount, sps_usds(), rate, round_up);
    }
    return 0;
  }
  return 0;
}

int sps_exact_in(int asset_in, int asset_out, int amount_in, int rate) {
  if (amount_in <= 0) {
    return 0;
  }
  return sps_quote(asset_in, asset_out, amount_in, rate, 0);
}

int sps_exact_out(int asset_in, int asset_out, int amount_out, int rate) {
  if (amount_out <= 0) {
    return 0;
  }
  return sps_quote(asset_out, asset_in, amount_out, rate, 1);
}

int sps_to_shares(int asset_value, int total_shares, int total_assets) {
  if (asset_value < 0) {
    return 0;
  }
  if (total_shares < 0) {
    return 0;
  }
  if (total_assets < 0) {
    return 0;
  }
  if (total_assets == 0) {
    return asset_value;
  }
  if (sps_mul_ok(asset_value, total_shares) == 0) {
    return 0;
  }
  return sps_div(asset_value * total_shares, total_assets);
}
