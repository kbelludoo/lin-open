/* Independent C11 oracle for Morpho Blue public accrueInterest leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * lu leftover of lastUpdate as an argument; now leftover of block.timestamp
 * as an unused wrapper argument (the wrapper does not itself write lastUpdate).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t HOST_WAD = 1000000000000000000LL;

static int64_t ts_ok(int64_t t) {
  if (t <= 0) return 0;
  if (t > 65535) return 0;
  return 1;
}
static int64_t created_fn(int64_t lu) {
  if (!ts_ok(lu)) return 0;
  return 1;
}
static int64_t anyone_ok(void) { return 1; }
static int64_t owner_ok(void) { return 0; }
static int64_t already_fn(void) { return 0; }
static int64_t calls_accrue(void) { return 1; }
static int64_t skip_accrue(void) { return 0; }
static int64_t wrapper_writes(void) { return 0; }
static int64_t uses_taylor(void) { return 0; }
static int64_t uses_fee(void) { return 0; }
static int64_t uses_irm(void) { return 0; }
static int64_t uses_keccak(void) { return 0; }
static int64_t wad_fn(void) { return 10000; }
static int64_t ok_fn(int64_t lu) {
  if (!created_fn(lu)) return 0;
  return 1;
}
static int64_t next_fn(int64_t lu, int64_t now) {
  if (!created_fn(lu)) return 0;
  if (now < 0) return 0;
  if (now > 65535) return 0;
  return lu;
}
static int64_t is_created(int64_t lu) {
  if (!created_fn(lu)) return 0;
  return 1;
}
static int64_t recon(void) {
  if (created_fn(0) != 0) return 0;
  if (created_fn(1) != 1) return 0;
  if (created_fn(1000) != 1) return 0;
  if (anyone_ok() != 1) return 0;
  if (owner_ok() != 0) return 0;
  if (already_fn() != 0) return 0;
  if (skip_accrue() != 0) return 0;
  if (calls_accrue() != 1) return 0;
  if (uses_taylor() != 0) return 0;
  if (uses_fee() != 0) return 0;
  if (uses_irm() != 0) return 0;
  if (uses_keccak() != 0) return 0;
  if (wrapper_writes() != 0) return 0;
  if (ok_fn(1) != 1) return 0;
  if (ok_fn(0) != 0) return 0;
  if (ok_fn(1000) != 1) return 0;
  if (next_fn(0, 2000) != 0) return 0;
  if (next_fn(1000, 2000) != 1000) return 0;
  if (next_fn(1000, 1000) != 1000) return 0;
  if (is_created(1000) != 1) return 0;
  return 1;
}
static int64_t gate_fn(void) {
  int64_t first = ok_fn(1000);
  int64_t again = ok_fn(1000);
  int64_t nxt = next_fn(1000, 2000);
  if (created_fn(0) != 0) return 0;
  if (created_fn(1) != 1) return 0;
  if (first != 1) return 0;
  if (again != 1) return 0;
  if (already_fn() != 0) return 0;
  if (calls_accrue() != 1) return 0;
  if (skip_accrue() != 0) return 0;
  if (wrapper_writes() != 0) return 0;
  if (uses_taylor() != 0) return 0;
  if (uses_fee() != 0) return 0;
  if (nxt != 1000) return 0;
  if (next_fn(0, 2000) != 0) return 0;
  if (owner_ok() != 0) return 0;
  if (anyone_ok() != 1) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t ts_ok_i128(int64_t t) {
  if ((__int128)t <= 0) return 0;
  if ((__int128)t > 65535) return 0;
  return 1;
}
static int64_t created_i128(int64_t lu) {
  if (!ts_ok_i128(lu)) return 0;
  return 1;
}
static int64_t anyone_ok_i128(void) { return 1; }
static int64_t owner_ok_i128(void) { return 0; }
static int64_t already_i128(void) { return 0; }
static int64_t calls_accrue_i128(void) { return 1; }
static int64_t skip_accrue_i128(void) { return 0; }
static int64_t wrapper_writes_i128(void) { return 0; }
static int64_t uses_taylor_i128(void) { return 0; }
static int64_t uses_fee_i128(void) { return 0; }
static int64_t uses_irm_i128(void) { return 0; }
static int64_t uses_keccak_i128(void) { return 0; }
static int64_t wad_i128(void) { return 10000; }
static int64_t ok_i128(int64_t lu) {
  if (!created_i128(lu)) return 0;
  return 1;
}
static int64_t next_i128(int64_t lu, int64_t now) {
  if (!created_i128(lu)) return 0;
  if ((__int128)now < 0) return 0;
  if ((__int128)now > 65535) return 0;
  return lu;
}
static int64_t is_created_i128(int64_t lu) {
  if (!created_i128(lu)) return 0;
  return 1;
}
static int64_t recon_i128(void) {
  if (created_i128(0) != 0) return 0;
  if (created_i128(1) != 1) return 0;
  if (created_i128(1000) != 1) return 0;
  if (anyone_ok_i128() != 1) return 0;
  if (owner_ok_i128() != 0) return 0;
  if (already_i128() != 0) return 0;
  if (skip_accrue_i128() != 0) return 0;
  if (calls_accrue_i128() != 1) return 0;
  if (uses_taylor_i128() != 0) return 0;
  if (uses_fee_i128() != 0) return 0;
  if (uses_irm_i128() != 0) return 0;
  if (uses_keccak_i128() != 0) return 0;
  if (wrapper_writes_i128() != 0) return 0;
  if (ok_i128(1) != 1) return 0;
  if (ok_i128(0) != 0) return 0;
  if (ok_i128(1000) != 1) return 0;
  if (next_i128(0, 2000) != 0) return 0;
  if (next_i128(1000, 2000) != 1000) return 0;
  if (next_i128(1000, 1000) != 1000) return 0;
  if (is_created_i128(1000) != 1) return 0;
  return 1;
}
static int64_t gate_i128(void) {
  int64_t first = ok_i128(1000);
  int64_t again = ok_i128(1000);
  int64_t nxt = next_i128(1000, 2000);
  if (created_i128(0) != 0) return 0;
  if (created_i128(1) != 1) return 0;
  if (first != 1) return 0;
  if (again != 1) return 0;
  if (already_i128() != 0) return 0;
  if (calls_accrue_i128() != 1) return 0;
  if (skip_accrue_i128() != 0) return 0;
  if (wrapper_writes_i128() != 0) return 0;
  if (uses_taylor_i128() != 0) return 0;
  if (uses_fee_i128() != 0) return 0;
  if (nxt != 1000) return 0;
  if (next_i128(0, 2000) != 0) return 0;
  if (owner_ok_i128() != 0) return 0;
  if (anyone_ok_i128() != 1) return 0;
  return 1;
}
#else
static int64_t ts_ok_i128(int64_t t) { return ts_ok(t); }
static int64_t created_i128(int64_t lu) { return created_fn(lu); }
static int64_t anyone_ok_i128(void) { return anyone_ok(); }
static int64_t owner_ok_i128(void) { return owner_ok(); }
static int64_t already_i128(void) { return already_fn(); }
static int64_t calls_accrue_i128(void) { return calls_accrue(); }
static int64_t skip_accrue_i128(void) { return skip_accrue(); }
static int64_t wrapper_writes_i128(void) { return wrapper_writes(); }
static int64_t uses_taylor_i128(void) { return uses_taylor(); }
static int64_t uses_fee_i128(void) { return uses_fee(); }
static int64_t uses_irm_i128(void) { return uses_irm(); }
static int64_t uses_keccak_i128(void) { return uses_keccak(); }
static int64_t wad_i128(void) { return wad_fn(); }
static int64_t ok_i128(int64_t lu) { return ok_fn(lu); }
static int64_t next_i128(int64_t lu, int64_t now) { return next_fn(lu, now); }
static int64_t is_created_i128(int64_t lu) { return is_created(lu); }
static int64_t recon_i128(void) { return recon(); }
static int64_t gate_i128(void) { return gate_fn(); }
#endif

static int selftest(void) {
  if (created_fn(0) != 0) return 1;
  if (created_fn(1) != 1) return 1;
  if (created_fn(1000) != 1) return 1;
  if (created_fn(I64MIN) != 0) return 1;
  if (created_fn(HOST_WAD) != 0) return 1;
  if (anyone_ok() != 1) return 1;
  if (owner_ok() != 0) return 1;
  if (already_fn() != 0) return 1;
  if (calls_accrue() != 1) return 1;
  if (skip_accrue() != 0) return 1;
  if (wrapper_writes() != 0) return 1;
  if (uses_taylor() != 0) return 1;
  if (uses_fee() != 0) return 1;
  if (uses_irm() != 0) return 1;
  if (uses_keccak() != 0) return 1;
  if (ok_fn(1) != 1) return 1;
  if (ok_fn(0) != 0) return 1;
  if (ok_fn(1000) != 1) return 1;
  if (ok_fn(I64MIN) != 0) return 1;
  if (ok_fn(HOST_WAD) != 0) return 1;
  if (next_fn(0, 2000) != 0) return 1;
  if (next_fn(1000, 2000) != 1000) return 1;
  if (next_fn(1000, 1000) != 1000) return 1;
  if (next_fn(1000, 0) != 1000) return 1;
  if (next_fn(1000, I64MIN) != 0) return 1;
  if (next_fn(1000, HOST_WAD) != 0) return 1;
  if (is_created(1000) != 1) return 1;
  if (is_created(0) != 0) return 1;
  if (ts_ok(1) != 1) return 1;
  if (ts_ok(0) != 0) return 1;
  if (ts_ok(65535) != 1) return 1;
  if (ts_ok(65536) != 0) return 1;
  if (wad_fn() != 10000) return 1;
  if (created_i128(1000) != 1) return 1;
  if (ok_i128(0) != 0) return 1;
  if (next_i128(1000, 2000) != 1000) return 1;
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
  if (strcmp(kind, "ts_ok") == 0)
    out = use_i128 ? ts_ok_i128(a[0]) : ts_ok(a[0]);
  else if (strcmp(kind, "created") == 0)
    out = use_i128 ? created_i128(a[0]) : created_fn(a[0]);
  else if (strcmp(kind, "anyone_ok") == 0)
    out = use_i128 ? anyone_ok_i128() : anyone_ok();
  else if (strcmp(kind, "owner_ok") == 0)
    out = use_i128 ? owner_ok_i128() : owner_ok();
  else if (strcmp(kind, "already") == 0)
    out = use_i128 ? already_i128() : already_fn();
  else if (strcmp(kind, "calls_accrue") == 0)
    out = use_i128 ? calls_accrue_i128() : calls_accrue();
  else if (strcmp(kind, "skip_accrue") == 0)
    out = use_i128 ? skip_accrue_i128() : skip_accrue();
  else if (strcmp(kind, "wrapper_writes") == 0)
    out = use_i128 ? wrapper_writes_i128() : wrapper_writes();
  else if (strcmp(kind, "uses_taylor") == 0)
    out = use_i128 ? uses_taylor_i128() : uses_taylor();
  else if (strcmp(kind, "uses_fee") == 0)
    out = use_i128 ? uses_fee_i128() : uses_fee();
  else if (strcmp(kind, "uses_irm") == 0)
    out = use_i128 ? uses_irm_i128() : uses_irm();
  else if (strcmp(kind, "uses_keccak") == 0)
    out = use_i128 ? uses_keccak_i128() : uses_keccak();
  else if (strcmp(kind, "wad") == 0)
    out = use_i128 ? wad_i128() : wad_fn();
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0]) : ok_fn(a[0]);
  else if (strcmp(kind, "next") == 0)
    out = use_i128 ? next_i128(a[0], a[1]) : next_fn(a[0], a[1]);
  else if (strcmp(kind, "is_created") == 0)
    out = use_i128 ? is_created_i128(a[0]) : is_created(a[0]);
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
