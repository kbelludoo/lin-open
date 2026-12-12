/* Independent C11 oracle for Uniswap v4 Position.update Q16 leftover.
 * Schoolbook int64, C % remainder identity, optional __int128 muldiv.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (int64_t)((uint64_t)1 << 63);
static const int64_t Q16 = 65536;

static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (a == 0 || b == 0) return 1;
  return b <= I64MAX / a ? 1 : 0;
}

static int64_t add_ok(int64_t x, int64_t y) {
  if (x < 0) return 0;
  if (y == I64MIN) return 0;
  if (y > 0) return x <= I64MAX - y ? 1 : 0;
  if (y < 0) return x >= -y ? 1 : 0;
  return 1;
}

static int64_t new_liq(int64_t x, int64_t y) {
  if (!add_ok(x, y)) return 0;
  return x + y;
}

static int64_t fees_ok(int64_t L, int64_t fg, int64_t last) {
  if (L < 0 || fg < 0 || last < 0 || fg < last) return 0;
  return mul_ok(L, fg - last);
}

static int64_t fees_school(int64_t L, int64_t fg, int64_t last) {
  int64_t d;
  if (!fees_ok(L, fg, last)) return 0;
  d = fg - last;
  return (L * d) / Q16;
}

static int64_t fees_rem_school(int64_t L, int64_t fg, int64_t last) {
  int64_t d, num, q;
  if (!fees_ok(L, fg, last)) return 0;
  d = fg - last;
  num = L * d;
  q = num / Q16;
  return num - q * Q16;
}

static int64_t fees_rem_cmod(int64_t L, int64_t fg, int64_t last) {
  int64_t d, num;
  if (!fees_ok(L, fg, last)) return 0;
  d = fg - last;
  num = L * d;
  return num % Q16;
}

#ifdef __SIZEOF_INT128__
static int64_t fees_i128(int64_t L, int64_t fg, int64_t last) {
  __int128 d, num;
  if (!fees_ok(L, fg, last)) return 0;
  d = (__int128)fg - last;
  num = (__int128)L * d;
  return (int64_t)(num / Q16);
}
#else
static int64_t fees_i128(int64_t L, int64_t fg, int64_t last) { return fees_school(L, fg, last); }
#endif

static int64_t update_ok(int64_t L, int64_t y, int64_t fg0, int64_t last0, int64_t fg1, int64_t last1) {
  if (L < 0) return 0;
  if (y == 0) {
    if (L == 0) return 0;
  } else {
    if (!add_ok(L, y)) return 0;
  }
  if (!fees_ok(L, fg0, last0)) return 0;
  if (!fees_ok(L, fg1, last1)) return 0;
  return 1;
}

static int64_t fees0(int64_t L, int64_t y, int64_t fg0, int64_t last0, int64_t fg1, int64_t last1) {
  if (!update_ok(L, y, fg0, last0, fg1, last1)) return 0;
  return fees_school(L, fg0, last0);
}

static int64_t fees1(int64_t L, int64_t y, int64_t fg0, int64_t last0, int64_t fg1, int64_t last1) {
  if (!update_ok(L, y, fg0, last0, fg1, last1)) return 0;
  return fees_school(L, fg1, last1);
}

static int64_t liq_after(int64_t L, int64_t y, int64_t fg0, int64_t last0, int64_t fg1, int64_t last1) {
  if (!update_ok(L, y, fg0, last0, fg1, last1)) return 0;
  return new_liq(L, y);
}

#ifdef __SIZEOF_INT128__
static int64_t fees0_i128(int64_t L, int64_t y, int64_t fg0, int64_t last0, int64_t fg1, int64_t last1) {
  if (!update_ok(L, y, fg0, last0, fg1, last1)) return 0;
  return fees_i128(L, fg0, last0);
}
static int64_t fees1_i128(int64_t L, int64_t y, int64_t fg0, int64_t last0, int64_t fg1, int64_t last1) {
  if (!update_ok(L, y, fg0, last0, fg1, last1)) return 0;
  return fees_i128(L, fg1, last1);
}
#else
static int64_t fees0_i128(int64_t L, int64_t y, int64_t fg0, int64_t last0, int64_t fg1, int64_t last1) {
  return fees0(L, y, fg0, last0, fg1, last1);
}
static int64_t fees1_i128(int64_t L, int64_t y, int64_t fg0, int64_t last0, int64_t fg1, int64_t last1) {
  return fees1(L, y, fg0, last0, fg1, last1);
}
#endif

static int selftest(void) {
  if (fees_school(1000, 65536, 0) != 1000) return 1;
  if (fees_school(1000, 32768, 0) != 500) return 1;
  if (fees_school(1000, 1, 0) != 0) return 1;
  if (fees_rem_school(1000, 1, 0) != 1000) return 1;
  if (fees_rem_cmod(1000, 1, 0) != 1000) return 1;
  if (fees_school(1000, 70000, 8000) != 946) return 1;
  if (fees_rem_school(1000, 70000, 8000) != 2944) return 1;
  if (fees_rem_cmod(1000, 70000, 8000) != 2944) return 1;
  if (fees_i128(1000, 65536, 0) != 1000) return 1;
  if (update_ok(0, 0, 65536, 0, 65536, 0) != 0) return 1;
  if (fees0(1000, 500, 65536, 0, 0, 0) != 1000) return 1;
  if (liq_after(1000, 500, 65536, 0, 0, 0) != 1500) return 1;
  if (add_ok(1000, I64MIN) != 0) return 1;
  if (mul_ok(4294967296LL, 4294967296LL) != 0) return 1;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) {
  return strtoll(s, NULL, 10);
}

int main(int argc, char **argv) {
  const char *kind;
  int use_cmod = 0;
  int use_i128 = 0;
  int i;
  int64_t a[8];
  int n = 0;
  int64_t out;

  if (argc < 2) {
    fprintf(stderr, "usage: %s selftest | KIND ARGS... [--cmod|--i128]\n", argv[0]);
    return 2;
  }
  if (strcmp(argv[1], "selftest") == 0) return selftest();
  kind = argv[1];
  for (i = 2; i < argc; i++) {
    if (strcmp(argv[i], "--cmod") == 0) {
      use_cmod = 1;
      continue;
    }
    if (strcmp(argv[i], "--i128") == 0) {
      use_i128 = 1;
      continue;
    }
    if (n < 8) a[n++] = parse_i64(argv[i]);
  }
  out = 0;
  if (strcmp(kind, "i64_max") == 0) out = I64MAX;
  else if (strcmp(kind, "i64_min") == 0) out = I64MIN;
  else if (strcmp(kind, "q") == 0) out = Q16;
  else if (strcmp(kind, "mul_ok") == 0) out = mul_ok(a[0], a[1]);
  else if (strcmp(kind, "add_ok") == 0) out = add_ok(a[0], a[1]);
  else if (strcmp(kind, "new_liq") == 0) out = new_liq(a[0], a[1]);
  else if (strcmp(kind, "fees_ok") == 0) out = fees_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "fees") == 0) out = use_i128 ? fees_i128(a[0], a[1], a[2]) : fees_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "fees_rem") == 0) out = use_cmod ? fees_rem_cmod(a[0], a[1], a[2]) : fees_rem_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "update_ok") == 0) out = update_ok(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "fees0") == 0) out = use_i128 ? fees0_i128(a[0], a[1], a[2], a[3], a[4], a[5]) : fees0(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "fees1") == 0) out = use_i128 ? fees1_i128(a[0], a[1], a[2], a[3], a[4], a[5]) : fees1(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "liq_after") == 0) out = liq_after(a[0], a[1], a[2], a[3], a[4], a[5]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
