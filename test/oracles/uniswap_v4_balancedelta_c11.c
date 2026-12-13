/* Independent C11 oracle for Uniswap v4 BalanceDelta leftover.
 * Schoolbook int64 plus optional __int128 path for the signed-add overflow fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I16MAX = 32767;
static const int64_t I16MIN = -32768;
static const int64_t MASK16 = 65535;
static const int64_t WAD = 1000000000000000000LL;

static int64_t i16_ok(int64_t x) {
  return x >= I16MIN && x <= I16MAX;
}

#ifdef __SIZEOF_INT128__
static int64_t add_comp_ok_i128(int64_t a, int64_t b) {
  __int128 n;
  if (!i16_ok(a) || !i16_ok(b)) return 0;
  n = (__int128)a + (__int128)b;
  return n >= (__int128)I16MIN && n <= (__int128)I16MAX;
}
#else
static int64_t add_comp_ok_i128(int64_t a, int64_t b);
#endif

static int64_t add_comp_ok(int64_t a, int64_t b) {
  if (!i16_ok(a) || !i16_ok(b)) return 0;
  if (b > 0) {
    if (a > I16MAX - b) return 0;
    return 1;
  }
  if (b < 0) {
    if (b == I16MIN) return a >= 0;
    if (a < I16MIN - b) return 0;
    return 1;
  }
  return 1;
}

#ifndef __SIZEOF_INT128__
static int64_t add_comp_ok_i128(int64_t a, int64_t b) { return add_comp_ok(a, b); }
#endif

static int64_t pack_ok(int64_t a0, int64_t a1) {
  return i16_ok(a0) && i16_ok(a1);
}

static int64_t pack_fn(int64_t a0, int64_t a1) {
  int64_t lo, hi;
  if (!pack_ok(a0, a1)) return 0;
  lo = a1 >= 0 ? a1 : a1 + 65536;
  hi = a0 >= 0 ? a0 : a0 + 65536;
  return lo + (hi * 65536);
}

static int64_t unpack_ok(int64_t slot) {
  return slot >= 0 && slot <= 4294967295LL;
}

static int64_t amount0(int64_t slot) {
  int64_t u;
  if (!unpack_ok(slot)) return 0;
  u = slot / 65536;
  return u < 32768 ? u : u - 65536;
}

static int64_t amount1(int64_t slot) {
  int64_t u;
  if (!unpack_ok(slot)) return 0;
  u = slot - ((slot / 65536) * 65536);
  return u < 32768 ? u : u - 65536;
}

static int64_t is_zero(int64_t slot) { return slot == 0; }
static int64_t eq_fn(int64_t a, int64_t b) { return a == b; }
static int64_t neq_fn(int64_t a, int64_t b) { return a != b; }

static int64_t add_ok(int64_t a0, int64_t a1, int64_t b0, int64_t b1) {
  return add_comp_ok(a0, b0) && add_comp_ok(a1, b1);
}

static int64_t add_ok_i128(int64_t a0, int64_t a1, int64_t b0, int64_t b1) {
  return add_comp_ok_i128(a0, b0) && add_comp_ok_i128(a1, b1);
}

static int64_t add_a0(int64_t a0, int64_t a1, int64_t b0, int64_t b1) {
  if (!add_ok(a0, a1, b0, b1)) return 0;
  return a0 + b0;
}

static int64_t add_a1(int64_t a0, int64_t a1, int64_t b0, int64_t b1) {
  if (!add_ok(a0, a1, b0, b1)) return 0;
  return a1 + b1;
}

static int64_t add_fn(int64_t a0, int64_t a1, int64_t b0, int64_t b1) {
  if (!add_ok(a0, a1, b0, b1)) return 0;
  return pack_fn(a0 + b0, a1 + b1);
}

static int64_t sub_ok(int64_t a0, int64_t a1, int64_t b0, int64_t b1) {
  if (!i16_ok(a0) || !i16_ok(a1) || !i16_ok(b0) || !i16_ok(b1)) return 0;
  if (b0 == I16MIN || b1 == I16MIN) return 0;
  return add_comp_ok(a0, -b0) && add_comp_ok(a1, -b1);
}

static int64_t sub_a0(int64_t a0, int64_t a1, int64_t b0, int64_t b1) {
  if (!sub_ok(a0, a1, b0, b1)) return 0;
  return a0 - b0;
}

static int64_t sub_a1(int64_t a0, int64_t a1, int64_t b0, int64_t b1) {
  if (!sub_ok(a0, a1, b0, b1)) return 0;
  return a1 - b1;
}

static int64_t sub_fn(int64_t a0, int64_t a1, int64_t b0, int64_t b1) {
  if (!sub_ok(a0, a1, b0, b1)) return 0;
  return pack_fn(a0 - b0, a1 - b1);
}

static int64_t recon_pack(int64_t a0, int64_t a1) {
  int64_t slot;
  if (!pack_ok(a0, a1)) return 0;
  slot = pack_fn(a0, a1);
  return amount0(slot) == a0 && amount1(slot) == a1;
}

static int64_t recon_add_sub(int64_t a0, int64_t a1, int64_t b0, int64_t b1) {
  int64_t s, back0, back1;
  if (!add_ok(a0, a1, b0, b1)) return 0;
  if (!sub_ok(a0 + b0, a1 + b1, b0, b1)) return 0;
  s = add_fn(a0, a1, b0, b1);
  back0 = sub_a0(a0 + b0, a1 + b1, b0, b1);
  back1 = sub_a1(a0 + b0, a1 + b1, b0, b1);
  return back0 == a0 && back1 == a1 && amount0(s) == a0 + b0 &&
         amount1(s) == a1 + b1;
}

static int selftest(void) {
  if (MASK16 != 65535 || I16MAX != 32767 || I16MIN != -32768) return 1;
  if (pack_fn(1, 2) != 65538) return 1;
  if (amount0(65538) != 1 || amount1(65538) != 2) return 1;
  if (pack_fn(1, -2) != 131070) return 1;
  if (amount0(131070) != 1 || amount1(131070) != -2) return 1;
  if (pack_fn(-1, 2) != 4294901762LL) return 1;
  if (amount0(4294901762LL) != -1 || amount1(4294901762LL) != 2) return 1;
  if (pack_fn(0, 0) != 0 || is_zero(0) != 1 || is_zero(65538) != 0) return 1;
  if (add_fn(1000, -400, 0, 500) != 65536100LL) return 1;
  if (add_a0(1000, -400, 0, 500) != 1000) return 1;
  if (add_a1(1000, -400, 0, 500) != 100) return 1;
  if (amount0(65536100LL) != 1000 || amount1(65536100LL) != 100) return 1;
  if (sub_fn(1000, 100, 1000, 100) != 0) return 1;
  if (add_fn(-1000, 997, 1000, -997) != 0) return 1;
  if (eq_fn(65538, 65538) != 1 || neq_fn(65538, 65539) != 1) return 1;
  if (recon_pack(1, 2) != 1 || recon_pack(1, -2) != 1) return 1;
  if (recon_pack(-1, 2) != 1 || recon_pack(0, 0) != 1) return 1;
  if (recon_pack(32767, 32767) != 1 || recon_pack(I16MIN, 0) != 1) return 1;
  if (recon_add_sub(1000, -400, 0, 500) != 1) return 1;
  if (recon_add_sub(-1000, 997, 1000, -997) != 1) return 1;
  if (pack_ok(32768, 0) != 0 || pack_fn(32768, 0) != 0) return 1;
  if (pack_ok(0, I16MIN - 1) != 0) return 1;
  if (pack_ok(WAD, 0) != 0) return 1;
  if (add_ok(20000, 0, 20000, 0) != 0 || add_fn(20000, 0, 20000, 0) != 0)
    return 1;
  if (add_ok(I16MAX, 0, 1, 0) != 0) return 1;
  if (add_ok(I16MIN, 0, -1, 0) != 0) return 1;
  if (add_ok(0, 0, I16MIN, 0) != 1 || add_a0(0, 0, I16MIN, 0) != I16MIN)
    return 1;
  if (add_ok(-1, 0, I16MIN, 0) != 0) return 1;
  if (sub_ok(0, 0, I16MIN, 0) != 0 || sub_fn(0, 0, I16MIN, 0) != 0) return 1;
  if (add_ok(I16MAX, 0, 1, 0) != add_ok_i128(I16MAX, 0, 1, 0)) return 1;
  if (add_ok(1000, -400, 0, 500) != add_ok_i128(1000, -400, 0, 500)) return 1;
  if (add_ok(I16MIN, 0, -1, 0) != add_ok_i128(I16MIN, 0, -1, 0)) return 1;
  if (add_ok(0, 0, I16MIN, 0) != add_ok_i128(0, 0, I16MIN, 0)) return 1;
  if (unpack_ok(-1) != 0) return 1;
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
  if (strcmp(kind, "i16_max") == 0)
    out = I16MAX;
  else if (strcmp(kind, "i16_min") == 0)
    out = I16MIN;
  else if (strcmp(kind, "mask16") == 0)
    out = MASK16;
  else if (strcmp(kind, "zero") == 0)
    out = 0;
  else if (strcmp(kind, "i16_ok") == 0)
    out = i16_ok(a[0]);
  else if (strcmp(kind, "pack_ok") == 0)
    out = pack_ok(a[0], a[1]);
  else if (strcmp(kind, "pack") == 0)
    out = pack_fn(a[0], a[1]);
  else if (strcmp(kind, "to_delta") == 0)
    out = pack_fn(a[0], a[1]);
  else if (strcmp(kind, "unpack_ok") == 0)
    out = unpack_ok(a[0]);
  else if (strcmp(kind, "amount0") == 0)
    out = amount0(a[0]);
  else if (strcmp(kind, "amount1") == 0)
    out = amount1(a[0]);
  else if (strcmp(kind, "is_zero") == 0)
    out = is_zero(a[0]);
  else if (strcmp(kind, "eq") == 0)
    out = eq_fn(a[0], a[1]);
  else if (strcmp(kind, "neq") == 0)
    out = neq_fn(a[0], a[1]);
  else if (strcmp(kind, "add_comp_ok") == 0)
    out = use_i128 ? add_comp_ok_i128(a[0], a[1]) : add_comp_ok(a[0], a[1]);
  else if (strcmp(kind, "add_ok") == 0)
    out = use_i128 ? add_ok_i128(a[0], a[1], a[2], a[3])
                   : add_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "add_a0") == 0)
    out = add_a0(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "add_a1") == 0)
    out = add_a1(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "add") == 0)
    out = add_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "sub_ok") == 0)
    out = sub_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "sub_a0") == 0)
    out = sub_a0(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "sub_a1") == 0)
    out = sub_a1(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "sub") == 0)
    out = sub_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "recon_pack") == 0)
    out = recon_pack(a[0], a[1]);
  else if (strcmp(kind, "recon_add_sub") == 0)
    out = recon_add_sub(a[0], a[1], a[2], a[3]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
