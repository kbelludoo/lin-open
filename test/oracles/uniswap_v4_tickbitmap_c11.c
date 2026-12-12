/*
 * Independent C11 oracle for Uniswap v4 TickBitmap compress / position /
 * flipTick / nextInitializedTickWithinOneWord (uint64-scale, 63-bit words).
 *
 * Two implementations:
 *   1. toward-zero division plus a negative remainder adjust (same control
 *      flow as the LIN clone)
 *   2. Python-style floor via an independent mask walk XOR __builtin_clzll
 *      / ctzll on the masked word
 *
 * Consensus of scan XOR clz/ctz is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/TickBitmap.sol (MIT).
 * Original C11. Yul assembly, uint256 mapping, keccak256, sstore and
 * signextend/sar are arguments or sentinels, not executed. Solidity source
 * is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((int64_t)9223372036854775807LL)
#define WORD_BITS ((int64_t)63)

static int use_clz = 0;

static int64_t u4tb_pow2(int64_t r) {
  if (r < 0 || r > 62) return 0;
  return (int64_t)(1ULL << (unsigned)r);
}

static int64_t u4tb_msb_scan(int64_t x) {
  uint64_t w;
  int64_t r;
  if (x <= 0) return 0;
  w = (uint64_t)x;
  r = 0;
  if (w >= 4294967296ULL) {
    w /= 4294967296ULL;
    r += 32;
  }
  if (w >= 65536ULL) {
    w /= 65536ULL;
    r += 16;
  }
  if (w >= 256ULL) {
    w /= 256ULL;
    r += 8;
  }
  if (w >= 16ULL) {
    w /= 16ULL;
    r += 4;
  }
  if (w >= 4ULL) {
    w /= 4ULL;
    r += 2;
  }
  if (w >= 2ULL) r += 1;
  return r;
}

static int64_t u4tb_lsb_scan(int64_t x) {
  uint64_t w;
  uint64_t q;
  int64_t r;
  if (x <= 0) return 0;
  w = (uint64_t)x;
  r = 0;
  q = w / 4294967296ULL;
  if (q * 4294967296ULL == w) {
    w = q;
    r += 32;
  }
  q = w / 65536ULL;
  if (q * 65536ULL == w) {
    w = q;
    r += 16;
  }
  q = w / 256ULL;
  if (q * 256ULL == w) {
    w = q;
    r += 8;
  }
  q = w / 16ULL;
  if (q * 16ULL == w) {
    w = q;
    r += 4;
  }
  q = w / 4ULL;
  if (q * 4ULL == w) {
    w = q;
    r += 2;
  }
  q = w / 2ULL;
  if (q * 2ULL == w) r += 1;
  return r;
}

static int64_t u4tb_msb_clz(int64_t x) {
  uint64_t w;
  if (x <= 0) return 0;
  w = (uint64_t)x;
  if (w > (uint64_t)I64MAX) return 0;
  return (int64_t)(63 - __builtin_clzll(w));
}

static int64_t u4tb_lsb_clz(int64_t x) {
  uint64_t w;
  if (x <= 0) return 0;
  w = (uint64_t)x;
  if (w > (uint64_t)I64MAX) return 0;
  return (int64_t)__builtin_ctzll(w);
}

static int64_t u4tb_msb(int64_t x) { return use_clz ? u4tb_msb_clz(x) : u4tb_msb_scan(x); }

static int64_t u4tb_lsb(int64_t x) { return use_clz ? u4tb_lsb_clz(x) : u4tb_lsb_scan(x); }

static int64_t u4tb_word_ok(int64_t word) { return word < 0 ? 0 : 1; }

static int64_t u4tb_spacing_ok(int64_t spacing) { return spacing <= 0 ? 0 : 1; }

static int64_t u4tb_tick_ok(int64_t tick) { return tick < -I64MAX ? 0 : 1; }

static int64_t u4tb_floor_div(int64_t a, int64_t b) {
  int64_t q;
  int64_t r;
  if (!u4tb_spacing_ok(b) || !u4tb_tick_ok(a)) return 0;
  q = a / b;
  r = a % b;
  if (r != 0 && a < 0) q -= 1;
  return q;
}

static int64_t u4tb_floor_mod(int64_t a, int64_t b) {
  if (!u4tb_spacing_ok(b) || !u4tb_tick_ok(a)) return 0;
  return a - u4tb_floor_div(a, b) * b;
}

static int64_t u4tb_compress_ok(int64_t tick, int64_t spacing) {
  return u4tb_spacing_ok(spacing) && u4tb_tick_ok(tick) ? 1 : 0;
}

static int64_t u4tb_compress(int64_t tick, int64_t spacing) {
  if (!u4tb_compress_ok(tick, spacing)) return 0;
  return u4tb_floor_div(tick, spacing);
}

static int64_t u4tb_word_pos(int64_t compressed) {
  if (!u4tb_tick_ok(compressed)) return 0;
  return u4tb_floor_div(compressed, WORD_BITS);
}

static int64_t u4tb_bit_pos(int64_t compressed) {
  int64_t wp;
  if (!u4tb_tick_ok(compressed)) return 0;
  wp = u4tb_floor_div(compressed, WORD_BITS);
  return compressed - wp * WORD_BITS;
}

static int64_t u4tb_mask_lte(int64_t bit_pos) {
  if (bit_pos < 0 || bit_pos > 62) return 0;
  if (bit_pos == 62) return I64MAX;
  return u4tb_pow2(bit_pos + 1) - 1;
}

static int64_t u4tb_mask_gt(int64_t bit_pos) {
  if (bit_pos < 0 || bit_pos > 62) return 0;
  return I64MAX - u4tb_pow2(bit_pos) + 1;
}

static int64_t u4tb_mul_ok(int64_t a, int64_t b) {
  int64_t lim;
  if (b <= 0) return 0;
  if (a == 0) return 1;
  lim = I64MAX / b;
  if (a > lim) return 0;
  if (a < -lim) return 0;
  return 1;
}

static int64_t u4tb_flip_ok(int64_t word, int64_t tick, int64_t spacing) {
  if (!u4tb_word_ok(word) || !u4tb_compress_ok(tick, spacing)) return 0;
  if (u4tb_floor_mod(tick, spacing) != 0) return 0;
  return 1;
}

static int64_t u4tb_flip(int64_t word, int64_t tick, int64_t spacing) {
  int64_t c;
  int64_t bp;
  if (!u4tb_flip_ok(word, tick, spacing)) return 0;
  c = u4tb_floor_div(tick, spacing);
  bp = u4tb_bit_pos(c);
  return word ^ u4tb_pow2(bp);
}

static int64_t u4tb_next_ok(int64_t word, int64_t tick, int64_t spacing, int64_t lte) {
  int64_t c;
  int64_t bp;
  int64_t masked;
  int64_t nc;
  if (!u4tb_word_ok(word) || !u4tb_compress_ok(tick, spacing)) return 0;
  if (lte != 0 && lte != 1) return 0;
  c = u4tb_floor_div(tick, spacing);
  if (lte == 1) {
    bp = u4tb_bit_pos(c);
    masked = word & u4tb_mask_lte(bp);
    if (masked != 0) {
      nc = c - (bp - u4tb_msb(masked));
      return u4tb_mul_ok(nc, spacing);
    }
    return u4tb_mul_ok(c - bp, spacing);
  }
  if (c == I64MAX) return 0;
  c += 1;
  bp = u4tb_bit_pos(c);
  masked = word & u4tb_mask_gt(bp);
  if (masked != 0) {
    nc = c + (u4tb_lsb(masked) - bp);
    return u4tb_mul_ok(nc, spacing);
  }
  return u4tb_mul_ok(c + (62 - bp), spacing);
}

static int64_t u4tb_next(int64_t word, int64_t tick, int64_t spacing, int64_t lte) {
  int64_t c;
  int64_t bp;
  int64_t masked;
  int64_t nc;
  if (!u4tb_next_ok(word, tick, spacing, lte)) return 0;
  c = u4tb_floor_div(tick, spacing);
  if (lte == 1) {
    bp = u4tb_bit_pos(c);
    masked = word & u4tb_mask_lte(bp);
    if (masked != 0) {
      nc = c - (bp - u4tb_msb(masked));
      return nc * spacing;
    }
    return (c - bp) * spacing;
  }
  c += 1;
  bp = u4tb_bit_pos(c);
  masked = word & u4tb_mask_gt(bp);
  if (masked != 0) {
    nc = c + (u4tb_lsb(masked) - bp);
    return nc * spacing;
  }
  return (c + (62 - bp)) * spacing;
}

static int64_t u4tb_next_init(int64_t word, int64_t tick, int64_t spacing, int64_t lte) {
  int64_t c;
  int64_t bp;
  int64_t masked;
  if (!u4tb_next_ok(word, tick, spacing, lte)) return 0;
  c = u4tb_floor_div(tick, spacing);
  if (lte == 1) {
    bp = u4tb_bit_pos(c);
    masked = word & u4tb_mask_lte(bp);
    return masked != 0 ? 1 : 0;
  }
  c += 1;
  bp = u4tb_bit_pos(c);
  masked = word & u4tb_mask_gt(bp);
  return masked != 0 ? 1 : 0;
}

static int selftest(void) {
  int64_t w;
  int64_t p62;
  use_clz = 0;
  if (u4tb_compress(1140, 60) != 19) return 1;
  if (u4tb_compress(300, 60) != 5) return 1;
  if (u4tb_compress(-1, 60) != -1) return 1;
  if (u4tb_compress(-61, 60) != -2) return 1;
  if (u4tb_bit_pos(-1) != 62) return 1;
  if (u4tb_word_pos(-1) != -1) return 1;
  if (u4tb_floor_mod(-61, 60) != 59) return 1;
  w = 524320;
  if (u4tb_next(w, 360, 60, 1) != 300) return 1;
  if (u4tb_next_init(w, 360, 60, 1) != 1) return 1;
  if (u4tb_next(w, 300, 60, 0) != 1140) return 1;
  if (u4tb_next(w, 1140, 60, 0) != 3720) return 1;
  if (u4tb_next_init(w, 1140, 60, 0) != 0) return 1;
  if (u4tb_flip(0, 300, 60) != 32) return 1;
  if (u4tb_flip(32, 300, 60) != 0) return 1;
  if (u4tb_flip_ok(0, 301, 60) != 0) return 1;
  p62 = u4tb_pow2(62);
  if (u4tb_next(p62, -60, 60, 1) != -60) return 1;
  if (u4tb_msb(w) != 19) return 1;
  if (u4tb_lsb(w) != 5) return 1;
  if (u4tb_word_ok(-1) != 0) return 1;
  if (u4tb_compress_ok(1, 0) != 0) return 1;
  use_clz = 1;
  if (u4tb_next(w, 360, 60, 1) != 300) return 1;
  if (u4tb_next(w, 300, 60, 0) != 1140) return 1;
  if (u4tb_msb(w) != 19) return 1;
  if (u4tb_lsb(w) != 5) return 1;
  if (u4tb_next(p62, -60, 60, 1) != -60) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_tickbitmap_c11 selftest\n", stderr);
  fputs("  compress TICK SPACING\n", stderr);
  fputs("  bit_pos COMPRESSED\n", stderr);
  fputs("  word_pos COMPRESSED\n", stderr);
  fputs("  floor_div A B\n", stderr);
  fputs("  floor_mod A B\n", stderr);
  fputs("  flip WORD TICK SPACING\n", stderr);
  fputs("  flip_ok WORD TICK SPACING\n", stderr);
  fputs("  next WORD TICK SPACING LTE [--clz]\n", stderr);
  fputs("  next_ok WORD TICK SPACING LTE\n", stderr);
  fputs("  next_init WORD TICK SPACING LTE [--clz]\n", stderr);
  fputs("  msb X [--clz]\n", stderr);
  fputs("  lsb X [--clz]\n", stderr);
  fputs("  word_ok WORD\n", stderr);
  fputs("  compress_ok TICK SPACING\n", stderr);
  fputs("  mask_lte BIT\n", stderr);
  fputs("  mask_gt BIT\n", stderr);
  fputs("  pow2 R\n", stderr);
}

static int last_clz(int argc, char **argv) {
  int i;
  for (i = 2; i < argc; i++)
    if (strcmp(argv[i], "--clz") == 0) return 1;
  return 0;
}

static int64_t arg(char **argv, int i) { return strtoll(argv[i], NULL, 10); }

int main(int argc, char **argv) {
  const char *cmd;
  if (argc < 2) {
    usage();
    return 2;
  }
  use_clz = last_clz(argc, argv);
  cmd = argv[1];
  if (strcmp(cmd, "selftest") == 0) return selftest();
  if (strcmp(cmd, "compress") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4tb_compress(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "bit_pos") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tb_bit_pos(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "word_pos") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tb_word_pos(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "floor_div") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4tb_floor_div(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "floor_mod") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4tb_floor_mod(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "flip") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4tb_flip(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "flip_ok") == 0 && argc >= 5) {
    printf("%" PRId64 "\n", u4tb_flip_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4)));
    return 0;
  }
  if (strcmp(cmd, "next") == 0 && argc >= 6) {
    printf("%" PRId64 "\n", u4tb_next(arg(argv, 2), arg(argv, 3), arg(argv, 4), arg(argv, 5)));
    return 0;
  }
  if (strcmp(cmd, "next_ok") == 0 && argc >= 6) {
    printf("%" PRId64 "\n", u4tb_next_ok(arg(argv, 2), arg(argv, 3), arg(argv, 4), arg(argv, 5)));
    return 0;
  }
  if (strcmp(cmd, "next_init") == 0 && argc >= 6) {
    printf("%" PRId64 "\n", u4tb_next_init(arg(argv, 2), arg(argv, 3), arg(argv, 4), arg(argv, 5)));
    return 0;
  }
  if (strcmp(cmd, "msb") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tb_msb(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "lsb") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tb_lsb(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "word_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tb_word_ok(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "compress_ok") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4tb_compress_ok(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "mask_lte") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tb_mask_lte(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "mask_gt") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tb_mask_gt(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "pow2") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tb_pow2(arg(argv, 2)));
    return 0;
  }
  usage();
  return 2;
}
