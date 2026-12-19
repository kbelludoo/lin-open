/* Independent C11 oracle for Morpho Blue supplyCollateral leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * last leftover: 0 = not created; assets leftover of ZERO_ASSETS; onb leftover of ZERO_ADDRESS.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t HOST_WAD = 1000000000000000000LL;

static int64_t created_fn(int64_t last) {
  if (last < 0) return 0;
  return last != 0;
}
static int64_t zero_fn(int64_t assets) {
  if (assets < 0) return 0;
  return assets == 0;
}
static int64_t zero_ok(int64_t assets) { return assets > 0; }
static int64_t onb_fn(int64_t onb) { return onb > 0; }
static int64_t accrue_fn(void) { return 0; }
static int64_t uses_shares(void) { return 0; }
static int64_t anyone_ok(void) { return 1; }
static int64_t ok_fn(int64_t last, int64_t assets, int64_t onb) {
  if (!created_fn(last)) return 0;
  if (!zero_ok(assets)) return 0;
  if (!onb_fn(onb)) return 0;
  return 1;
}
static int64_t next_fn(int64_t coll, int64_t assets, int64_t last, int64_t onb) {
  if (!ok_fn(last, assets, onb)) return 0;
  if (coll < 0) return 0;
  if (assets > I64MAX - coll) return 0;
  return coll + assets;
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
  if (onb_fn(0) != 0) return 0;
  if (onb_fn(1) != 1) return 0;
  if (accrue_fn() != 0) return 0;
  if (uses_shares() != 0) return 0;
  if (anyone_ok() != 1) return 0;
  if (ok_fn(1000, 1000, 1) != 1) return 0;
  if (ok_fn(0, 1000, 1) != 0) return 0;
  if (ok_fn(1000, 0, 1) != 0) return 0;
  if (ok_fn(1000, 1000, 0) != 0) return 0;
  if (next_fn(0, 1000, 1000, 1) != 1000) return 0;
  if (next_fn(500, 1000, 1000, 1) != 1500) return 0;
  if (next_fn(0, 1000, 0, 1) != 0) return 0;
  if (next_fn(0, 0, 1000, 1) != 0) return 0;
  if (next_fn(0, 1000, 1000, 0) != 0) return 0;
  if (is_coll(0) != 0) return 0;
  if (is_coll(1000) != 1) return 0;
  return 1;
}
static int64_t gate_fn(void) {
  int64_t nxt = next_fn(0, 1000, 1000, 1);
  if (created_fn(0) != 0) return 0;
  if (zero_fn(0) != 1) return 0;
  if (onb_fn(0) != 0) return 0;
  if (accrue_fn() != 0) return 0;
  if (uses_shares() != 0) return 0;
  if (anyone_ok() != 1) return 0;
  if (nxt != 1000) return 0;
  if (next_fn(0, 1000, 0, 1) != 0) return 0;
  if (next_fn(500, 1000, 1000, 1) != 1500) return 0;
  if (is_coll(nxt) != 1) return 0;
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
static int64_t onb_i128(int64_t onb) { return (__int128)onb > 0; }
static int64_t accrue_i128(void) { return 0; }
static int64_t uses_shares_i128(void) { return 0; }
static int64_t anyone_ok_i128(void) { return 1; }
static int64_t ok_i128(int64_t last, int64_t assets, int64_t onb) {
  if (!created_i128(last)) return 0;
  if (!zero_ok_i128(assets)) return 0;
  if (!onb_i128(onb)) return 0;
  return 1;
}
static int64_t next_i128(int64_t coll, int64_t assets, int64_t last, int64_t onb) {
  if (!ok_i128(last, assets, onb)) return 0;
  if ((__int128)coll < 0) return 0;
  if ((__int128)assets > (__int128)I64MAX - (__int128)coll) return 0;
  return (int64_t)((__int128)coll + (__int128)assets);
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
  if (onb_i128(0) != 0) return 0;
  if (onb_i128(1) != 1) return 0;
  if (accrue_i128() != 0) return 0;
  if (uses_shares_i128() != 0) return 0;
  if (anyone_ok_i128() != 1) return 0;
  if (ok_i128(1000, 1000, 1) != 1) return 0;
  if (ok_i128(0, 1000, 1) != 0) return 0;
  if (ok_i128(1000, 0, 1) != 0) return 0;
  if (ok_i128(1000, 1000, 0) != 0) return 0;
  if (next_i128(0, 1000, 1000, 1) != 1000) return 0;
  if (next_i128(500, 1000, 1000, 1) != 1500) return 0;
  if (next_i128(0, 1000, 0, 1) != 0) return 0;
  if (next_i128(0, 0, 1000, 1) != 0) return 0;
  if (next_i128(0, 1000, 1000, 0) != 0) return 0;
  if (is_coll_i128(0) != 0) return 0;
  if (is_coll_i128(1000) != 1) return 0;
  return 1;
}
static int64_t gate_i128(void) {
  int64_t nxt = next_i128(0, 1000, 1000, 1);
  if (created_i128(0) != 0) return 0;
  if (zero_i128(0) != 1) return 0;
  if (onb_i128(0) != 0) return 0;
  if (accrue_i128() != 0) return 0;
  if (uses_shares_i128() != 0) return 0;
  if (anyone_ok_i128() != 1) return 0;
  if (nxt != 1000) return 0;
  if (next_i128(0, 1000, 0, 1) != 0) return 0;
  if (next_i128(500, 1000, 1000, 1) != 1500) return 0;
  if (is_coll_i128(nxt) != 1) return 0;
  return 1;
}
#else
static int64_t created_i128(int64_t last) { return created_fn(last); }
static int64_t zero_i128(int64_t assets) { return zero_fn(assets); }
static int64_t zero_ok_i128(int64_t assets) { return zero_ok(assets); }
static int64_t onb_i128(int64_t onb) { return onb_fn(onb); }
static int64_t accrue_i128(void) { return accrue_fn(); }
static int64_t uses_shares_i128(void) { return uses_shares(); }
static int64_t anyone_ok_i128(void) { return anyone_ok(); }
static int64_t ok_i128(int64_t last, int64_t assets, int64_t onb) {
  return ok_fn(last, assets, onb);
}
static int64_t next_i128(int64_t coll, int64_t assets, int64_t last, int64_t onb) {
  return next_fn(coll, assets, last, onb);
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
  if (onb_fn(0) != 0) return 1;
  if (onb_fn(1) != 1) return 1;
  if (accrue_fn() != 0) return 1;
  if (uses_shares() != 0) return 1;
  if (anyone_ok() != 1) return 1;
  if (ok_fn(1000, 1000, 1) != 1) return 1;
  if (ok_fn(0, 1000, 1) != 0) return 1;
  if (ok_fn(1000, 0, 1) != 0) return 1;
  if (ok_fn(1000, 1000, 0) != 0) return 1;
  if (ok_fn(HOST_WAD, 1000, 1) != 1) return 1;
  if (next_fn(0, 1000, 1000, 1) != 1000) return 1;
  if (next_fn(500, 1000, 1000, 1) != 1500) return 1;
  if (next_fn(0, 1000, 0, 1) != 0) return 1;
  if (next_fn(0, 0, 1000, 1) != 0) return 1;
  if (next_fn(0, 1000, 1000, 0) != 0) return 1;
  if (next_fn(0, HOST_WAD, 1000, 1) != HOST_WAD) return 1;
  if (is_coll(0) != 0) return 1;
  if (is_coll(1000) != 1) return 1;
  if (created_fn(I64MIN) != 0) return 1;
  if (zero_ok(I64MIN) != 0) return 1;
  if (onb_fn(I64MIN) != 0) return 1;
  if (next_fn(I64MIN, 1000, 1000, 1) != 0) return 1;
  if (next_fn(I64MAX, 1, 1000, 1) != 0) return 1;
  if (next_i128(0, 1000, 1000, 1) != 1000) return 1;
  if (ok_i128(0, 1000, 1) != 0) return 1;
  if (ok_i128(1000, 0, 1) != 0) return 1;
  if (ok_i128(1000, 1000, 0) != 0) return 1;
  if (zero_ok_i128(0) != 0) return 1;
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
  if (strcmp(kind, "created") == 0)
    out = use_i128 ? created_i128(a[0]) : created_fn(a[0]);
  else if (strcmp(kind, "zero") == 0)
    out = use_i128 ? zero_i128(a[0]) : zero_fn(a[0]);
  else if (strcmp(kind, "zero_ok") == 0)
    out = use_i128 ? zero_ok_i128(a[0]) : zero_ok(a[0]);
  else if (strcmp(kind, "onb") == 0)
    out = use_i128 ? onb_i128(a[0]) : onb_fn(a[0]);
  else if (strcmp(kind, "accrue") == 0)
    out = use_i128 ? accrue_i128() : accrue_fn();
  else if (strcmp(kind, "uses_shares") == 0)
    out = use_i128 ? uses_shares_i128() : uses_shares();
  else if (strcmp(kind, "anyone_ok") == 0)
    out = use_i128 ? anyone_ok_i128() : anyone_ok();
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1], a[2]) : ok_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "next") == 0)
    out = use_i128 ? next_i128(a[0], a[1], a[2], a[3]) : next_fn(a[0], a[1], a[2], a[3]);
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
