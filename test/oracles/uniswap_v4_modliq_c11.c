/* Independent C11 oracle for Uniswap v4 Pool.modifyLiquidity leftover.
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
static const int64_t PACK_IN_MINT = 2031648LL;
static const int64_t PACK_IN_BURN = 4293066721LL;
static const int64_t PACK_BELOW = 4128768LL;
static const int64_t PACK_ABOVE = 63LL;
static const int64_t PACK_TINY = 65538LL;

static int64_t tick_ok(int64_t t) { return t >= -16 && t <= 16; }
static int64_t liq_ok(int64_t L) { return L >= 0 && L <= 65535; }
static int64_t i16_ok(int64_t x) { return x >= -32768 && x <= 32767; }
static int64_t delta_ok(int64_t d) {
  if (d == I64MIN) return 0;
  return d >= -65535 && d <= 65535;
}
static int64_t check_fn(int64_t lo, int64_t hi) {
  return tick_ok(lo) && tick_ok(hi) && lo < hi;
}
static int64_t sqrt_fn(int64_t t) { return tick_ok(t) ? 256 + t : 0; }
static int64_t region_fn(int64_t tick, int64_t lo, int64_t hi) {
  if (!check_fn(lo, hi) || !tick_ok(tick)) return 0;
  if (tick < lo) return 0;
  if (tick < hi) return 1;
  return 2;
}
static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b == 0) return 1;
  return a <= I64MAX / b;
}
static int64_t ceil_div(int64_t n, int64_t d) {
  int64_t q, r;
  if (d <= 0 || n <= 0) return 0;
  q = n / d;
  r = n - q * d;
  return r == 0 ? q : q + 1;
}
static int64_t amt0_u(int64_t L, int64_t sa, int64_t sb, int64_t up) {
  int64_t a, b, num, inner;
  if (L <= 0 || sa <= 0 || sb <= 0) return 0;
  if (sa > sb) { a = sb; b = sa; } else { a = sa; b = sb; }
  if (b <= a) return 0;
  if (!mul_ok(L, 256)) return 0;
  num = L * 256;
  if (!mul_ok(num, b - a)) return 0;
  num = num * (b - a);
  if (up) {
    inner = ceil_div(num, b);
    return ceil_div(inner, a);
  }
  inner = num / b;
  return inner / a;
}
static int64_t amt1_u(int64_t L, int64_t sa, int64_t sb, int64_t up) {
  int64_t a, b, n;
  if (L <= 0 || sa <= 0 || sb <= 0) return 0;
  if (sa > sb) { a = sb; b = sa; } else { a = sa; b = sb; }
  if (b <= a) return 0;
  if (!mul_ok(L, b - a)) return 0;
  n = L * (b - a);
  return up ? ceil_div(n, 256) : n / 256;
}
static int64_t amt0(int64_t dL, int64_t sa, int64_t sb) {
  if (dL == I64MIN) return 0;
  if (dL > 0) return amt0_u(dL, sa, sb, 1);
  if (dL < 0) return -amt0_u(-dL, sa, sb, 0);
  return 0;
}
static int64_t amt1(int64_t dL, int64_t sa, int64_t sb) {
  if (dL == I64MIN) return 0;
  if (dL > 0) return amt1_u(dL, sa, sb, 1);
  if (dL < 0) return -amt1_u(-dL, sa, sb, 0);
  return 0;
}
static int64_t add_fn(int64_t L, int64_t d) {
  int64_t n;
  if (!liq_ok(L) || d == I64MIN) return 0;
  if (d == 0) return L;
  if (d > 0) {
    if (!liq_ok(d)) return 0;
    n = L + d;
    if (n < L || !liq_ok(n)) return 0;
    return n;
  }
  if (L < -d) return 0;
  return L + d;
}
static int64_t a0_fn(int64_t tick, int64_t lo, int64_t hi, int64_t dL) {
  int64_t r;
  if (!check_fn(lo, hi) || !tick_ok(tick) || !delta_ok(dL) || dL == 0) return 0;
  r = region_fn(tick, lo, hi);
  if (r == 2) return 0;
  if (r == 0) return amt0(dL, sqrt_fn(lo), sqrt_fn(hi));
  return amt0(dL, sqrt_fn(tick), sqrt_fn(hi));
}
static int64_t a1_fn(int64_t tick, int64_t lo, int64_t hi, int64_t dL) {
  int64_t r;
  if (!check_fn(lo, hi) || !tick_ok(tick) || !delta_ok(dL) || dL == 0) return 0;
  r = region_fn(tick, lo, hi);
  if (r == 0) return 0;
  if (r == 2) return amt1(dL, sqrt_fn(lo), sqrt_fn(hi));
  return amt1(dL, sqrt_fn(lo), sqrt_fn(tick));
}
static int64_t liq_fn(int64_t tick, int64_t lo, int64_t hi, int64_t L, int64_t dL) {
  if (!check_fn(lo, hi) || !tick_ok(tick) || !liq_ok(L) || !delta_ok(dL)) return 0;
  if (dL == 0) return L;
  if (region_fn(tick, lo, hi) != 1) return L;
  return add_fn(L, dL);
}
static int64_t pack_fn(int64_t a0, int64_t a1) {
  int64_t t0, t1;
  if (!i16_ok(a0) || !i16_ok(a1)) return 0;
  t0 = a0 >= 0 ? a0 : a0 + POW16;
  t1 = a1 >= 0 ? a1 : a1 + POW16;
  return t0 * POW16 + t1;
}
static int64_t unpack_a0(int64_t p) {
  int64_t u;
  if (p < 0) return 0;
  u = p / POW16;
  return u < 32768 ? u : u - POW16;
}
static int64_t unpack_a1(int64_t p) {
  int64_t u;
  if (p < 0) return 0;
  u = p - (p / POW16) * POW16;
  return u < 32768 ? u : u - POW16;
}
static int64_t apply_fn(int64_t tick, int64_t lo, int64_t hi, int64_t L, int64_t dL) {
  if (!check_fn(lo, hi) || !tick_ok(tick) || !liq_ok(L) || !delta_ok(dL)) return 0;
  return pack_fn(a0_fn(tick, lo, hi, dL), a1_fn(tick, lo, hi, dL));
}
static int64_t recon(void) {
  int64_t p;
  if (check_fn(-8, 8) != 1) return 0;
  if (check_fn(8, -8) != 0) return 0;
  if (region_fn(0, -8, 8) != 1) return 0;
  if (region_fn(-16, -8, 8) != 0) return 0;
  if (region_fn(16, -8, 8) != 2) return 0;
  if (sqrt_fn(0) != 256 || sqrt_fn(-8) != 248 || sqrt_fn(8) != 264) return 0;
  if (a0_fn(0, -8, 8, 1000) != 31) return 0;
  if (a1_fn(0, -8, 8, 1000) != 32) return 0;
  if (liq_fn(0, -8, 8, 1000, 500) != 1500) return 0;
  if (liq_fn(-16, -8, 8, 1000, 500) != 1000) return 0;
  p = pack_fn(31, 32);
  if (p != PACK_IN_MINT) return 0;
  if (unpack_a0(p) != 31 || unpack_a1(p) != 32) return 0;
  if (apply_fn(0, -8, 8, 1000, 1000) != p) return 0;
  return 1;
}
static int64_t swap_gate(void) {
  int64_t p_mint, p_burn, L1, L2;
  p_mint = apply_fn(0, -8, 8, 1000, 1000);
  if (unpack_a0(p_mint) != 31 || unpack_a1(p_mint) != 32) return 0;
  L1 = liq_fn(0, -8, 8, 1000, 1000);
  if (L1 != 2000) return 0;
  p_burn = apply_fn(0, -8, 8, L1, -1000);
  if (unpack_a0(p_burn) != -30 || unpack_a1(p_burn) != -31) return 0;
  L2 = liq_fn(0, -8, 8, L1, -1000);
  if (L2 != 1000) return 0;
  if (apply_fn(-16, -8, 8, 1000, 1000) != PACK_BELOW) return 0;
  if (liq_fn(-16, -8, 8, 1000, 1000) != 1000) return 0;
  if (apply_fn(16, -8, 8, 1000, 1000) != PACK_ABOVE) return 0;
  if (liq_fn(16, -8, 8, 1000, 1000) != 1000) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t tick_ok_i128(int64_t t) { return (__int128)t >= -16 && (__int128)t <= 16; }
static int64_t liq_ok_i128(int64_t L) { return (__int128)L >= 0 && (__int128)L <= 65535; }
static int64_t i16_ok_i128(int64_t x) { return (__int128)x >= -32768 && (__int128)x <= 32767; }
static int64_t delta_ok_i128(int64_t d) {
  if ((__int128)d == (__int128)I64MIN) return 0;
  return (__int128)d >= -65535 && (__int128)d <= 65535;
}
static int64_t check_i128(int64_t lo, int64_t hi) {
  return tick_ok_i128(lo) && tick_ok_i128(hi) && (__int128)lo < (__int128)hi;
}
static int64_t sqrt_i128(int64_t t) { return tick_ok_i128(t) ? (int64_t)((__int128)256 + (__int128)t) : 0; }
static int64_t region_i128(int64_t tick, int64_t lo, int64_t hi) {
  if (!check_i128(lo, hi) || !tick_ok_i128(tick)) return 0;
  if ((__int128)tick < (__int128)lo) return 0;
  if ((__int128)tick < (__int128)hi) return 1;
  return 2;
}
static int64_t mul_ok_i128(int64_t a, int64_t b) {
  if ((__int128)a < 0 || (__int128)b < 0) return 0;
  if ((__int128)b == 0) return 1;
  return (__int128)a <= (__int128)I64MAX / (__int128)b;
}
static int64_t ceil_div_i128(int64_t n, int64_t d) {
  __int128 q, r;
  if ((__int128)d <= 0 || (__int128)n <= 0) return 0;
  q = (__int128)n / (__int128)d;
  r = (__int128)n - q * (__int128)d;
  return (int64_t)(r == 0 ? q : q + 1);
}
static int64_t amt0_u_i128(int64_t L, int64_t sa, int64_t sb, int64_t up) {
  __int128 a, b, num, inner;
  if ((__int128)L <= 0 || (__int128)sa <= 0 || (__int128)sb <= 0) return 0;
  if ((__int128)sa > (__int128)sb) { a = sb; b = sa; } else { a = sa; b = sb; }
  if (b <= a) return 0;
  if (!mul_ok_i128(L, 256)) return 0;
  num = (__int128)L * 256;
  if (num > (__int128)I64MAX / (b - a)) return 0;
  num = num * (b - a);
  if (up) {
    inner = (__int128)ceil_div_i128((int64_t)num, (int64_t)b);
    return ceil_div_i128((int64_t)inner, (int64_t)a);
  }
  inner = num / b;
  return (int64_t)(inner / a);
}
static int64_t amt1_u_i128(int64_t L, int64_t sa, int64_t sb, int64_t up) {
  __int128 a, b, n;
  if ((__int128)L <= 0 || (__int128)sa <= 0 || (__int128)sb <= 0) return 0;
  if ((__int128)sa > (__int128)sb) { a = sb; b = sa; } else { a = sa; b = sb; }
  if (b <= a) return 0;
  if (!mul_ok_i128(L, (int64_t)(b - a))) return 0;
  n = (__int128)L * (b - a);
  return up ? ceil_div_i128((int64_t)n, 256) : (int64_t)(n / 256);
}
static int64_t amt0_i128(int64_t dL, int64_t sa, int64_t sb) {
  if ((__int128)dL == (__int128)I64MIN) return 0;
  if ((__int128)dL > 0) return amt0_u_i128(dL, sa, sb, 1);
  if ((__int128)dL < 0) return -amt0_u_i128(-dL, sa, sb, 0);
  return 0;
}
static int64_t amt1_i128(int64_t dL, int64_t sa, int64_t sb) {
  if ((__int128)dL == (__int128)I64MIN) return 0;
  if ((__int128)dL > 0) return amt1_u_i128(dL, sa, sb, 1);
  if ((__int128)dL < 0) return -amt1_u_i128(-dL, sa, sb, 0);
  return 0;
}
static int64_t add_i128(int64_t L, int64_t d) {
  __int128 n;
  if (!liq_ok_i128(L) || (__int128)d == (__int128)I64MIN) return 0;
  if ((__int128)d == 0) return L;
  if ((__int128)d > 0) {
    if (!liq_ok_i128(d)) return 0;
    n = (__int128)L + (__int128)d;
    if (n < (__int128)L || n > 65535) return 0;
    return (int64_t)n;
  }
  if ((__int128)L < -(__int128)d) return 0;
  return (int64_t)((__int128)L + (__int128)d);
}
static int64_t a0_i128(int64_t tick, int64_t lo, int64_t hi, int64_t dL) {
  int64_t r;
  if (!check_i128(lo, hi) || !tick_ok_i128(tick) || !delta_ok_i128(dL) || dL == 0) return 0;
  r = region_i128(tick, lo, hi);
  if (r == 2) return 0;
  if (r == 0) return amt0_i128(dL, sqrt_i128(lo), sqrt_i128(hi));
  return amt0_i128(dL, sqrt_i128(tick), sqrt_i128(hi));
}
static int64_t a1_i128(int64_t tick, int64_t lo, int64_t hi, int64_t dL) {
  int64_t r;
  if (!check_i128(lo, hi) || !tick_ok_i128(tick) || !delta_ok_i128(dL) || dL == 0) return 0;
  r = region_i128(tick, lo, hi);
  if (r == 0) return 0;
  if (r == 2) return amt1_i128(dL, sqrt_i128(lo), sqrt_i128(hi));
  return amt1_i128(dL, sqrt_i128(lo), sqrt_i128(tick));
}
static int64_t liq_i128(int64_t tick, int64_t lo, int64_t hi, int64_t L, int64_t dL) {
  if (!check_i128(lo, hi) || !tick_ok_i128(tick) || !liq_ok_i128(L) || !delta_ok_i128(dL)) return 0;
  if (dL == 0) return L;
  if (region_i128(tick, lo, hi) != 1) return L;
  return add_i128(L, dL);
}
static int64_t pack_i128(int64_t a0, int64_t a1) {
  __int128 t0, t1;
  if (!i16_ok_i128(a0) || !i16_ok_i128(a1)) return 0;
  t0 = (__int128)a0 >= 0 ? (__int128)a0 : (__int128)a0 + (__int128)POW16;
  t1 = (__int128)a1 >= 0 ? (__int128)a1 : (__int128)a1 + (__int128)POW16;
  return (int64_t)(t0 * (__int128)POW16 + t1);
}
static int64_t unpack_a0_i128(int64_t p) {
  __int128 u;
  if ((__int128)p < 0) return 0;
  u = (__int128)p / (__int128)POW16;
  return (int64_t)(u < 32768 ? u : u - (__int128)POW16);
}
static int64_t unpack_a1_i128(int64_t p) {
  __int128 u;
  if ((__int128)p < 0) return 0;
  u = (__int128)p - ((__int128)p / (__int128)POW16) * (__int128)POW16;
  return (int64_t)(u < 32768 ? u : u - (__int128)POW16);
}
static int64_t apply_i128(int64_t tick, int64_t lo, int64_t hi, int64_t L, int64_t dL) {
  if (!check_i128(lo, hi) || !tick_ok_i128(tick) || !liq_ok_i128(L) || !delta_ok_i128(dL)) return 0;
  return pack_i128(a0_i128(tick, lo, hi, dL), a1_i128(tick, lo, hi, dL));
}
static int64_t recon_i128(void) {
  int64_t p;
  if (check_i128(-8, 8) != 1) return 0;
  if (check_i128(8, -8) != 0) return 0;
  if (region_i128(0, -8, 8) != 1) return 0;
  if (region_i128(-16, -8, 8) != 0) return 0;
  if (region_i128(16, -8, 8) != 2) return 0;
  if (sqrt_i128(0) != 256 || sqrt_i128(-8) != 248 || sqrt_i128(8) != 264) return 0;
  if (a0_i128(0, -8, 8, 1000) != 31) return 0;
  if (a1_i128(0, -8, 8, 1000) != 32) return 0;
  if (liq_i128(0, -8, 8, 1000, 500) != 1500) return 0;
  if (liq_i128(-16, -8, 8, 1000, 500) != 1000) return 0;
  p = pack_i128(31, 32);
  if (p != PACK_IN_MINT) return 0;
  if (unpack_a0_i128(p) != 31 || unpack_a1_i128(p) != 32) return 0;
  if (apply_i128(0, -8, 8, 1000, 1000) != p) return 0;
  return 1;
}
static int64_t swap_gate_i128(void) {
  int64_t p_mint, p_burn, L1, L2;
  p_mint = apply_i128(0, -8, 8, 1000, 1000);
  if (unpack_a0_i128(p_mint) != 31 || unpack_a1_i128(p_mint) != 32) return 0;
  L1 = liq_i128(0, -8, 8, 1000, 1000);
  if (L1 != 2000) return 0;
  p_burn = apply_i128(0, -8, 8, L1, -1000);
  if (unpack_a0_i128(p_burn) != -30 || unpack_a1_i128(p_burn) != -31) return 0;
  L2 = liq_i128(0, -8, 8, L1, -1000);
  if (L2 != 1000) return 0;
  if (apply_i128(-16, -8, 8, 1000, 1000) != PACK_BELOW) return 0;
  if (liq_i128(-16, -8, 8, 1000, 1000) != 1000) return 0;
  if (apply_i128(16, -8, 8, 1000, 1000) != PACK_ABOVE) return 0;
  if (liq_i128(16, -8, 8, 1000, 1000) != 1000) return 0;
  return 1;
}
#else
static int64_t tick_ok_i128(int64_t t) { return tick_ok(t); }
static int64_t liq_ok_i128(int64_t L) { return liq_ok(L); }
static int64_t i16_ok_i128(int64_t x) { return i16_ok(x); }
static int64_t delta_ok_i128(int64_t d) { return delta_ok(d); }
static int64_t check_i128(int64_t lo, int64_t hi) { return check_fn(lo, hi); }
static int64_t sqrt_i128(int64_t t) { return sqrt_fn(t); }
static int64_t region_i128(int64_t tick, int64_t lo, int64_t hi) { return region_fn(tick, lo, hi); }
static int64_t mul_ok_i128(int64_t a, int64_t b) { return mul_ok(a, b); }
static int64_t ceil_div_i128(int64_t n, int64_t d) { return ceil_div(n, d); }
static int64_t amt0_u_i128(int64_t L, int64_t sa, int64_t sb, int64_t up) { return amt0_u(L, sa, sb, up); }
static int64_t amt1_u_i128(int64_t L, int64_t sa, int64_t sb, int64_t up) { return amt1_u(L, sa, sb, up); }
static int64_t amt0_i128(int64_t dL, int64_t sa, int64_t sb) { return amt0(dL, sa, sb); }
static int64_t amt1_i128(int64_t dL, int64_t sa, int64_t sb) { return amt1(dL, sa, sb); }
static int64_t add_i128(int64_t L, int64_t d) { return add_fn(L, d); }
static int64_t a0_i128(int64_t tick, int64_t lo, int64_t hi, int64_t dL) { return a0_fn(tick, lo, hi, dL); }
static int64_t a1_i128(int64_t tick, int64_t lo, int64_t hi, int64_t dL) { return a1_fn(tick, lo, hi, dL); }
static int64_t liq_i128(int64_t tick, int64_t lo, int64_t hi, int64_t L, int64_t dL) { return liq_fn(tick, lo, hi, L, dL); }
static int64_t pack_i128(int64_t a0, int64_t a1) { return pack_fn(a0, a1); }
static int64_t unpack_a0_i128(int64_t p) { return unpack_a0(p); }
static int64_t unpack_a1_i128(int64_t p) { return unpack_a1(p); }
static int64_t apply_i128(int64_t tick, int64_t lo, int64_t hi, int64_t L, int64_t dL) { return apply_fn(tick, lo, hi, L, dL); }
static int64_t recon_i128(void) { return recon(); }
static int64_t swap_gate_i128(void) { return swap_gate(); }
#endif

static int selftest(void) {
  if (check_fn(-8, 8) != 1) return 1;
  if (check_fn(8, -8) != 0) return 1;
  if (region_fn(0, -8, 8) != 1) return 1;
  if (region_fn(-16, -8, 8) != 0) return 1;
  if (region_fn(16, -8, 8) != 2) return 1;
  if (a0_fn(0, -8, 8, 1000) != 31) return 1;
  if (a1_fn(0, -8, 8, 1000) != 32) return 1;
  if (a0_fn(0, -8, 8, -1000) != -30) return 1;
  if (a1_fn(0, -8, 8, -1000) != -31) return 1;
  if (a0_fn(-16, -8, 8, 1000) != 63) return 1;
  if (a1_fn(-16, -8, 8, 1000) != 0) return 1;
  if (a0_fn(16, -8, 8, 1000) != 0) return 1;
  if (a1_fn(16, -8, 8, 1000) != 63) return 1;
  if (liq_fn(0, -8, 8, 1000, 500) != 1500) return 1;
  if (liq_fn(-16, -8, 8, 1000, 500) != 1000) return 1;
  if (apply_fn(0, -8, 8, 1000, 1000) != PACK_IN_MINT) return 1;
  if (apply_fn(0, -8, 8, 1000, -1000) != PACK_IN_BURN) return 1;
  if (apply_fn(-16, -8, 8, 1000, 1000) != PACK_BELOW) return 1;
  if (apply_fn(16, -8, 8, 1000, 1000) != PACK_ABOVE) return 1;
  if (pack_fn(1, 2) != PACK_TINY) return 1;
  if (pack_fn(WAD, 0) != 0) return 1;
  if (liq_fn(0, -8, 8, WAD, 1) != 0) return 1;
  if (a0_fn(0, -8, 8, I64MIN) != 0) return 1;
  if (add_fn(100, -1000) != 0) return 1;
  if (apply_i128(0, -8, 8, 1000, 1000) != PACK_IN_MINT) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (swap_gate() != 1 || swap_gate_i128() != 1) return 1;
  (void)I64MAX;
  (void)tick_ok_i128;
  (void)liq_ok_i128;
  (void)i16_ok_i128;
  (void)delta_ok_i128;
  (void)mul_ok_i128;
  (void)ceil_div_i128;
  (void)amt0_u_i128;
  (void)amt1_u_i128;
  (void)amt0_i128;
  (void)amt1_i128;
  (void)add_i128;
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
  else if (strcmp(kind, "check") == 0)
    out = use_i128 ? check_i128(a[0], a[1]) : check_fn(a[0], a[1]);
  else if (strcmp(kind, "sqrt") == 0)
    out = use_i128 ? sqrt_i128(a[0]) : sqrt_fn(a[0]);
  else if (strcmp(kind, "region") == 0)
    out = use_i128 ? region_i128(a[0], a[1], a[2]) : region_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "a0") == 0)
    out = use_i128 ? a0_i128(a[0], a[1], a[2], a[3]) : a0_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "a1") == 0)
    out = use_i128 ? a1_i128(a[0], a[1], a[2], a[3]) : a1_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "liq") == 0)
    out = use_i128 ? liq_i128(a[0], a[1], a[2], a[3], a[4]) : liq_fn(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "pack") == 0)
    out = use_i128 ? pack_i128(a[0], a[1]) : pack_fn(a[0], a[1]);
  else if (strcmp(kind, "unpack_a0") == 0)
    out = use_i128 ? unpack_a0_i128(a[0]) : unpack_a0(a[0]);
  else if (strcmp(kind, "unpack_a1") == 0)
    out = use_i128 ? unpack_a1_i128(a[0]) : unpack_a1(a[0]);
  else if (strcmp(kind, "apply") == 0)
    out = use_i128 ? apply_i128(a[0], a[1], a[2], a[3], a[4]) : apply_fn(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "add") == 0)
    out = use_i128 ? add_i128(a[0], a[1]) : add_fn(a[0], a[1]);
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
