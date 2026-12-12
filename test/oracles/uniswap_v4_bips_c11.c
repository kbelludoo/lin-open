/* Independent C11 oracle for Uniswap v4 BipsLibrary leftover.
 * Schoolbook int64 floor(amount*bips/10000) with bips<=10000.
 * Optional __int128 path for the same product/quotient.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t BPS = 10000;

static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b == 0) return 1;
  if (a > I64MAX / b) return 0;
  return 1;
}

static int64_t ok_school(int64_t amount, int64_t bips) {
  if (amount < 0 || bips < 0 || bips > BPS) return 0;
  if (!mul_ok(amount, bips)) return 0;
  return 1;
}

static int64_t portion_school(int64_t amount, int64_t bips) {
  if (!ok_school(amount, bips)) return 0;
  return (amount * bips) / BPS;
}

#ifdef __SIZEOF_INT128__
static int64_t portion_i128(int64_t amount, int64_t bips) {
  __int128 p;
  if (!ok_school(amount, bips)) return 0;
  p = (__int128)amount * (__int128)bips;
  return (int64_t)(p / (__int128)BPS);
}
#else
static int64_t portion_i128(int64_t amount, int64_t bips) {
  return portion_school(amount, bips);
}
#endif

static int64_t rem_school(int64_t amount, int64_t bips) {
  int64_t p;
  if (!ok_school(amount, bips)) return 0;
  p = portion_school(amount, bips);
  return (amount * bips) - (p * BPS);
}

static int64_t recon_ok(int64_t amount, int64_t bips) {
  int64_t p;
  int64_t r;
  if (!ok_school(amount, bips)) return 0;
  p = portion_school(amount, bips);
  r = rem_school(amount, bips);
  if ((p * BPS) + r != amount * bips) return 0;
  if (r < 0 || r >= BPS) return 0;
  return 1;
}

static int selftest(void) {
  if (portion_school(10000, 10000) != 10000) return 1;
  if (portion_school(10000, 5000) != 5000) return 1;
  if (portion_school(10000, 30) != 30) return 1;
  if (portion_school(10000, 1) != 1) return 1;
  if (portion_school(10000, 0) != 0) return 1;
  if (portion_school(1, 1) != 0) return 1;
  if (portion_school(9999, 1) != 0) return 1;
  if (rem_school(9999, 1) != 9999) return 1;
  if (portion_school(1000000000LL, 30) != 3000000) return 1;
  if (portion_school(1, 10000) != 1) return 1;
  if (ok_school(10000, 10001) != 0) return 1;
  if (ok_school(-1, 1) != 0) return 1;
  if (ok_school(1, -1) != 0) return 1;
  if (ok_school(1000000000000000000LL, 997) != 0) return 1;
  if (ok_school(I64MAX, 2) != 0) return 1;
  if (portion_school(I64MAX, 1) != 922337203685477LL) return 1;
  if (portion_school(922337203685477LL, 10000) != 922337203685477LL) return 1;
  if (ok_school(922337203685478LL, 10000) != 0) return 1;
  if (recon_ok(10000, 30) != 1) return 1;
  if (recon_ok(9999, 1) != 1) return 1;
  if (recon_ok(1000000000LL, 30) != 1) return 1;
  if (portion_i128(10000, 30) != 30) return 1;
  if (portion_i128(1000000000LL, 30) != 3000000) return 1;
  if (portion_i128(I64MAX, 1) != 922337203685477LL) return 1;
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
  else if (strcmp(kind, "bps") == 0) out = BPS;
  else if (strcmp(kind, "mul_ok") == 0) out = mul_ok(a[0], a[1]);
  else if (strcmp(kind, "ok") == 0) out = ok_school(a[0], a[1]);
  else if (strcmp(kind, "portion") == 0)
    out = use_i128 ? portion_i128(a[0], a[1]) : portion_school(a[0], a[1]);
  else if (strcmp(kind, "rem") == 0) out = rem_school(a[0], a[1]);
  else if (strcmp(kind, "recon_ok") == 0) out = recon_ok(a[0], a[1]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
