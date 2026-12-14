/* Independent C11 oracle for Morpho Blue setFee leftover.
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
static int64_t already_fn(int64_t cur, int64_t neu) {
  if (!amt_ok(cur) || !amt_ok(neu)) return 0;
  return cur == neu;
}
static int64_t cap_ok(int64_t neu) {
  if (!amt_ok(neu) || neu > 2500) return 0;
  return 1;
}
static int64_t ok_fn(int64_t last, int64_t cur, int64_t neu) {
  if (!amt_ok(last) || !amt_ok(cur) || !amt_ok(neu)) return 0;
  if (!created_fn(last) || already_fn(cur, neu) || !cap_ok(neu)) return 0;
  return 1;
}
static int64_t next_fn(int64_t last, int64_t cur, int64_t neu) {
  if (!ok_fn(last, cur, neu)) return 0;
  return neu;
}
static int64_t recon(void) {
  if (created_fn(0) != 0) return 0;
  if (created_fn(1) != 1) return 0;
  if (already_fn(1000, 1000) != 1) return 0;
  if (already_fn(0, 1000) != 0) return 0;
  if (cap_ok(2500) != 1) return 0;
  if (cap_ok(2501) != 0) return 0;
  if (ok_fn(0, 0, 1000) != 0) return 0;
  if (ok_fn(1, 1000, 1000) != 0) return 0;
  if (ok_fn(1, 0, 2501) != 0) return 0;
  if (ok_fn(1, 0, 1000) != 1) return 0;
  if (ok_fn(1, 0, 2500) != 1) return 0;
  if (ok_fn(1, 1000, 0) != 1) return 0;
  if (next_fn(1, 0, 1000) != 1000) return 0;
  if (next_fn(1, 1000, 500) != 500) return 0;
  if (next_fn(1, 0, 2500) != 2500) return 0;
  if (next_fn(1, 1000, 0) != 0) return 0;
  if (next_fn(0, 0, 1000) != 0) return 0;
  if (next_fn(1, 1000, 1000) != 0) return 0;
  if (next_fn(1, 0, 2501) != 0) return 0;
  return 1;
}
static int64_t fee_gate(void) {
  if (next_fn(1, 0, 1000) != 1000) return 0;
  if (next_fn(1, 0, 2500) != 2500) return 0;
  if (next_fn(0, 0, 1000) != 0) return 0;
  if (next_fn(1, 1000, 1000) != 0) return 0;
  if (next_fn(1, 0, 2501) != 0) return 0;
  if (ok_fn(1, 1000, 0) != 1) return 0;
  if (ok_fn(1, 0, 0) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t amt_ok_i128(int64_t a) { return (__int128)a >= 0 && (__int128)a <= 65535; }
static int64_t created_i128(int64_t last) {
  if (!amt_ok_i128(last)) return 0;
  return (__int128)last != 0;
}
static int64_t already_i128(int64_t cur, int64_t neu) {
  if (!amt_ok_i128(cur) || !amt_ok_i128(neu)) return 0;
  return (__int128)cur == (__int128)neu;
}
static int64_t cap_ok_i128(int64_t neu) {
  if (!amt_ok_i128(neu) || (__int128)neu > 2500) return 0;
  return 1;
}
static int64_t ok_i128(int64_t last, int64_t cur, int64_t neu) {
  if (!amt_ok_i128(last) || !amt_ok_i128(cur) || !amt_ok_i128(neu)) return 0;
  if (!created_i128(last) || already_i128(cur, neu) || !cap_ok_i128(neu)) return 0;
  return 1;
}
static int64_t next_i128(int64_t last, int64_t cur, int64_t neu) {
  if (!ok_i128(last, cur, neu)) return 0;
  return neu;
}
static int64_t recon_i128(void) {
  if (created_i128(0) != 0) return 0;
  if (created_i128(1) != 1) return 0;
  if (already_i128(1000, 1000) != 1) return 0;
  if (already_i128(0, 1000) != 0) return 0;
  if (cap_ok_i128(2500) != 1) return 0;
  if (cap_ok_i128(2501) != 0) return 0;
  if (ok_i128(0, 0, 1000) != 0) return 0;
  if (ok_i128(1, 1000, 1000) != 0) return 0;
  if (ok_i128(1, 0, 2501) != 0) return 0;
  if (ok_i128(1, 0, 1000) != 1) return 0;
  if (ok_i128(1, 0, 2500) != 1) return 0;
  if (ok_i128(1, 1000, 0) != 1) return 0;
  if (next_i128(1, 0, 1000) != 1000) return 0;
  if (next_i128(1, 1000, 500) != 500) return 0;
  if (next_i128(1, 0, 2500) != 2500) return 0;
  if (next_i128(1, 1000, 0) != 0) return 0;
  if (next_i128(0, 0, 1000) != 0) return 0;
  if (next_i128(1, 1000, 1000) != 0) return 0;
  if (next_i128(1, 0, 2501) != 0) return 0;
  return 1;
}
static int64_t fee_gate_i128(void) {
  if (next_i128(1, 0, 1000) != 1000) return 0;
  if (next_i128(1, 0, 2500) != 2500) return 0;
  if (next_i128(0, 0, 1000) != 0) return 0;
  if (next_i128(1, 1000, 1000) != 0) return 0;
  if (next_i128(1, 0, 2501) != 0) return 0;
  if (ok_i128(1, 1000, 0) != 1) return 0;
  if (ok_i128(1, 0, 0) != 0) return 0;
  return 1;
}
#else
static int64_t amt_ok_i128(int64_t a) { return amt_ok(a); }
static int64_t created_i128(int64_t last) { return created_fn(last); }
static int64_t already_i128(int64_t cur, int64_t neu) { return already_fn(cur, neu); }
static int64_t cap_ok_i128(int64_t neu) { return cap_ok(neu); }
static int64_t ok_i128(int64_t last, int64_t cur, int64_t neu) { return ok_fn(last, cur, neu); }
static int64_t next_i128(int64_t last, int64_t cur, int64_t neu) { return next_fn(last, cur, neu); }
static int64_t recon_i128(void) { return recon(); }
static int64_t fee_gate_i128(void) { return fee_gate(); }
#endif

static int selftest(void) {
  if (created_fn(0) != 0) return 1;
  if (created_fn(1) != 1) return 1;
  if (already_fn(1000, 1000) != 1) return 1;
  if (already_fn(0, 1000) != 0) return 1;
  if (cap_ok(0) != 1) return 1;
  if (cap_ok(1000) != 1) return 1;
  if (cap_ok(2500) != 1) return 1;
  if (cap_ok(2501) != 0) return 1;
  if (ok_fn(0, 0, 1000) != 0) return 1;
  if (ok_fn(1, 1000, 1000) != 0) return 1;
  if (ok_fn(1, 0, 2501) != 0) return 1;
  if (ok_fn(1, 0, 1000) != 1) return 1;
  if (ok_fn(1, 0, 2500) != 1) return 1;
  if (ok_fn(1, 1000, 0) != 1) return 1;
  if (ok_fn(1, 0, 0) != 0) return 1;
  if (next_fn(1, 0, 1000) != 1000) return 1;
  if (next_fn(1, 1000, 500) != 500) return 1;
  if (next_fn(1, 0, 2500) != 2500) return 1;
  if (next_fn(1, 1000, 0) != 0) return 1;
  if (next_fn(0, 0, 1000) != 0) return 1;
  if (next_fn(1, 1000, 1000) != 0) return 1;
  if (next_fn(1, 0, 2501) != 0) return 1;
  if (next_fn(1, 0, HOST_WAD) != 0) return 1;
  if (created_fn(I64MIN) != 0) return 1;
  if (next_fn(I64MIN, 0, 1000) != 0) return 1;
  if (cap_ok(HOST_WAD) != 0) return 1;
  if (next_i128(1, 0, 1000) != 1000) return 1;
  if (next_i128(1, 0, 2500) != 2500) return 1;
  if (ok_i128(1, 1000, 0) != 1) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (fee_gate() != 1 || fee_gate_i128() != 1) return 1;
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
  else if (strcmp(kind, "already") == 0)
    out = use_i128 ? already_i128(a[0], a[1]) : already_fn(a[0], a[1]);
  else if (strcmp(kind, "cap_ok") == 0)
    out = use_i128 ? cap_ok_i128(a[0]) : cap_ok(a[0]);
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1], a[2]) : ok_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "next") == 0)
    out = use_i128 ? next_i128(a[0], a[1], a[2]) : next_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "fee_gate") == 0)
    out = use_i128 ? fee_gate_i128() : fee_gate();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
