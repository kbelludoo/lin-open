/* Pointer-free C kernel: Uniswap v4 Pool.swap leftover (experimental 64-bit scale).
 * Eligible for lin_from_c. No pointers, no wide ints, no asm.
 */
int sw_fee_ok(int f) {
  if (f < 0) { return 0; }
  if (f > 10000) { return 0; }
  return 1;
}

int sw_liq_ok(int L) {
  if (L < 0) { return 0; }
  if (L > 65535) { return 0; }
  return 1;
}

int sw_i16_ok(int x) {
  if (x < (0 - 32768)) { return 0; }
  if (x > 32767) { return 0; }
  return 1;
}

int sw_abs_ok(int a) {
  if (a <= 0) { return 0; }
  if (a > 65535) { return 0; }
  return 1;
}

int sw_override(int f) {
  if (f < 32768) { return 0; }
  return 1;
}

int sw_lp(int raw, int storage) {
  int lp;
  if (raw >= 32768) {
    lp = raw - 32768;
    if (sw_fee_ok(lp) == 0) { return 0; }
    return lp;
  }
  if (sw_fee_ok(storage) == 0) { return 0; }
  return storage;
}

int sw_mul_ok(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (b == 0) { return 1; }
  if (a > (9223372036854775807 / b)) { return 0; }
  return 1;
}

int sw_swapfee(int protocol, int lp) {
  int prod;
  if (sw_fee_ok(protocol) == 0) { return 0; }
  if (sw_fee_ok(lp) == 0) { return 0; }
  if (protocol == 0) { return lp; }
  if (sw_mul_ok(protocol, lp) == 0) { return 0; }
  prod = protocol * lp;
  return (protocol + lp) - (prod / 10000);
}

int sw_exact_out_ok(int sf, int amt) {
  if (amt > 0) {
    if (sf >= 10000) { return 0; }
  }
  return 1;
}

int sw_dir(int zfo, int cur, int lim) {
  if (zfo == 1) {
    if (lim < cur) { return 1; }
    return 0;
  }
  if (zfo == 0) {
    if (lim > cur) { return 1; }
    return 0;
  }
  return 0;
}

int sw_bound(int zfo, int lim) {
  if (zfo == 1) {
    if (lim > 240) { return 1; }
    return 0;
  }
  if (zfo == 0) {
    if (lim < 272) { return 1; }
    return 0;
  }
  return 0;
}

int sw_ceil_div(int n, int d) {
  int q;
  int r;
  if (d <= 0) { return 0; }
  if (n <= 0) { return 0; }
  q = n / d;
  r = n - (q * d);
  if (r == 0) { return q; }
  return q + 1;
}

int sw_fee_amt(int absv, int sf) {
  if (sw_abs_ok(absv) == 0) { return 0; }
  if (sw_fee_ok(sf) == 0) { return 0; }
  if (sw_mul_ok(absv, sf) == 0) { return 0; }
  return sw_ceil_div(absv * sf, 10000);
}

int sw_amount_in(int absv, int sf) {
  int f;
  if (sw_abs_ok(absv) == 0) { return 0; }
  f = sw_fee_amt(absv, sf);
  if (absv < f) { return 0; }
  return absv - f;
}

int sw_proto(int sf, int protocol, int ain, int fee) {
  int tot;
  if (protocol == 0) { return 0; }
  if (sw_fee_ok(protocol) == 0) { return 0; }
  if (sw_fee_ok(sf) == 0) { return 0; }
  if (ain < 0) { return 0; }
  if (fee < 0) { return 0; }
  if (sf == protocol) { return fee; }
  tot = ain + fee;
  if (tot < ain) { return 0; }
  if (sw_mul_ok(tot, protocol) == 0) { return 0; }
  return (tot * protocol) / 10000;
}

int sw_growth(int fee, int L) {
  if (L <= 0) { return 0; }
  if (fee < 0) { return 0; }
  if (sw_liq_ok(L) == 0) { return 0; }
  if (sw_mul_ok(fee, 65536) == 0) { return 0; }
  return (fee * 65536) / L;
}

int sw_add(int L, int d) {
  int n;
  int minv;
  minv = 0 - 9223372036854775807;
  minv = minv - 1;
  if (sw_liq_ok(L) == 0) { return 0; }
  if (d == minv) { return 0; }
  if (d == 0) { return L; }
  if (d > 0) {
    if (sw_liq_ok(d) == 0) { return 0; }
    n = L + d;
    if (n < L) { return 0; }
    if (sw_liq_ok(n) == 0) { return 0; }
    return n;
  }
  if (L < (0 - d)) { return 0; }
  return L + d;
}

