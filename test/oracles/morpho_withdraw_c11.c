/* Independent C11 oracle for Morpho Blue withdraw leftover.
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
static int64_t recv_fn(int64_t recv) {
  if (!amt_ok(recv)) return 0;
  return recv != 0;
}
static int64_t auth_fn(int64_t sender, int64_t onb) {
  if (!amt_ok(sender) || !amt_ok(onb) || sender == 0 || onb == 0) return 0;
  return sender == onb;
}
static int64_t shares_up(int64_t assets, int64_t tsa, int64_t tss) {
  int64_t sh;
  if (!amt_ok(assets) || !amt_ok(tsa) || !amt_ok(tss) || tsa == 0) return 0;
  sh = (assets * tss + tsa - 1) / tsa;
  if (!amt_ok(sh)) return 0;
  return sh;
}
static int64_t assets_down(int64_t shares, int64_t tsa, int64_t tss) {
  int64_t ast;
  if (!amt_ok(shares) || !amt_ok(tsa) || !amt_ok(tss) || tss == 0) return 0;
  ast = (shares * tsa) / tss;
  if (!amt_ok(ast)) return 0;
  return ast;
}
static int64_t liq_fn(int64_t tba, int64_t next_tsa) {
  if (!amt_ok(tba) || !amt_ok(next_tsa)) return 0;
  return tba <= next_tsa;
}
static int64_t ok_fn(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                    int64_t tba, int64_t pos) {
  int64_t sh, ast;
  if (!amt_ok(last) || !amt_ok(assets) || !amt_ok(shares) || !amt_ok(recv) || !amt_ok(tsa) || !amt_ok(tss) ||
      !amt_ok(tba) || !amt_ok(pos))
    return 0;
  if (!created_fn(last) || !exactly_fn(assets, shares) || !recv_fn(recv)) return 0;
  if (assets > 0) {
    if (tsa == 0) return 0;
    sh = (assets * tss + tsa - 1) / tsa;
    if (!amt_ok(sh) || tsa < assets || tss < sh || pos < sh || tba > tsa - assets) return 0;
    return 1;
  }
  if (tss == 0) return 0;
  ast = (shares * tsa) / tss;
  if (!amt_ok(ast) || tsa < ast || tss < shares || pos < shares || tba > tsa - ast) return 0;
  return 1;
}
static int64_t out_shares(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                         int64_t tba, int64_t pos) {
  if (!ok_fn(last, assets, shares, recv, tsa, tss, tba, pos)) return 0;
  if (assets > 0) return (assets * tss + tsa - 1) / tsa;
  return shares;
}
static int64_t out_assets(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                         int64_t tba, int64_t pos) {
  if (!ok_fn(last, assets, shares, recv, tsa, tss, tba, pos)) return 0;
  if (assets > 0) return assets;
  return (shares * tsa) / tss;
}
static int64_t next_tsa(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                       int64_t tba, int64_t pos) {
  if (!ok_fn(last, assets, shares, recv, tsa, tss, tba, pos)) return 0;
  return tsa - out_assets(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t next_tss(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                       int64_t tba, int64_t pos) {
  if (!ok_fn(last, assets, shares, recv, tsa, tss, tba, pos)) return 0;
  return tss - out_shares(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t next_pos(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                       int64_t tba, int64_t pos) {
  if (!ok_fn(last, assets, shares, recv, tsa, tss, tba, pos)) return 0;
  return pos - out_shares(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t recon(void) {
  if (created_fn(0) != 0) return 0;
  if (created_fn(1) != 1) return 0;
  if (exactly_fn(1000, 0) != 1) return 0;
  if (exactly_fn(0, 1000) != 1) return 0;
  if (exactly_fn(1000, 1000) != 0) return 0;
  if (exactly_fn(0, 0) != 0) return 0;
  if (recv_fn(0) != 0) return 0;
  if (recv_fn(1) != 1) return 0;
  if (auth_fn(1, 1) != 1) return 0;
  if (auth_fn(1, 2) != 0) return 0;
  if (shares_up(1000, 20000, 20000) != 1000) return 0;
  if (shares_up(1000, 20000, 10000) != 500) return 0;
  if (shares_up(1, 20000, 3000) != 1) return 0;
  if (assets_down(1000, 20000, 20000) != 1000) return 0;
  if (assets_down(1000, 20000, 10000) != 2000) return 0;
  if (assets_down(1, 20000, 3000) != 6) return 0;
  if (liq_fn(19000, 19000) != 1) return 0;
  if (liq_fn(19001, 19000) != 0) return 0;
  if (ok_fn(0, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) return 0;
  if (ok_fn(1, 1000, 1000, 1, 20000, 20000, 0, 1000) != 0) return 0;
  if (ok_fn(1, 1000, 0, 0, 20000, 20000, 0, 1000) != 0) return 0;
  if (ok_fn(1, 1000, 0, 1, 0, 0, 0, 1000) != 0) return 0;
  if (ok_fn(1, 1000, 0, 1, 20000, 20000, 19001, 1000) != 0) return 0;
  if (ok_fn(1, 1000, 0, 1, 20000, 20000, 0, 999) != 0) return 0;
  if (ok_fn(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 1) return 0;
  if (ok_fn(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 1) return 0;
  if (next_tsa(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tss(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_pos(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) return 0;
  if (next_tsa(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tss(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tsa(1, 1, 0, 1, 20000, 3000, 0, 1) != 19999) return 0;
  if (next_tss(1, 1, 0, 1, 20000, 3000, 0, 1) != 2999) return 0;
  if (next_pos(1, 1, 0, 1, 20000, 3000, 0, 1) != 0) return 0;
  return 1;
}
static int64_t wd_gate(void) {
  if (next_tsa(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tss(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tsa(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tsa(1, 1000, 0, 1, 20000, 10000, 0, 1000) != 19000) return 0;
  if (next_tss(1, 1000, 0, 1, 20000, 10000, 0, 1000) != 9500) return 0;
  if (next_tsa(1, 1, 0, 1, 20000, 3000, 0, 1) != 19999) return 0;
  if (next_tss(1, 1, 0, 1, 20000, 3000, 0, 1) != 2999) return 0;
  if (ok_fn(0, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) return 0;
  if (ok_fn(1, 1000, 1000, 1, 20000, 20000, 0, 1000) != 0) return 0;
  if (ok_fn(1, 1000, 0, 1, 20000, 20000, 19001, 1000) != 0) return 0;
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
static int64_t recv_i128(int64_t recv) {
  if (!amt_ok_i128(recv)) return 0;
  return (__int128)recv != 0;
}
static int64_t auth_i128(int64_t sender, int64_t onb) {
  if (!amt_ok_i128(sender) || !amt_ok_i128(onb) || sender == 0 || onb == 0) return 0;
  return (__int128)sender == (__int128)onb;
}
static int64_t shares_up_i128(int64_t assets, int64_t tsa, int64_t tss) {
  __int128 sh;
  if (!amt_ok_i128(assets) || !amt_ok_i128(tsa) || !amt_ok_i128(tss) || tsa == 0) return 0;
  sh = ((__int128)assets * (__int128)tss + (__int128)tsa - 1) / (__int128)tsa;
  if (sh < 0 || sh > 65535) return 0;
  return (int64_t)sh;
}
static int64_t assets_down_i128(int64_t shares, int64_t tsa, int64_t tss) {
  __int128 ast;
  if (!amt_ok_i128(shares) || !amt_ok_i128(tsa) || !amt_ok_i128(tss) || tss == 0) return 0;
  ast = ((__int128)shares * (__int128)tsa) / (__int128)tss;
  if (ast < 0 || ast > 65535) return 0;
  return (int64_t)ast;
}
static int64_t liq_i128(int64_t tba, int64_t next_tsa) {
  if (!amt_ok_i128(tba) || !amt_ok_i128(next_tsa)) return 0;
  return (__int128)tba <= (__int128)next_tsa;
}
static int64_t ok_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                      int64_t tba, int64_t pos) {
  __int128 sh, ast;
  if (!amt_ok_i128(last) || !amt_ok_i128(assets) || !amt_ok_i128(shares) || !amt_ok_i128(recv) ||
      !amt_ok_i128(tsa) || !amt_ok_i128(tss) || !amt_ok_i128(tba) || !amt_ok_i128(pos))
    return 0;
  if (!created_i128(last) || !exactly_i128(assets, shares) || !recv_i128(recv)) return 0;
  if (assets > 0) {
    if (tsa == 0) return 0;
    sh = ((__int128)assets * (__int128)tss + (__int128)tsa - 1) / (__int128)tsa;
    if (sh < 0 || sh > 65535 || (__int128)tsa < (__int128)assets || (__int128)tss < sh || (__int128)pos < sh ||
        (__int128)tba > (__int128)tsa - (__int128)assets)
      return 0;
    return 1;
  }
  if (tss == 0) return 0;
  ast = ((__int128)shares * (__int128)tsa) / (__int128)tss;
  if (ast < 0 || ast > 65535 || (__int128)tsa < ast || (__int128)tss < (__int128)shares ||
      (__int128)pos < (__int128)shares || (__int128)tba > (__int128)tsa - ast)
    return 0;
  return 1;
}
static int64_t out_shares_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                              int64_t tba, int64_t pos) {
  if (!ok_i128(last, assets, shares, recv, tsa, tss, tba, pos)) return 0;
  if (assets > 0)
    return (int64_t)(((__int128)assets * (__int128)tss + (__int128)tsa - 1) / (__int128)tsa);
  return shares;
}
static int64_t out_assets_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                              int64_t tba, int64_t pos) {
  if (!ok_i128(last, assets, shares, recv, tsa, tss, tba, pos)) return 0;
  if (assets > 0) return assets;
  return (int64_t)(((__int128)shares * (__int128)tsa) / (__int128)tss);
}
static int64_t next_tsa_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                            int64_t tba, int64_t pos) {
  if (!ok_i128(last, assets, shares, recv, tsa, tss, tba, pos)) return 0;
  return tsa - out_assets_i128(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t next_tss_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                            int64_t tba, int64_t pos) {
  if (!ok_i128(last, assets, shares, recv, tsa, tss, tba, pos)) return 0;
  return tss - out_shares_i128(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t next_pos_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                            int64_t tba, int64_t pos) {
  if (!ok_i128(last, assets, shares, recv, tsa, tss, tba, pos)) return 0;
  return pos - out_shares_i128(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t recon_i128(void) {
  if (created_i128(0) != 0) return 0;
  if (created_i128(1) != 1) return 0;
  if (exactly_i128(1000, 0) != 1) return 0;
  if (exactly_i128(0, 1000) != 1) return 0;
  if (exactly_i128(1000, 1000) != 0) return 0;
  if (exactly_i128(0, 0) != 0) return 0;
  if (recv_i128(0) != 0) return 0;
  if (recv_i128(1) != 1) return 0;
  if (auth_i128(1, 1) != 1) return 0;
  if (auth_i128(1, 2) != 0) return 0;
  if (shares_up_i128(1000, 20000, 20000) != 1000) return 0;
  if (shares_up_i128(1000, 20000, 10000) != 500) return 0;
  if (shares_up_i128(1, 20000, 3000) != 1) return 0;
  if (assets_down_i128(1000, 20000, 20000) != 1000) return 0;
  if (assets_down_i128(1000, 20000, 10000) != 2000) return 0;
  if (assets_down_i128(1, 20000, 3000) != 6) return 0;
  if (liq_i128(19000, 19000) != 1) return 0;
  if (liq_i128(19001, 19000) != 0) return 0;
  if (ok_i128(0, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) return 0;
  if (ok_i128(1, 1000, 1000, 1, 20000, 20000, 0, 1000) != 0) return 0;
  if (ok_i128(1, 1000, 0, 0, 20000, 20000, 0, 1000) != 0) return 0;
  if (ok_i128(1, 1000, 0, 1, 0, 0, 0, 1000) != 0) return 0;
  if (ok_i128(1, 1000, 0, 1, 20000, 20000, 19001, 1000) != 0) return 0;
  if (ok_i128(1, 1000, 0, 1, 20000, 20000, 0, 999) != 0) return 0;
  if (ok_i128(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 1) return 0;
  if (ok_i128(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 1) return 0;
  if (next_tsa_i128(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tss_i128(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_pos_i128(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) return 0;
  if (next_tsa_i128(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tss_i128(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tsa_i128(1, 1, 0, 1, 20000, 3000, 0, 1) != 19999) return 0;
  if (next_tss_i128(1, 1, 0, 1, 20000, 3000, 0, 1) != 2999) return 0;
  if (next_pos_i128(1, 1, 0, 1, 20000, 3000, 0, 1) != 0) return 0;
  return 1;
}
static int64_t wd_gate_i128(void) {
  if (next_tsa_i128(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tss_i128(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tsa_i128(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) return 0;
  if (next_tsa_i128(1, 1000, 0, 1, 20000, 10000, 0, 1000) != 19000) return 0;
  if (next_tss_i128(1, 1000, 0, 1, 20000, 10000, 0, 1000) != 9500) return 0;
  if (next_tsa_i128(1, 1, 0, 1, 20000, 3000, 0, 1) != 19999) return 0;
  if (next_tss_i128(1, 1, 0, 1, 20000, 3000, 0, 1) != 2999) return 0;
  if (ok_i128(0, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) return 0;
  if (ok_i128(1, 1000, 1000, 1, 20000, 20000, 0, 1000) != 0) return 0;
  if (ok_i128(1, 1000, 0, 1, 20000, 20000, 19001, 1000) != 0) return 0;
  return 1;
}
#else
static int64_t amt_ok_i128(int64_t a) { return amt_ok(a); }
static int64_t created_i128(int64_t last) { return created_fn(last); }
static int64_t exactly_i128(int64_t assets, int64_t shares) { return exactly_fn(assets, shares); }
static int64_t recv_i128(int64_t recv) { return recv_fn(recv); }
static int64_t auth_i128(int64_t sender, int64_t onb) { return auth_fn(sender, onb); }
static int64_t shares_up_i128(int64_t assets, int64_t tsa, int64_t tss) { return shares_up(assets, tsa, tss); }
static int64_t assets_down_i128(int64_t shares, int64_t tsa, int64_t tss) { return assets_down(shares, tsa, tss); }
static int64_t liq_i128(int64_t tba, int64_t next_tsa) { return liq_fn(tba, next_tsa); }
static int64_t ok_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                      int64_t tba, int64_t pos) {
  return ok_fn(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t out_shares_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                              int64_t tba, int64_t pos) {
  return out_shares(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t out_assets_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                              int64_t tba, int64_t pos) {
  return out_assets(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t next_tsa_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                            int64_t tba, int64_t pos) {
  return next_tsa(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t next_tss_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                            int64_t tba, int64_t pos) {
  return next_tss(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t next_pos_i128(int64_t last, int64_t assets, int64_t shares, int64_t recv, int64_t tsa, int64_t tss,
                            int64_t tba, int64_t pos) {
  return next_pos(last, assets, shares, recv, tsa, tss, tba, pos);
}
static int64_t recon_i128(void) { return recon(); }
static int64_t wd_gate_i128(void) { return wd_gate(); }
#endif

static int selftest(void) {
  if (created_fn(0) != 0) return 1;
  if (created_fn(1) != 1) return 1;
  if (exactly_fn(1000, 0) != 1) return 1;
  if (exactly_fn(0, 1000) != 1) return 1;
  if (exactly_fn(1000, 1000) != 0) return 1;
  if (exactly_fn(0, 0) != 0) return 1;
  if (recv_fn(0) != 0) return 1;
  if (recv_fn(1) != 1) return 1;
  if (auth_fn(1, 1) != 1) return 1;
  if (auth_fn(1, 2) != 0) return 1;
  if (shares_up(1000, 20000, 20000) != 1000) return 1;
  if (shares_up(1000, 20000, 10000) != 500) return 1;
  if (shares_up(1, 20000, 3000) != 1) return 1;
  if (assets_down(1000, 20000, 20000) != 1000) return 1;
  if (assets_down(1000, 20000, 10000) != 2000) return 1;
  if (assets_down(1, 20000, 3000) != 6) return 1;
  if (liq_fn(19000, 19000) != 1) return 1;
  if (liq_fn(19001, 19000) != 0) return 1;
  if (ok_fn(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 1) return 1;
  if (ok_fn(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 1) return 1;
  if (ok_fn(0, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) return 1;
  if (ok_fn(1, 1000, 1000, 1, 20000, 20000, 0, 1000) != 0) return 1;
  if (ok_fn(1, 1000, 0, 0, 20000, 20000, 0, 1000) != 0) return 1;
  if (ok_fn(1, 1000, 0, 1, 0, 0, 0, 1000) != 0) return 1;
  if (ok_fn(1, 1000, 0, 1, 20000, 20000, 19001, 1000) != 0) return 1;
  if (ok_fn(1, 1000, 0, 1, 20000, 20000, 0, 999) != 0) return 1;
  if (next_tsa(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 1;
  if (next_tss(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 1;
  if (next_pos(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) return 1;
  if (next_tsa(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) return 1;
  if (next_tss(1, 0, 1000, 1, 20000, 20000, 0, 1000) != 19000) return 1;
  if (next_tsa(1, 1000, 0, 1, 20000, 10000, 0, 1000) != 19000) return 1;
  if (next_tss(1, 1000, 0, 1, 20000, 10000, 0, 1000) != 9500) return 1;
  if (next_tsa(1, 1, 0, 1, 20000, 3000, 0, 1) != 19999) return 1;
  if (next_tss(1, 1, 0, 1, 20000, 3000, 0, 1) != 2999) return 1;
  if (next_pos(1, 1, 0, 1, 20000, 3000, 0, 1) != 0) return 1;
  if (ok_fn(1, HOST_WAD, 0, 1, 20000, 20000, 0, 1000) != 0) return 1;
  if (created_fn(I64MIN) != 0) return 1;
  if (ok_fn(I64MIN, 1000, 0, 1, 20000, 20000, 0, 1000) != 0) return 1;
  if (next_tsa(1, HOST_WAD, 0, 1, 20000, 20000, 0, 1000) != 0) return 1;
  if (next_tsa_i128(1, 1000, 0, 1, 20000, 20000, 0, 1000) != 19000) return 1;
  if (next_tss_i128(1, 1000, 0, 1, 20000, 10000, 0, 1000) != 9500) return 1;
  if (next_pos_i128(1, 1, 0, 1, 20000, 3000, 0, 1) != 0) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (wd_gate() != 1 || wd_gate_i128() != 1) return 1;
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
  else if (strcmp(kind, "recv") == 0)
    out = use_i128 ? recv_i128(a[0]) : recv_fn(a[0]);
  else if (strcmp(kind, "auth") == 0)
    out = use_i128 ? auth_i128(a[0], a[1]) : auth_fn(a[0], a[1]);
  else if (strcmp(kind, "shares_up") == 0)
    out = use_i128 ? shares_up_i128(a[0], a[1], a[2]) : shares_up(a[0], a[1], a[2]);
  else if (strcmp(kind, "assets_down") == 0)
    out = use_i128 ? assets_down_i128(a[0], a[1], a[2]) : assets_down(a[0], a[1], a[2]);
  else if (strcmp(kind, "liq") == 0)
    out = use_i128 ? liq_i128(a[0], a[1]) : liq_fn(a[0], a[1]);
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7])
                   : ok_fn(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
  else if (strcmp(kind, "out_shares") == 0)
    out = use_i128 ? out_shares_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7])
                   : out_shares(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
  else if (strcmp(kind, "out_assets") == 0)
    out = use_i128 ? out_assets_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7])
                   : out_assets(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
  else if (strcmp(kind, "next_tsa") == 0)
    out = use_i128 ? next_tsa_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7])
                   : next_tsa(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
  else if (strcmp(kind, "next_tss") == 0)
    out = use_i128 ? next_tss_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7])
                   : next_tss(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
  else if (strcmp(kind, "next_pos") == 0)
    out = use_i128 ? next_pos_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7])
                   : next_pos(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "wd_gate") == 0)
    out = use_i128 ? wd_gate_i128() : wd_gate();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
