/* Independent C11 oracle for Uniswap v4 Pool.swap leftover.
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
static const int64_t PACK_ZFO = 4229432293LL;
static const int64_t PACK_OFO = 65403928LL;
static const int64_t PACK_PROTO = 4229432292LL;

static int64_t fee_ok(int64_t f) { return f >= 0 && f <= 10000; }
static int64_t liq_ok(int64_t L) { return L >= 0 && L <= 65535; }
static int64_t i16_ok(int64_t x) { return x >= -32768 && x <= 32767; }
static int64_t abs_ok(int64_t a) { return a > 0 && a <= 65535; }
static int64_t override_fn(int64_t f) { return f >= 32768; }
static int64_t lp_fn(int64_t raw, int64_t storage) {
  int64_t lp;
  if (raw >= 32768) {
    lp = raw - 32768;
    return fee_ok(lp) ? lp : 0;
  }
  return fee_ok(storage) ? storage : 0;
}
static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b == 0) return 1;
  return a <= I64MAX / b;
}
static int64_t swapfee_fn(int64_t protocol, int64_t lp) {
  if (!fee_ok(protocol) || !fee_ok(lp)) return 0;
  if (protocol == 0) return lp;
  if (!mul_ok(protocol, lp)) return 0;
  return (protocol + lp) - (protocol * lp) / 10000;
}
static int64_t exact_out_ok(int64_t sf, int64_t amt) {
  if (amt > 0 && sf >= 10000) return 0;
  return 1;
}
static int64_t dir_fn(int64_t zfo, int64_t cur, int64_t lim) {
  if (zfo == 1) return lim < cur;
  if (zfo == 0) return lim > cur;
  return 0;
}
static int64_t bound_fn(int64_t zfo, int64_t lim) {
  if (zfo == 1) return lim > 240;
  if (zfo == 0) return lim < 272;
  return 0;
}
static int64_t ceil_div(int64_t n, int64_t d) {
  int64_t q, r;
  if (d <= 0 || n <= 0) return 0;
  q = n / d;
  r = n - q * d;
  return r == 0 ? q : q + 1;
}
static int64_t fee_amt(int64_t absv, int64_t sf) {
  if (!abs_ok(absv) || !fee_ok(sf) || !mul_ok(absv, sf)) return 0;
  return ceil_div(absv * sf, 10000);
}
static int64_t amount_in(int64_t absv, int64_t sf) {
  int64_t f;
  if (!abs_ok(absv)) return 0;
  f = fee_amt(absv, sf);
  if (absv < f) return 0;
  return absv - f;
}
static int64_t proto_fn(int64_t sf, int64_t protocol, int64_t ain, int64_t fee) {
  int64_t tot;
  if (protocol == 0) return 0;
  if (!fee_ok(protocol) || !fee_ok(sf) || ain < 0 || fee < 0) return 0;
  if (sf == protocol) return fee;
  tot = ain + fee;
  if (tot < ain || !mul_ok(tot, protocol)) return 0;
  return (tot * protocol) / 10000;
}
static int64_t growth_fn(int64_t fee, int64_t L) {
  if (L <= 0 || fee < 0 || !liq_ok(L) || !mul_ok(fee, 65536)) return 0;
  return (fee * 65536) / L;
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
static int64_t cross_fn(int64_t L, int64_t net, int64_t zfo, int64_t hit, int64_t init) {
  if (!hit || !init) return L;
  if (zfo == 1) return add_fn(L, -net);
  if (zfo == 0) return add_fn(L, net);
  return 0;
}
static int64_t tick_fn(int64_t tick, int64_t nxt, int64_t zfo, int64_t hit) {
  if (!hit) return tick;
  if (zfo == 1) return nxt - 1;
  if (zfo == 0) return nxt;
  return 0;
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
static int64_t apply_fn(int64_t zfo, int64_t amt, int64_t L, int64_t lp, int64_t protocol) {
  int64_t absv, sf, f, ain;
  if (amt == 0 || amt == I64MIN) return 0;
  if (!liq_ok(L) || L == 0 || !fee_ok(lp) || !fee_ok(protocol) || amt > 0) return 0;
  absv = -amt;
  if (!abs_ok(absv)) return 0;
  sf = swapfee_fn(protocol, lp);
  if (!exact_out_ok(sf, amt)) return 0;
  f = fee_amt(absv, sf);
  ain = absv - f;
  if (zfo == 1) return pack_fn(amt, ain);
  if (zfo == 0) return pack_fn(ain, amt);
  return 0;
}
static int64_t recon(void) {
  int64_t p;
  if (swapfee_fn(0, 30) != 30) return 0;
  if (swapfee_fn(10, 30) != 40) return 0;
  if (override_fn(32768) != 1) return 0;
  if (override_fn(30) != 0) return 0;
  if (lp_fn(32798, 0) != 30) return 0;
  if (fee_amt(1000, 30) != 3) return 0;
  if (amount_in(1000, 30) != 997) return 0;
  if (proto_fn(40, 10, 996, 4) != 1) return 0;
  if (growth_fn(3, 1000) != 196) return 0;
  if (cross_fn(1000, 500, 1, 1, 1) != 500) return 0;
  p = pack_fn(-1000, 997);
  if (p != PACK_ZFO) return 0;
  if (unpack_a0(p) != -1000 || unpack_a1(p) != 997) return 0;
  if (apply_fn(1, -1000, 1000, 30, 0) != p) return 0;
  return 1;
}
static int64_t swap_gate(void) {
  int64_t p_zfo, p_ofo;
  p_zfo = apply_fn(1, -1000, 1000, 30, 0);
  if (unpack_a0(p_zfo) != -1000 || unpack_a1(p_zfo) != 997) return 0;
  p_ofo = apply_fn(0, -1000, 1000, 30, 0);
  if (unpack_a0(p_ofo) != 997 || unpack_a1(p_ofo) != -1000) return 0;
  if (apply_fn(1, 0, 1000, 30, 0) != 0) return 0;
  if (apply_fn(1, 1000, 1000, 30, 0) != 0) return 0;
  if (exact_out_ok(10000, 1000) != 0) return 0;
  if (dir_fn(1, 256, 256) != 0) return 0;
  if (bound_fn(1, 240) != 0) return 0;
  if (cross_fn(1000, 500, 1, 1, 1) != 500) return 0;
  if (cross_fn(1000, 500, 0, 1, 1) != 1500) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t fee_ok_i128(int64_t f) { return (__int128)f >= 0 && (__int128)f <= 10000; }
static int64_t liq_ok_i128(int64_t L) { return (__int128)L >= 0 && (__int128)L <= 65535; }
static int64_t i16_ok_i128(int64_t x) { return (__int128)x >= -32768 && (__int128)x <= 32767; }
static int64_t abs_ok_i128(int64_t a) { return (__int128)a > 0 && (__int128)a <= 65535; }
static int64_t override_i128(int64_t f) { return (__int128)f >= 32768; }
static int64_t lp_i128(int64_t raw, int64_t storage) {
  __int128 lp;
  if ((__int128)raw >= 32768) {
    lp = (__int128)raw - 32768;
    return fee_ok_i128((int64_t)lp) ? (int64_t)lp : 0;
  }
  return fee_ok_i128(storage) ? storage : 0;
}
static int64_t mul_ok_i128(int64_t a, int64_t b) {
  if ((__int128)a < 0 || (__int128)b < 0) return 0;
  if ((__int128)b == 0) return 1;
  return (__int128)a <= (__int128)I64MAX / (__int128)b;
}
static int64_t swapfee_i128(int64_t protocol, int64_t lp) {
  __int128 prod;
  if (!fee_ok_i128(protocol) || !fee_ok_i128(lp)) return 0;
  if ((__int128)protocol == 0) return lp;
  if (!mul_ok_i128(protocol, lp)) return 0;
  prod = (__int128)protocol * (__int128)lp;
  return (int64_t)(((__int128)protocol + (__int128)lp) - prod / 10000);
}
static int64_t exact_out_ok_i128(int64_t sf, int64_t amt) {
  if ((__int128)amt > 0 && (__int128)sf >= 10000) return 0;
  return 1;
}
static int64_t dir_i128(int64_t zfo, int64_t cur, int64_t lim) {
  if ((__int128)zfo == 1) return (__int128)lim < (__int128)cur;
  if ((__int128)zfo == 0) return (__int128)lim > (__int128)cur;
  return 0;
}
static int64_t bound_i128(int64_t zfo, int64_t lim) {
  if ((__int128)zfo == 1) return (__int128)lim > 240;
  if ((__int128)zfo == 0) return (__int128)lim < 272;
  return 0;
}
static int64_t ceil_div_i128(int64_t n, int64_t d) {
  __int128 q, r;
  if ((__int128)d <= 0 || (__int128)n <= 0) return 0;
  q = (__int128)n / (__int128)d;
  r = (__int128)n - q * (__int128)d;
  return (int64_t)(r == 0 ? q : q + 1);
}
static int64_t fee_amt_i128(int64_t absv, int64_t sf) {
  if (!abs_ok_i128(absv) || !fee_ok_i128(sf) || !mul_ok_i128(absv, sf)) return 0;
  return ceil_div_i128((int64_t)((__int128)absv * (__int128)sf), 10000);
}
static int64_t amount_in_i128(int64_t absv, int64_t sf) {
  int64_t f;
  if (!abs_ok_i128(absv)) return 0;
  f = fee_amt_i128(absv, sf);
  if ((__int128)absv < (__int128)f) return 0;
  return (int64_t)((__int128)absv - (__int128)f);
}
static int64_t proto_i128(int64_t sf, int64_t protocol, int64_t ain, int64_t fee) {
  __int128 tot;
  if ((__int128)protocol == 0) return 0;
  if (!fee_ok_i128(protocol) || !fee_ok_i128(sf) || (__int128)ain < 0 || (__int128)fee < 0) return 0;
  if ((__int128)sf == (__int128)protocol) return fee;
  tot = (__int128)ain + (__int128)fee;
  if (tot < (__int128)ain || tot > (__int128)I64MAX / ((__int128)protocol ? (__int128)protocol : 1)) return 0;
  return (int64_t)((tot * (__int128)protocol) / 10000);
}
static int64_t growth_i128(int64_t fee, int64_t L) {
  if ((__int128)L <= 0 || (__int128)fee < 0 || !liq_ok_i128(L) || !mul_ok_i128(fee, 65536)) return 0;
  return (int64_t)(((__int128)fee * 65536) / (__int128)L);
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
static int64_t cross_i128(int64_t L, int64_t net, int64_t zfo, int64_t hit, int64_t init) {
  if (!hit || !init) return L;
  if ((__int128)zfo == 1) return add_i128(L, (int64_t)(-(__int128)net));
  if ((__int128)zfo == 0) return add_i128(L, net);
  return 0;
}
static int64_t tick_i128(int64_t tick, int64_t nxt, int64_t zfo, int64_t hit) {
  if (!hit) return tick;
  if ((__int128)zfo == 1) return (int64_t)((__int128)nxt - 1);
  if ((__int128)zfo == 0) return nxt;
  return 0;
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
static int64_t apply_i128(int64_t zfo, int64_t amt, int64_t L, int64_t lp, int64_t protocol) {
  int64_t absv, sf, f, ain;
  if ((__int128)amt == 0 || (__int128)amt == (__int128)I64MIN) return 0;
  if (!liq_ok_i128(L) || (__int128)L == 0 || !fee_ok_i128(lp) || !fee_ok_i128(protocol) || (__int128)amt > 0) return 0;
  absv = (int64_t)(-(__int128)amt);
  if (!abs_ok_i128(absv)) return 0;
  sf = swapfee_i128(protocol, lp);
  if (!exact_out_ok_i128(sf, amt)) return 0;
  f = fee_amt_i128(absv, sf);
  ain = (int64_t)((__int128)absv - (__int128)f);
  if ((__int128)zfo == 1) return pack_i128(amt, ain);
  if ((__int128)zfo == 0) return pack_i128(ain, amt);
  return 0;
}
static int64_t recon_i128(void) {
  int64_t p;
  if (swapfee_i128(0, 30) != 30) return 0;
  if (swapfee_i128(10, 30) != 40) return 0;
  if (override_i128(32768) != 1) return 0;
  if (override_i128(30) != 0) return 0;
  if (lp_i128(32798, 0) != 30) return 0;
  if (fee_amt_i128(1000, 30) != 3) return 0;
  if (amount_in_i128(1000, 30) != 997) return 0;
  if (proto_i128(40, 10, 996, 4) != 1) return 0;
  if (growth_i128(3, 1000) != 196) return 0;
  if (cross_i128(1000, 500, 1, 1, 1) != 500) return 0;
  p = pack_i128(-1000, 997);
  if (p != PACK_ZFO) return 0;
  if (unpack_a0_i128(p) != -1000 || unpack_a1_i128(p) != 997) return 0;
  if (apply_i128(1, -1000, 1000, 30, 0) != p) return 0;
  return 1;
}
static int64_t swap_gate_i128(void) {
  int64_t p_zfo, p_ofo;
  p_zfo = apply_i128(1, -1000, 1000, 30, 0);
  if (unpack_a0_i128(p_zfo) != -1000 || unpack_a1_i128(p_zfo) != 997) return 0;
  p_ofo = apply_i128(0, -1000, 1000, 30, 0);
  if (unpack_a0_i128(p_ofo) != 997 || unpack_a1_i128(p_ofo) != -1000) return 0;
  if (apply_i128(1, 0, 1000, 30, 0) != 0) return 0;
  if (apply_i128(1, 1000, 1000, 30, 0) != 0) return 0;
  if (exact_out_ok_i128(10000, 1000) != 0) return 0;
  if (dir_i128(1, 256, 256) != 0) return 0;
  if (bound_i128(1, 240) != 0) return 0;
  if (cross_i128(1000, 500, 1, 1, 1) != 500) return 0;
  if (cross_i128(1000, 500, 0, 1, 1) != 1500) return 0;
  return 1;
}
#else
static int64_t fee_ok_i128(int64_t f) { return fee_ok(f); }
static int64_t liq_ok_i128(int64_t L) { return liq_ok(L); }
static int64_t i16_ok_i128(int64_t x) { return i16_ok(x); }
static int64_t abs_ok_i128(int64_t a) { return abs_ok(a); }
static int64_t override_i128(int64_t f) { return override_fn(f); }
static int64_t lp_i128(int64_t raw, int64_t storage) { return lp_fn(raw, storage); }
static int64_t mul_ok_i128(int64_t a, int64_t b) { return mul_ok(a, b); }
static int64_t swapfee_i128(int64_t protocol, int64_t lp) { return swapfee_fn(protocol, lp); }
static int64_t exact_out_ok_i128(int64_t sf, int64_t amt) { return exact_out_ok(sf, amt); }
static int64_t dir_i128(int64_t zfo, int64_t cur, int64_t lim) { return dir_fn(zfo, cur, lim); }
static int64_t bound_i128(int64_t zfo, int64_t lim) { return bound_fn(zfo, lim); }
static int64_t ceil_div_i128(int64_t n, int64_t d) { return ceil_div(n, d); }
static int64_t fee_amt_i128(int64_t absv, int64_t sf) { return fee_amt(absv, sf); }
static int64_t amount_in_i128(int64_t absv, int64_t sf) { return amount_in(absv, sf); }
static int64_t proto_i128(int64_t sf, int64_t protocol, int64_t ain, int64_t fee) { return proto_fn(sf, protocol, ain, fee); }
static int64_t growth_i128(int64_t fee, int64_t L) { return growth_fn(fee, L); }
static int64_t add_i128(int64_t L, int64_t d) { return add_fn(L, d); }
static int64_t cross_i128(int64_t L, int64_t net, int64_t zfo, int64_t hit, int64_t init) { return cross_fn(L, net, zfo, hit, init); }
static int64_t tick_i128(int64_t tick, int64_t nxt, int64_t zfo, int64_t hit) { return tick_fn(tick, nxt, zfo, hit); }
static int64_t pack_i128(int64_t a0, int64_t a1) { return pack_fn(a0, a1); }
static int64_t unpack_a0_i128(int64_t p) { return unpack_a0(p); }
static int64_t unpack_a1_i128(int64_t p) { return unpack_a1(p); }
static int64_t apply_i128(int64_t zfo, int64_t amt, int64_t L, int64_t lp, int64_t protocol) { return apply_fn(zfo, amt, L, lp, protocol); }
static int64_t recon_i128(void) { return recon(); }
static int64_t swap_gate_i128(void) { return swap_gate(); }
#endif

static int selftest(void) {
  if (swapfee_fn(0, 30) != 30) return 1;
  if (swapfee_fn(10, 30) != 40) return 1;
  if (override_fn(32768) != 1) return 1;
  if (override_fn(30) != 0) return 1;
  if (lp_fn(32798, 0) != 30) return 1;
  if (exact_out_ok(10000, 1000) != 0) return 1;
  if (exact_out_ok(10000, -1000) != 1) return 1;
  if (dir_fn(1, 256, 255) != 1) return 1;
  if (dir_fn(1, 256, 256) != 0) return 1;
  if (bound_fn(1, 241) != 1) return 1;
  if (bound_fn(1, 240) != 0) return 1;
  if (fee_amt(1000, 30) != 3) return 1;
  if (amount_in(1000, 30) != 997) return 1;
  if (proto_fn(40, 10, 996, 4) != 1) return 1;
  if (growth_fn(3, 1000) != 196) return 1;
  if (cross_fn(1000, 500, 1, 1, 1) != 500) return 1;
  if (apply_fn(1, -1000, 1000, 30, 0) != PACK_ZFO) return 1;
  if (apply_fn(0, -1000, 1000, 30, 0) != PACK_OFO) return 1;
  if (apply_fn(1, -1000, 1000, 30, 10) != PACK_PROTO) return 1;
  if (apply_fn(1, 0, 1000, 30, 0) != 0) return 1;
  if (apply_fn(1, -1000, WAD, 30, 0) != 0) return 1;
  if (apply_fn(1, I64MIN, 1000, 30, 0) != 0) return 1;
  if (pack_fn(WAD, 0) != 0) return 1;
  if (add_fn(100, -1000) != 0) return 1;
  if (apply_i128(1, -1000, 1000, 30, 0) != PACK_ZFO) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (swap_gate() != 1 || swap_gate_i128() != 1) return 1;
  (void)I64MAX;
  (void)fee_ok_i128;
  (void)liq_ok_i128;
  (void)i16_ok_i128;
  (void)abs_ok_i128;
  (void)mul_ok_i128;
  (void)ceil_div_i128;
  (void)amount_in_i128;
  (void)add_i128;
  (void)tick_i128;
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
  if (strcmp(kind, "override") == 0)
    out = use_i128 ? override_i128(a[0]) : override_fn(a[0]);
  else if (strcmp(kind, "lp") == 0)
    out = use_i128 ? lp_i128(a[0], a[1]) : lp_fn(a[0], a[1]);
  else if (strcmp(kind, "swapfee") == 0)
    out = use_i128 ? swapfee_i128(a[0], a[1]) : swapfee_fn(a[0], a[1]);
  else if (strcmp(kind, "exact_out_ok") == 0)
    out = use_i128 ? exact_out_ok_i128(a[0], a[1]) : exact_out_ok(a[0], a[1]);
  else if (strcmp(kind, "dir") == 0)
    out = use_i128 ? dir_i128(a[0], a[1], a[2]) : dir_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "bound") == 0)
    out = use_i128 ? bound_i128(a[0], a[1]) : bound_fn(a[0], a[1]);
  else if (strcmp(kind, "fee_amt") == 0)
    out = use_i128 ? fee_amt_i128(a[0], a[1]) : fee_amt(a[0], a[1]);
  else if (strcmp(kind, "amount_in") == 0)
    out = use_i128 ? amount_in_i128(a[0], a[1]) : amount_in(a[0], a[1]);
  else if (strcmp(kind, "proto") == 0)
    out = use_i128 ? proto_i128(a[0], a[1], a[2], a[3]) : proto_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "growth") == 0)
    out = use_i128 ? growth_i128(a[0], a[1]) : growth_fn(a[0], a[1]);
  else if (strcmp(kind, "add") == 0)
    out = use_i128 ? add_i128(a[0], a[1]) : add_fn(a[0], a[1]);
  else if (strcmp(kind, "cross") == 0)
    out = use_i128 ? cross_i128(a[0], a[1], a[2], a[3], a[4]) : cross_fn(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "tick") == 0)
    out = use_i128 ? tick_i128(a[0], a[1], a[2], a[3]) : tick_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "pack") == 0)
    out = use_i128 ? pack_i128(a[0], a[1]) : pack_fn(a[0], a[1]);
  else if (strcmp(kind, "unpack_a0") == 0)
    out = use_i128 ? unpack_a0_i128(a[0]) : unpack_a0(a[0]);
  else if (strcmp(kind, "unpack_a1") == 0)
    out = use_i128 ? unpack_a1_i128(a[0]) : unpack_a1(a[0]);
  else if (strcmp(kind, "apply") == 0)
    out = use_i128 ? apply_i128(a[0], a[1], a[2], a[3], a[4]) : apply_fn(a[0], a[1], a[2], a[3], a[4]);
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
