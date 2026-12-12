/*
 * Independent C11 oracle for Uniswap v4 TickMath maxUsableTick /
 * minUsableTick (Solidity toward-zero int division) plus specified
 * Q16 leftover getSqrtPriceAtTick / getTickAtSqrtPrice for |tick|<=16.
 *
 * Two implementations of toward-zero division:
 *   1. sign restore of abs(a)/b  (same control flow as the LIN clone)
 *   2. C11 a/b (implementation toward-zero for int64_t) XOR a remainder
 *      identity check a == q*b + r with |r|<|b|
 *
 * Consensus of (1) XOR (2) is required before any LIN comparison.
 * Not linked into the LIN compiler TCB. libm is not called.
 *
 * Upstream algorithm: Uniswap/v4-core src/libraries/TickMath.sol (MIT).
 * Original C11. Yul, uint160/uint256, signextend/sar/sgt and CustomRevert
 * are sentinels, not executed. Solidity source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((int64_t)9223372036854775807LL)
#define MIN_TICK ((int64_t)-887272)
#define MAX_TICK ((int64_t)887272)
#define MAX_SPACING ((int64_t)32767)
#define Q16_ONE ((int64_t)65536)
#define LEFTOVER_ABS ((int64_t)16)

static int use_cdiv = 0;

static int64_t u4tm_min_tick(void) { return MIN_TICK; }
static int64_t u4tm_max_tick(void) { return MAX_TICK; }
static int64_t u4tm_min_spacing(void) { return 1; }
static int64_t u4tm_max_spacing(void) { return MAX_SPACING; }
static int64_t u4tm_q16_one(void) { return Q16_ONE; }
static int64_t u4tm_leftover_abs(void) { return LEFTOVER_ABS; }

static int64_t u4tm_spacing_ok(int64_t spacing) {
  if (spacing < 1 || spacing > MAX_SPACING) return 0;
  return 1;
}

static int64_t u4tm_tick_ok(int64_t tick) {
  if (tick < MIN_TICK || tick > MAX_TICK) return 0;
  return 1;
}

static int64_t u4tm_abs_tick(int64_t tick) {
  if (!u4tm_tick_ok(tick)) return 0;
  return tick >= 0 ? tick : -tick;
}

static int64_t u4tm_trunc_div_restore(int64_t a, int64_t b) {
  if (b <= 0) return 0;
  if (a >= 0) return a / b;
  return -((-a) / b);
}

static int64_t u4tm_trunc_div_c(int64_t a, int64_t b) {
  int64_t q;
  int64_t r;
  if (b <= 0) return 0;
  q = a / b;
  r = a % b;
  if (a != q * b + r) return 0;
  return q;
}

static int64_t u4tm_trunc_div(int64_t a, int64_t b) {
  return use_cdiv ? u4tm_trunc_div_c(a, b) : u4tm_trunc_div_restore(a, b);
}

static int64_t u4tm_max_usable_ok(int64_t spacing) { return u4tm_spacing_ok(spacing); }

static int64_t u4tm_max_usable(int64_t spacing) {
  int64_t q;
  if (!u4tm_max_usable_ok(spacing)) return 0;
  q = u4tm_trunc_div(MAX_TICK, spacing);
  return q * spacing;
}

static int64_t u4tm_min_usable_ok(int64_t spacing) { return u4tm_spacing_ok(spacing); }

static int64_t u4tm_min_usable(int64_t spacing) {
  int64_t q;
  if (!u4tm_min_usable_ok(spacing)) return 0;
  q = u4tm_trunc_div(MIN_TICK, spacing);
  return q * spacing;
}

static int64_t u4tm_pow2(int64_t r) {
  int64_t v;
  int64_t k;
  if (r < 0 || r > 4) return 0;
  v = 1;
  k = 0;
  while (k < r) {
    v *= 2;
    k += 1;
  }
  return v;
}

static int64_t u4tm_bit(int64_t x, int64_t i) {
  int64_t d;
  int64_t q;
  if (x < 0) return 0;
  d = u4tm_pow2(i);
  if (d == 0) return 0;
  q = x / d;
  return q - (q / 2) * 2;
}

static int64_t u4tm_magic(int64_t i) {
  if (i == 0) return 65533;
  if (i == 1) return 65529;
  if (i == 2) return 65523;
  if (i == 3) return 65510;
  if (i == 4) return 65484;
  return 0;
}

static int64_t u4tm_sqrt_ok(int64_t tick) {
  int64_t a;
  if (!u4tm_tick_ok(tick)) return 0;
  a = tick < 0 ? -tick : tick;
  if (a > LEFTOVER_ABS) return 0;
  return 1;
}

static int64_t u4tm_sqrt_price(int64_t tick) {
  int64_t a;
  int64_t price;
  int64_t i;
  if (!u4tm_sqrt_ok(tick)) return 0;
  a = tick < 0 ? -tick : tick;
  price = Q16_ONE;
  if (u4tm_bit(a, 0) == 1) price = 65533;
  i = 1;
  while (i <= 4) {
    if (u4tm_bit(a, i) == 1) price = (price * u4tm_magic(i)) / Q16_ONE;
    i += 1;
  }
  if (tick > 0) price = (Q16_ONE * Q16_ONE + price - 1) / price;
  return price;
}

static int64_t u4tm_tick_at_ok(int64_t price) {
  int64_t lo;
  int64_t hi;
  if (price <= 0) return 0;
  lo = u4tm_sqrt_price(-LEFTOVER_ABS);
  hi = u4tm_sqrt_price(LEFTOVER_ABS);
  if (price < lo || price >= hi) return 0;
  return 1;
}

static int64_t u4tm_tick_at_sqrt(int64_t price) {
  int64_t t;
  if (!u4tm_tick_at_ok(price)) return 0;
  t = LEFTOVER_ABS;
  while (t >= -LEFTOVER_ABS) {
    if (u4tm_sqrt_price(t) <= price) return t;
    t -= 1;
  }
  return 0;
}

static int selftest(void) {
  use_cdiv = 0;
  if (u4tm_max_usable(60) != 887220) return 1;
  if (u4tm_min_usable(60) != -887220) return 1;
  if (u4tm_max_usable(1) != 887272) return 1;
  if (u4tm_min_usable(1) != -887272) return 1;
  if (u4tm_max_usable(10) != 887270) return 1;
  if (u4tm_min_usable(200) != -887200) return 1;
  if (u4tm_max_usable(32767) != 884709) return 1;
  if (u4tm_min_usable(32767) != -884709) return 1;
  if (u4tm_trunc_div(-887272, 60) != -14787) return 1;
  if (u4tm_spacing_ok(0) != 0) return 1;
  if (u4tm_spacing_ok(32768) != 0) return 1;
  if (u4tm_tick_ok(-887273) != 0) return 1;
  if (u4tm_sqrt_price(0) != 65536) return 1;
  if (u4tm_sqrt_price(-1) != 65533) return 1;
  if (u4tm_sqrt_price(1) != 65540) return 1;
  if (u4tm_sqrt_price(-16) != 65484) return 1;
  if (u4tm_sqrt_ok(17) != 0) return 1;
  if (u4tm_tick_at_sqrt(65536) != 0) return 1;
  if (u4tm_tick_at_sqrt(65540) != 1) return 1;
  if (u4tm_tick_at_sqrt(65539) != 0) return 1;
  if (u4tm_tick_at_ok(65589) != 0) return 1;
  if (u4tm_tick_at_ok(65483) != 0) return 1;
  if (u4tm_tick_at_sqrt(65484) != -16) return 1;
  use_cdiv = 1;
  if (u4tm_max_usable(60) != 887220) return 1;
  if (u4tm_min_usable(60) != -887220) return 1;
  if (u4tm_trunc_div(-887272, 60) != -14787) return 1;
  if (u4tm_max_usable(32767) != 884709) return 1;
  if (u4tm_min_usable(32767) != -884709) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: uniswap_v4_tickmath_c11 selftest\n", stderr);
  fputs("  min_tick | max_tick | min_spacing | max_spacing | q16_one | leftover_abs\n", stderr);
  fputs("  spacing_ok S | tick_ok T | abs_tick T | trunc_div A B [--cdiv]\n", stderr);
  fputs("  max_usable S [--cdiv] | min_usable S [--cdiv]\n", stderr);
  fputs("  max_usable_ok S | min_usable_ok S\n", stderr);
  fputs("  sqrt_ok T | sqrt_price T | tick_at_ok P | tick_at_sqrt P | magic I | bit X I\n", stderr);
}

static int last_cdiv(int argc, char **argv) {
  int i;
  for (i = 2; i < argc; i++)
    if (strcmp(argv[i], "--cdiv") == 0) return 1;
  return 0;
}

static int64_t arg(char **argv, int i) { return strtoll(argv[i], NULL, 10); }

int main(int argc, char **argv) {
  const char *cmd;
  if (argc < 2) {
    usage();
    return 2;
  }
  use_cdiv = last_cdiv(argc, argv);
  cmd = argv[1];
  if (strcmp(cmd, "selftest") == 0) return selftest();
  if (strcmp(cmd, "min_tick") == 0) {
    printf("%" PRId64 "\n", u4tm_min_tick());
    return 0;
  }
  if (strcmp(cmd, "max_tick") == 0) {
    printf("%" PRId64 "\n", u4tm_max_tick());
    return 0;
  }
  if (strcmp(cmd, "min_spacing") == 0) {
    printf("%" PRId64 "\n", u4tm_min_spacing());
    return 0;
  }
  if (strcmp(cmd, "max_spacing") == 0) {
    printf("%" PRId64 "\n", u4tm_max_spacing());
    return 0;
  }
  if (strcmp(cmd, "q16_one") == 0) {
    printf("%" PRId64 "\n", u4tm_q16_one());
    return 0;
  }
  if (strcmp(cmd, "leftover_abs") == 0) {
    printf("%" PRId64 "\n", u4tm_leftover_abs());
    return 0;
  }
  if (strcmp(cmd, "spacing_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_spacing_ok(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "tick_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_tick_ok(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "abs_tick") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_abs_tick(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "trunc_div") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4tm_trunc_div(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  if (strcmp(cmd, "max_usable") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_max_usable(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "min_usable") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_min_usable(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "max_usable_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_max_usable_ok(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "min_usable_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_min_usable_ok(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "sqrt_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_sqrt_ok(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "sqrt_price") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_sqrt_price(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "tick_at_ok") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_tick_at_ok(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "tick_at_sqrt") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_tick_at_sqrt(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "magic") == 0 && argc >= 3) {
    printf("%" PRId64 "\n", u4tm_magic(arg(argv, 2)));
    return 0;
  }
  if (strcmp(cmd, "bit") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", u4tm_bit(arg(argv, 2), arg(argv, 3)));
    return 0;
  }
  usage();
  return 2;
}
