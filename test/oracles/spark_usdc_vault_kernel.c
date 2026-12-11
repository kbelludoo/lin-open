/*
 * Pointer-free C11 kernel of Spark UsdcVault USDC 6-dec convert + PSM tin/tout.
 * Eligible for lin_from_c (no pointers, no record types, no float, no goto, no wide int).
 * Original C; does not copy UsdcVault.sol (hash-pinned elsewhere).
 * Amounts, tin/tout and chi are arguments; proxy upgrade, signature
 * recovery, token transfer and host-width scale constants are not called.
 */
int suv_u_lt(int a, int b) {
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

int suv_add_ok(int x, int y) {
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
  if (suv_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int suv_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (suv_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int suv_mul_ok(int x, int y) {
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

int suv_add(int x, int y) {
  if (suv_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int suv_sub(int x, int y) {
  if (suv_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int suv_mul(int x, int y) {
  if (suv_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int suv_div(int a, int d) {
  if (d <= 0) {
    return 0;
  }
  if (a < 0) {
    return 0;
  }
  return a / d;
}

int suv_divup(int x, int y) {
  int q;
  if (y <= 0) {
    return 0;
  }
  if (x < 0) {
    return 0;
  }
  if (x == 0) {
    return 0;
  }
  if (suv_sub_ok(x, 1) == 0) {
    return 0;
  }
  q = (x - 1) / y;
  if (suv_add_ok(q, 1) == 0) {
    return 0;
  }
  return q + 1;
}

int suv_scale(void) {
  return 1000;
}

int suv_wad(void) {
  return 1000000000;
}

int suv_ray(void) {
  return 1000000000;
}

int suv_gem_mul(void) {
  return 1000000;
}

int suv_halted(void) {
  return 9223372036854775807;
}

int suv_gem_in_to_usds_out(int gem, int tin) {
  int usds;
  int fee;
  if (gem < 0) {
    return 0;
  }
  if (tin < 0) {
    return 0;
  }
  if (suv_u_lt(tin, suv_wad()) == 0) {
    return 0;
  }
  if (suv_mul_ok(gem, suv_scale()) == 0) {
    return 0;
  }
  usds = gem * suv_scale();
  if (suv_mul_ok(usds, tin) == 0) {
    return 0;
  }
  fee = suv_div(usds * tin, suv_wad());
  return suv_sub(usds, fee);
}

int suv_gem_out_to_usds_in(int gem, int tout) {
  int usds;
  int fee;
  if (gem < 0) {
    return 0;
  }
  if (tout < 0) {
    return 0;
  }
  if (tout == suv_halted()) {
    return 0;
  }
  if (suv_mul_ok(gem, suv_scale()) == 0) {
    return 0;
  }
  usds = gem * suv_scale();
  if (suv_mul_ok(usds, tout) == 0) {
    return 0;
  }
  fee = suv_div(usds * tout, suv_wad());
  return suv_add(usds, fee);
}

int suv_usds_in_to_gem_out(int usds, int tout) {
  int den;
  if (usds < 0) {
    return 0;
  }
  if (tout < 0) {
    return 0;
  }
  if (tout == suv_halted()) {
    return 0;
  }
  if (suv_add_ok(suv_wad(), tout) == 0) {
    return 0;
  }
  den = suv_wad() + tout;
  if (suv_mul_ok(usds, suv_gem_mul()) == 0) {
    return 0;
  }
  return suv_div(usds * suv_gem_mul(), den);
}

int suv_usds_out_to_gem_in_up(int usds, int tin) {
  int den;
  if (usds < 0) {
    return 0;
  }
  if (tin < 0) {
    return 0;
  }
  if (suv_u_lt(tin, suv_wad()) == 0) {
    return 0;
  }
  if (suv_sub_ok(suv_wad(), tin) == 0) {
    return 0;
  }
  den = suv_wad() - tin;
  if (suv_mul_ok(usds, suv_gem_mul()) == 0) {
    return 0;
  }
  return suv_divup(usds * suv_gem_mul(), den);
}

int suv_usds_out_to_gem_in_down(int usds, int tin) {
  int den;
  if (usds < 0) {
    return 0;
  }
  if (tin < 0) {
    return 0;
  }
  if (suv_u_lt(tin, suv_wad()) == 0) {
    return 0;
  }
  if (suv_sub_ok(suv_wad(), tin) == 0) {
    return 0;
  }
  den = suv_wad() - tin;
  if (suv_mul_ok(usds, suv_gem_mul()) == 0) {
    return 0;
  }
  return suv_div(usds * suv_gem_mul(), den);
}

int suv_to_shares(int usds, int chi) {
  if (usds < 0) {
    return 0;
  }
  if (chi <= 0) {
    return 0;
  }
  if (suv_mul_ok(usds, suv_ray()) == 0) {
    return 0;
  }
  return suv_div(usds * suv_ray(), chi);
}

int suv_to_assets(int shares, int chi) {
  if (shares < 0) {
    return 0;
  }
  if (chi <= 0) {
    return 0;
  }
  if (suv_mul_ok(shares, chi) == 0) {
    return 0;
  }
  return suv_div(shares * chi, suv_ray());
}

int suv_preview_mint_usds(int shares, int chi) {
  if (shares < 0) {
    return 0;
  }
  if (chi <= 0) {
    return 0;
  }
  if (suv_mul_ok(shares, chi) == 0) {
    return 0;
  }
  return suv_divup(shares * chi, suv_ray());
}

int suv_preview_withdraw_shares(int usds, int chi) {
  if (usds < 0) {
    return 0;
  }
  if (chi <= 0) {
    return 0;
  }
  if (suv_mul_ok(usds, suv_ray()) == 0) {
    return 0;
  }
  return suv_divup(usds * suv_ray(), chi);
}

int suv_convert_to_shares(int assets, int chi) {
  if (suv_mul_ok(assets, suv_scale()) == 0) {
    return 0;
  }
  return suv_to_shares(assets * suv_scale(), chi);
}

int suv_convert_to_assets(int shares, int chi) {
  int usds;
  usds = suv_to_assets(shares, chi);
  return suv_div(usds, suv_scale());
}

int suv_preview_deposit(int assets, int tin, int chi) {
  int usds;
  usds = suv_gem_in_to_usds_out(assets, tin);
  if (usds == 0) {
    if (assets != 0) {
      return 0;
    }
  }
  return suv_to_shares(usds, chi);
}

int suv_preview_mint(int shares, int tin, int chi) {
  int usds;
  usds = suv_preview_mint_usds(shares, chi);
  if (usds == 0) {
    if (shares != 0) {
      return 0;
    }
  }
  return suv_usds_out_to_gem_in_up(usds, tin);
}

int suv_preview_withdraw(int assets, int tout, int chi) {
  int usds;
  usds = suv_gem_out_to_usds_in(assets, tout);
  if (usds == 0) {
    if (assets != 0) {
      return 0;
    }
  }
  return suv_preview_withdraw_shares(usds, chi);
}

int suv_preview_redeem(int shares, int tout, int chi) {
  int usds;
  usds = suv_to_assets(shares, chi);
  if (usds == 0) {
    if (shares != 0) {
      return 0;
    }
  }
  return suv_usds_in_to_gem_out(usds, tout);
}
