/* Independent C11 oracle for Morpho Blue supply leftover.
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
static const int64_t HOST_WAD = 1000000000000000000LL;

static int64_t amt_ok(int64_t a) { return a >= 0 && a <= 65535; }
static int64_t created_fn(int64_t last) {
  if (!amt_ok(last)) return 0;
  return last != 0;
}
static int64_t exactly_fn(int64_t assets, int64_t shares) {
  if (!amt_ok(assets) || !amt_ok(shares)) return 0;
  return (assets == 0) != (shares == 0);
}
static int64_t onb_fn(int64_t onb) {
  if (!amt_ok(onb)) return 0;
  return onb != 0;
}
static int64_t shares_down(int64_t assets, int64_t tsa, int64_t tss) {
  int64_t sh;
  if (!amt_ok(assets) || !amt_ok(tsa) || !amt_ok(tss) || tsa == 0) return 0;
  sh = (assets * tss) / tsa;
  if (!amt_ok(sh)) return 0;
  return sh;
}
static int64_t assets_up(int64_t shares, int64_t tsa, int64_t tss) {
  int64_t ast;
  if (!amt_ok(shares) || !amt_ok(tsa) || !amt_ok(tss) || tss == 0) return 0;
  ast = (shares * tsa + tss - 1) / tss;
  if (!amt_ok(ast)) return 0;
  return ast;
}
static int64_t ok_fn(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  int64_t sh, ast;
  if (!amt_ok(last) || !amt_ok(assets) || !amt_ok(shares) || !amt_ok(onb) || !amt_ok(tsa) || !amt_ok(tss))
    return 0;
  if (!created_fn(last) || !exactly_fn(assets, shares) || !onb_fn(onb)) return 0;
  if (assets > 0) {
    if (tsa == 0) return 0;
    sh = (assets * tss) / tsa;
    if (!amt_ok(sh) || tsa + assets > 65535 || tss + sh > 65535) return 0;
    return 1;
  }
  if (tss == 0) return 0;
  ast = (shares * tsa + tss - 1) / tss;
  if (!amt_ok(ast) || tsa + ast > 65535 || tss + shares > 65535) return 0;
  return 1;
}
static int64_t out_shares(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  if (!ok_fn(last, assets, shares, onb, tsa, tss)) return 0;
  if (assets > 0) return (assets * tss) / tsa;
  return shares;
}
static int64_t out_assets(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  if (!ok_fn(last, assets, shares, onb, tsa, tss)) return 0;
  if (assets > 0) return assets;
  return (shares * tsa + tss - 1) / tss;
}
static int64_t next_tsa(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  if (!ok_fn(last, assets, shares, onb, tsa, tss)) return 0;
  return tsa + out_assets(last, assets, shares, onb, tsa, tss);
}
static int64_t next_tss(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  if (!ok_fn(last, assets, shares, onb, tsa, tss)) return 0;
  return tss + out_shares(last, assets, shares, onb, tsa, tss);
}
static int64_t next_pos(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss, int64_t pos) {
  int64_t sh;
  if (!amt_ok(pos) || !ok_fn(last, assets, shares, onb, tsa, tss)) return 0;
  sh = out_shares(last, assets, shares, onb, tsa, tss);
  if (pos + sh > 65535) return 0;
  return pos + sh;
}
static int64_t recon(void) {
  if (created_fn(0) != 0) return 0;
  if (created_fn(1) != 1) return 0;
  if (exactly_fn(1000, 0) != 1) return 0;
  if (exactly_fn(0, 1000) != 1) return 0;
  if (exactly_fn(1000, 1000) != 0) return 0;
  if (exactly_fn(0, 0) != 0) return 0;
  if (onb_fn(0) != 0) return 0;
  if (onb_fn(1) != 1) return 0;
  if (shares_down(1000, 20000, 20000) != 1000) return 0;
  if (shares_down(1000, 20000, 10000) != 500) return 0;
  if (shares_down(1, 20000, 3000) != 0) return 0;
  if (assets_up(1000, 20000, 20000) != 1000) return 0;
  if (assets_up(1000, 20000, 10000) != 2000) return 0;
  if (assets_up(1, 20000, 3000) != 7) return 0;
  if (ok_fn(0, 1000, 0, 1, 20000, 20000) != 0) return 0;
  if (ok_fn(1, 1000, 1000, 1, 20000, 20000) != 0) return 0;
  if (ok_fn(1, 1000, 0, 0, 20000, 20000) != 0) return 0;
  if (ok_fn(1, 1000, 0, 1, 0, 0) != 0) return 0;
  if (ok_fn(1, 1000, 0, 1, 20000, 20000) != 1) return 0;
  if (ok_fn(1, 0, 1000, 1, 20000, 20000) != 1) return 0;
  if (next_tsa(1, 1000, 0, 1, 20000, 20000) != 21000) return 0;
  if (next_tss(1, 1000, 0, 1, 20000, 20000) != 21000) return 0;
  if (next_pos(1, 1000, 0, 1, 20000, 20000, 0) != 1000) return 0;
  if (next_tsa(1, 0, 1000, 1, 20000, 20000) != 21000) return 0;
  if (next_tss(1, 0, 1000, 1, 20000, 20000) != 21000) return 0;
  if (next_tsa(1, 1, 0, 1, 20000, 3000) != 20001) return 0;
  if (next_tss(1, 1, 0, 1, 20000, 3000) != 3000) return 0;
  if (next_pos(1, 1, 0, 1, 20000, 3000, 0) != 0) return 0;
  return 1;
}
static int64_t sup_gate(void) {
  if (next_tsa(1, 1000, 0, 1, 20000, 20000) != 21000) return 0;
  if (next_tss(1, 1000, 0, 1, 20000, 20000) != 21000) return 0;
  if (next_tsa(1, 0, 1000, 1, 20000, 20000) != 21000) return 0;
  if (next_tsa(1, 1000, 0, 1, 20000, 10000) != 21000) return 0;
  if (next_tss(1, 1000, 0, 1, 20000, 10000) != 10500) return 0;
  if (next_tsa(1, 1, 0, 1, 20000, 3000) != 20001) return 0;
  if (next_tss(1, 1, 0, 1, 20000, 3000) != 3000) return 0;
  if (ok_fn(0, 1000, 0, 1, 20000, 20000) != 0) return 0;
  if (ok_fn(1, 1000, 1000, 1, 20000, 20000) != 0) return 0;
  if (ok_fn(1, 1000, 0, 1, 0, 0) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t amt_ok_i128(int64_t a) { return (__int128)a >= 0 && (__int128)a <= 65535; }
static int64_t created_i128(int64_t last) {
  if (!amt_ok_i128(last)) return 0;
  return (__int128)last != 0;
}
static int64_t exactly_i128(int64_t assets, int64_t shares) {
  if (!amt_ok_i128(assets) || !amt_ok_i128(shares)) return 0;
  return ((__int128)assets == 0) != ((__int128)shares == 0);
}
static int64_t onb_i128(int64_t onb) {
  if (!amt_ok_i128(onb)) return 0;
  return (__int128)onb != 0;
}
static int64_t shares_down_i128(int64_t assets, int64_t tsa, int64_t tss) {
  __int128 sh;
  if (!amt_ok_i128(assets) || !amt_ok_i128(tsa) || !amt_ok_i128(tss) || tsa == 0) return 0;
  sh = ((__int128)assets * (__int128)tss) / (__int128)tsa;
  if (sh < 0 || sh > 65535) return 0;
  return (int64_t)sh;
}
static int64_t assets_up_i128(int64_t shares, int64_t tsa, int64_t tss) {
  __int128 ast;
  if (!amt_ok_i128(shares) || !amt_ok_i128(tsa) || !amt_ok_i128(tss) || tss == 0) return 0;
  ast = ((__int128)shares * (__int128)tsa + (__int128)tss - 1) / (__int128)tss;
  if (ast < 0 || ast > 65535) return 0;
  return (int64_t)ast;
}
static int64_t ok_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  __int128 sh, ast;
  if (!amt_ok_i128(last) || !amt_ok_i128(assets) || !amt_ok_i128(shares) || !amt_ok_i128(onb) ||
      !amt_ok_i128(tsa) || !amt_ok_i128(tss))
    return 0;
  if (!created_i128(last) || !exactly_i128(assets, shares) || !onb_i128(onb)) return 0;
  if (assets > 0) {
    if (tsa == 0) return 0;
    sh = ((__int128)assets * (__int128)tss) / (__int128)tsa;
    if (sh < 0 || sh > 65535 || (__int128)tsa + (__int128)assets > 65535 || (__int128)tss + sh > 65535)
      return 0;
    return 1;
  }
  if (tss == 0) return 0;
  ast = ((__int128)shares * (__int128)tsa + (__int128)tss - 1) / (__int128)tss;
  if (ast < 0 || ast > 65535 || (__int128)tsa + ast > 65535 || (__int128)tss + (__int128)shares > 65535)
    return 0;
  return 1;
}
static int64_t out_shares_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  if (!ok_i128(last, assets, shares, onb, tsa, tss)) return 0;
  if (assets > 0) return (int64_t)(((__int128)assets * (__int128)tss) / (__int128)tsa);
  return shares;
}
static int64_t out_assets_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  if (!ok_i128(last, assets, shares, onb, tsa, tss)) return 0;
  if (assets > 0) return assets;
  return (int64_t)(((__int128)shares * (__int128)tsa + (__int128)tss - 1) / (__int128)tss);
}
static int64_t next_tsa_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  if (!ok_i128(last, assets, shares, onb, tsa, tss)) return 0;
  return tsa + out_assets_i128(last, assets, shares, onb, tsa, tss);
}
static int64_t next_tss_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  if (!ok_i128(last, assets, shares, onb, tsa, tss)) return 0;
  return tss + out_shares_i128(last, assets, shares, onb, tsa, tss);
}
static int64_t next_pos_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss, int64_t pos) {
  int64_t sh;
  if (!amt_ok_i128(pos) || !ok_i128(last, assets, shares, onb, tsa, tss)) return 0;
  sh = out_shares_i128(last, assets, shares, onb, tsa, tss);
  if ((__int128)pos + (__int128)sh > 65535) return 0;
  return pos + sh;
}
static int64_t recon_i128(void) {
  if (created_i128(0) != 0) return 0;
  if (created_i128(1) != 1) return 0;
  if (exactly_i128(1000, 0) != 1) return 0;
  if (exactly_i128(0, 1000) != 1) return 0;
  if (exactly_i128(1000, 1000) != 0) return 0;
  if (exactly_i128(0, 0) != 0) return 0;
  if (onb_i128(0) != 0) return 0;
  if (onb_i128(1) != 1) return 0;
  if (shares_down_i128(1000, 20000, 20000) != 1000) return 0;
  if (shares_down_i128(1000, 20000, 10000) != 500) return 0;
  if (shares_down_i128(1, 20000, 3000) != 0) return 0;
  if (assets_up_i128(1000, 20000, 20000) != 1000) return 0;
  if (assets_up_i128(1000, 20000, 10000) != 2000) return 0;
  if (assets_up_i128(1, 20000, 3000) != 7) return 0;
  if (ok_i128(0, 1000, 0, 1, 20000, 20000) != 0) return 0;
  if (ok_i128(1, 1000, 1000, 1, 20000, 20000) != 0) return 0;
  if (ok_i128(1, 1000, 0, 0, 20000, 20000) != 0) return 0;
  if (ok_i128(1, 1000, 0, 1, 0, 0) != 0) return 0;
  if (ok_i128(1, 1000, 0, 1, 20000, 20000) != 1) return 0;
  if (ok_i128(1, 0, 1000, 1, 20000, 20000) != 1) return 0;
  if (next_tsa_i128(1, 1000, 0, 1, 20000, 20000) != 21000) return 0;
  if (next_tss_i128(1, 1000, 0, 1, 20000, 20000) != 21000) return 0;
  if (next_pos_i128(1, 1000, 0, 1, 20000, 20000, 0) != 1000) return 0;
  if (next_tsa_i128(1, 0, 1000, 1, 20000, 20000) != 21000) return 0;
  if (next_tss_i128(1, 0, 1000, 1, 20000, 20000) != 21000) return 0;
  if (next_tsa_i128(1, 1, 0, 1, 20000, 3000) != 20001) return 0;
  if (next_tss_i128(1, 1, 0, 1, 20000, 3000) != 3000) return 0;
  if (next_pos_i128(1, 1, 0, 1, 20000, 3000, 0) != 0) return 0;
  return 1;
}
static int64_t sup_gate_i128(void) {
  if (next_tsa_i128(1, 1000, 0, 1, 20000, 20000) != 21000) return 0;
  if (next_tss_i128(1, 1000, 0, 1, 20000, 20000) != 21000) return 0;
  if (next_tsa_i128(1, 0, 1000, 1, 20000, 20000) != 21000) return 0;
  if (next_tsa_i128(1, 1000, 0, 1, 20000, 10000) != 21000) return 0;
  if (next_tss_i128(1, 1000, 0, 1, 20000, 10000) != 10500) return 0;
  if (next_tsa_i128(1, 1, 0, 1, 20000, 3000) != 20001) return 0;
  if (next_tss_i128(1, 1, 0, 1, 20000, 3000) != 3000) return 0;
  if (ok_i128(0, 1000, 0, 1, 20000, 20000) != 0) return 0;
  if (ok_i128(1, 1000, 1000, 1, 20000, 20000) != 0) return 0;
  if (ok_i128(1, 1000, 0, 1, 0, 0) != 0) return 0;
  return 1;
}
#else
static int64_t amt_ok_i128(int64_t a) { return amt_ok(a); }
static int64_t created_i128(int64_t last) { return created_fn(last); }
static int64_t exactly_i128(int64_t assets, int64_t shares) { return exactly_fn(assets, shares); }
static int64_t onb_i128(int64_t onb) { return onb_fn(onb); }
static int64_t shares_down_i128(int64_t assets, int64_t tsa, int64_t tss) { return shares_down(assets, tsa, tss); }
static int64_t assets_up_i128(int64_t shares, int64_t tsa, int64_t tss) { return assets_up(shares, tsa, tss); }
static int64_t ok_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  return ok_fn(last, assets, shares, onb, tsa, tss);
}
static int64_t out_shares_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  return out_shares(last, assets, shares, onb, tsa, tss);
}
static int64_t out_assets_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  return out_assets(last, assets, shares, onb, tsa, tss);
}
static int64_t next_tsa_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  return next_tsa(last, assets, shares, onb, tsa, tss);
}
static int64_t next_tss_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss) {
  return next_tss(last, assets, shares, onb, tsa, tss);
}
static int64_t next_pos_i128(int64_t last, int64_t assets, int64_t shares, int64_t onb, int64_t tsa, int64_t tss, int64_t pos) {
  return next_pos(last, assets, shares, onb, tsa, tss, pos);
}
static int64_t recon_i128(void) { return recon(); }
static int64_t sup_gate_i128(void) { return sup_gate(); }
#endif

static int selftest(void) {
  if (created_fn(0) != 0) return 1;
  if (created_fn(1) != 1) return 1;
  if (exactly_fn(1000, 0) != 1) return 1;
  if (exactly_fn(0, 1000) != 1) return 1;
  if (exactly_fn(1000, 1000) != 0) return 1;
  if (exactly_fn(0, 0) != 0) return 1;
  if (onb_fn(0) != 0) return 1;
  if (onb_fn(1) != 1) return 1;
  if (shares_down(1000, 20000, 20000) != 1000) return 1;
  if (shares_down(1000, 20000, 10000) != 500) return 1;
  if (shares_down(1, 20000, 3000) != 0) return 1;
  if (assets_up(1000, 20000, 20000) != 1000) return 1;
  if (assets_up(1000, 20000, 10000) != 2000) return 1;
  if (assets_up(1, 20000, 3000) != 7) return 1;
  if (ok_fn(1, 1000, 0, 1, 20000, 20000) != 1) return 1;
  if (ok_fn(1, 0, 1000, 1, 20000, 20000) != 1) return 1;
  if (ok_fn(0, 1000, 0, 1, 20000, 20000) != 0) return 1;
  if (ok_fn(1, 1000, 1000, 1, 20000, 20000) != 0) return 1;
  if (ok_fn(1, 1000, 0, 0, 20000, 20000) != 0) return 1;
  if (ok_fn(1, 1000, 0, 1, 0, 0) != 0) return 1;
  if (next_tsa(1, 1000, 0, 1, 20000, 20000) != 21000) return 1;
  if (next_tss(1, 1000, 0, 1, 20000, 20000) != 21000) return 1;
  if (next_pos(1, 1000, 0, 1, 20000, 20000, 0) != 1000) return 1;
  if (next_tsa(1, 0, 1000, 1, 20000, 20000) != 21000) return 1;
  if (next_tss(1, 0, 1000, 1, 20000, 20000) != 21000) return 1;
  if (next_tsa(1, 1000, 0, 1, 20000, 10000) != 21000) return 1;
  if (next_tss(1, 1000, 0, 1, 20000, 10000) != 10500) return 1;
  if (next_tsa(1, 1, 0, 1, 20000, 3000) != 20001) return 1;
  if (next_tss(1, 1, 0, 1, 20000, 3000) != 3000) return 1;
  if (next_pos(1, 1, 0, 1, 20000, 3000, 0) != 0) return 1;
  if (ok_fn(1, HOST_WAD, 0, 1, 20000, 20000) != 0) return 1;
  if (created_fn(I64MIN) != 0) return 1;
  if (ok_fn(I64MIN, 1000, 0, 1, 20000, 20000) != 0) return 1;
  if (next_tsa(1, HOST_WAD, 0, 1, 20000, 20000) != 0) return 1;
  if (next_tsa_i128(1, 1000, 0, 1, 20000, 20000) != 21000) return 1;
  if (next_tss_i128(1, 1000, 0, 1, 20000, 10000) != 10500) return 1;
  if (next_pos_i128(1, 1, 0, 1, 20000, 3000, 0) != 0) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (sup_gate() != 1 || sup_gate_i128() != 1) return 1;
  (void)I64MAX;
  (void)amt_ok_i128;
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
  if (strcmp(kind, "amt_ok") == 0)
    out = use_i128 ? amt_ok_i128(a[0]) : amt_ok(a[0]);
  else if (strcmp(kind, "created") == 0)
    out = use_i128 ? created_i128(a[0]) : created_fn(a[0]);
  else if (strcmp(kind, "exactly") == 0)
    out = use_i128 ? exactly_i128(a[0], a[1]) : exactly_fn(a[0], a[1]);
  else if (strcmp(kind, "onb") == 0)
    out = use_i128 ? onb_i128(a[0]) : onb_fn(a[0]);
  else if (strcmp(kind, "shares_down") == 0)
    out = use_i128 ? shares_down_i128(a[0], a[1], a[2]) : shares_down(a[0], a[1], a[2]);
  else if (strcmp(kind, "assets_up") == 0)
    out = use_i128 ? assets_up_i128(a[0], a[1], a[2]) : assets_up(a[0], a[1], a[2]);
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1], a[2], a[3], a[4], a[5]) : ok_fn(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "out_shares") == 0)
    out = use_i128 ? out_shares_i128(a[0], a[1], a[2], a[3], a[4], a[5])
                   : out_shares(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "out_assets") == 0)
    out = use_i128 ? out_assets_i128(a[0], a[1], a[2], a[3], a[4], a[5])
                   : out_assets(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "next_tsa") == 0)
    out = use_i128 ? next_tsa_i128(a[0], a[1], a[2], a[3], a[4], a[5])
                   : next_tsa(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "next_tss") == 0)
    out = use_i128 ? next_tss_i128(a[0], a[1], a[2], a[3], a[4], a[5])
                   : next_tss(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "next_pos") == 0)
    out = use_i128 ? next_pos_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6])
                   : next_pos(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "sup_gate") == 0)
    out = use_i128 ? sup_gate_i128() : sup_gate();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
