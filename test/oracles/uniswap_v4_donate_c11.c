/* Independent C11 oracle for Uniswap v4 Pool.donate leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t WAD = 1000000000000000000LL;
static const int64_t SCALE = 65536LL;
static const int64_t AMT_CAP = 140737488355327LL;

static int64_t liq_ok(int64_t liq) {
  return liq > 0;
}

static int64_t amount_ok(int64_t amount) {
  return amount >= 0 && amount <= AMT_CAP;
}

static int64_t growth_ok(int64_t amount, int64_t liq) {
  return amount_ok(amount) && liq_ok(liq);
}

static int64_t growth(int64_t amount, int64_t liq) {
  if (!growth_ok(amount, liq)) return 0;
  return (amount * SCALE) / liq;
}

static int64_t rem(int64_t amount, int64_t liq) {
  if (!growth_ok(amount, liq)) return 0;
  return (amount * SCALE) - growth(amount, liq) * liq;
}

static int64_t delta_ok(int64_t amount) {
  return amount_ok(amount);
}

static int64_t delta(int64_t amount) {
  if (!delta_ok(amount)) return 0;
  return -amount;
}

static int64_t collect(int64_t liq, int64_t g) {
  if (liq <= 0) return 0;
  if (g <= 0) return 0;
  if (g > AMT_CAP) return 0;
  if (liq > (I64MAX / g)) return 0;
  return (liq * g) / SCALE;
}

static int64_t apply_ok(int64_t fg, int64_t amount, int64_t liq) {
  int64_t g;
  if (!growth_ok(amount, liq)) return 0;
  if (fg < 0) return 0;
  g = growth(amount, liq);
  if (g > 0 && fg > (I64MAX - g)) return 0;
  return 1;
}

static int64_t apply(int64_t fg, int64_t amount, int64_t liq) {
  int64_t g;
  if (!apply_ok(fg, amount, liq)) return 0;
  g = growth(amount, liq);
  return fg + g;
}

static int64_t recon(void) {
  if (growth(1000, 1000) != 65536) return 0;
  if (rem(1000, 1000) != 0) return 0;
  if (collect(1000, 65536) != 1000) return 0;
  if ((growth(1000, 1000) * 1000 + rem(1000, 1000)) != (1000 * SCALE)) return 0;
  if (growth(1, 1000) != 65) return 0;
  if (rem(1, 1000) != 536) return 0;
  if (collect(1000, 65) != 0) return 0;
  if (growth(10000, 10000) != 65536) return 0;
  if (collect(10000, 65536) != 10000) return 0;
  if (liq_ok(0) != 0) return 0;
  return 1;
}

static int64_t swap_gate(void) {
  if (growth(997, 1000) != 65339) return 0;
  if (rem(997, 1000) != 392) return 0;
  if (collect(1000, 65339) != 996) return 0;
  if (delta(997) != -997) return 0;
  if (apply(0, 997, 1000) != 65339) return 0;
  if (liq_ok(0) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t liq_ok_i128(int64_t liq) {
  return (__int128)liq > 0;
}
static int64_t amount_ok_i128(int64_t amount) {
  return (__int128)amount >= 0 && (__int128)amount <= (__int128)AMT_CAP;
}
static int64_t growth_ok_i128(int64_t amount, int64_t liq) {
  return amount_ok_i128(amount) && liq_ok_i128(liq);
}
static int64_t growth_i128(int64_t amount, int64_t liq) {
  if (!growth_ok_i128(amount, liq)) return 0;
  return (int64_t)(((__int128)amount * (__int128)SCALE) / (__int128)liq);
}
static int64_t rem_i128(int64_t amount, int64_t liq) {
  if (!growth_ok_i128(amount, liq)) return 0;
  return (int64_t)((__int128)amount * (__int128)SCALE - (__int128)growth_i128(amount, liq) * (__int128)liq);
}
static int64_t delta_ok_i128(int64_t amount) {
  return amount_ok_i128(amount);
}
static int64_t delta_i128(int64_t amount) {
  if (!delta_ok_i128(amount)) return 0;
  return (int64_t)(-(__int128)amount);
}
static int64_t collect_i128(int64_t liq, int64_t g) {
  if ((__int128)liq <= 0) return 0;
  if ((__int128)g <= 0) return 0;
  if ((__int128)g > (__int128)AMT_CAP) return 0;
  if ((__int128)liq > ((__int128)I64MAX / (__int128)g)) return 0;
  return (int64_t)(((__int128)liq * (__int128)g) / (__int128)SCALE);
}
static int64_t apply_ok_i128(int64_t fg, int64_t amount, int64_t liq) {
  int64_t g;
  if (!growth_ok_i128(amount, liq)) return 0;
  if ((__int128)fg < 0) return 0;
  g = growth_i128(amount, liq);
  if ((__int128)g > 0 && (__int128)fg > ((__int128)I64MAX - (__int128)g)) return 0;
  return 1;
}
static int64_t apply_i128(int64_t fg, int64_t amount, int64_t liq) {
  int64_t g;
  if (!apply_ok_i128(fg, amount, liq)) return 0;
  g = growth_i128(amount, liq);
  return (int64_t)((__int128)fg + (__int128)g);
}
static int64_t recon_i128(void) {
  if (growth_i128(1000, 1000) != 65536) return 0;
  if (rem_i128(1000, 1000) != 0) return 0;
  if (collect_i128(1000, 65536) != 1000) return 0;
  if ((__int128)growth_i128(1000, 1000) * 1000 + rem_i128(1000, 1000) != (__int128)1000 * SCALE) return 0;
  if (growth_i128(1, 1000) != 65) return 0;
  if (rem_i128(1, 1000) != 536) return 0;
  if (collect_i128(1000, 65) != 0) return 0;
  if (growth_i128(10000, 10000) != 65536) return 0;
  if (collect_i128(10000, 65536) != 10000) return 0;
  if (liq_ok_i128(0) != 0) return 0;
  return 1;
}
static int64_t swap_gate_i128(void) {
  if (growth_i128(997, 1000) != 65339) return 0;
  if (rem_i128(997, 1000) != 392) return 0;
  if (collect_i128(1000, 65339) != 996) return 0;
  if (delta_i128(997) != -997) return 0;
  if (apply_i128(0, 997, 1000) != 65339) return 0;
  if (liq_ok_i128(0) != 0) return 0;
  return 1;
}
#else
static int64_t liq_ok_i128(int64_t liq) { return liq_ok(liq); }
static int64_t amount_ok_i128(int64_t amount) { return amount_ok(amount); }
static int64_t growth_ok_i128(int64_t amount, int64_t liq) { return growth_ok(amount, liq); }
static int64_t growth_i128(int64_t amount, int64_t liq) { return growth(amount, liq); }
static int64_t rem_i128(int64_t amount, int64_t liq) { return rem(amount, liq); }
static int64_t delta_ok_i128(int64_t amount) { return delta_ok(amount); }
static int64_t delta_i128(int64_t amount) { return delta(amount); }
static int64_t collect_i128(int64_t liq, int64_t g) { return collect(liq, g); }
static int64_t apply_ok_i128(int64_t fg, int64_t amount, int64_t liq) { return apply_ok(fg, amount, liq); }
static int64_t apply_i128(int64_t fg, int64_t amount, int64_t liq) { return apply(fg, amount, liq); }
static int64_t recon_i128(void) { return recon(); }
static int64_t swap_gate_i128(void) { return swap_gate(); }
#endif

static int selftest(void) {
  if (growth(1000, 1000) != 65536) return 1;
  if (growth_i128(1000, 1000) != 65536) return 1;
  if (rem(1000, 1000) != 0) return 1;
  if (collect(1000, 65536) != 1000) return 1;
  if (growth(500, 1000) != 32768) return 1;
  if (collect(1000, 32768) != 500) return 1;
  if (growth(1, 1000) != 65) return 1;
  if (rem(1, 1000) != 536) return 1;
  if (collect(1000, 65) != 0) return 1;
  if (growth(0, 1000) != 0) return 1;
  if (growth(1000, 0) != 0) return 1;
  if (growth(-1, 1000) != 0) return 1;
  if (growth(WAD, 1000) != 0) return 1;
  if (growth(997, 1000) != 65339) return 1;
  if (rem(997, 1000) != 392) return 1;
  if (collect(1000, 65339) != 996) return 1;
  if (growth(10000, 10000) != 65536) return 1;
  if (collect(10000, 65536) != 10000) return 1;
  if (growth(30, 10000) != 196) return 1;
  if (collect(10000, 196) != 29) return 1;
  if (growth(1, 9999) != 6) return 1;
  if (rem(1, 9999) != 5542) return 1;
  if (delta(1000) != -1000) return 1;
  if (delta(0) != 0) return 1;
  if (apply(0, 1000, 1000) != 65536) return 1;
  if (apply(100, 1000, 1000) != 65636) return 1;
  if (liq_ok(0) != 0) return 1;
  if (liq_ok(1000) != 1) return 1;
  if (amount_ok(WAD) != 0) return 1;
  if (growth_ok(1000, 0) != 0) return 1;
  if (liq_ok(I64MIN) != 0) return 1;
  if (growth(I64MIN, 1000) != 0) return 1;
  if (growth(1000, 1) != 65536000) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (swap_gate() != 1 || swap_gate_i128() != 1) return 1;
  (void)I64MAX;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) { return strtoll(s, NULL, 10); }

int main(int argc, char **argv) {
  const char *kind;
  int use_i128 = 0;
  int i;
  int64_t a[8];
  int n = 0;
  int64_t out;

  if (argc < 2) {
    fprintf(stderr, "usage: %s selftest | KIND ARGS... [--i128]\n", argv[0]);
    return 2;
  }
  if (strcmp(argv[1], "selftest") == 0) return selftest();
  kind = argv[1];
  for (i = 2; i < argc; i++) {
    if (strcmp(argv[i], "--i128") == 0) {
      use_i128 = 1;
      continue;
    }
    if (n < 8) a[n++] = parse_i64(argv[i]);
  }
  out = 0;
  if (strcmp(kind, "liq_ok") == 0)
    out = use_i128 ? liq_ok_i128(a[0]) : liq_ok(a[0]);
  else if (strcmp(kind, "amount_ok") == 0)
    out = use_i128 ? amount_ok_i128(a[0]) : amount_ok(a[0]);
  else if (strcmp(kind, "growth_ok") == 0)
    out = use_i128 ? growth_ok_i128(a[0], a[1]) : growth_ok(a[0], a[1]);
  else if (strcmp(kind, "growth") == 0)
    out = use_i128 ? growth_i128(a[0], a[1]) : growth(a[0], a[1]);
  else if (strcmp(kind, "rem") == 0)
    out = use_i128 ? rem_i128(a[0], a[1]) : rem(a[0], a[1]);
  else if (strcmp(kind, "delta_ok") == 0)
    out = use_i128 ? delta_ok_i128(a[0]) : delta_ok(a[0]);
  else if (strcmp(kind, "delta") == 0)
    out = use_i128 ? delta_i128(a[0]) : delta(a[0]);
  else if (strcmp(kind, "collect") == 0)
    out = use_i128 ? collect_i128(a[0], a[1]) : collect(a[0], a[1]);
  else if (strcmp(kind, "apply_ok") == 0)
    out = use_i128 ? apply_ok_i128(a[0], a[1], a[2]) : apply_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "apply") == 0)
    out = use_i128 ? apply_i128(a[0], a[1], a[2]) : apply(a[0], a[1], a[2]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "swap_gate") == 0)
    out = use_i128 ? swap_gate_i128() : swap_gate();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
