/*
 * Pointer-free C11 kernel of Uniswap v4 BitMath mostSignificantBit /
 * leastSignificantBit (uint64-scale). Eligible for lin_from_c (no
 * pointers, no record types, no float, no goto, no wide int, no inline
 * machine code, no host count-leading-zeros builtins). Original C; does not copy
 * BitMath.sol (hash-pinned elsewhere). Word x is an argument; host Yul
 * lookup tables, table-index opcodes and wide host words are not called.
 */
int u4b_word_ok(int x) {
  if (x <= 0) {
    return 0;
  }
  return 1;
}

int u4b_msb_ok(int x) {
  return u4b_word_ok(x);
}

int u4b_lsb_ok(int x) {
  return u4b_word_ok(x);
}

int u4b_msb(int x) {
  int w;
  int r;
  if (u4b_msb_ok(x) == 0) {
    return 0;
  }
  w = x;
  r = 0;
  if (w >= 4294967296) {
    w = w / 4294967296;
    r = r + 32;
  }
  if (w >= 65536) {
    w = w / 65536;
    r = r + 16;
  }
  if (w >= 256) {
    w = w / 256;
    r = r + 8;
  }
  if (w >= 16) {
    w = w / 16;
    r = r + 4;
  }
  if (w >= 4) {
    w = w / 4;
    r = r + 2;
  }
  if (w >= 2) {
    r = r + 1;
  }
  return r;
}

int u4b_lsb(int x) {
  int w;
  int r;
  int q;
  if (u4b_lsb_ok(x) == 0) {
    return 0;
  }
  w = x;
  r = 0;
  q = w / 4294967296;
  if (q * 4294967296 == w) {
    w = q;
    r = r + 32;
  }
  q = w / 65536;
  if (q * 65536 == w) {
    w = q;
    r = r + 16;
  }
  q = w / 256;
  if (q * 256 == w) {
    w = q;
    r = r + 8;
  }
  q = w / 16;
  if (q * 16 == w) {
    w = q;
    r = r + 4;
  }
  q = w / 4;
  if (q * 4 == w) {
    w = q;
    r = r + 2;
  }
  q = w / 2;
  if (q * 2 == w) {
    r = r + 1;
  }
  return r;
}

int u4b_pow2(int r) {
  int v;
  int k;
  if (r < 0) {
    return 0;
  }
  if (r > 62) {
    return 0;
  }
  v = 1;
  k = 0;
  while (k < r) {
    v = v * 2;
    k = k + 1;
  }
  return v;
}
