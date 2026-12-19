/* Independent C11 oracle for Morpho Blue setAuthorization leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * cur leftover of isAuthorized[msg.sender][authorized]; neu leftover of newIsAuthorized;
 * authorized leftover of the nested mapping key (authorizer is always the caller).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t HOST_WAD = 1000000000000000000LL;

static int64_t addr_ok(int64_t a) {
  if (a < 0) return 0;
  if (a > 65535) return 0;
  return 1;
}
static int64_t bool_ok(int64_t b) {
  if (b < 0) return 0;
  if (b > 1) return 0;
  return 1;
}
static int64_t already_fn(int64_t cur, int64_t neu) {
  if (!bool_ok(cur) || !bool_ok(neu)) return 0;
  return cur == neu;
}
static int64_t owner_ok(void) { return 0; }
static int64_t zero_ok(int64_t authorized) { return addr_ok(authorized); }
static int64_t self_ok(void) { return 1; }
static int64_t sig_ok(void) { return 0; }
static int64_t disable_ok(void) { return 1; }
static int64_t sender_ok(void) { return 1; }
static int64_t ok_fn(int64_t cur, int64_t neu, int64_t authorized) {
  if (!addr_ok(authorized) || !bool_ok(cur) || !bool_ok(neu)) return 0;
  if (already_fn(cur, neu)) return 0;
  return 1;
}
static int64_t next_fn(int64_t cur, int64_t neu, int64_t authorized) {
  if (!ok_fn(cur, neu, authorized)) return 0;
  return neu;
}
static int64_t is_auth(int64_t cur) {
  if (!bool_ok(cur)) return 0;
  return cur == 1;
}
static int64_t recon(void) {
  if (already_fn(0, 1) != 0) return 0;
  if (already_fn(1, 1) != 1) return 0;
  if (already_fn(0, 0) != 1) return 0;
  if (already_fn(1, 0) != 0) return 0;
  if (owner_ok() != 0) return 0;
  if (zero_ok(0) != 1) return 0;
  if (self_ok() != 1) return 0;
  if (sig_ok() != 0) return 0;
  if (disable_ok() != 1) return 0;
  if (sender_ok() != 1) return 0;
  if (ok_fn(0, 1, 1) != 1) return 0;
  if (ok_fn(1, 1, 1) != 0) return 0;
  if (ok_fn(1, 0, 1) != 1) return 0;
  if (ok_fn(0, 0, 1) != 0) return 0;
  if (ok_fn(0, 1, 0) != 1) return 0;
  if (next_fn(0, 1, 1) != 1) return 0;
  if (next_fn(1, 0, 1) != 0) return 0;
  if (next_fn(1, 1, 1) != 0) return 0;
  if (next_fn(0, 0, 1) != 0) return 0;
  if (next_fn(0, 1, 0) != 1) return 0;
  if (is_auth(1) != 1) return 0;
  if (is_auth(0) != 0) return 0;
  return 1;
}
static int64_t gate_fn(void) {
  int64_t nxt = next_fn(0, 1, 1);
  int64_t rev = next_fn(1, 0, 1);
  if (already_fn(1, 1) != 1) return 0;
  if (owner_ok() != 0) return 0;
  if (zero_ok(0) != 1) return 0;
  if (self_ok() != 1) return 0;
  if (sig_ok() != 0) return 0;
  if (disable_ok() != 1) return 0;
  if (sender_ok() != 1) return 0;
  if (nxt != 1) return 0;
  if (rev != 0) return 0;
  if (next_fn(1, 1, 1) != 0) return 0;
  if (ok_fn(0, 0, 1) != 0) return 0;
  if (is_auth(nxt) != 1) return 0;
  if (is_auth(rev) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t addr_ok_i128(int64_t a) {
  if ((__int128)a < 0) return 0;
  if ((__int128)a > 65535) return 0;
  return 1;
}
static int64_t bool_ok_i128(int64_t b) {
  if ((__int128)b < 0) return 0;
  if ((__int128)b > 1) return 0;
  return 1;
}
static int64_t already_i128(int64_t cur, int64_t neu) {
  if (!bool_ok_i128(cur) || !bool_ok_i128(neu)) return 0;
  return (__int128)cur == (__int128)neu;
}
static int64_t owner_ok_i128(void) { return 0; }
static int64_t zero_ok_i128(int64_t authorized) { return addr_ok_i128(authorized); }
static int64_t self_ok_i128(void) { return 1; }
static int64_t sig_ok_i128(void) { return 0; }
static int64_t disable_ok_i128(void) { return 1; }
static int64_t sender_ok_i128(void) { return 1; }
static int64_t ok_i128(int64_t cur, int64_t neu, int64_t authorized) {
  if (!addr_ok_i128(authorized) || !bool_ok_i128(cur) || !bool_ok_i128(neu)) return 0;
  if (already_i128(cur, neu)) return 0;
  return 1;
}
static int64_t next_i128(int64_t cur, int64_t neu, int64_t authorized) {
  if (!ok_i128(cur, neu, authorized)) return 0;
  return (int64_t)((__int128)neu);
}
static int64_t is_auth_i128(int64_t cur) {
  if (!bool_ok_i128(cur)) return 0;
  return (__int128)cur == 1;
}
static int64_t recon_i128(void) {
  if (already_i128(0, 1) != 0) return 0;
  if (already_i128(1, 1) != 1) return 0;
  if (already_i128(0, 0) != 1) return 0;
  if (already_i128(1, 0) != 0) return 0;
  if (owner_ok_i128() != 0) return 0;
  if (zero_ok_i128(0) != 1) return 0;
  if (self_ok_i128() != 1) return 0;
  if (sig_ok_i128() != 0) return 0;
  if (disable_ok_i128() != 1) return 0;
  if (sender_ok_i128() != 1) return 0;
  if (ok_i128(0, 1, 1) != 1) return 0;
  if (ok_i128(1, 1, 1) != 0) return 0;
  if (ok_i128(1, 0, 1) != 1) return 0;
  if (ok_i128(0, 0, 1) != 0) return 0;
  if (ok_i128(0, 1, 0) != 1) return 0;
  if (next_i128(0, 1, 1) != 1) return 0;
  if (next_i128(1, 0, 1) != 0) return 0;
  if (next_i128(1, 1, 1) != 0) return 0;
  if (next_i128(0, 0, 1) != 0) return 0;
  if (next_i128(0, 1, 0) != 1) return 0;
  if (is_auth_i128(1) != 1) return 0;
  if (is_auth_i128(0) != 0) return 0;
  return 1;
}
static int64_t gate_i128(void) {
  int64_t nxt = next_i128(0, 1, 1);
  int64_t rev = next_i128(1, 0, 1);
  if (already_i128(1, 1) != 1) return 0;
  if (owner_ok_i128() != 0) return 0;
  if (zero_ok_i128(0) != 1) return 0;
  if (self_ok_i128() != 1) return 0;
  if (sig_ok_i128() != 0) return 0;
  if (disable_ok_i128() != 1) return 0;
  if (sender_ok_i128() != 1) return 0;
  if (nxt != 1) return 0;
  if (rev != 0) return 0;
  if (next_i128(1, 1, 1) != 0) return 0;
  if (ok_i128(0, 0, 1) != 0) return 0;
  if (is_auth_i128(nxt) != 1) return 0;
  if (is_auth_i128(rev) != 0) return 0;
  return 1;
}
#else
static int64_t addr_ok_i128(int64_t a) { return addr_ok(a); }
static int64_t bool_ok_i128(int64_t b) { return bool_ok(b); }
static int64_t already_i128(int64_t cur, int64_t neu) { return already_fn(cur, neu); }
static int64_t owner_ok_i128(void) { return owner_ok(); }
static int64_t zero_ok_i128(int64_t authorized) { return zero_ok(authorized); }
static int64_t self_ok_i128(void) { return self_ok(); }
static int64_t sig_ok_i128(void) { return sig_ok(); }
static int64_t disable_ok_i128(void) { return disable_ok(); }
static int64_t sender_ok_i128(void) { return sender_ok(); }
static int64_t ok_i128(int64_t cur, int64_t neu, int64_t authorized) {
  return ok_fn(cur, neu, authorized);
}
static int64_t next_i128(int64_t cur, int64_t neu, int64_t authorized) {
  return next_fn(cur, neu, authorized);
}
static int64_t is_auth_i128(int64_t cur) { return is_auth(cur); }
static int64_t recon_i128(void) { return recon(); }
static int64_t gate_i128(void) { return gate_fn(); }
#endif

static int selftest(void) {
  if (already_fn(0, 1) != 0) return 1;
  if (already_fn(1, 1) != 1) return 1;
  if (already_fn(0, 0) != 1) return 1;
  if (already_fn(1, 0) != 0) return 1;
  if (owner_ok() != 0) return 1;
  if (zero_ok(0) != 1) return 1;
  if (zero_ok(1) != 1) return 1;
  if (self_ok() != 1) return 1;
  if (sig_ok() != 0) return 1;
  if (disable_ok() != 1) return 1;
  if (sender_ok() != 1) return 1;
  if (ok_fn(0, 1, 1) != 1) return 1;
  if (ok_fn(1, 1, 1) != 0) return 1;
  if (ok_fn(1, 0, 1) != 1) return 1;
  if (ok_fn(0, 0, 1) != 0) return 1;
  if (ok_fn(0, 1, 0) != 1) return 1;
  if (ok_fn(0, 2, 1) != 0) return 1;
  if (ok_fn(0, 1, HOST_WAD) != 0) return 1;
  if (next_fn(0, 1, 1) != 1) return 1;
  if (next_fn(1, 0, 1) != 0) return 1;
  if (next_fn(1, 1, 1) != 0) return 1;
  if (next_fn(0, 0, 1) != 0) return 1;
  if (next_fn(0, 1, 0) != 1) return 1;
  if (is_auth(1) != 1) return 1;
  if (is_auth(0) != 0) return 1;
  if (addr_ok(65535) != 1) return 1;
  if (addr_ok(65536) != 0) return 1;
  if (bool_ok(0) != 1) return 1;
  if (bool_ok(1) != 1) return 1;
  if (bool_ok(2) != 0) return 1;
  if (already_fn(I64MIN, 1) != 0) return 1;
  if (ok_fn(0, 1, I64MIN) != 0) return 1;
  if (next_fn(0, 1, I64MIN) != 0) return 1;
  if (ok_fn(0, 1, I64MAX) != 0) return 1;
  if (next_i128(0, 1, 1) != 1) return 1;
  if (ok_i128(1, 1, 1) != 0) return 1;
  if (ok_i128(1, 0, 1) != 1) return 1;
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
  if (strcmp(kind, "addr_ok") == 0)
    out = use_i128 ? addr_ok_i128(a[0]) : addr_ok(a[0]);
  else if (strcmp(kind, "bool_ok") == 0)
    out = use_i128 ? bool_ok_i128(a[0]) : bool_ok(a[0]);
  else if (strcmp(kind, "already") == 0)
    out = use_i128 ? already_i128(a[0], a[1]) : already_fn(a[0], a[1]);
  else if (strcmp(kind, "owner_ok") == 0)
    out = use_i128 ? owner_ok_i128() : owner_ok();
  else if (strcmp(kind, "zero_ok") == 0)
    out = use_i128 ? zero_ok_i128(a[0]) : zero_ok(a[0]);
  else if (strcmp(kind, "self_ok") == 0)
    out = use_i128 ? self_ok_i128() : self_ok();
  else if (strcmp(kind, "sig_ok") == 0)
    out = use_i128 ? sig_ok_i128() : sig_ok();
  else if (strcmp(kind, "disable_ok") == 0)
    out = use_i128 ? disable_ok_i128() : disable_ok();
  else if (strcmp(kind, "sender_ok") == 0)
    out = use_i128 ? sender_ok_i128() : sender_ok();
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1], a[2]) : ok_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "next") == 0)
    out = use_i128 ? next_i128(a[0], a[1], a[2]) : next_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "is_auth") == 0)
    out = use_i128 ? is_auth_i128(a[0]) : is_auth(a[0]);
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
