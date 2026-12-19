/* Independent C11 oracle for Morpho Blue withdrawCollateral leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * last leftover: 0 = not created; assets leftover of ZERO_ASSETS; recv leftover of
 * ZERO_ADDRESS; auth leftover of sender==onBehalf; healthy leftover of remaining*lltv/10000.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t HOST_WAD = 1000000000000000000LL;
static const int64_t SCALE = 10000LL;

static int64_t created_fn(int64_t last) {
  if (last < 0) return 0;
  return last != 0;
}
static int64_t zero_fn(int64_t assets) {
  if (assets < 0) return 0;
  return assets == 0;
}
static int64_t zero_ok(int64_t assets) { return assets > 0; }
static int64_t recv_fn(int64_t recv) { return recv > 0; }
static int64_t auth_fn(int64_t sender, int64_t onb, int64_t authorized) {
  if (sender <= 0) return 0;
  if (onb < 0) return 0;
  if (authorized < 0) return 0;
  if (sender == onb) return 1;
  if (authorized > 0) return 1;
  return 0;
}
static int64_t anyone_ok(void) { return 0; }
static int64_t accrue_fn(void) { return 1; }
static int64_t uses_shares(void) { return 0; }
static int64_t healthy_fn(int64_t coll, int64_t borrowed, int64_t lltv) {
  int64_t mb;
  if (coll < 0) return 0;
  if (borrowed < 0) return 0;
  if (lltv <= 0) return 0;
  if (lltv >= SCALE) return 0;
  if (borrowed == 0) return 1;
  if (coll > I64MAX / lltv) return 0;
  mb = coll * lltv / SCALE;
  if (mb < borrowed) return 0;
  return 1;
}
static int64_t ok_fn(int64_t last, int64_t assets, int64_t recv, int64_t auth_ok,
                     int64_t coll, int64_t borrowed, int64_t lltv) {
  int64_t rem;
  if (!created_fn(last)) return 0;
  if (!zero_ok(assets)) return 0;
  if (!recv_fn(recv)) return 0;
  if (auth_ok <= 0) return 0;
  if (coll < 0) return 0;
  if (assets > coll) return 0;
  rem = coll - assets;
  if (!healthy_fn(rem, borrowed, lltv)) return 0;
  return 1;
}
static int64_t next_fn(int64_t coll, int64_t assets, int64_t last, int64_t recv,
                       int64_t auth_ok, int64_t borrowed, int64_t lltv) {
  if (!ok_fn(last, assets, recv, auth_ok, coll, borrowed, lltv)) return 0;
  return coll - assets;
}
static int64_t is_coll(int64_t coll) { return coll > 0; }
static int64_t recon(void) {
  if (created_fn(0) != 0) return 0;
  if (created_fn(1) != 1) return 0;
  if (created_fn(1000) != 1) return 0;
  if (zero_fn(0) != 1) return 0;
  if (zero_fn(1000) != 0) return 0;
  if (zero_ok(0) != 0) return 0;
  if (zero_ok(1000) != 1) return 0;
  if (recv_fn(0) != 0) return 0;
  if (recv_fn(1) != 1) return 0;
  if (auth_fn(1, 1, 0) != 1) return 0;
  if (auth_fn(1, 2, 0) != 0) return 0;
  if (auth_fn(1, 2, 1) != 1) return 0;
  if (anyone_ok() != 0) return 0;
  if (accrue_fn() != 1) return 0;
  if (uses_shares() != 0) return 0;
  if (healthy_fn(1000, 0, 8600) != 1) return 0;
  if (healthy_fn(1000, 860, 8600) != 1) return 0;
  if (healthy_fn(1000, 861, 8600) != 0) return 0;
  if (ok_fn(1000, 400, 1, 1, 2000, 0, 8600) != 1) return 0;
  if (ok_fn(0, 400, 1, 1, 2000, 0, 8600) != 0) return 0;
  if (ok_fn(1000, 0, 1, 1, 2000, 0, 8600) != 0) return 0;
  if (ok_fn(1000, 400, 0, 1, 2000, 0, 8600) != 0) return 0;
  if (ok_fn(1000, 400, 1, 0, 2000, 0, 8600) != 0) return 0;
  if (ok_fn(1000, 1000, 1, 1, 2000, 861, 8600) != 0) return 0;
  if (ok_fn(1000, 1000, 1, 1, 2000, 860, 8600) != 1) return 0;
  if (next_fn(2000, 1000, 1000, 1, 1, 0, 8600) != 1000) return 0;
  if (next_fn(2000, 2000, 1000, 1, 1, 0, 8600) != 0) return 0;
  if (next_fn(2000, 1000, 0, 1, 1, 0, 8600) != 0) return 0;
  if (next_fn(2000, 0, 1000, 1, 1, 0, 8600) != 0) return 0;
  if (next_fn(2000, 1000, 1000, 0, 1, 0, 8600) != 0) return 0;
  if (next_fn(2000, 1000, 1000, 1, 0, 0, 8600) != 0) return 0;
  if (next_fn(2000, 1000, 1000, 1, 1, 861, 8600) != 0) return 0;
  if (is_coll(0) != 0) return 0;
  if (is_coll(1000) != 1) return 0;
  return 1;
}
static int64_t gate_fn(void) {
  int64_t nxt = next_fn(2000, 1000, 1000, 1, 1, 0, 8600);
  int64_t drain = next_fn(2000, 2000, 1000, 1, 1, 0, 8600);
  if (created_fn(0) != 0) return 0;
  if (zero_fn(0) != 1) return 0;
  if (recv_fn(0) != 0) return 0;
  if (auth_fn(1, 2, 0) != 0) return 0;
  if (anyone_ok() != 0) return 0;
  if (accrue_fn() != 1) return 0;
  if (uses_shares() != 0) return 0;
  if (healthy_fn(1000, 861, 8600) != 0) return 0;
  if (nxt != 1000) return 0;
  if (drain != 0) return 0;
  if (ok_fn(1000, 2000, 1, 1, 2000, 0, 8600) != 1) return 0;
  if (next_fn(2000, 1000, 0, 1, 1, 0, 8600) != 0) return 0;
  if (is_coll(nxt) != 1) return 0;
  if (is_coll(drain) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t created_i128(int64_t last) {
  if ((__int128)last < 0) return 0;
  return (__int128)last != 0;
}
static int64_t zero_i128(int64_t assets) {
  if ((__int128)assets < 0) return 0;
  return (__int128)assets == 0;
}
static int64_t zero_ok_i128(int64_t assets) { return (__int128)assets > 0; }
static int64_t recv_i128(int64_t recv) { return (__int128)recv > 0; }
static int64_t auth_i128(int64_t sender, int64_t onb, int64_t authorized) {
  if ((__int128)sender <= 0) return 0;
  if ((__int128)onb < 0) return 0;
  if ((__int128)authorized < 0) return 0;
  if ((__int128)sender == (__int128)onb) return 1;
  if ((__int128)authorized > 0) return 1;
  return 0;
}
static int64_t anyone_ok_i128(void) { return 0; }
static int64_t accrue_i128(void) { return 1; }
static int64_t uses_shares_i128(void) { return 0; }
static int64_t healthy_i128(int64_t coll, int64_t borrowed, int64_t lltv) {
  __int128 mb;
  if ((__int128)coll < 0) return 0;
  if ((__int128)borrowed < 0) return 0;
  if ((__int128)lltv <= 0) return 0;
  if ((__int128)lltv >= (__int128)SCALE) return 0;
  if ((__int128)borrowed == 0) return 1;
  if ((__int128)coll > (__int128)I64MAX / (__int128)lltv) return 0;
  mb = (__int128)coll * (__int128)lltv / (__int128)SCALE;
  if (mb < (__int128)borrowed) return 0;
  return 1;
}
static int64_t ok_i128(int64_t last, int64_t assets, int64_t recv, int64_t auth_ok,
                       int64_t coll, int64_t borrowed, int64_t lltv) {
  __int128 rem;
  if (!created_i128(last)) return 0;
  if (!zero_ok_i128(assets)) return 0;
  if (!recv_i128(recv)) return 0;
  if ((__int128)auth_ok <= 0) return 0;
  if ((__int128)coll < 0) return 0;
  if ((__int128)assets > (__int128)coll) return 0;
  rem = (__int128)coll - (__int128)assets;
  if (!healthy_i128((int64_t)rem, borrowed, lltv)) return 0;
  return 1;
}
static int64_t next_i128(int64_t coll, int64_t assets, int64_t last, int64_t recv,
                         int64_t auth_ok, int64_t borrowed, int64_t lltv) {
  if (!ok_i128(last, assets, recv, auth_ok, coll, borrowed, lltv)) return 0;
  return (int64_t)((__int128)coll - (__int128)assets);
}
static int64_t is_coll_i128(int64_t coll) { return (__int128)coll > 0; }
static int64_t recon_i128(void) {
  if (created_i128(0) != 0) return 0;
  if (created_i128(1) != 1) return 0;
  if (created_i128(1000) != 1) return 0;
  if (zero_i128(0) != 1) return 0;
  if (zero_i128(1000) != 0) return 0;
  if (zero_ok_i128(0) != 0) return 0;
  if (zero_ok_i128(1000) != 1) return 0;
  if (recv_i128(0) != 0) return 0;
  if (recv_i128(1) != 1) return 0;
  if (auth_i128(1, 1, 0) != 1) return 0;
  if (auth_i128(1, 2, 0) != 0) return 0;
  if (auth_i128(1, 2, 1) != 1) return 0;
  if (anyone_ok_i128() != 0) return 0;
  if (accrue_i128() != 1) return 0;
  if (uses_shares_i128() != 0) return 0;
  if (healthy_i128(1000, 0, 8600) != 1) return 0;
  if (healthy_i128(1000, 860, 8600) != 1) return 0;
  if (healthy_i128(1000, 861, 8600) != 0) return 0;
  if (ok_i128(1000, 400, 1, 1, 2000, 0, 8600) != 1) return 0;
  if (ok_i128(0, 400, 1, 1, 2000, 0, 8600) != 0) return 0;
  if (ok_i128(1000, 0, 1, 1, 2000, 0, 8600) != 0) return 0;
  if (ok_i128(1000, 400, 0, 1, 2000, 0, 8600) != 0) return 0;
  if (ok_i128(1000, 400, 1, 0, 2000, 0, 8600) != 0) return 0;
  if (ok_i128(1000, 1000, 1, 1, 2000, 861, 8600) != 0) return 0;
  if (ok_i128(1000, 1000, 1, 1, 2000, 860, 8600) != 1) return 0;
  if (next_i128(2000, 1000, 1000, 1, 1, 0, 8600) != 1000) return 0;
  if (next_i128(2000, 2000, 1000, 1, 1, 0, 8600) != 0) return 0;
  if (next_i128(2000, 1000, 0, 1, 1, 0, 8600) != 0) return 0;
  if (next_i128(2000, 0, 1000, 1, 1, 0, 8600) != 0) return 0;
  if (next_i128(2000, 1000, 1000, 0, 1, 0, 8600) != 0) return 0;
  if (next_i128(2000, 1000, 1000, 1, 0, 0, 8600) != 0) return 0;
  if (next_i128(2000, 1000, 1000, 1, 1, 861, 8600) != 0) return 0;
  if (is_coll_i128(0) != 0) return 0;
  if (is_coll_i128(1000) != 1) return 0;
  return 1;
}
static int64_t gate_i128(void) {
  int64_t nxt = next_i128(2000, 1000, 1000, 1, 1, 0, 8600);
  int64_t drain = next_i128(2000, 2000, 1000, 1, 1, 0, 8600);
  if (created_i128(0) != 0) return 0;
  if (zero_i128(0) != 1) return 0;
  if (recv_i128(0) != 0) return 0;
  if (auth_i128(1, 2, 0) != 0) return 0;
  if (anyone_ok_i128() != 0) return 0;
  if (accrue_i128() != 1) return 0;
  if (uses_shares_i128() != 0) return 0;
  if (healthy_i128(1000, 861, 8600) != 0) return 0;
  if (nxt != 1000) return 0;
  if (drain != 0) return 0;
  if (ok_i128(1000, 2000, 1, 1, 2000, 0, 8600) != 1) return 0;
  if (next_i128(2000, 1000, 0, 1, 1, 0, 8600) != 0) return 0;
  if (is_coll_i128(nxt) != 1) return 0;
  if (is_coll_i128(drain) != 0) return 0;
  return 1;
}
#else
static int64_t created_i128(int64_t last) { return created_fn(last); }
static int64_t zero_i128(int64_t assets) { return zero_fn(assets); }
static int64_t zero_ok_i128(int64_t assets) { return zero_ok(assets); }
static int64_t recv_i128(int64_t recv) { return recv_fn(recv); }
static int64_t auth_i128(int64_t sender, int64_t onb, int64_t authorized) {
  return auth_fn(sender, onb, authorized);
}
static int64_t anyone_ok_i128(void) { return anyone_ok(); }
static int64_t accrue_i128(void) { return accrue_fn(); }
static int64_t uses_shares_i128(void) { return uses_shares(); }
static int64_t healthy_i128(int64_t coll, int64_t borrowed, int64_t lltv) {
  return healthy_fn(coll, borrowed, lltv);
}
static int64_t ok_i128(int64_t last, int64_t assets, int64_t recv, int64_t auth_ok,
                       int64_t coll, int64_t borrowed, int64_t lltv) {
  return ok_fn(last, assets, recv, auth_ok, coll, borrowed, lltv);
}
static int64_t next_i128(int64_t coll, int64_t assets, int64_t last, int64_t recv,
                         int64_t auth_ok, int64_t borrowed, int64_t lltv) {
  return next_fn(coll, assets, last, recv, auth_ok, borrowed, lltv);
}
static int64_t is_coll_i128(int64_t coll) { return is_coll(coll); }
static int64_t recon_i128(void) { return recon(); }
static int64_t gate_i128(void) { return gate_fn(); }
#endif

static int selftest(void) {
  if (created_fn(0) != 0) return 1;
  if (created_fn(1) != 1) return 1;
  if (created_fn(1000) != 1) return 1;
  if (zero_fn(0) != 1) return 1;
  if (zero_fn(1000) != 0) return 1;
  if (zero_ok(0) != 0) return 1;
  if (zero_ok(1000) != 1) return 1;
  if (recv_fn(0) != 0) return 1;
  if (recv_fn(1) != 1) return 1;
  if (auth_fn(1, 1, 0) != 1) return 1;
  if (auth_fn(1, 2, 0) != 0) return 1;
  if (auth_fn(1, 2, 1) != 1) return 1;
  if (anyone_ok() != 0) return 1;
  if (accrue_fn() != 1) return 1;
  if (uses_shares() != 0) return 1;
  if (healthy_fn(1000, 0, 8600) != 1) return 1;
  if (healthy_fn(1000, 860, 8600) != 1) return 1;
  if (healthy_fn(1000, 861, 8600) != 0) return 1;
  if (ok_fn(1000, 400, 1, 1, 2000, 0, 8600) != 1) return 1;
  if (ok_fn(0, 400, 1, 1, 2000, 0, 8600) != 0) return 1;
  if (ok_fn(1000, 0, 1, 1, 2000, 0, 8600) != 0) return 1;
  if (ok_fn(1000, 400, 0, 1, 2000, 0, 8600) != 0) return 1;
  if (ok_fn(1000, 400, 1, 0, 2000, 0, 8600) != 0) return 1;
  if (ok_fn(1000, 1000, 1, 1, 2000, 861, 8600) != 0) return 1;
  if (ok_fn(1000, 1000, 1, 1, 2000, 860, 8600) != 1) return 1;
  if (ok_fn(HOST_WAD, 400, 1, 1, 2000, 0, 8600) != 1) return 1;
  if (healthy_fn(1000, 0, HOST_WAD) != 0) return 1;
  if (next_fn(2000, 1000, 1000, 1, 1, 0, 8600) != 1000) return 1;
  if (next_fn(2000, 2000, 1000, 1, 1, 0, 8600) != 0) return 1;
  if (next_fn(2000, 1000, 0, 1, 1, 0, 8600) != 0) return 1;
  if (next_fn(2000, 0, 1000, 1, 1, 0, 8600) != 0) return 1;
  if (next_fn(2000, 1000, 1000, 0, 1, 0, 8600) != 0) return 1;
  if (next_fn(2000, 1000, 1000, 1, 0, 0, 8600) != 0) return 1;
  if (next_fn(2000, 1000, 1000, 1, 1, 861, 8600) != 0) return 1;
  if (is_coll(0) != 0) return 1;
  if (is_coll(1000) != 1) return 1;
  if (created_fn(I64MIN) != 0) return 1;
  if (zero_ok(I64MIN) != 0) return 1;
  if (recv_fn(I64MIN) != 0) return 1;
  if (auth_fn(I64MIN, 1, 0) != 0) return 1;
  if (healthy_fn(I64MIN, 0, 8600) != 0) return 1;
  if (next_fn(I64MIN, 1000, 1000, 1, 1, 0, 8600) != 0) return 1;
  if (next_fn(0, 1, 1000, 1, 1, 0, 8600) != 0) return 1;
  if (healthy_fn(I64MAX, 1, 8600) != 0) return 1;
  if (next_fn(I64MAX, 1, 1000, 1, 1, 1, 8600) != 0) return 1;
  if (next_i128(2000, 1000, 1000, 1, 1, 0, 8600) != 1000) return 1;
  if (ok_i128(0, 400, 1, 1, 2000, 0, 8600) != 0) return 1;
  if (ok_i128(1000, 0, 1, 1, 2000, 0, 8600) != 0) return 1;
  if (ok_i128(1000, 400, 0, 1, 2000, 0, 8600) != 0) return 1;
  if (healthy_i128(1000, 861, 8600) != 0) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (gate_fn() != 1 || gate_i128() != 1) return 1;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) { return strtoll(s, NULL, 10); }

int main(int argc, char **argv) {
  const char *kind;
  int use_i128 = 0;
  int i;
  int64_t a[16] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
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
    if (n < 16) a[n++] = parse_i64(argv[i]);
  }
  out = 0;
  if (strcmp(kind, "created") == 0)
    out = use_i128 ? created_i128(a[0]) : created_fn(a[0]);
  else if (strcmp(kind, "zero") == 0)
    out = use_i128 ? zero_i128(a[0]) : zero_fn(a[0]);
  else if (strcmp(kind, "zero_ok") == 0)
    out = use_i128 ? zero_ok_i128(a[0]) : zero_ok(a[0]);
  else if (strcmp(kind, "recv") == 0)
    out = use_i128 ? recv_i128(a[0]) : recv_fn(a[0]);
  else if (strcmp(kind, "auth") == 0)
    out = use_i128 ? auth_i128(a[0], a[1], a[2]) : auth_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "anyone_ok") == 0)
    out = use_i128 ? anyone_ok_i128() : anyone_ok();
  else if (strcmp(kind, "accrue") == 0)
    out = use_i128 ? accrue_i128() : accrue_fn();
  else if (strcmp(kind, "uses_shares") == 0)
    out = use_i128 ? uses_shares_i128() : uses_shares();
  else if (strcmp(kind, "healthy") == 0)
    out = use_i128 ? healthy_i128(a[0], a[1], a[2]) : healthy_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6])
                   : ok_fn(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  else if (strcmp(kind, "next") == 0)
    out = use_i128 ? next_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6])
                   : next_fn(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  else if (strcmp(kind, "is_coll") == 0)
    out = use_i128 ? is_coll_i128(a[0]) : is_coll(a[0]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "gate") == 0)
    out = use_i128 ? gate_i128() : gate_fn();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
