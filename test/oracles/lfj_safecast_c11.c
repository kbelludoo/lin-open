/* Independent C11 oracle for LFJ SafeCast leftover.
 * Schoolbook int64 plus optional __int128 path for the range check.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t HOST248 = 248;
static const int64_t HOST256 = 256;
static const int64_t HOST64 = 64;
static const int64_t WAD = 1000000000000000000LL;

static int64_t bits_ok(int64_t bits) {
  return bits == 8 || bits == 16 || bits == 24 || bits == 32 || bits == 40 ||
         bits == 48 || bits == 56;
}

static int64_t pow2(int64_t bits) {
  if (bits == 8) return 256;
  if (bits == 16) return 65536;
  if (bits == 24) return 16777216;
  if (bits == 32) return 4294967296LL;
  if (bits == 40) return 1099511627776LL;
  if (bits == 48) return 281474976710656LL;
  if (bits == 56) return 72057594037927936LL;
  return 0;
}

static int64_t max_bits(int64_t bits) {
  int64_t p;
  if (!bits_ok(bits)) return 0;
  p = pow2(bits);
  if (p <= 0) return 0;
  return p - 1;
}

static int64_t ok(int64_t x, int64_t bits) {
  int64_t m;
  if (!bits_ok(bits)) return 0;
  if (x < 0) return 0;
  m = max_bits(bits);
  if (x > m) return 0;
  return 1;
}

static int64_t safe(int64_t x, int64_t bits) {
  if (!ok(x, bits)) return 0;
  return x;
}

#ifdef __SIZEOF_INT128__
static int64_t safe_i128(int64_t x, int64_t bits) {
  int64_t m;
  if (!bits_ok(bits) || x < 0) return 0;
  m = max_bits(bits);
  if ((__int128)x > (__int128)m) return 0;
  return x;
}
#else
static int64_t safe_i128(int64_t x, int64_t bits) {
  return safe(x, bits);
}
#endif

static int64_t recon_ok(int64_t x, int64_t bits) {
  if (!ok(x, bits)) return 0;
  if (safe(x, bits) != x) return 0;
  if (x > max_bits(bits)) return 0;
  return 1;
}

static int selftest(void) {
  if (pow2(8) != 256 || max_bits(8) != 255) return 1;
  if (pow2(16) != 65536 || max_bits(16) != 65535) return 1;
  if (pow2(24) != 16777216LL || max_bits(24) != 16777215LL) return 1;
  if (pow2(32) != 4294967296LL || max_bits(32) != 4294967295LL) return 1;
  if (pow2(40) != 1099511627776LL || max_bits(40) != 1099511627775LL) return 1;
  if (pow2(48) != 281474976710656LL || max_bits(48) != 281474976710655LL) return 1;
  if (pow2(56) != 72057594037927936LL || max_bits(56) != 72057594037927935LL)
    return 1;
  if (safe(0, 8) != 0 || safe(255, 8) != 255 || safe(256, 8) != 0) return 1;
  if (safe_i128(255, 8) != 255 || safe_i128(256, 8) != 0) return 1;
  if (safe(65535, 16) != 65535 || safe(65536, 16) != 0) return 1;
  if (safe(10000, 16) != 10000) return 1;
  if (safe(8, 24) != 8 || safe(16777215LL, 24) != 16777215LL) return 1;
  if (safe(16777216LL, 24) != 0) return 1;
  if (safe_i128(16777215LL, 24) != 16777215LL) return 1;
  if (safe(4294967295LL, 32) != 4294967295LL || safe(4294967296LL, 32) != 0)
    return 1;
  if (safe(1099511627775LL, 40) != 1099511627775LL) return 1;
  if (safe(1099511627776LL, 40) != 0) return 1;
  if (safe(1000000000000LL, 40) != 1000000000000LL) return 1;
  if (safe(281474976710655LL, 48) != 281474976710655LL) return 1;
  if (safe(281474976710656LL, 48) != 0) return 1;
  if (safe(72057594037927935LL, 56) != 72057594037927935LL) return 1;
  if (safe(72057594037927936LL, 56) != 0) return 1;
  if (safe(WAD, 56) != 0) return 1;
  if (ok(-1, 8) != 0 || safe(-1, 8) != 0) return 1;
  if (ok(0, 64) != 0 || ok(0, 248) != 0 || ok(0, 256) != 0) return 1;
  if (pow2(64) != 0 || pow2(248) != 0 || bits_ok(64) != 0) return 1;
  if (recon_ok(255, 8) != 1 || recon_ok(256, 8) != 0) return 1;
  if (recon_ok(16777215LL, 24) != 1 || recon_ok(10000, 16) != 1) return 1;
  if (recon_ok(8, 24) != 1 || recon_ok(1000000000000LL, 40) != 1) return 1;
  if (recon_ok(72057594037927935LL, 56) != 1) return 1;
  if (max_bits(64) != 0) return 1;
  if (HOST248 != 248 || HOST256 != 256 || HOST64 != 64 || I64MAX <= 0) return 1;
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
  if (strcmp(kind, "i64_max") == 0)
    out = I64MAX;
  else if (strcmp(kind, "host_uint248") == 0)
    out = HOST248;
  else if (strcmp(kind, "host_uint256") == 0)
    out = HOST256;
  else if (strcmp(kind, "host_uint64") == 0)
    out = HOST64;
  else if (strcmp(kind, "bits_ok") == 0)
    out = bits_ok(a[0]);
  else if (strcmp(kind, "pow2") == 0)
    out = pow2(a[0]);
  else if (strcmp(kind, "max") == 0)
    out = max_bits(a[0]);
  else if (strcmp(kind, "ok") == 0)
    out = ok(a[0], a[1]);
  else if (strcmp(kind, "safe") == 0)
    out = use_i128 ? safe_i128(a[0], a[1]) : safe(a[0], a[1]);
  else if (strcmp(kind, "safe8") == 0)
    out = use_i128 ? safe_i128(a[0], 8) : safe(a[0], 8);
  else if (strcmp(kind, "safe16") == 0)
    out = use_i128 ? safe_i128(a[0], 16) : safe(a[0], 16);
  else if (strcmp(kind, "safe24") == 0)
    out = use_i128 ? safe_i128(a[0], 24) : safe(a[0], 24);
  else if (strcmp(kind, "safe32") == 0)
    out = use_i128 ? safe_i128(a[0], 32) : safe(a[0], 32);
  else if (strcmp(kind, "safe40") == 0)
    out = use_i128 ? safe_i128(a[0], 40) : safe(a[0], 40);
  else if (strcmp(kind, "safe48") == 0)
    out = use_i128 ? safe_i128(a[0], 48) : safe(a[0], 48);
  else if (strcmp(kind, "safe56") == 0)
    out = use_i128 ? safe_i128(a[0], 56) : safe(a[0], 56);
  else if (strcmp(kind, "recon_ok") == 0)
    out = recon_ok(a[0], a[1]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
