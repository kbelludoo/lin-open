/*
 * Pointer-free C11 kernel of Uniswap v4 periphery BipsLibrary leftover:
 * floor(amount * bips / 10000) on non-negative i64 with bips<=10000 and
 * product in-range. Eligible for lin_from_c (no pointers, no record types,
 * no float, no host digest keys or 256-bit mul). Original C; does not copy
 * the upstream Solidity (hash-pinned elsewhere). Host inline machine code
 * and wide host integers are not called.
 */
int u4bips_i64_max(void) {
  return 9223372036854775807;
}

int u4bips_bps(void) {
  return 10000;
}

int u4bips_mul_ok(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (b == 0) {
    return 1;
  }
  if (a > u4bips_i64_max() / b) {
    return 0;
  }
  return 1;
}

int u4bips_ok(int amount, int bips) {
  if (amount < 0) {
    return 0;
  }
  if (bips < 0) {
    return 0;
  }
  if (bips > u4bips_bps()) {
    return 0;
  }
  if (u4bips_mul_ok(amount, bips) == 0) {
    return 0;
  }
  return 1;
}

int u4bips_portion(int amount, int bips) {
  if (u4bips_ok(amount, bips) == 0) {
    return 0;
  }
  return (amount * bips) / u4bips_bps();
}

int u4bips_rem(int amount, int bips) {
  if (u4bips_ok(amount, bips) == 0) {
    return 0;
  }
  return (amount * bips) - (u4bips_portion(amount, bips) * u4bips_bps());
}

int u4bips_recon_ok(int amount, int bips) {
  int p;
  int r;
  if (u4bips_ok(amount, bips) == 0) {
    return 0;
  }
  p = u4bips_portion(amount, bips);
  r = u4bips_rem(amount, bips);
  if ((p * u4bips_bps()) + r != amount * bips) {
    return 0;
  }
  if (r < 0) {
    return 0;
  }
  if (r >= u4bips_bps()) {
    return 0;
  }
  return 1;
}
