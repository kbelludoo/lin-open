/*
 * Independent C11 oracle for Morpho Blue borrow leftover (uint64-scale).
 *
 * Schoolbook int64 reconstruction vs unsigned/signed __int128 range fence.
 * Consensus is required before any LIN comparison. Not in the LIN TCB.
 *
 * Upstream: morpho-org/morpho-blue src/Morpho.sol borrow leftover.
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

static int64_t br_amt_ok(int64_t a) { return amt_ok64(a); }

static int64_t br_created(int64_t last) {
  if (!amt_ok64(last)) { return 0; }
  if (last == 0) { return 0; }
  return 1;
}

static int64_t br_exactly(int64_t assets, int64_t shares) {
  if (!amt_ok64(assets) || !amt_ok64(shares)) { return 0; }
  if (assets == 0) {
    if (shares == 0) { return 0; }
    return 1;
  }
  if (shares == 0) { return 1; }
  return 0;
}

static int64_t br_recv(int64_t recv) {
  if (!amt_ok64(recv)) { return 0; }
  if (recv == 0) { return 0; }
  return 1;
}

static int64_t br_auth(int64_t sender, int64_t onb) {
  if (!amt_ok64(sender) || !amt_ok64(onb) || sender == 0 || onb == 0) { return 0; }
  if (sender == onb) { return 1; }
  return 0;
}

static int64_t br_shares_up(int64_t assets, int64_t tba, int64_t tbs) {
  int64_t sh;
  if (!amt_ok64(assets) || !amt_ok64(tba) || !amt_ok64(tbs) || tba == 0) { return 0; }
  sh = ceil_div(assets, tbs, tba);
  if (!amt_ok64(sh)) { return 0; }
  return sh;
}

static int64_t br_assets_down(int64_t shares, int64_t tba, int64_t tbs) {
  int64_t ast;
  if (!amt_ok64(shares) || !amt_ok64(tba) || !amt_ok64(tbs) || tbs == 0) { return 0; }
  ast = floor_div(shares, tba, tbs);
  if (!amt_ok64(ast)) { return 0; }
  return ast;
}

static int64_t br_liq(int64_t next_tba, int64_t tsa) {
  if (!amt_ok64(next_tba) || !amt_ok64(tsa)) { return 0; }
  if (next_tba > tsa) { return 0; }
  return 1;
}

static int64_t br_ok(int64_t last, int64_t assets, int64_t shares, int64_t recv,
                    int64_t tba, int64_t tbs, int64_t tsa, int64_t pos) {
  int64_t sh, ast;
  if (!amt_ok64(last) || !amt_ok64(assets) || !amt_ok64(shares) || !amt_ok64(recv)) { return 0; }
  if (!amt_ok64(tba) || !amt_ok64(tbs) || !amt_ok64(tsa) || !amt_ok64(pos)) { return 0; }
  if (br_created(last) == 0) { return 0; }
  if (br_exactly(assets, shares) == 0) { return 0; }
  if (br_recv(recv) == 0) { return 0; }
  if (assets > 0) {
    if (tba == 0) { return 0; }
    sh = ceil_div(assets, tbs, tba);
    if (!amt_ok64(sh)) { return 0; }
    if (!amt_ok64(tba + assets)) { return 0; }
    if (!amt_ok64(tbs + sh)) { return 0; }
    if (!amt_ok64(pos + sh)) { return 0; }
    if (tba + assets > tsa) { return 0; }
    return 1;
  }
  if (tbs == 0) { return 0; }
  ast = floor_div(shares, tba, tbs);
  if (!amt_ok64(ast)) { return 0; }
  if (!amt_ok64(tba + ast)) { return 0; }
  if (!amt_ok64(tbs + shares)) { return 0; }
  if (!amt_ok64(pos + shares)) { return 0; }
  if (tba + ast > tsa) { return 0; }
  return 1;
}

static int64_t br_out_shares(int64_t last, int64_t assets, int64_t shares, int64_t recv,
                            int64_t tba, int64_t tbs, int64_t tsa, int64_t pos) {
  if (br_ok(last, assets, shares, recv, tba, tbs, tsa, pos) == 0) { return 0; }
  if (assets > 0) { return ceil_div(assets, tbs, tba); }
  return shares;
}

static int64_t br_out_assets(int64_t last, int64_t assets, int64_t shares, int64_t recv,
                            int64_t tba, int64_t tbs, int64_t tsa, int64_t pos) {
  if (br_ok(last, assets, shares, recv, tba, tbs, tsa, pos) == 0) { return 0; }
  if (assets > 0) { return assets; }
  return floor_div(shares, tba, tbs);
}

static int64_t br_next_tba(int64_t last, int64_t assets, int64_t shares, int64_t recv,
                          int64_t tba, int64_t tbs, int64_t tsa, int64_t pos) {
  int64_t ast;
  if (br_ok(last, assets, shares, recv, tba, tbs, tsa, pos) == 0) { return 0; }
  ast = br_out_assets(last, assets, shares, recv, tba, tbs, tsa, pos);
  return tba + ast;
}

static int64_t br_next_tbs(int64_t last, int64_t assets, int64_t shares, int64_t recv,
                          int64_t tba, int64_t tbs, int64_t tsa, int64_t pos) {
  int64_t sh;
  if (br_ok(last, assets, shares, recv, tba, tbs, tsa, pos) == 0) { return 0; }
  sh = br_out_shares(last, assets, shares, recv, tba, tbs, tsa, pos);
  return tbs + sh;
}

static int64_t br_next_pos(int64_t last, int64_t assets, int64_t shares, int64_t recv,
                          int64_t tba, int64_t tbs, int64_t tsa, int64_t pos) {
  int64_t sh;
  if (br_ok(last, assets, shares, recv, tba, tbs, tsa, pos) == 0) { return 0; }
  sh = br_out_shares(last, assets, shares, recv, tba, tbs, tsa, pos);
  return pos + sh;
}

static int64_t br_recon(void) {
  if (br_created(0) != 0) { return 0; }
  if (br_created(1) != 1) { return 0; }
  if (br_exactly(1000, 0) != 1) { return 0; }
  if (br_exactly(0, 1000) != 1) { return 0; }
  if (br_exactly(1000, 1000) != 0) { return 0; }
  if (br_exactly(0, 0) != 0) { return 0; }
  if (br_recv(0) != 0) { return 0; }
  if (br_recv(1) != 1) { return 0; }
  if (br_auth(1, 1) != 1) { return 0; }
  if (br_auth(1, 2) != 0) { return 0; }
  if (br_shares_up(1000, 20000, 20000) != 1000) { return 0; }
  if (br_shares_up(1000, 20000, 10000) != 500) { return 0; }
  if (br_shares_up(1, 20000, 3000) != 1) { return 0; }
  if (br_assets_down(1000, 20000, 20000) != 1000) { return 0; }
  if (br_assets_down(1000, 20000, 10000) != 2000) { return 0; }
  if (br_assets_down(1, 20000, 3000) != 6) { return 0; }
  if (br_liq(21000, 21000) != 1) { return 0; }
  if (br_liq(21001, 21000) != 0) { return 0; }
  if (br_ok(0, 1000, 0, 1, 20000, 20000, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 1000, 1, 20000, 20000, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 0, 20000, 20000, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 1, 0, 0, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 1, 20000, 20000, 20999, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 1, 20000, 20000, 30000, 65535) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 1) { return 0; }
  if (br_ok(1, 0, 1000, 1, 20000, 20000, 30000, 0) != 1) { return 0; }
  if (br_next_tba(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tbs(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_pos(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 1000) { return 0; }
  if (br_next_tba(1, 0, 1000, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tbs(1, 0, 1000, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tba(1, 1, 0, 1, 20000, 3000, 30000, 0) != 20001) { return 0; }
  if (br_next_tbs(1, 1, 0, 1, 20000, 3000, 30000, 0) != 3001) { return 0; }
  if (br_next_pos(1, 1, 0, 1, 20000, 3000, 30000, 0) != 1) { return 0; }
  return 1;
}

static int64_t br_gate(void) {
  if (br_next_tba(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tbs(1, 1000, 0, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tba(1, 0, 1000, 1, 20000, 20000, 30000, 0) != 21000) { return 0; }
  if (br_next_tba(1, 1000, 0, 1, 20000, 10000, 30000, 0) != 21000) { return 0; }
  if (br_next_tbs(1, 1000, 0, 1, 20000, 10000, 30000, 0) != 10500) { return 0; }
  if (br_next_tba(1, 1, 0, 1, 20000, 3000, 30000, 0) != 20001) { return 0; }
  if (br_next_tbs(1, 1, 0, 1, 20000, 3000, 30000, 0) != 3001) { return 0; }
  if (br_ok(0, 1000, 0, 1, 20000, 20000, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 1000, 1, 20000, 20000, 30000, 0) != 0) { return 0; }
  if (br_ok(1, 1000, 0, 1, 20000, 20000, 20999, 0) != 0) { return 0; }
  return 1;
}

static int selftest(void) {
  int64_t school, wide;
  g_i128 = 0;
  school = br_recon();
  g_i128 = 1;
  wide = br_recon();
  g_i128 = 0;
  if (school != 1 || wide != 1) {
    fprintf(stderr, "selftest FAIL school=%" PRId64 " i128=%" PRId64 "\n", school, wide);
    return 1;
  }
  g_i128 = 0;
  school = br_gate();
  g_i128 = 1;
  wide = br_gate();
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
    fprintf(stderr, "usage: morpho_borrow_c11 selftest | KIND ARGS... [--i128]\n");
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
  if (strcmp(kind, "amt_ok") == 0 && n == 1) { out = br_amt_ok(a[0]); }
  else if (strcmp(kind, "created") == 0 && n == 1) { out = br_created(a[0]); }
  else if (strcmp(kind, "exactly") == 0 && n == 2) { out = br_exactly(a[0], a[1]); }
  else if (strcmp(kind, "recv") == 0 && n == 1) { out = br_recv(a[0]); }
  else if (strcmp(kind, "auth") == 0 && n == 2) { out = br_auth(a[0], a[1]); }
  else if (strcmp(kind, "shares_up") == 0 && n == 3) { out = br_shares_up(a[0], a[1], a[2]); }
  else if (strcmp(kind, "assets_down") == 0 && n == 3) { out = br_assets_down(a[0], a[1], a[2]); }
  else if (strcmp(kind, "liq") == 0 && n == 2) { out = br_liq(a[0], a[1]); }
  else if (strcmp(kind, "ok") == 0 && n == 8) { out = br_ok(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]); }
  else if (strcmp(kind, "out_shares") == 0 && n == 8) { out = br_out_shares(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]); }
  else if (strcmp(kind, "out_assets") == 0 && n == 8) { out = br_out_assets(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]); }
  else if (strcmp(kind, "next_tba") == 0 && n == 8) { out = br_next_tba(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]); }
  else if (strcmp(kind, "next_tbs") == 0 && n == 8) { out = br_next_tbs(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]); }
  else if (strcmp(kind, "next_pos") == 0 && n == 8) { out = br_next_pos(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]); }
  else if (strcmp(kind, "recon") == 0 && n == 0) { out = br_recon(); }
  else if (strcmp(kind, "br_gate") == 0 && n == 0) { out = br_gate(); }
  else {
    fprintf(stderr, "unknown kind/arity: %s n=%d\n", kind, n);
    return 2;
  }
  printf("%" PRId64 "\n", out);
  return 0;
}
