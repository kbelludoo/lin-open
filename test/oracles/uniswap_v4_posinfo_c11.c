/* Independent C11 oracle for Uniswap v4 PositionInfo leftover.
 * Schoolbook int64 pack/unpack of 23+16+16+8 bits.
 * Optional __int128 path for the same shift/or formulas.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t MASK8 = 255;
static const int64_t MASK16 = 65535;
static const int64_t MASK_POOL = 8388607;
static const int64_t TICK_MIN = -32768;
static const int64_t TICK_MAX = 32767;

static int64_t info_ok(int64_t info) {
  return info < 0 ? 0 : 1;
}

static int64_t tick_ok(int64_t t) {
  if (t < TICK_MIN || t > TICK_MAX) return 0;
  return 1;
}

static int64_t pool_ok(int64_t pid) {
  if (pid < 0 || pid > MASK_POOL) return 0;
  return 1;
}

static int64_t init_ok(int64_t pid, int64_t lo, int64_t hi) {
  if (!pool_ok(pid) || !tick_ok(lo) || !tick_ok(hi)) return 0;
  return 1;
}

static int64_t pack16(int64_t t) {
  if (!tick_ok(t)) return 0;
  if (t < 0) return 65536 + t;
  return t;
}

static int64_t sx16(int64_t w) {
  int64_t b = w & MASK16;
  if (b >= 32768) return b - 65536;
  return b;
}

static int64_t initialize_school(int64_t pid, int64_t lo, int64_t hi) {
  int64_t z;
  if (!init_ok(pid, lo, hi)) return 0;
  z = pid << 40;
  z = z | (pack16(hi) << 24);
  z = z | (pack16(lo) << 8);
  return z;
}

#ifdef __SIZEOF_INT128__
static int64_t initialize_i128(int64_t pid, int64_t lo, int64_t hi) {
  __int128 z;
  if (!init_ok(pid, lo, hi)) return 0;
  z = (__int128)pid << 40;
  z = z | ((__int128)pack16(hi) << 24);
  z = z | ((__int128)pack16(lo) << 8);
  if (z < 0 || z > (__int128)I64MAX) return 0;
  return (int64_t)z;
}
#else
static int64_t initialize_i128(int64_t pid, int64_t lo, int64_t hi) {
  return initialize_school(pid, lo, hi);
}
#endif

static int64_t pool_id(int64_t info) {
  if (!info_ok(info)) return 0;
  return (info >> 40) & MASK_POOL;
}

static int64_t tick_lower(int64_t info) {
  if (!info_ok(info)) return 0;
  return sx16(info >> 8);
}

static int64_t tick_upper(int64_t info) {
  if (!info_ok(info)) return 0;
  return sx16(info >> 24);
}

static int64_t has_subscriber(int64_t info) {
  if (!info_ok(info)) return 0;
  return ((info & MASK8) == 0) ? 0 : 1;
}

static int64_t set_subscribe(int64_t info) {
  if (!info_ok(info)) return 0;
  return info | 1;
}

static int64_t set_unsubscribe(int64_t info) {
  if (!info_ok(info)) return 0;
  return (info / 256) * 256;
}

static int64_t roundtrip_ok(int64_t pid, int64_t lo, int64_t hi) {
  int64_t z;
  if (!init_ok(pid, lo, hi)) return 0;
  z = initialize_school(pid, lo, hi);
  if (pool_id(z) != pid) return 0;
  if (tick_lower(z) != lo) return 0;
  if (tick_upper(z) != hi) return 0;
  if (has_subscriber(z) != 0) return 0;
  return 1;
}

static int selftest(void) {
  int64_t z;
  if (initialize_school(291, -10, 20) != 319958236001792LL) return 1;
  z = initialize_school(291, -10, 20);
  if (pool_id(z) != 291) return 1;
  if (tick_lower(z) != -10) return 1;
  if (tick_upper(z) != 20) return 1;
  if (has_subscriber(z) != 0) return 1;
  if (roundtrip_ok(291, -10, 20) != 1) return 1;
  if (set_subscribe(z) != 319958236001793LL) return 1;
  if (has_subscriber(set_subscribe(z)) != 1) return 1;
  if (set_unsubscribe(set_subscribe(z)) != z) return 1;
  if (initialize_school(0, 0, 0) != 0) return 1;
  if (initialize_school(0, -1, 1) != 33554176LL) return 1;
  if (initialize_school(1, -32768, 32767) != 1649259053056LL) return 1;
  if (init_ok(1, -32769, 0) != 0) return 1;
  if (init_ok(1, 0, 32768) != 0) return 1;
  if (init_ok(8388608, 0, 1) != 0) return 1;
  if (initialize_i128(291, -10, 20) != 319958236001792LL) return 1;
  if (initialize_i128(0, -1, 1) != 33554176LL) return 1;
  if (set_subscribe(0) != 1) return 1;
  if (set_unsubscribe(1) != 0) return 1;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) {
  return strtoll(s, NULL, 10);
}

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
  if (strcmp(kind, "i64_max") == 0) out = I64MAX;
  else if (strcmp(kind, "mask8") == 0) out = MASK8;
  else if (strcmp(kind, "mask16") == 0) out = MASK16;
  else if (strcmp(kind, "mask_pool") == 0) out = MASK_POOL;
  else if (strcmp(kind, "tick_min") == 0) out = TICK_MIN;
  else if (strcmp(kind, "tick_max") == 0) out = TICK_MAX;
  else if (strcmp(kind, "info_ok") == 0) out = info_ok(a[0]);
  else if (strcmp(kind, "tick_ok") == 0) out = tick_ok(a[0]);
  else if (strcmp(kind, "pool_ok") == 0) out = pool_ok(a[0]);
  else if (strcmp(kind, "init_ok") == 0) out = init_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "pack16") == 0) out = pack16(a[0]);
  else if (strcmp(kind, "sx16") == 0) out = sx16(a[0]);
  else if (strcmp(kind, "initialize") == 0)
    out = use_i128 ? initialize_i128(a[0], a[1], a[2])
                   : initialize_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "pool_id") == 0) out = pool_id(a[0]);
  else if (strcmp(kind, "tick_lower") == 0) out = tick_lower(a[0]);
  else if (strcmp(kind, "tick_upper") == 0) out = tick_upper(a[0]);
  else if (strcmp(kind, "has_subscriber") == 0) out = has_subscriber(a[0]);
  else if (strcmp(kind, "set_subscribe") == 0) out = set_subscribe(a[0]);
  else if (strcmp(kind, "set_unsubscribe") == 0) out = set_unsubscribe(a[0]);
  else if (strcmp(kind, "roundtrip_ok") == 0) out = roundtrip_ok(a[0], a[1], a[2]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
