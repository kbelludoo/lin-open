/* Independent C11 oracle for Uniswap v4 SlippageCheck leftover.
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

static int64_t uint_ok(int64_t x) { return x >= 0; }
static int64_t to_u_ok(int64_t x) { return x >= 0; }
static int64_t neg_ok(int64_t x) {
  if (x >= 0) return 0;
  if (x == I64MIN) return 0;
  return 1;
}

static int64_t min_out(int64_t a0, int64_t a1, int64_t min0, int64_t min1) {
  if (!uint_ok(min0) || !uint_ok(min1)) return 0;
  if (!to_u_ok(a0) || !to_u_ok(a1)) return 0;
  if (a0 < min0 || a1 < min1) return 0;
  return 1;
}

static int64_t max_in(int64_t a0, int64_t a1, int64_t max0, int64_t max1) {
  int64_t paid;
  if (!uint_ok(max0) || !uint_ok(max1)) return 0;
  if (a0 < 0) {
    if (!neg_ok(a0)) return 0;
    paid = -a0;
    if (max0 < paid) return 0;
  }
  if (a1 < 0) {
    if (!neg_ok(a1)) return 0;
    paid = -a1;
    if (max1 < paid) return 0;
  }
  return 1;
}

static int64_t recon(void) {
  if (max_in(-1000, -400, 1000, 400) != 1) return 0;
  if (min_out(1000, 400, 1000, 400) != 1) return 0;
  if (max_in(100, -400, 0, 400) != 1) return 0;
  if (min_out(1000, 500, 1000, 500) != 1) return 0;
  if (min_out(1000, 500, 1001, 500) != 0) return 0;
  if (max_in(-1000, -400, 999, 400) != 0) return 0;
  return 1;
}

static int64_t mint_burn(void) {
  if (max_in(-1000, -400, 1000, 400) != 1) return 0;
  if (min_out(1000, 400, 1000, 400) != 1) return 0;
  if (max_in(0, 0, 0, 0) != 1) return 0;
  if (min_out(0, 0, 0, 0) != 1) return 0;
  if (min_out(-1, 500, 0, 0) != 0) return 0;
  if (max_in(100, -400, 0, 399) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t uint_ok_i128(int64_t x) {
  if (x < 0) return 0;
  {
    __int128 u = (__int128)x;
    if (u > (__int128)I64MAX) return 0;
  }
  return 1;
}
static int64_t to_u_ok_i128(int64_t x) { return uint_ok_i128(x); }
static int64_t neg_ok_i128(int64_t x) {
  if (x >= 0) return 0;
  {
    __int128 u = (__int128)x;
    if (u + (__int128)I64MAX < 0) return 0;
  }
  return 1;
}
static int64_t min_out_i128(int64_t a0, int64_t a1, int64_t min0, int64_t min1) {
  if (!uint_ok_i128(min0) || !uint_ok_i128(min1)) return 0;
  if (!to_u_ok_i128(a0) || !to_u_ok_i128(a1)) return 0;
  {
    __int128 A0 = (__int128)a0;
    __int128 A1 = (__int128)a1;
    __int128 M0 = (__int128)min0;
    __int128 M1 = (__int128)min1;
    if (A0 < M0 || A1 < M1) return 0;
  }
  return 1;
}
static int64_t max_in_i128(int64_t a0, int64_t a1, int64_t max0, int64_t max1) {
  if (!uint_ok_i128(max0) || !uint_ok_i128(max1)) return 0;
  if (a0 < 0) {
    if (!neg_ok_i128(a0)) return 0;
    {
      __int128 paid = -(__int128)a0;
      if ((__int128)max0 < paid) return 0;
    }
  }
  if (a1 < 0) {
    if (!neg_ok_i128(a1)) return 0;
    {
      __int128 paid = -(__int128)a1;
      if ((__int128)max1 < paid) return 0;
    }
  }
  return 1;
}
static int64_t recon_i128(void) {
  if (max_in_i128(-1000, -400, 1000, 400) != 1) return 0;
  if (min_out_i128(1000, 400, 1000, 400) != 1) return 0;
  if (max_in_i128(100, -400, 0, 400) != 1) return 0;
  if (min_out_i128(1000, 500, 1000, 500) != 1) return 0;
  if (min_out_i128(1000, 500, 1001, 500) != 0) return 0;
  if (max_in_i128(-1000, -400, 999, 400) != 0) return 0;
  return 1;
}
static int64_t mint_burn_i128(void) {
  if (max_in_i128(-1000, -400, 1000, 400) != 1) return 0;
  if (min_out_i128(1000, 400, 1000, 400) != 1) return 0;
  if (max_in_i128(0, 0, 0, 0) != 1) return 0;
  if (min_out_i128(0, 0, 0, 0) != 1) return 0;
  if (min_out_i128(-1, 500, 0, 0) != 0) return 0;
  if (max_in_i128(100, -400, 0, 399) != 0) return 0;
  return 1;
}
#else
static int64_t uint_ok_i128(int64_t x) { return uint_ok(x); }
static int64_t to_u_ok_i128(int64_t x) { return to_u_ok(x); }
static int64_t neg_ok_i128(int64_t x) { return neg_ok(x); }
static int64_t min_out_i128(int64_t a0, int64_t a1, int64_t min0, int64_t min1) {
  return min_out(a0, a1, min0, min1);
}
static int64_t max_in_i128(int64_t a0, int64_t a1, int64_t max0, int64_t max1) {
  return max_in(a0, a1, max0, max1);
}
static int64_t recon_i128(void) { return recon(); }
static int64_t mint_burn_i128(void) { return mint_burn(); }
#endif

static int selftest(void) {
  if (min_out(1000, 500, 1000, 500) != 1) return 1;
  if (min_out_i128(1000, 500, 1000, 500) != 1) return 1;
  if (min_out(1000, 500, 999, 500) != 1) return 1;
  if (min_out(1000, 500, 1001, 500) != 0) return 1;
  if (min_out(1000, 500, 1000, 501) != 0) return 1;
  if (min_out(-1, 500, 0, 0) != 0) return 1;
  if (min_out_i128(-1, 500, 0, 0) != 0) return 1;
  if (min_out(0, 0, 0, 0) != 1) return 1;
  if (max_in(-1000, -400, 1000, 400) != 1) return 1;
  if (max_in_i128(-1000, -400, 1000, 400) != 1) return 1;
  if (max_in(-1000, -400, 999, 400) != 0) return 1;
  if (max_in(-1000, -400, 1000, 399) != 0) return 1;
  if (max_in(100, -400, 0, 400) != 1) return 1;
  if (max_in_i128(100, -400, 0, 400) != 1) return 1;
  if (max_in(0, 0, 0, 0) != 1) return 1;
  if (min_out(WAD, WAD, WAD, WAD) != 1) return 1;
  if (max_in(-WAD, -WAD, WAD, WAD) != 1) return 1;
  if (uint_ok(-1) != 0 || uint_ok(0) != 1) return 1;
  if (to_u_ok(-1) != 0 || to_u_ok(1000) != 1) return 1;
  if (min_out(1000, 500, -1, 0) != 0) return 1;
  if (max_in(-1000, 0, -1, 0) != 0) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (mint_burn() != 1 || mint_burn_i128() != 1) return 1;
  if (neg_ok(0) != 0 || neg_ok(-1) != 1) return 1;
  if (neg_ok(I64MIN) != 0 || neg_ok_i128(I64MIN) != 0) return 1;
  if (max_in(I64MIN, 0, I64MAX, 0) != 0) return 1;
  if (max_in_i128(I64MIN, 0, I64MAX, 0) != 0) return 1;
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
  if (strcmp(kind, "uint_ok") == 0)
    out = use_i128 ? uint_ok_i128(a[0]) : uint_ok(a[0]);
  else if (strcmp(kind, "to_u_ok") == 0)
    out = use_i128 ? to_u_ok_i128(a[0]) : to_u_ok(a[0]);
  else if (strcmp(kind, "neg_ok") == 0)
    out = use_i128 ? neg_ok_i128(a[0]) : neg_ok(a[0]);
  else if (strcmp(kind, "min_out") == 0)
    out = use_i128 ? min_out_i128(a[0], a[1], a[2], a[3]) : min_out(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "max_in") == 0)
    out = use_i128 ? max_in_i128(a[0], a[1], a[2], a[3]) : max_in(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "mint_burn") == 0)
    out = use_i128 ? mint_burn_i128() : mint_burn();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
