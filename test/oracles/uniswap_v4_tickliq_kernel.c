/*
 * Pointer-free C11 kernel of Uniswap v4 Pool leftover:
 * i64-scale tickSpacingToMaxLiquidityPerTick leftover of
 * host wide-max / numTicks with Yul floor of negative MIN/spacing
 * (sdiv toward-zero then decrement when remainder < 0),
 * check_ticks leftover of TicksMisordered / TickLowerOutOfBounds /
 * TickUpperOutOfBounds, overflow leftover of TickLiquidityOverflow
 * (gross > max). MIN=-16 leftover of -887272, MAX=16 leftover of 887272,
 * cap leftover of host wide-max as 4294967295, MAX_SPACING leftover
 * of type(int16).max as 32767.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host digest keys or 128-bit types). Original C; does not copy the
 * upstream Solidity (hash-pinned elsewhere). Host Yul, wide ids, 24-bit
 * ticks and host sign-extend are not called. Distinct from TickMath leftover
 * (usable ticks toward-zero) and LiquidityMath.addDelta leftover.
 */
int ml_spacing_ok(int spacing) {
  if (spacing <= 0) {
    return 0;
  }
  if (spacing > 32767) {
    return 0;
  }
  return 1;
}

int ml_sdiv(int a, int b) {
  int q;
  if (b <= 0) {
    return 0;
  }
  if (a >= 0) {
    return a / b;
  }
  q = (0 - a) / b;
  return 0 - q;
}

int ml_smod(int a, int b) {
  if (b <= 0) {
    return 0;
  }
  return a - ml_sdiv(a, b) * b;
}

int ml_comp_min(int spacing) {
  int mt;
  if (ml_spacing_ok(spacing) == 0) {
    return 0;
  }
  mt = ml_sdiv(0 - 16, spacing);
  if (ml_smod(0 - 16, spacing) < 0) {
    return mt - 1;
  }
  return mt;
}

int ml_comp_max(int spacing) {
  if (ml_spacing_ok(spacing) == 0) {
    return 0;
  }
  return ml_sdiv(16, spacing);
}

int ml_num_ticks(int spacing) {
  if (ml_spacing_ok(spacing) == 0) {
    return 0;
  }
  return ml_comp_max(spacing) - ml_comp_min(spacing) + 1;
}

int ml_max_liq(int spacing) {
  int n;
  if (ml_spacing_ok(spacing) == 0) {
    return 0;
  }
  n = ml_num_ticks(spacing);
  if (n <= 0) {
    return 0;
  }
  return 4294967295 / n;
}

int ml_rem(int spacing) {
  int n;
  if (ml_spacing_ok(spacing) == 0) {
    return 0;
  }
  n = ml_num_ticks(spacing);
  if (n <= 0) {
    return 0;
  }
  return 4294967295 - ml_max_liq(spacing) * n;
}

int ml_check_ticks(int lo, int hi) {
  if (lo >= hi) {
    return 0;
  }
  if (lo < (0 - 16)) {
    return 0;
  }
  if (hi > 16) {
    return 0;
  }
  return 1;
}

int ml_overflow(int gross, int spacing) {
  int cap;
  if (gross < 0) {
    return 0;
  }
  if (ml_spacing_ok(spacing) == 0) {
    return 0;
  }
  cap = ml_max_liq(spacing);
  if (gross > cap) {
    return 0;
  }
  return 1;
}

int ml_recon(void) {
  if (ml_num_ticks(1) != 33) {
    return 0;
  }
  if (ml_max_liq(1) != 130150524) {
    return 0;
  }
  if (ml_rem(1) != 3) {
    return 0;
  }
  if ((ml_max_liq(1) * 33 + ml_rem(1)) != 4294967295) {
    return 0;
  }
  if (ml_num_ticks(10) != 4) {
    return 0;
  }
  if (ml_max_liq(10) != 1073741823) {
    return 0;
  }
  if (ml_check_ticks(0 - 16, 16) != 1) {
    return 0;
  }
  if (ml_overflow(130150524, 1) != 1) {
    return 0;
  }
  if (ml_overflow(130150525, 1) != 0) {
    return 0;
  }
  return 1;
}

int ml_swap_gate(void) {
  if (ml_max_liq(60) != 2147483647) {
    return 0;
  }
  if (ml_num_ticks(60) != 2) {
    return 0;
  }
  if (ml_overflow(2147483647, 60) != 1) {
    return 0;
  }
  if (ml_overflow(2147483648, 60) != 0) {
    return 0;
  }
  if (ml_check_ticks(0 - 16, 16) != 1) {
    return 0;
  }
  if (ml_check_ticks(0, 0) != 0) {
    return 0;
  }
  return 1;
}
