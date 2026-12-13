/* Independent C11 oracle for Uniswap v4 Pool.clearTick leftover.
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
static const int64_t POW16 = 65536LL;
static const int64_t POW32 = 4294967296LL;
static const int64_t POW48 = 281474976710656LL;
static const int64_t PACK_TINY = 1125912791875585LL;
static const int64_t PACK_DRAIN = 5629675562337256LL;
static const int64_t PACK_MINT = 5629671398441960LL;

static int64_t tick_ok(int64_t tick) {
  if (tick < -32768 || tick > 32767) return 0;
  return 1;
}
static int64_t gross_ok(int64_t g) {
  if (g < 0 || g > 65535) return 0;
  return 1;
}
static int64_t net_ok(int64_t n) {
  if (n < -32768 || n > 32767) return 0;
  return 1;
}
static int64_t fo0_ok(int64_t f0) {
  if (f0 < 0 || f0 > 65535) return 0;
  return 1;
}
static int64_t fo1_ok(int64_t f1) {
  if (f1 < 0 || f1 > 32767) return 0;
  return 1;
}
static int64_t pack_ok(int64_t g, int64_t n, int64_t f0, int64_t f1) {
  return gross_ok(g) && net_ok(n) && fo0_ok(f0) && fo1_ok(f1);
}
static int64_t pack_fn(int64_t g, int64_t n, int64_t f0, int64_t f1) {
  int64_t tu;
  if (!pack_ok(g, n, f0, f1)) return 0;
  tu = n >= 0 ? n : n + POW16;
  return g + tu * POW16 + f0 * POW32 + f1 * POW48;
}
static int64_t unpack_ok(int64_t slot) { return slot >= 0; }
static int64_t gross_fn(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return slot - (slot / POW16) * POW16;
}
static int64_t net_fn(int64_t slot) {
  int64_t u;
  if (!unpack_ok(slot)) return 0;
  u = (slot / POW16) - (slot / POW32) * POW16;
  return u < 32768 ? u : u - POW16;
}
static int64_t fo0_fn(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return (slot / POW32) - (slot / POW48) * POW16;
}
static int64_t fo1_fn(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return slot / POW48;
}
static int64_t is_empty(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return slot == 0;
}
static int64_t should_ok(int64_t delta, int64_t flipped) {
  if (flipped != 0 && flipped != 1) return 0;
  if (delta < -9223372036854775807LL) return 0;
  return 1;
}
static int64_t should_fn(int64_t delta, int64_t flipped) {
  if (!should_ok(delta, flipped)) return 0;
  return delta < 0 && flipped == 1;
}
static int64_t clear_fn(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return 0;
}
static int64_t apply_fn(int64_t delta, int64_t flipped, int64_t slot) {
  if (!should_ok(delta, flipped) || !unpack_ok(slot)) return 0;
  if (should_fn(delta, flipped)) return 0;
  return slot;
}
static int64_t echidna_ok(int64_t delta, int64_t flipped, int64_t after) {
  if (!should_ok(delta, flipped) || after < 0) return 0;
  if (flipped == 0) return 1;
  if (delta < 0) return after == 0;
  return after > 0;
}
static int64_t recon(void) {
  int64_t s;
  int64_t n;
  if (pack_ok(1000, -1000, 40, 20) != 1) return 0;
  s = pack_fn(1000, -1000, 40, 20);
  if (gross_fn(s) != 1000) return 0;
  if (net_fn(s) != -1000) return 0;
  if (fo0_fn(s) != 40) return 0;
  if (fo1_fn(s) != 20) return 0;
  if (is_empty(s) != 0) return 0;
  if (should_fn(-1000, 1) != 1) return 0;
  n = apply_fn(-1000, 1, s);
  if (n != 0) return 0;
  if (is_empty(n) != 1) return 0;
  if (clear_fn(s) != 0) return 0;
  if (apply_fn(-500, 0, s) != s) return 0;
  if (apply_fn(1000, 1, s) != s) return 0;
  if (echidna_ok(-1000, 1, 0) != 1) return 0;
  if (echidna_ok(1000, 1, 1000) != 1) return 0;
  return 1;
}
static int64_t swap_gate(void) {
  int64_t s;
  int64_t n;
  s = pack_fn(1000, 1000, 40, 20);
  if (should_fn(1000, 1) != 0) return 0;
  if (apply_fn(1000, 1, s) != s) return 0;
  if (should_fn(-1000, 1) != 1) return 0;
  n = apply_fn(-1000, 1, s);
  if (is_empty(n) != 1) return 0;
  if (apply_fn(-500, 0, s) != s) return 0;
  if (echidna_ok(-1000, 1, 0) != 1) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t tick_ok_i128(int64_t tick) {
  if ((__int128)tick < -32768 || (__int128)tick > 32767) return 0;
  return 1;
}
static int64_t pack_ok_i128(int64_t g, int64_t n, int64_t f0, int64_t f1) {
  if ((__int128)g < 0 || (__int128)g > 65535) return 0;
  if ((__int128)n < -32768 || (__int128)n > 32767) return 0;
  if ((__int128)f0 < 0 || (__int128)f0 > 65535) return 0;
  if ((__int128)f1 < 0 || (__int128)f1 > 32767) return 0;
  return 1;
}
static int64_t pack_i128(int64_t g, int64_t n, int64_t f0, int64_t f1) {
  __int128 tu;
  if (!pack_ok_i128(g, n, f0, f1)) return 0;
  tu = (__int128)n >= 0 ? (__int128)n : (__int128)n + (__int128)POW16;
  return (int64_t)((__int128)g + tu * (__int128)POW16 + (__int128)f0 * (__int128)POW32 + (__int128)f1 * (__int128)POW48);
}
static int64_t unpack_ok_i128(int64_t slot) { return (__int128)slot >= 0; }
static int64_t gross_i128(int64_t slot) {
  __int128 s;
  if (!unpack_ok_i128(slot)) return 0;
  s = slot;
  return (int64_t)(s - (s / (__int128)POW16) * (__int128)POW16);
}
static int64_t net_i128(int64_t slot) {
  __int128 u;
  if (!unpack_ok_i128(slot)) return 0;
  u = ((__int128)slot / (__int128)POW16) - ((__int128)slot / (__int128)POW32) * (__int128)POW16;
  return (int64_t)(u < 32768 ? u : u - (__int128)POW16);
}
static int64_t fo0_i128(int64_t slot) {
  if (!unpack_ok_i128(slot)) return 0;
  return (int64_t)(((__int128)slot / (__int128)POW32) - ((__int128)slot / (__int128)POW48) * (__int128)POW16);
}
static int64_t fo1_i128(int64_t slot) {
  if (!unpack_ok_i128(slot)) return 0;
  return (int64_t)((__int128)slot / (__int128)POW48);
}
static int64_t is_empty_i128(int64_t slot) {
  if (!unpack_ok_i128(slot)) return 0;
  return (__int128)slot == 0;
}
static int64_t should_ok_i128(int64_t delta, int64_t flipped) {
  if ((__int128)flipped != 0 && (__int128)flipped != 1) return 0;
  if ((__int128)delta < (__int128)(-9223372036854775807LL)) return 0;
  return 1;
}
static int64_t should_i128(int64_t delta, int64_t flipped) {
  if (!should_ok_i128(delta, flipped)) return 0;
  return (__int128)delta < 0 && (__int128)flipped == 1;
}
static int64_t clear_i128(int64_t slot) {
  if (!unpack_ok_i128(slot)) return 0;
  return 0;
}
static int64_t apply_i128(int64_t delta, int64_t flipped, int64_t slot) {
  if (!should_ok_i128(delta, flipped) || !unpack_ok_i128(slot)) return 0;
  if (should_i128(delta, flipped)) return 0;
  return slot;
}
static int64_t echidna_ok_i128(int64_t delta, int64_t flipped, int64_t after) {
  if (!should_ok_i128(delta, flipped) || (__int128)after < 0) return 0;
  if ((__int128)flipped == 0) return 1;
  if ((__int128)delta < 0) return (__int128)after == 0;
  return (__int128)after > 0;
}
static int64_t recon_i128(void) {
  int64_t s;
  int64_t n;
  if (pack_ok_i128(1000, -1000, 40, 20) != 1) return 0;
  s = pack_i128(1000, -1000, 40, 20);
  if (gross_i128(s) != 1000) return 0;
  if (net_i128(s) != -1000) return 0;
  if (fo0_i128(s) != 40) return 0;
  if (fo1_i128(s) != 20) return 0;
  if (is_empty_i128(s) != 0) return 0;
  if (should_i128(-1000, 1) != 1) return 0;
  n = apply_i128(-1000, 1, s);
  if (n != 0) return 0;
  if (is_empty_i128(n) != 1) return 0;
  if (clear_i128(s) != 0) return 0;
  if (apply_i128(-500, 0, s) != s) return 0;
  if (apply_i128(1000, 1, s) != s) return 0;
  if (echidna_ok_i128(-1000, 1, 0) != 1) return 0;
  if (echidna_ok_i128(1000, 1, 1000) != 1) return 0;
  return 1;
}
static int64_t swap_gate_i128(void) {
  int64_t s;
  int64_t n;
  s = pack_i128(1000, 1000, 40, 20);
  if (should_i128(1000, 1) != 0) return 0;
  if (apply_i128(1000, 1, s) != s) return 0;
  if (should_i128(-1000, 1) != 1) return 0;
  n = apply_i128(-1000, 1, s);
  if (is_empty_i128(n) != 1) return 0;
  if (apply_i128(-500, 0, s) != s) return 0;
  if (echidna_ok_i128(-1000, 1, 0) != 1) return 0;
  return 1;
}
#else
static int64_t tick_ok_i128(int64_t tick) { return tick_ok(tick); }
static int64_t pack_ok_i128(int64_t g, int64_t n, int64_t f0, int64_t f1) { return pack_ok(g, n, f0, f1); }
static int64_t pack_i128(int64_t g, int64_t n, int64_t f0, int64_t f1) { return pack_fn(g, n, f0, f1); }
static int64_t unpack_ok_i128(int64_t slot) { return unpack_ok(slot); }
static int64_t gross_i128(int64_t slot) { return gross_fn(slot); }
static int64_t net_i128(int64_t slot) { return net_fn(slot); }
static int64_t fo0_i128(int64_t slot) { return fo0_fn(slot); }
static int64_t fo1_i128(int64_t slot) { return fo1_fn(slot); }
static int64_t is_empty_i128(int64_t slot) { return is_empty(slot); }
static int64_t should_ok_i128(int64_t delta, int64_t flipped) { return should_ok(delta, flipped); }
static int64_t should_i128(int64_t delta, int64_t flipped) { return should_fn(delta, flipped); }
static int64_t clear_i128(int64_t slot) { return clear_fn(slot); }
static int64_t apply_i128(int64_t delta, int64_t flipped, int64_t slot) { return apply_fn(delta, flipped, slot); }
static int64_t echidna_ok_i128(int64_t delta, int64_t flipped, int64_t after) { return echidna_ok(delta, flipped, after); }
static int64_t recon_i128(void) { return recon(); }
static int64_t swap_gate_i128(void) { return swap_gate(); }
#endif

static int selftest(void) {
  int64_t s;
  int64_t n;
  if (should_fn(-1000, 1) != 1) return 1;
  if (should_fn(-500, 0) != 0) return 1;
  if (should_fn(1000, 1) != 0) return 1;
  if (should_fn(0, 1) != 0) return 1;
  s = pack_fn(1, 2, 3, 4);
  if (s != PACK_TINY) return 1;
  if (gross_fn(s) != 1 || net_fn(s) != 2 || fo0_fn(s) != 3 || fo1_fn(s) != 4) return 1;
  s = pack_fn(1000, -1000, 40, 20);
  if (s != PACK_DRAIN) return 1;
  n = apply_fn(-1000, 1, s);
  if (n != 0 || is_empty(n) != 1) return 1;
  if (clear_fn(s) != 0) return 1;
  if (apply_fn(-500, 0, s) != s) return 1;
  if (apply_fn(1000, 1, s) != s) return 1;
  if (pack_fn(WAD, 0, 0, 0) != 0) return 1;
  if (pack_ok(0, I64MIN, 0, 0) != 0) return 1;
  if (tick_ok(I64MIN) != 0) return 1;
  if (should_ok(I64MIN, 1) != 0) return 1;
  if (pack_fn(1000, 1000, 40, 20) != PACK_MINT) return 1;
  if (pack_i128(1000, -1000, 40, 20) != PACK_DRAIN) return 1;
  if (apply_i128(-1000, 1, s) != 0) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (swap_gate() != 1 || swap_gate_i128() != 1) return 1;
  (void)I64MAX;
  (void)unpack_ok_i128;
  (void)tick_ok_i128;
  (void)gross_ok;
  (void)fo0_ok;
  (void)fo1_ok;
  (void)gross_i128;
  (void)net_i128;
  (void)fo0_i128;
  (void)fo1_i128;
  (void)is_empty_i128;
  (void)clear_i128;
  (void)echidna_ok_i128;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) { return strtoll(s, NULL, 10); }

int main(int argc, char **argv) {
  const char *kind;
  int use_i128 = 0;
  int i;
  int64_t a[8] = {0, 0, 0, 0, 0, 0, 0, 0};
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
  if (strcmp(kind, "tick_ok") == 0)
    out = use_i128 ? tick_ok_i128(a[0]) : tick_ok(a[0]);
  else if (strcmp(kind, "pack_ok") == 0)
    out = use_i128 ? pack_ok_i128(a[0], a[1], a[2], a[3]) : pack_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "pack") == 0)
    out = use_i128 ? pack_i128(a[0], a[1], a[2], a[3]) : pack_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "gross") == 0)
    out = use_i128 ? gross_i128(a[0]) : gross_fn(a[0]);
  else if (strcmp(kind, "net") == 0)
    out = use_i128 ? net_i128(a[0]) : net_fn(a[0]);
  else if (strcmp(kind, "fo0") == 0)
    out = use_i128 ? fo0_i128(a[0]) : fo0_fn(a[0]);
  else if (strcmp(kind, "fo1") == 0)
    out = use_i128 ? fo1_i128(a[0]) : fo1_fn(a[0]);
  else if (strcmp(kind, "is_empty") == 0)
    out = use_i128 ? is_empty_i128(a[0]) : is_empty(a[0]);
  else if (strcmp(kind, "should_ok") == 0)
    out = use_i128 ? should_ok_i128(a[0], a[1]) : should_ok(a[0], a[1]);
  else if (strcmp(kind, "should") == 0)
    out = use_i128 ? should_i128(a[0], a[1]) : should_fn(a[0], a[1]);
  else if (strcmp(kind, "clear") == 0)
    out = use_i128 ? clear_i128(a[0]) : clear_fn(a[0]);
  else if (strcmp(kind, "apply") == 0)
    out = use_i128 ? apply_i128(a[0], a[1], a[2]) : apply_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "echidna_ok") == 0)
    out = use_i128 ? echidna_ok_i128(a[0], a[1], a[2]) : echidna_ok(a[0], a[1], a[2]);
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
