/* Independent C11 oracle for Morpho Blue setOwner leftover.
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

static int64_t addr_ok(int64_t a) { return a >= 0 && a <= 65535; }
static int64_t ctor_ok(int64_t neu) {
  if (!addr_ok(neu)) return 0;
  return neu != 0;
}
static int64_t already_fn(int64_t cur, int64_t neu) {
  if (!addr_ok(cur) || !addr_ok(neu)) return 0;
  return cur == neu;
}
static int64_t set_zero_ok(int64_t neu) {
  if (!addr_ok(neu)) return 0;
  return 1;
}
static int64_t ok_fn(int64_t cur, int64_t neu) {
  if (!addr_ok(cur) || !addr_ok(neu)) return 0;
  if (already_fn(cur, neu)) return 0;
  return 1;
}
static int64_t next_fn(int64_t cur, int64_t neu) {
  if (!ok_fn(cur, neu)) return 0;
  return neu;
}
static int64_t ctor_next(int64_t neu) {
  if (!ctor_ok(neu)) return 0;
  return neu;
}
static int64_t is_owner(int64_t cur, int64_t who) {
  if (!addr_ok(cur) || !addr_ok(who)) return 0;
  return cur == who;
}
static int64_t recon(void) {
  if (ctor_ok(0) != 0) return 0;
  if (ctor_ok(1) != 1) return 0;
  if (ctor_next(0) != 0) return 0;
  if (ctor_next(1) != 1) return 0;
  if (already_fn(1, 1) != 1) return 0;
  if (already_fn(1, 2) != 0) return 0;
  if (already_fn(1, 0) != 0) return 0;
  if (set_zero_ok(0) != 1) return 0;
  if (ok_fn(1, 2) != 1) return 0;
  if (ok_fn(1, 1) != 0) return 0;
  if (ok_fn(1, 0) != 1) return 0;
  if (next_fn(1, 2) != 2) return 0;
  if (next_fn(1, 0) != 0) return 0;
  if (next_fn(1, 1) != 0) return 0;
  if (is_owner(2, 1) != 0) return 0;
  if (is_owner(2, 2) != 1) return 0;
  return 1;
}
static int64_t gate_fn(void) {
  int64_t nxt = next_fn(1, 2);
  if (ctor_ok(0) != 0) return 0;
  if (set_zero_ok(0) != 1) return 0;
  if (ok_fn(1, 0) != 1) return 0;
  if (nxt != 2) return 0;
  if (next_fn(1, 1) != 0) return 0;
  if (is_owner(nxt, 1) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t addr_ok_i128(int64_t a) { return (__int128)a >= 0 && (__int128)a <= 65535; }
static int64_t ctor_ok_i128(int64_t neu) {
  if (!addr_ok_i128(neu)) return 0;
  return (__int128)neu != 0;
}
static int64_t already_i128(int64_t cur, int64_t neu) {
  if (!addr_ok_i128(cur) || !addr_ok_i128(neu)) return 0;
  return (__int128)cur == (__int128)neu;
}
static int64_t set_zero_ok_i128(int64_t neu) {
  if (!addr_ok_i128(neu)) return 0;
  return 1;
}
static int64_t ok_i128(int64_t cur, int64_t neu) {
  if (!addr_ok_i128(cur) || !addr_ok_i128(neu)) return 0;
  if (already_i128(cur, neu)) return 0;
  return 1;
}
static int64_t next_i128(int64_t cur, int64_t neu) {
  if (!ok_i128(cur, neu)) return 0;
  return neu;
}
static int64_t ctor_next_i128(int64_t neu) {
  if (!ctor_ok_i128(neu)) return 0;
  return neu;
}
static int64_t is_owner_i128(int64_t cur, int64_t who) {
  if (!addr_ok_i128(cur) || !addr_ok_i128(who)) return 0;
  return (__int128)cur == (__int128)who;
}
static int64_t recon_i128(void) {
  if (ctor_ok_i128(0) != 0) return 0;
  if (ctor_ok_i128(1) != 1) return 0;
  if (ctor_next_i128(0) != 0) return 0;
  if (ctor_next_i128(1) != 1) return 0;
  if (already_i128(1, 1) != 1) return 0;
  if (already_i128(1, 2) != 0) return 0;
  if (already_i128(1, 0) != 0) return 0;
  if (set_zero_ok_i128(0) != 1) return 0;
  if (ok_i128(1, 2) != 1) return 0;
  if (ok_i128(1, 1) != 0) return 0;
  if (ok_i128(1, 0) != 1) return 0;
  if (next_i128(1, 2) != 2) return 0;
  if (next_i128(1, 0) != 0) return 0;
  if (next_i128(1, 1) != 0) return 0;
  if (is_owner_i128(2, 1) != 0) return 0;
  if (is_owner_i128(2, 2) != 1) return 0;
  return 1;
}
static int64_t gate_i128(void) {
  int64_t nxt = next_i128(1, 2);
  if (ctor_ok_i128(0) != 0) return 0;
  if (set_zero_ok_i128(0) != 1) return 0;
  if (ok_i128(1, 0) != 1) return 0;
  if (nxt != 2) return 0;
  if (next_i128(1, 1) != 0) return 0;
  if (is_owner_i128(nxt, 1) != 0) return 0;
  return 1;
}
#else
static int64_t addr_ok_i128(int64_t a) { return addr_ok(a); }
static int64_t ctor_ok_i128(int64_t neu) { return ctor_ok(neu); }
static int64_t already_i128(int64_t cur, int64_t neu) { return already_fn(cur, neu); }
static int64_t set_zero_ok_i128(int64_t neu) { return set_zero_ok(neu); }
static int64_t ok_i128(int64_t cur, int64_t neu) { return ok_fn(cur, neu); }
static int64_t next_i128(int64_t cur, int64_t neu) { return next_fn(cur, neu); }
static int64_t ctor_next_i128(int64_t neu) { return ctor_next(neu); }
static int64_t is_owner_i128(int64_t cur, int64_t who) { return is_owner(cur, who); }
static int64_t recon_i128(void) { return recon(); }
static int64_t gate_i128(void) { return gate_fn(); }
#endif

static int selftest(void) {
  if (ctor_ok(0) != 0) return 1;
  if (ctor_ok(1) != 1) return 1;
  if (ctor_next(0) != 0) return 1;
  if (ctor_next(1) != 1) return 1;
  if (already_fn(1, 1) != 1) return 1;
  if (already_fn(1, 2) != 0) return 1;
  if (already_fn(1, 0) != 0) return 1;
  if (set_zero_ok(0) != 1) return 1;
  if (ok_fn(1, 2) != 1) return 1;
  if (ok_fn(1, 1) != 0) return 1;
  if (ok_fn(1, 0) != 1) return 1;
  if (ok_fn(0, 1) != 1) return 1;
  if (next_fn(1, 2) != 2) return 1;
  if (next_fn(1, 0) != 0) return 1;
  if (next_fn(1, 1) != 0) return 1;
  if (is_owner(2, 1) != 0) return 1;
  if (is_owner(2, 2) != 1) return 1;
  if (next_fn(1, HOST_WAD) != 0) return 1;
  if (already_fn(I64MIN, 1) != 0) return 1;
  if (next_fn(I64MIN, 1) != 0) return 1;
  if (ctor_ok(HOST_WAD) != 0) return 1;
  if (addr_ok(65535) != 1) return 1;
  if (addr_ok(65536) != 0) return 1;
  if (next_i128(1, 2) != 2) return 1;
  if (ok_i128(1, 0) != 1) return 1;
  if (ctor_ok_i128(0) != 0) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (gate_fn() != 1 || gate_i128() != 1) return 1;
  (void)I64MAX;
  (void)addr_ok_i128;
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
  if (strcmp(kind, "addr_ok") == 0)
    out = use_i128 ? addr_ok_i128(a[0]) : addr_ok(a[0]);
  else if (strcmp(kind, "ctor_ok") == 0)
    out = use_i128 ? ctor_ok_i128(a[0]) : ctor_ok(a[0]);
  else if (strcmp(kind, "already") == 0)
    out = use_i128 ? already_i128(a[0], a[1]) : already_fn(a[0], a[1]);
  else if (strcmp(kind, "set_zero_ok") == 0)
    out = use_i128 ? set_zero_ok_i128(a[0]) : set_zero_ok(a[0]);
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1]) : ok_fn(a[0], a[1]);
  else if (strcmp(kind, "next") == 0)
    out = use_i128 ? next_i128(a[0], a[1]) : next_fn(a[0], a[1]);
  else if (strcmp(kind, "ctor_next") == 0)
    out = use_i128 ? ctor_next_i128(a[0]) : ctor_next(a[0]);
  else if (strcmp(kind, "is_owner") == 0)
    out = use_i128 ? is_owner_i128(a[0], a[1]) : is_owner(a[0], a[1]);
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
