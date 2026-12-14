/* Independent C11 oracle for Morpho Blue enableLltv leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * WAD leftover = 10000. MAX_LLTV leftover is exclusive (lltv < WAD), unlike
 * setFee leftover of newFee <= MAX_FEE leftover of 2500 inclusive.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t HOST_WAD = 1000000000000000000LL;
static const int64_t SCALE_WAD = 10000LL;

static int64_t cap_ok(int64_t lltv) { return lltv >= 0 && lltv < SCALE_WAD; }
static int64_t zero_ok(int64_t lltv) {
  if (!cap_ok(lltv)) return 0;
  return 1;
}
static int64_t already_fn(int64_t cur) {
  if (cur < 0 || cur > 1) return 0;
  return cur == 1;
}
static int64_t disable_ok(void) { return 0; }
static int64_t ok_fn(int64_t cur, int64_t lltv) {
  if (!cap_ok(lltv)) return 0;
  if (cur < 0 || cur > 1) return 0;
  if (already_fn(cur)) return 0;
  return 1;
}
static int64_t next_fn(int64_t cur, int64_t lltv) {
  if (!ok_fn(cur, lltv)) return 0;
  return 1;
}
static int64_t is_enabled(int64_t cur) {
  if (cur < 0 || cur > 1) return 0;
  return cur == 1;
}
static int64_t recon(void) {
  if (already_fn(0) != 0) return 0;
  if (already_fn(1) != 1) return 0;
  if (zero_ok(0) != 1) return 0;
  if (disable_ok() != 0) return 0;
  if (cap_ok(8600) != 1) return 0;
  if (cap_ok(9999) != 1) return 0;
  if (cap_ok(10000) != 0) return 0;
  if (cap_ok(2501) != 1) return 0;
  if (ok_fn(0, 8600) != 1) return 0;
  if (ok_fn(1, 8600) != 0) return 0;
  if (ok_fn(0, 10000) != 0) return 0;
  if (ok_fn(0, 0) != 1) return 0;
  if (next_fn(0, 8600) != 1) return 0;
  if (next_fn(1, 8600) != 0) return 0;
  if (next_fn(0, 10000) != 0) return 0;
  if (next_fn(0, 0) != 1) return 0;
  if (is_enabled(0) != 0) return 0;
  if (is_enabled(1) != 1) return 0;
  return 1;
}
static int64_t gate_fn(void) {
  int64_t nxt = next_fn(0, 8600);
  if (already_fn(0) != 0) return 0;
  if (zero_ok(0) != 1) return 0;
  if (disable_ok() != 0) return 0;
  if (cap_ok(10000) != 0) return 0;
  if (cap_ok(2501) != 1) return 0;
  if (nxt != 1) return 0;
  if (next_fn(1, 8600) != 0) return 0;
  if (is_enabled(nxt) != 1) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t cap_ok_i128(int64_t lltv) {
  return (__int128)lltv >= 0 && (__int128)lltv < (__int128)SCALE_WAD;
}
static int64_t zero_ok_i128(int64_t lltv) {
  if (!cap_ok_i128(lltv)) return 0;
  return 1;
}
static int64_t already_i128(int64_t cur) {
  if ((__int128)cur < 0 || (__int128)cur > 1) return 0;
  return (__int128)cur == 1;
}
static int64_t disable_ok_i128(void) { return 0; }
static int64_t ok_i128(int64_t cur, int64_t lltv) {
  if (!cap_ok_i128(lltv)) return 0;
  if ((__int128)cur < 0 || (__int128)cur > 1) return 0;
  if (already_i128(cur)) return 0;
  return 1;
}
static int64_t next_i128(int64_t cur, int64_t lltv) {
  if (!ok_i128(cur, lltv)) return 0;
  return 1;
}
static int64_t is_enabled_i128(int64_t cur) {
  if ((__int128)cur < 0 || (__int128)cur > 1) return 0;
  return (__int128)cur == 1;
}
static int64_t recon_i128(void) {
  if (already_i128(0) != 0) return 0;
  if (already_i128(1) != 1) return 0;
  if (zero_ok_i128(0) != 1) return 0;
  if (disable_ok_i128() != 0) return 0;
  if (cap_ok_i128(8600) != 1) return 0;
  if (cap_ok_i128(9999) != 1) return 0;
  if (cap_ok_i128(10000) != 0) return 0;
  if (cap_ok_i128(2501) != 1) return 0;
  if (ok_i128(0, 8600) != 1) return 0;
  if (ok_i128(1, 8600) != 0) return 0;
  if (ok_i128(0, 10000) != 0) return 0;
  if (ok_i128(0, 0) != 1) return 0;
  if (next_i128(0, 8600) != 1) return 0;
  if (next_i128(1, 8600) != 0) return 0;
  if (next_i128(0, 10000) != 0) return 0;
  if (next_i128(0, 0) != 1) return 0;
  if (is_enabled_i128(0) != 0) return 0;
  if (is_enabled_i128(1) != 1) return 0;
  return 1;
}
static int64_t gate_i128(void) {
  int64_t nxt = next_i128(0, 8600);
  if (already_i128(0) != 0) return 0;
  if (zero_ok_i128(0) != 1) return 0;
  if (disable_ok_i128() != 0) return 0;
  if (cap_ok_i128(10000) != 0) return 0;
  if (cap_ok_i128(2501) != 1) return 0;
  if (nxt != 1) return 0;
  if (next_i128(1, 8600) != 0) return 0;
  if (is_enabled_i128(nxt) != 1) return 0;
  return 1;
}
#else
static int64_t cap_ok_i128(int64_t lltv) { return cap_ok(lltv); }
static int64_t zero_ok_i128(int64_t lltv) { return zero_ok(lltv); }
static int64_t already_i128(int64_t cur) { return already_fn(cur); }
static int64_t disable_ok_i128(void) { return disable_ok(); }
static int64_t ok_i128(int64_t cur, int64_t lltv) { return ok_fn(cur, lltv); }
static int64_t next_i128(int64_t cur, int64_t lltv) { return next_fn(cur, lltv); }
static int64_t is_enabled_i128(int64_t cur) { return is_enabled(cur); }
static int64_t recon_i128(void) { return recon(); }
static int64_t gate_i128(void) { return gate_fn(); }
#endif

static int selftest(void) {
  if (already_fn(0) != 0) return 1;
  if (already_fn(1) != 1) return 1;
  if (zero_ok(0) != 1) return 1;
  if (disable_ok() != 0) return 1;
  if (cap_ok(8600) != 1) return 1;
  if (cap_ok(9999) != 1) return 1;
  if (cap_ok(10000) != 0) return 1;
  if (cap_ok(2501) != 1) return 1;
  if (ok_fn(0, 8600) != 1) return 1;
  if (ok_fn(1, 8600) != 0) return 1;
  if (ok_fn(0, 10000) != 0) return 1;
  if (ok_fn(0, 0) != 1) return 1;
  if (ok_fn(1, 0) != 0) return 1;
  if (next_fn(0, 8600) != 1) return 1;
  if (next_fn(1, 8600) != 0) return 1;
  if (next_fn(0, 10000) != 0) return 1;
  if (next_fn(0, 0) != 1) return 1;
  if (next_fn(0, 9999) != 1) return 1;
  if (is_enabled(0) != 0) return 1;
  if (is_enabled(1) != 1) return 1;
  if (next_fn(0, HOST_WAD) != 0) return 1;
  if (already_fn(I64MIN) != 0) return 1;
  if (next_fn(I64MIN, 8600) != 0) return 1;
  if (zero_ok(HOST_WAD) != 0) return 1;
  if (cap_ok(HOST_WAD) != 0) return 1;
  if (already_fn(2) != 0) return 1;
  if (ok_fn(2, 8600) != 0) return 1;
  if (next_i128(0, 8600) != 1) return 1;
  if (ok_i128(1, 8600) != 0) return 1;
  if (cap_ok_i128(10000) != 0) return 1;
  if (cap_ok_i128(2501) != 1) return 1;
  if (zero_ok_i128(0) != 1) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (gate_fn() != 1 || gate_i128() != 1) return 1;
  (void)I64MAX;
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
  if (strcmp(kind, "cap_ok") == 0)
    out = use_i128 ? cap_ok_i128(a[0]) : cap_ok(a[0]);
  else if (strcmp(kind, "zero_ok") == 0)
    out = use_i128 ? zero_ok_i128(a[0]) : zero_ok(a[0]);
  else if (strcmp(kind, "already") == 0)
    out = use_i128 ? already_i128(a[0]) : already_fn(a[0]);
  else if (strcmp(kind, "disable_ok") == 0)
    out = use_i128 ? disable_ok_i128() : disable_ok();
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1]) : ok_fn(a[0], a[1]);
  else if (strcmp(kind, "next") == 0)
    out = use_i128 ? next_i128(a[0], a[1]) : next_fn(a[0], a[1]);
  else if (strcmp(kind, "is_enabled") == 0)
    out = use_i128 ? is_enabled_i128(a[0]) : is_enabled(a[0]);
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
