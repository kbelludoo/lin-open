/*
 * Independent C11 oracle for Morpho Blue repay leftover (uint64-scale).
 *
 * Schoolbook int64 reconstruction vs unsigned/signed __int128 range fence.
 * Consensus is required before any LIN comparison. Not in the LIN TCB.
 *
 * Upstream: morpho-org/morpho-blue src/Morpho.sol repay leftover
 * (toSharesDown/toAssetsUp then zeroFloorSub of totalBorrowAssets).
 * This oracle is original C11 (GPL-2.0-or-later leftover of Morpho.sol math).
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define SCALE_MAX 65535

static int g_i128;

static int amt_ok64(int64_t a) {
  if (a < 0) { return 0; }
  if (a > SCALE_MAX) { return 0; }
  return 1;
}

static int64_t ceil_div(int64_t a, int64_t b, int64_t d) {
  if (d == 0) { return 0; }
  if (g_i128) {
    __int128 num = (__int128)a * (__int128)b + (__int128)d - 1;
    __int128 q = num / (__int128)d;
    if (q < 0 || q > SCALE_MAX) { return 0; }
    return (int64_t)q;
  }
  {
    int64_t num = a * b + d - 1;
    int64_t q = num / d;
    if (!amt_ok64(q)) { return 0; }
    return q;
  }
}

static int64_t floor_div(int64_t a, int64_t b, int64_t d) {
  if (d == 0) { return 0; }
  if (g_i128) {
    __int128 q = ((__int128)a * (__int128)b) / (__int128)d;
    if (q < 0 || q > SCALE_MAX) { return 0; }
    return (int64_t)q;
  }
  {
    int64_t q = (a * b) / d;
    if (!amt_ok64(q)) { return 0; }
    return q;
  }
}

static int64_t rp_amt_ok(int64_t a) { return amt_ok64(a); }

static int64_t rp_created(int64_t last) {
  if (!amt_ok64(last)) { return 0; }
  if (last == 0) { return 0; }
  return 1;
}

static int64_t rp_exactly(int64_t assets, int64_t shares) {
  if (!amt_ok64(assets) || !amt_ok64(shares)) { return 0; }
  if (assets == 0) {
    if (shares == 0) { return 0; }
    return 1;
  }
  if (shares == 0) { return 1; }
  return 0;
}

static int64_t rp_onb(int64_t onb) {
  if (!amt_ok64(onb)) { return 0; }
  if (onb == 0) { return 0; }
  return 1;
}

static int64_t rp_shares_down(int64_t assets, int64_t tba, int64_t tbs) {
  int64_t sh;
  if (!amt_ok64(assets) || !amt_ok64(tba) || !amt_ok64(tbs) || tba == 0) { return 0; }
  sh = floor_div(assets, tbs, tba);
  if (!amt_ok64(sh)) { return 0; }
  return sh;
}

static int64_t rp_assets_up(int64_t shares, int64_t tba, int64_t tbs) {
  int64_t ast;
  if (!amt_ok64(shares) || !amt_ok64(tba) || !amt_ok64(tbs) || tbs == 0) { return 0; }
  ast = ceil_div(shares, tba, tbs);
  if (!amt_ok64(ast)) { return 0; }
  return ast;
}

static int64_t rp_zfs(int64_t x, int64_t y) {
  if (!amt_ok64(x) || !amt_ok64(y)) { return 0; }
  if (x > y) { return x - y; }
  return 0;
}

static int64_t rp_ok(int64_t last, int64_t assets, int64_t shares, int64_t onb,
                    int64_t tba, int64_t tbs, int64_t pos) {
  int64_t sh, ast;
  if (!amt_ok64(last) || !amt_ok64(assets) || !amt_ok64(shares) || !amt_ok64(onb)) { return 0; }
  if (!amt_ok64(tba) || !amt_ok64(tbs) || !amt_ok64(pos)) { return 0; }
  if (rp_created(last) == 0) { return 0; }
  if (rp_exactly(assets, shares) == 0) { return 0; }
  if (rp_onb(onb) == 0) { return 0; }
  if (assets > 0) {
    if (tba == 0) { return 0; }
    sh = floor_div(assets, tbs, tba);
    if (!amt_ok64(sh)) { return 0; }
    if (sh > pos) { return 0; }
    if (sh > tbs) { return 0; }
    return 1;
  }
  if (tbs == 0) { return 0; }
  ast = ceil_div(shares, tba, tbs);
  if (!amt_ok64(ast)) { return 0; }
  if (shares > pos) { return 0; }
  if (shares > tbs) { return 0; }
  return 1;
}

static int64_t rp_out_shares(int64_t last, int64_t assets, int64_t shares, int64_t onb,
                            int64_t tba, int64_t tbs, int64_t pos) {
  if (rp_ok(last, assets, shares, onb, tba, tbs, pos) == 0) { return 0; }
  if (assets > 0) { return floor_div(assets, tbs, tba); }
  return shares;
}

static int64_t rp_out_assets(int64_t last, int64_t assets, int64_t shares, int64_t onb,
                            int64_t tba, int64_t tbs, int64_t pos) {
  if (rp_ok(last, assets, shares, onb, tba, tbs, pos) == 0) { return 0; }
  if (assets > 0) { return assets; }
  return ceil_div(shares, tba, tbs);
}

static int64_t rp_next_tba(int64_t last, int64_t assets, int64_t shares, int64_t onb,
                          int64_t tba, int64_t tbs, int64_t pos) {
  int64_t ast;
  if (rp_ok(last, assets, shares, onb, tba, tbs, pos) == 0) { return 0; }
  ast = rp_out_assets(last, assets, shares, onb, tba, tbs, pos);
  return rp_zfs(tba, ast);
}

static int64_t rp_next_tbs(int64_t last, int64_t assets, int64_t shares, int64_t onb,
                          int64_t tba, int64_t tbs, int64_t pos) {
  int64_t sh;
  if (rp_ok(last, assets, shares, onb, tba, tbs, pos) == 0) { return 0; }
  sh = rp_out_shares(last, assets, shares, onb, tba, tbs, pos);
  return tbs - sh;
}

static int64_t rp_next_pos(int64_t last, int64_t assets, int64_t shares, int64_t onb,
                          int64_t tba, int64_t tbs, int64_t pos) {
  int64_t sh;
  if (rp_ok(last, assets, shares, onb, tba, tbs, pos) == 0) { return 0; }
  sh = rp_out_shares(last, assets, shares, onb, tba, tbs, pos);
  return pos - sh;
}

static int64_t rp_recon(void) {
  if (rp_created(0) != 0) { return 0; }
  if (rp_created(1) != 1) { return 0; }
  if (rp_exactly(1000, 0) != 1) { return 0; }
  if (rp_exactly(0, 1000) != 1) { return 0; }
  if (rp_exactly(1000, 1000) != 0) { return 0; }
  if (rp_exactly(0, 0) != 0) { return 0; }
  if (rp_onb(0) != 0) { return 0; }
  if (rp_onb(1) != 1) { return 0; }
  if (rp_shares_down(1000, 20000, 20000) != 1000) { return 0; }
  if (rp_shares_down(1000, 20000, 10000) != 500) { return 0; }
  if (rp_shares_down(1, 20000, 3000) != 0) { return 0; }
  if (rp_assets_up(1000, 20000, 20000) != 1000) { return 0; }
  if (rp_assets_up(1000, 20000, 10000) != 2000) { return 0; }
  if (rp_assets_up(1, 20000, 3000) != 7) { return 0; }
  if (rp_zfs(20000, 1000) != 19000) { return 0; }
  if (rp_zfs(20000, 20000) != 0) { return 0; }
  if (rp_zfs(20000, 20001) != 0) { return 0; }
  if (rp_zfs(0, 1) != 0) { return 0; }
  if (rp_ok(0, 1000, 0, 1, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 1000, 1000, 1, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 1000, 0, 0, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 1000, 0, 1, 0, 0, 0) != 0) { return 0; }
  if (rp_ok(1, 1000, 0, 1, 20000, 20000, 0) != 0) { return 0; }
  if (rp_ok(1, 20001, 0, 1, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 1000, 0, 1, 20000, 20000, 20000) != 1) { return 0; }
  if (rp_ok(1, 0, 1000, 1, 20000, 20000, 20000) != 1) { return 0; }
  if (rp_next_tba(1, 1000, 0, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tbs(1, 1000, 0, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_pos(1, 1000, 0, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tba(1, 0, 1000, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tbs(1, 0, 1000, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tba(1, 1, 0, 1, 20000, 3000, 3000) != 19999) { return 0; }
  if (rp_next_tbs(1, 1, 0, 1, 20000, 3000, 3000) != 3000) { return 0; }
  if (rp_next_pos(1, 1, 0, 1, 20000, 3000, 3000) != 3000) { return 0; }
  if (rp_next_tba(1, 101, 0, 1, 100, 1, 1) != 0) { return 0; }
  if (rp_next_tbs(1, 101, 0, 1, 100, 1, 1) != 0) { return 0; }
  if (rp_next_pos(1, 101, 0, 1, 100, 1, 1) != 0) { return 0; }
  return 1;
}

static int64_t rp_gate(void) {
  if (rp_next_tba(1, 1000, 0, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tbs(1, 1000, 0, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tba(1, 0, 1000, 1, 20000, 20000, 20000) != 19000) { return 0; }
  if (rp_next_tba(1, 1000, 0, 1, 20000, 10000, 10000) != 19000) { return 0; }
  if (rp_next_tbs(1, 1000, 0, 1, 20000, 10000, 10000) != 9500) { return 0; }
  if (rp_next_tba(1, 1, 0, 1, 20000, 3000, 3000) != 19999) { return 0; }
  if (rp_next_tbs(1, 1, 0, 1, 20000, 3000, 3000) != 3000) { return 0; }
  if (rp_next_tba(1, 101, 0, 1, 100, 1, 1) != 0) { return 0; }
  if (rp_ok(0, 1000, 0, 1, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 1000, 1000, 1, 20000, 20000, 20000) != 0) { return 0; }
  if (rp_ok(1, 20001, 0, 1, 20000, 20000, 20000) != 0) { return 0; }
  return 1;
}

static int selftest(void) {
  int64_t school, wide;
  g_i128 = 0;
  school = rp_recon();
  g_i128 = 1;
  wide = rp_recon();
  g_i128 = 0;
  if (school != 1 || wide != 1) {
    fprintf(stderr, "selftest FAIL school=%" PRId64 " i128=%" PRId64 "\n", school, wide);
    return 1;
  }
  g_i128 = 0;
  school = rp_gate();
  g_i128 = 1;
  wide = rp_gate();
  g_i128 = 0;
  if (school != 1 || wide != 1) {
    fprintf(stderr, "selftest gate FAIL school=%" PRId64 " i128=%" PRId64 "\n", school, wide);
    return 1;
  }
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) {
  char *end = NULL;
  long long v = strtoll(s, &end, 10);
  if (end == s || (end && *end != '\0')) {
    fprintf(stderr, "bad int: %s\n", s);
    exit(2);
  }
  return (int64_t)v;
}

int main(int argc, char **argv) {
  const char *kind;
  int64_t a[8];
  int n = 0;
  int i;
  int64_t out;

  if (argc < 2) {
    fprintf(stderr, "usage: morpho_repay_c11 selftest | KIND ARGS... [--i128]\n");
    return 2;
  }
  g_i128 = 0;
  for (i = 1; i < argc; i++) {
    if (strcmp(argv[i], "--i128") == 0) { g_i128 = 1; }
  }
  if (strcmp(argv[1], "selftest") == 0) { return selftest(); }
  kind = argv[1];
  for (i = 2; i < argc && n < 8; i++) {
    if (strcmp(argv[i], "--i128") == 0) { continue; }
    a[n++] = parse_i64(argv[i]);
  }
  if (strcmp(kind, "amt_ok") == 0 && n == 1) { out = rp_amt_ok(a[0]); }
  else if (strcmp(kind, "created") == 0 && n == 1) { out = rp_created(a[0]); }
  else if (strcmp(kind, "exactly") == 0 && n == 2) { out = rp_exactly(a[0], a[1]); }
  else if (strcmp(kind, "onb") == 0 && n == 1) { out = rp_onb(a[0]); }
  else if (strcmp(kind, "shares_down") == 0 && n == 3) { out = rp_shares_down(a[0], a[1], a[2]); }
  else if (strcmp(kind, "assets_up") == 0 && n == 3) { out = rp_assets_up(a[0], a[1], a[2]); }
  else if (strcmp(kind, "zfs") == 0 && n == 2) { out = rp_zfs(a[0], a[1]); }
  else if (strcmp(kind, "ok") == 0 && n == 7) { out = rp_ok(a[0], a[1], a[2], a[3], a[4], a[5], a[6]); }
  else if (strcmp(kind, "out_shares") == 0 && n == 7) { out = rp_out_shares(a[0], a[1], a[2], a[3], a[4], a[5], a[6]); }
  else if (strcmp(kind, "out_assets") == 0 && n == 7) { out = rp_out_assets(a[0], a[1], a[2], a[3], a[4], a[5], a[6]); }
  else if (strcmp(kind, "next_tba") == 0 && n == 7) { out = rp_next_tba(a[0], a[1], a[2], a[3], a[4], a[5], a[6]); }
  else if (strcmp(kind, "next_tbs") == 0 && n == 7) { out = rp_next_tbs(a[0], a[1], a[2], a[3], a[4], a[5], a[6]); }
  else if (strcmp(kind, "next_pos") == 0 && n == 7) { out = rp_next_pos(a[0], a[1], a[2], a[3], a[4], a[5], a[6]); }
  else if (strcmp(kind, "recon") == 0 && n == 0) { out = rp_recon(); }
  else if (strcmp(kind, "rp_gate") == 0 && n == 0) { out = rp_gate(); }
  else {
    fprintf(stderr, "unknown kind/arity: %s n=%d\n", kind, n);
    return 2;
  }
  printf("%" PRId64 "\n", out);
  return 0;
}
