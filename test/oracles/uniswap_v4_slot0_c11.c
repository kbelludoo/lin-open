/* Independent C11 oracle for Uniswap v4 Slot0 leftover.
 * Schoolbook int64 plus optional __int128 path for the pack product fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t MASK16 = 65535;
static const int64_t MASK15 = 32767;
static const int64_t I16MAX = 32767;
static const int64_t I16MIN = -32768;
static const int64_t POW16 = 65536;
static const int64_t POW32 = 4294967296LL;
static const int64_t POW48 = 281474976710656LL;
static const int64_t WAD = 1000000000000000000LL;

static int64_t u16_ok(int64_t x) { return x >= 0 && x <= MASK16; }
static int64_t u15_ok(int64_t x) { return x >= 0 && x <= MASK15; }
static int64_t i16_ok(int64_t x) { return x >= I16MIN && x <= I16MAX; }

static int64_t pack_ok(int64_t sp, int64_t t, int64_t pf, int64_t lp) {
  return u16_ok(sp) && i16_ok(t) && u16_ok(pf) && u15_ok(lp);
}

static int64_t pack_fn(int64_t sp, int64_t t, int64_t pf, int64_t lp) {
  int64_t tu;
  if (!pack_ok(sp, t, pf, lp)) return 0;
  tu = t >= 0 ? t : t + 65536;
  return sp + (tu * POW16) + (pf * POW32) + (lp * POW48);
}

#ifdef __SIZEOF_INT128__
static int64_t pack_i128(int64_t sp, int64_t t, int64_t pf, int64_t lp) {
  __int128 n;
  int64_t tu;
  if (!pack_ok(sp, t, pf, lp)) return 0;
  tu = t >= 0 ? t : t + 65536;
  n = (__int128)sp + (__int128)tu * (__int128)POW16 +
      (__int128)pf * (__int128)POW32 + (__int128)lp * (__int128)POW48;
  if (n < 0 || n > (__int128)INT64_MAX) return 0;
  return (int64_t)n;
}
#else
static int64_t pack_i128(int64_t sp, int64_t t, int64_t pf, int64_t lp) {
  return pack_fn(sp, t, pf, lp);
}
#endif

static int64_t unpack_ok(int64_t slot) { return slot >= 0; }

static int64_t sqrt_price(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return slot - ((slot / POW16) * POW16);
}

static int64_t tick_fn(int64_t slot) {
  int64_t u;
  if (!unpack_ok(slot)) return 0;
  u = (slot / POW16) - ((slot / POW32) * POW16);
  return u < 32768 ? u : u - 65536;
}

static int64_t protocol_fee(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return (slot / POW32) - ((slot / POW48) * POW16);
}

static int64_t lp_fee(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return slot / POW48;
}

static int64_t set_sqrt(int64_t slot, int64_t sp) {
  int64_t lo;
  if (!unpack_ok(slot) || !u16_ok(sp)) return 0;
  lo = slot - ((slot / POW16) * POW16);
  return (slot - lo) + sp;
}

static int64_t set_tick(int64_t slot, int64_t t) {
  int64_t old, tu;
  if (!unpack_ok(slot) || !i16_ok(t)) return 0;
  old = (slot / POW16) - ((slot / POW32) * POW16);
  tu = t >= 0 ? t : t + 65536;
  return (slot - (old * POW16)) + (tu * POW16);
}

static int64_t set_protocol_fee(int64_t slot, int64_t pf) {
  int64_t old;
  if (!unpack_ok(slot) || !u16_ok(pf)) return 0;
  old = (slot / POW32) - ((slot / POW48) * POW16);
  return (slot - (old * POW32)) + (pf * POW32);
}

static int64_t set_lp_fee(int64_t slot, int64_t lp) {
  int64_t old;
  if (!unpack_ok(slot) || !u15_ok(lp)) return 0;
  old = slot / POW48;
  return (slot - (old * POW48)) + (lp * POW48);
}

static int64_t recon_pack(int64_t sp, int64_t t, int64_t pf, int64_t lp) {
  int64_t s;
  if (!pack_ok(sp, t, pf, lp)) return 0;
  s = pack_fn(sp, t, pf, lp);
  return sqrt_price(s) == sp && tick_fn(s) == t && protocol_fee(s) == pf &&
         lp_fee(s) == lp;
}

static int64_t recon_set(int64_t sp, int64_t t, int64_t pf, int64_t lp) {
  int64_t s, n;
  if (!pack_ok(sp, t, pf, lp)) return 0;
  s = pack_fn(sp, t, pf, lp);
  n = set_sqrt(s, 9);
  if (!(sqrt_price(n) == 9 && tick_fn(n) == t && protocol_fee(n) == pf &&
        lp_fee(n) == lp))
    return 0;
  n = set_tick(s, -5);
  if (!(sqrt_price(n) == sp && tick_fn(n) == -5 && protocol_fee(n) == pf &&
        lp_fee(n) == lp))
    return 0;
  n = set_protocol_fee(s, 1000);
  if (!(sqrt_price(n) == sp && tick_fn(n) == t && protocol_fee(n) == 1000 &&
        lp_fee(n) == lp))
    return 0;
  n = set_lp_fee(s, 3000);
  return sqrt_price(n) == sp && tick_fn(n) == t && protocol_fee(n) == pf &&
         lp_fee(n) == 3000;
}

static int selftest(void) {
  int64_t p;
  if (MASK16 != 65535 || MASK15 != 32767 || I16MAX != 32767 || I16MIN != -32768)
    return 1;
  if (POW16 != 65536 || POW32 != 4294967296LL || POW48 != 281474976710656LL)
    return 1;
  p = pack_fn(1, 2, 3, 4);
  if (p != 1125912791875585LL) return 1;
  if (pack_i128(1, 2, 3, 4) != p) return 1;
  if (sqrt_price(p) != 1 || tick_fn(p) != 2 || protocol_fee(p) != 3 ||
      lp_fee(p) != 4)
    return 1;
  p = pack_fn(1, -2, 0, 3000);
  if (p != 844424934426804225LL) return 1;
  if (pack_i128(1, -2, 0, 3000) != p) return 1;
  if (sqrt_price(p) != 1 || tick_fn(p) != -2 || protocol_fee(p) != 0 ||
      lp_fee(p) != 3000)
    return 1;
  if (pack_fn(256, 0, 1000, 3000) != 844429225099264256LL) return 1;
  if (pack_fn(0, 0, 0, 0) != 0) return 1;
  if (set_sqrt(1125912791875585LL, 9) != 1125912791875593LL) return 1;
  if (set_tick(1125912791875585LL, -5) != 1125917086384129LL) return 1;
  if (set_protocol_fee(1125912791875585LL, 1000) != 1130194874269697LL)
    return 1;
  if (set_lp_fee(1125912791875585LL, 3000) != 844424943017000961LL) return 1;
  if (recon_pack(1, 2, 3, 4) != 1) return 1;
  if (recon_pack(1, -2, 0, 3000) != 1) return 1;
  if (recon_pack(256, 0, 1000, 3000) != 1) return 1;
  if (recon_pack(0, 0, 0, 0) != 1) return 1;
  if (recon_pack(65535, 32767, 65535, 32767) != 1) return 1;
  if (recon_pack(1, I16MIN, 0, 0) != 1) return 1;
  if (recon_set(1, 2, 3, 4) != 1) return 1;
  if (pack_ok(65536, 0, 0, 0) != 0 || pack_fn(65536, 0, 0, 0) != 0) return 1;
  if (pack_ok(0, 32768, 0, 0) != 0) return 1;
  if (pack_ok(0, I16MIN - 1, 0, 0) != 0) return 1;
  if (pack_ok(WAD, 0, 0, 0) != 0) return 1;
  if (pack_ok(0, 0, 65536, 0) != 0) return 1;
  if (pack_ok(0, 0, 0, 32768) != 0 || pack_fn(0, 0, 0, 32768) != 0) return 1;
  if (set_sqrt(-1, 1) != 0) return 1;
  if (set_tick(1125912791875585LL, 32768) != 0) return 1;
  if (set_lp_fee(1125912791875585LL, 32768) != 0) return 1;
  if (unpack_ok(-1) != 0) return 1;
  if (pack_fn(1, I16MIN, 0, 0) != 2147483649LL) return 1;
  if (pack_i128(65535, 32767, 65535, 32767) !=
      pack_fn(65535, 32767, 65535, 32767))
    return 1;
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
  if (strcmp(kind, "mask16") == 0)
    out = MASK16;
  else if (strcmp(kind, "mask15") == 0)
    out = MASK15;
  else if (strcmp(kind, "i16_max") == 0)
    out = I16MAX;
  else if (strcmp(kind, "i16_min") == 0)
    out = I16MIN;
  else if (strcmp(kind, "pow16") == 0)
    out = POW16;
  else if (strcmp(kind, "pow32") == 0)
    out = POW32;
  else if (strcmp(kind, "pow48") == 0)
    out = POW48;
  else if (strcmp(kind, "lp_max") == 0)
    out = MASK15;
  else if (strcmp(kind, "u16_ok") == 0)
    out = u16_ok(a[0]);
  else if (strcmp(kind, "u15_ok") == 0)
    out = u15_ok(a[0]);
  else if (strcmp(kind, "i16_ok") == 0)
    out = i16_ok(a[0]);
  else if (strcmp(kind, "pack_ok") == 0)
    out = pack_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "pack") == 0)
    out = use_i128 ? pack_i128(a[0], a[1], a[2], a[3])
                   : pack_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "unpack_ok") == 0)
    out = unpack_ok(a[0]);
  else if (strcmp(kind, "sqrt_price") == 0)
    out = sqrt_price(a[0]);
  else if (strcmp(kind, "tick") == 0)
    out = tick_fn(a[0]);
  else if (strcmp(kind, "protocol_fee") == 0)
    out = protocol_fee(a[0]);
  else if (strcmp(kind, "lp_fee") == 0)
    out = lp_fee(a[0]);
  else if (strcmp(kind, "set_sqrt") == 0)
    out = set_sqrt(a[0], a[1]);
  else if (strcmp(kind, "set_tick") == 0)
    out = set_tick(a[0], a[1]);
  else if (strcmp(kind, "set_protocol_fee") == 0)
    out = set_protocol_fee(a[0], a[1]);
  else if (strcmp(kind, "set_lp_fee") == 0)
    out = set_lp_fee(a[0], a[1]);
  else if (strcmp(kind, "recon_pack") == 0)
    out = recon_pack(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "recon_set") == 0)
    out = recon_set(a[0], a[1], a[2], a[3]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