int sw_cross(int L, int net, int zfo, int hit, int init) {
  if (hit == 0) { return L; }
  if (init == 0) { return L; }
  if (zfo == 1) { return sw_add(L, 0 - net); }
  if (zfo == 0) { return sw_add(L, net); }
  return 0;
}

int sw_tick(int tick, int nxt, int zfo, int hit) {
  if (hit == 0) { return tick; }
  if (zfo == 1) { return nxt - 1; }
  if (zfo == 0) { return nxt; }
  return 0;
}

int sw_pack(int a0, int a1) {
  int t0;
  int t1;
  if (sw_i16_ok(a0) == 0) { return 0; }
  if (sw_i16_ok(a1) == 0) { return 0; }
  if (a0 >= 0) { t0 = a0; } else { t0 = a0 + 65536; }
  if (a1 >= 0) { t1 = a1; } else { t1 = a1 + 65536; }
  return (t0 * 65536) + t1;
}

int sw_unpack_a0(int p) {
  int u;
  if (p < 0) { return 0; }
  u = p / 65536;
  if (u < 32768) { return u; }
  return u - 65536;
}

int sw_unpack_a1(int p) {
  int u;
  if (p < 0) { return 0; }
  u = p - ((p / 65536) * 65536);
  if (u < 32768) { return u; }
  return u - 65536;
}

int sw_apply(int zfo, int amt, int L, int lp, int protocol) {
  int absv;
  int sf;
  int f;
  int ain;
  int minv;
  minv = 0 - 9223372036854775807;
  minv = minv - 1;
  if (amt == 0) { return 0; }
  if (amt == minv) { return 0; }
  if (sw_liq_ok(L) == 0) { return 0; }
  if (L == 0) { return 0; }
  if (sw_fee_ok(lp) == 0) { return 0; }
  if (sw_fee_ok(protocol) == 0) { return 0; }
  if (amt > 0) { return 0; }
  absv = 0 - amt;
  if (sw_abs_ok(absv) == 0) { return 0; }
  sf = sw_swapfee(protocol, lp);
  if (sw_exact_out_ok(sf, amt) == 0) { return 0; }
  f = sw_fee_amt(absv, sf);
  ain = absv - f;
  if (zfo == 1) { return sw_pack(amt, ain); }
  if (zfo == 0) { return sw_pack(ain, amt); }
  return 0;
}

int sw_recon(void) {
  int p;
  if (sw_swapfee(0, 30) != 30) { return 0; }
  if (sw_swapfee(10, 30) != 40) { return 0; }
  if (sw_override(32768) != 1) { return 0; }
  if (sw_override(30) != 0) { return 0; }
  if (sw_lp(32798, 0) != 30) { return 0; }
  if (sw_fee_amt(1000, 30) != 3) { return 0; }
  if (sw_amount_in(1000, 30) != 997) { return 0; }
  if (sw_proto(40, 10, 996, 4) != 1) { return 0; }
  if (sw_growth(3, 1000) != 196) { return 0; }
  if (sw_cross(1000, 500, 1, 1, 1) != 500) { return 0; }
  p = sw_pack(0 - 1000, 997);
  if (p != 4229432293) { return 0; }
  if (sw_unpack_a0(p) != (0 - 1000)) { return 0; }
  if (sw_unpack_a1(p) != 997) { return 0; }
  if (sw_apply(1, 0 - 1000, 1000, 30, 0) != p) { return 0; }
  return 1;
}

int sw_swap_gate(void) {
  int p_zfo;
  int p_ofo;
  p_zfo = sw_apply(1, 0 - 1000, 1000, 30, 0);
  if (sw_unpack_a0(p_zfo) != (0 - 1000)) { return 0; }
  if (sw_unpack_a1(p_zfo) != 997) { return 0; }
  p_ofo = sw_apply(0, 0 - 1000, 1000, 30, 0);
  if (sw_unpack_a0(p_ofo) != 997) { return 0; }
  if (sw_unpack_a1(p_ofo) != (0 - 1000)) { return 0; }
  if (sw_apply(1, 0, 1000, 30, 0) != 0) { return 0; }
  if (sw_apply(1, 1000, 1000, 30, 0) != 0) { return 0; }
  if (sw_exact_out_ok(10000, 1000) != 0) { return 0; }
  if (sw_dir(1, 256, 256) != 0) { return 0; }
  if (sw_bound(1, 240) != 0) { return 0; }
  if (sw_cross(1000, 500, 1, 1, 1) != 500) { return 0; }
  if (sw_cross(1000, 500, 0, 1, 1) != 1500) { return 0; }
  return 1;
}
