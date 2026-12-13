/* Independent C11 oracle for Uniswap v4 SafeCast leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t U16MAX = 65535;
static const int64_t I16MAX = 32767;
static const int64_t I16MIN = -32768;
static const int64_t I16BOUND = 32768;
static const int64_t WAD = 1000000000000000000LL;

static int64_t to_u16_ok(int64_t x) { return x >= 0 && x <= U16MAX; }
static int64_t to_u16(int64_t x) { return to_u16_ok(x) ? x : 0; }
static int64_t to_u16_from_i_ok(int64_t x) { return x >= 0 && to_u16_ok(x); }
static int64_t to_u16_from_i(int64_t x) { return to_u16_from_i_ok(x) ? x : 0; }
static int64_t to_i16_ok(int64_t x) { return x >= I16MIN && x <= I16MAX; }
static int64_t to_i16(int64_t x) { return to_i16_ok(x) ? x : 0; }
static int64_t to_i64_from_u_ok(int64_t x) { return x >= 0; }
static int64_t to_i64_from_u(int64_t x) { return to_i64_from_u_ok(x) ? x : 0; }
static int64_t to_i16_from_u_ok(int64_t x) { return x >= 0 && x < I16BOUND; }
static int64_t to_i16_from_u(int64_t x) { return to_i16_from_u_ok(x) ? x : 0; }

#ifdef __SIZEOF_INT128__
static int64_t to_u16_i128(int64_t x) {
  __int128 y = (__int128)x;
  if (y < 0 || y > (__int128)U16MAX) return 0;
  return (int64_t)y;
}
static int64_t to_i16_i128(int64_t x) {
  __int128 y = (__int128)x;
  if (y < (__int128)I16MIN || y > (__int128)I16MAX) return 0;
  return (int64_t)y;
}
static int64_t to_i16_from_u_i128(int64_t x) {
  __int128 y = (__int128)x;
  if (y < 0 || y >= (__int128)I16BOUND) return 0;
  return (int64_t)y;
}
static int64_t to_i64_from_u_i128(int64_t x) {
  __int128 y = (__int128)x;
  if (y < 0) return 0;
  if (y > (__int128)INT64_MAX) return 0;
  return (int64_t)y;
}
#else
static int64_t to_u16_i128(int64_t x) { return to_u16(x); }
static int64_t to_i16_i128(int64_t x) { return to_i16(x); }
static int64_t to_i16_from_u_i128(int64_t x) { return to_i16_from_u(x); }
static int64_t to_i64_from_u_i128(int64_t x) { return to_i64_from_u(x); }
#endif

static int64_t recon_u16(int64_t x) {
  return to_u16_ok(x) && to_u16(x) == x;
}
static int64_t recon_i16(int64_t x) {
  return to_i16_ok(x) && to_i16(x) == x;
}
static int64_t recon_signed_unsigned(int64_t x) {
  if (x < 0 || !to_i16_ok(x)) return 0;
  return to_u16_from_i(to_i16(x)) == x && to_i16(to_u16_from_i(x)) == x;
}
static int64_t recon_u_to_i(int64_t x) {
  if (!to_i16_from_u_ok(x)) return 0;
  return to_i16_from_u(x) == x && to_i64_from_u(x) == x && to_i16(x) == x;
}

static int selftest(void) {
  if (U16MAX != 65535 || I16MAX != 32767 || I16MIN != -32768 || I16BOUND != 32768)
    return 1;
  if (to_u16(10000) != 10000 || to_u16_i128(10000) != 10000) return 1;
  if (to_u16(65535) != 65535 || to_u16_i128(65535) != 65535) return 1;
  if (to_u16(0) != 0 || to_u16(256) != 256) return 1;
  if (to_u16_ok(65536) != 0 || to_u16(65536) != 0) return 1;
  if (to_u16_ok(WAD) != 0 || to_u16_i128(WAD) != 0) return 1;
  if (to_u16_from_i(1000) != 1000 || to_u16_from_i(0) != 0) return 1;
  if (to_u16_from_i_ok(-1) != 0 || to_u16_from_i(-1) != 0) return 1;
  if (to_u16_from_i_ok(-500) != 0) return 1;
  if (to_u16_from_i(65535) != 65535 || to_u16_from_i_ok(65536) != 0) return 1;
  if (to_i16(1000) != 1000 || to_i16_i128(1000) != 1000) return 1;
  if (to_i16(-1000) != -1000 || to_i16_i128(-1000) != -1000) return 1;
  if (to_i16(997) != 997 || to_i16(32767) != 32767) return 1;
  if (to_i16(I16MIN) != I16MIN || to_i16_i128(I16MIN) != I16MIN) return 1;
  if (to_i16_ok(32768) != 0 || to_i16(32768) != 0 || to_i16_i128(32768) != 0)
    return 1;
  if (to_i16_ok(-32769) != 0 || to_i16_ok(WAD) != 0) return 1;
  if (to_i64_from_u(0) != 0 || to_i64_from_u(1000) != 1000) return 1;
  if (to_i64_from_u(WAD) != WAD || to_i64_from_u_i128(WAD) != WAD) return 1;
  if (to_i64_from_u_ok(-1) != 0) return 1;
  if (to_i16_from_u(0) != 0 || to_i16_from_u(1000) != 1000) return 1;
  if (to_i16_from_u(32767) != 32767 || to_i16_from_u_i128(32767) != 32767)
    return 1;
  if (to_i16_from_u_ok(32768) != 0 || to_i16_from_u(32768) != 0) return 1;
  if (to_i16_from_u_i128(32768) != 0 || to_i16_from_u_ok(WAD) != 0) return 1;
  if (recon_u16(10000) != 1 || recon_u16(65536) != 0) return 1;
  if (recon_i16(-1000) != 1 || recon_i16(I16MIN) != 1 || recon_i16(32768) != 0)
    return 1;
  if (recon_signed_unsigned(1000) != 1 || recon_signed_unsigned(-1) != 0)
    return 1;
  if (recon_u_to_i(32767) != 1 || recon_u_to_i(32768) != 0) return 1;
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
  if (strcmp(kind, "u16_max") == 0)
    out = U16MAX;
  else if (strcmp(kind, "i16_max") == 0)
    out = I16MAX;
  else if (strcmp(kind, "i16_min") == 0)
    out = I16MIN;
  else if (strcmp(kind, "i16_bound") == 0)
    out = I16BOUND;
  else if (strcmp(kind, "to_u16_ok") == 0)
    out = to_u16_ok(a[0]);
  else if (strcmp(kind, "to_u16") == 0)
    out = use_i128 ? to_u16_i128(a[0]) : to_u16(a[0]);
  else if (strcmp(kind, "to_u16_from_i_ok") == 0)
    out = to_u16_from_i_ok(a[0]);
  else if (strcmp(kind, "to_u16_from_i") == 0)
    out = use_i128 ? to_u16_i128(a[0]) : to_u16_from_i(a[0]);
  else if (strcmp(kind, "to_i16_ok") == 0)
    out = to_i16_ok(a[0]);
  else if (strcmp(kind, "to_i16") == 0)
    out = use_i128 ? to_i16_i128(a[0]) : to_i16(a[0]);
  else if (strcmp(kind, "to_i64_from_u_ok") == 0)
    out = to_i64_from_u_ok(a[0]);
  else if (strcmp(kind, "to_i64_from_u") == 0)
    out = use_i128 ? to_i64_from_u_i128(a[0]) : to_i64_from_u(a[0]);
  else if (strcmp(kind, "to_i16_from_u_ok") == 0)
    out = to_i16_from_u_ok(a[0]);
  else if (strcmp(kind, "to_i16_from_u") == 0)
    out = use_i128 ? to_i16_from_u_i128(a[0]) : to_i16_from_u(a[0]);
  else if (strcmp(kind, "recon_u16") == 0)
    out = recon_u16(a[0]);
  else if (strcmp(kind, "recon_i16") == 0)
    out = recon_i16(a[0]);
  else if (strcmp(kind, "recon_signed_unsigned") == 0)
    out = recon_signed_unsigned(a[0]);
  else if (strcmp(kind, "recon_u_to_i") == 0)
    out = recon_u_to_i(a[0]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
