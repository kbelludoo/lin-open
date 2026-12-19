/* Independent C11 oracle for Morpho Blue setAuthorizationWithSig leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * now leftover of block.timestamp; deadline leftover of authorization.deadline;
 * nexp leftover of authorization.nonce; nact leftover of nonce[authorizer];
 * authorizer/signatory leftover of ecrecover match (keccak/EIP-712 not executed).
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
static int64_t ts_ok(int64_t t) {
  if (t < 0) return 0;
  return 1;
}
static int64_t deadline_ok(int64_t now, int64_t deadline) {
  if (!ts_ok(now) || !ts_ok(deadline)) return 0;
  return now <= deadline;
}
static int64_t nonce_ok(int64_t nexp, int64_t nact) {
  if (nexp < 0 || nact < 0) return 0;
  return nexp == nact;
}
static int64_t sig_ok(int64_t authorizer, int64_t signatory) {
  if (!addr_ok(authorizer) || !addr_ok(signatory)) return 0;
  if (signatory == 0) return 0;
  return authorizer == signatory;
}
static int64_t already_fn(int64_t cur, int64_t neu) {
  if (!bool_ok(cur) || !bool_ok(neu)) return 0;
  return 0;
}
static int64_t owner_ok(void) { return 0; }
static int64_t anyone_ok(void) { return 1; }
static int64_t zero_ok(int64_t authorized) { return addr_ok(authorized); }
static int64_t self_ok(void) { return 1; }
static int64_t disable_ok(void) { return 1; }
static int64_t sender_is_authorizer(void) { return 0; }
static int64_t ok_fn(int64_t now, int64_t deadline, int64_t nexp, int64_t nact,
                    int64_t authorizer, int64_t signatory, int64_t authorized, int64_t neu) {
  if (!deadline_ok(now, deadline)) return 0;
  if (!nonce_ok(nexp, nact)) return 0;
  if (!sig_ok(authorizer, signatory)) return 0;
  if (!addr_ok(authorized) || !bool_ok(neu)) return 0;
  return 1;
}
static int64_t next_auth(int64_t now, int64_t deadline, int64_t nexp, int64_t nact,
                         int64_t authorizer, int64_t signatory, int64_t authorized, int64_t neu) {
  if (!ok_fn(now, deadline, nexp, nact, authorizer, signatory, authorized, neu)) return 0;
  return neu;
}
static int64_t next_nonce(int64_t now, int64_t deadline, int64_t nexp, int64_t nact,
                          int64_t authorizer, int64_t signatory, int64_t authorized, int64_t neu) {
  if (!ok_fn(now, deadline, nexp, nact, authorizer, signatory, authorized, neu)) return 0;
  if (nact == I64MAX) return 0;
  return nact + 1;
}
static int64_t is_auth(int64_t cur) {
  if (!bool_ok(cur)) return 0;
  return cur == 1;
}
static int64_t recon(void) {
  if (deadline_ok(1000, 1000) != 1) return 0;
  if (deadline_ok(1001, 1000) != 0) return 0;
  if (nonce_ok(0, 0) != 1) return 0;
  if (nonce_ok(1, 0) != 0) return 0;
  if (sig_ok(1, 1) != 1) return 0;
  if (sig_ok(1, 2) != 0) return 0;
  if (sig_ok(1, 0) != 0) return 0;
  if (already_fn(1, 1) != 0) return 0;
  if (already_fn(0, 1) != 0) return 0;
  if (owner_ok() != 0) return 0;
  if (anyone_ok() != 1) return 0;
  if (zero_ok(0) != 1) return 0;
  if (self_ok() != 1) return 0;
  if (disable_ok() != 1) return 0;
  if (sender_is_authorizer() != 0) return 0;
  if (ok_fn(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 0;
  if (ok_fn(2001, 2000, 0, 0, 1, 1, 2, 1) != 0) return 0;
  if (ok_fn(1000, 2000, 1, 0, 1, 1, 2, 1) != 0) return 0;
  if (ok_fn(1000, 2000, 0, 0, 1, 2, 2, 1) != 0) return 0;
  if (ok_fn(1000, 2000, 0, 0, 1, 0, 2, 1) != 0) return 0;
  if (next_auth(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 0;
  if (next_auth(1000, 2000, 0, 0, 1, 1, 2, 0) != 0) return 0;
  if (next_nonce(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 0;
  if (next_nonce(1000, 2000, 5, 5, 1, 1, 2, 1) != 6) return 0;
  if (is_auth(1) != 1) return 0;
  if (is_auth(0) != 0) return 0;
  return 1;
}
static int64_t gate_fn(void) {
  int64_t nxt = next_auth(1000, 2000, 0, 0, 1, 1, 2, 1);
  int64_t rev = next_auth(1000, 2000, 1, 1, 1, 1, 2, 0);
  int64_t nn0 = next_nonce(1000, 2000, 0, 0, 1, 1, 2, 1);
  int64_t nn1 = next_nonce(1000, 2000, 5, 5, 1, 1, 2, 1);
  if (deadline_ok(1000, 1000) != 1) return 0;
  if (deadline_ok(1001, 1000) != 0) return 0;
  if (already_fn(1, 1) != 0) return 0;
  if (anyone_ok() != 1) return 0;
  if (sender_is_authorizer() != 0) return 0;
  if (ok_fn(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 0;
  if (nxt != 1) return 0;
  if (rev != 0) return 0;
  if (nn0 != 1) return 0;
  if (nn1 != 6) return 0;
  if (next_nonce(2001, 2000, 0, 0, 1, 1, 2, 1) != 0) return 0;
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
static int64_t ts_ok_i128(int64_t t) {
  if ((__int128)t < 0) return 0;
  return 1;
}
static int64_t deadline_ok_i128(int64_t now, int64_t deadline) {
  if (!ts_ok_i128(now) || !ts_ok_i128(deadline)) return 0;
  return (__int128)now <= (__int128)deadline;
}
static int64_t nonce_ok_i128(int64_t nexp, int64_t nact) {
  if ((__int128)nexp < 0 || (__int128)nact < 0) return 0;
  return (__int128)nexp == (__int128)nact;
}
static int64_t sig_ok_i128(int64_t authorizer, int64_t signatory) {
  if (!addr_ok_i128(authorizer) || !addr_ok_i128(signatory)) return 0;
  if ((__int128)signatory == 0) return 0;
  return (__int128)authorizer == (__int128)signatory;
}
static int64_t already_i128(int64_t cur, int64_t neu) {
  if (!bool_ok_i128(cur) || !bool_ok_i128(neu)) return 0;
  return 0;
}
static int64_t owner_ok_i128(void) { return 0; }
static int64_t anyone_ok_i128(void) { return 1; }
static int64_t zero_ok_i128(int64_t authorized) { return addr_ok_i128(authorized); }
static int64_t self_ok_i128(void) { return 1; }
static int64_t disable_ok_i128(void) { return 1; }
static int64_t sender_is_authorizer_i128(void) { return 0; }
static int64_t ok_i128(int64_t now, int64_t deadline, int64_t nexp, int64_t nact,
                      int64_t authorizer, int64_t signatory, int64_t authorized, int64_t neu) {
  if (!deadline_ok_i128(now, deadline)) return 0;
  if (!nonce_ok_i128(nexp, nact)) return 0;
  if (!sig_ok_i128(authorizer, signatory)) return 0;
  if (!addr_ok_i128(authorized) || !bool_ok_i128(neu)) return 0;
  return 1;
}
static int64_t next_auth_i128(int64_t now, int64_t deadline, int64_t nexp, int64_t nact,
                             int64_t authorizer, int64_t signatory, int64_t authorized, int64_t neu) {
  if (!ok_i128(now, deadline, nexp, nact, authorizer, signatory, authorized, neu)) return 0;
  return (int64_t)((__int128)neu);
}
static int64_t next_nonce_i128(int64_t now, int64_t deadline, int64_t nexp, int64_t nact,
                              int64_t authorizer, int64_t signatory, int64_t authorized, int64_t neu) {
  if (!ok_i128(now, deadline, nexp, nact, authorizer, signatory, authorized, neu)) return 0;
  if ((__int128)nact == (__int128)I64MAX) return 0;
  return (int64_t)((__int128)nact + 1);
}
static int64_t is_auth_i128(int64_t cur) {
  if (!bool_ok_i128(cur)) return 0;
  return (__int128)cur == 1;
}
static int64_t recon_i128(void) {
  if (deadline_ok_i128(1000, 1000) != 1) return 0;
  if (deadline_ok_i128(1001, 1000) != 0) return 0;
  if (nonce_ok_i128(0, 0) != 1) return 0;
  if (nonce_ok_i128(1, 0) != 0) return 0;
  if (sig_ok_i128(1, 1) != 1) return 0;
  if (sig_ok_i128(1, 2) != 0) return 0;
  if (sig_ok_i128(1, 0) != 0) return 0;
  if (already_i128(1, 1) != 0) return 0;
  if (already_i128(0, 1) != 0) return 0;
  if (owner_ok_i128() != 0) return 0;
  if (anyone_ok_i128() != 1) return 0;
  if (zero_ok_i128(0) != 1) return 0;
  if (self_ok_i128() != 1) return 0;
  if (disable_ok_i128() != 1) return 0;
  if (sender_is_authorizer_i128() != 0) return 0;
  if (ok_i128(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 0;
  if (ok_i128(2001, 2000, 0, 0, 1, 1, 2, 1) != 0) return 0;
  if (ok_i128(1000, 2000, 1, 0, 1, 1, 2, 1) != 0) return 0;
  if (ok_i128(1000, 2000, 0, 0, 1, 2, 2, 1) != 0) return 0;
  if (ok_i128(1000, 2000, 0, 0, 1, 0, 2, 1) != 0) return 0;
  if (next_auth_i128(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 0;
  if (next_auth_i128(1000, 2000, 0, 0, 1, 1, 2, 0) != 0) return 0;
  if (next_nonce_i128(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 0;
  if (next_nonce_i128(1000, 2000, 5, 5, 1, 1, 2, 1) != 6) return 0;
  if (is_auth_i128(1) != 1) return 0;
  if (is_auth_i128(0) != 0) return 0;
  return 1;
}
static int64_t gate_i128(void) {
  int64_t nxt = next_auth_i128(1000, 2000, 0, 0, 1, 1, 2, 1);
  int64_t rev = next_auth_i128(1000, 2000, 1, 1, 1, 1, 2, 0);
  int64_t nn0 = next_nonce_i128(1000, 2000, 0, 0, 1, 1, 2, 1);
  int64_t nn1 = next_nonce_i128(1000, 2000, 5, 5, 1, 1, 2, 1);
  if (deadline_ok_i128(1000, 1000) != 1) return 0;
  if (deadline_ok_i128(1001, 1000) != 0) return 0;
  if (already_i128(1, 1) != 0) return 0;
  if (anyone_ok_i128() != 1) return 0;
  if (sender_is_authorizer_i128() != 0) return 0;
  if (ok_i128(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 0;
  if (nxt != 1) return 0;
  if (rev != 0) return 0;
  if (nn0 != 1) return 0;
  if (nn1 != 6) return 0;
  if (next_nonce_i128(2001, 2000, 0, 0, 1, 1, 2, 1) != 0) return 0;
  if (is_auth_i128(nxt) != 1) return 0;
  if (is_auth_i128(rev) != 0) return 0;
  return 1;
}
#else
static int64_t addr_ok_i128(int64_t a) { return addr_ok(a); }
static int64_t bool_ok_i128(int64_t b) { return bool_ok(b); }
static int64_t ts_ok_i128(int64_t t) { return ts_ok(t); }
static int64_t deadline_ok_i128(int64_t now, int64_t deadline) { return deadline_ok(now, deadline); }
static int64_t nonce_ok_i128(int64_t nexp, int64_t nact) { return nonce_ok(nexp, nact); }
static int64_t sig_ok_i128(int64_t authorizer, int64_t signatory) { return sig_ok(authorizer, signatory); }
static int64_t already_i128(int64_t cur, int64_t neu) { return already_fn(cur, neu); }
static int64_t owner_ok_i128(void) { return owner_ok(); }
static int64_t anyone_ok_i128(void) { return anyone_ok(); }
static int64_t zero_ok_i128(int64_t authorized) { return zero_ok(authorized); }
static int64_t self_ok_i128(void) { return self_ok(); }
static int64_t disable_ok_i128(void) { return disable_ok(); }
static int64_t sender_is_authorizer_i128(void) { return sender_is_authorizer(); }
static int64_t ok_i128(int64_t now, int64_t deadline, int64_t nexp, int64_t nact,
                      int64_t authorizer, int64_t signatory, int64_t authorized, int64_t neu) {
  return ok_fn(now, deadline, nexp, nact, authorizer, signatory, authorized, neu);
}
static int64_t next_auth_i128(int64_t now, int64_t deadline, int64_t nexp, int64_t nact,
                             int64_t authorizer, int64_t signatory, int64_t authorized, int64_t neu) {
  return next_auth(now, deadline, nexp, nact, authorizer, signatory, authorized, neu);
}
static int64_t next_nonce_i128(int64_t now, int64_t deadline, int64_t nexp, int64_t nact,
                              int64_t authorizer, int64_t signatory, int64_t authorized, int64_t neu) {
  return next_nonce(now, deadline, nexp, nact, authorizer, signatory, authorized, neu);
}
static int64_t is_auth_i128(int64_t cur) { return is_auth(cur); }
static int64_t recon_i128(void) { return recon(); }
static int64_t gate_i128(void) { return gate_fn(); }
#endif

static int selftest(void) {
  if (deadline_ok(1000, 1000) != 1) return 1;
  if (deadline_ok(1001, 1000) != 0) return 1;
  if (deadline_ok(0, 1) != 1) return 1;
  if (nonce_ok(0, 0) != 1) return 1;
  if (nonce_ok(1, 0) != 0) return 1;
  if (nonce_ok(0, 1) != 0) return 1;
  if (sig_ok(1, 1) != 1) return 1;
  if (sig_ok(1, 2) != 0) return 1;
  if (sig_ok(1, 0) != 0) return 1;
  if (already_fn(1, 1) != 0) return 1;
  if (already_fn(0, 1) != 0) return 1;
  if (already_fn(0, 0) != 0) return 1;
  if (already_fn(1, 0) != 0) return 1;
  if (owner_ok() != 0) return 1;
  if (anyone_ok() != 1) return 1;
  if (zero_ok(0) != 1) return 1;
  if (zero_ok(1) != 1) return 1;
  if (self_ok() != 1) return 1;
  if (disable_ok() != 1) return 1;
  if (sender_is_authorizer() != 0) return 1;
  if (ok_fn(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 1;
  if (ok_fn(1000, 2000, 0, 0, 1, 1, 2, 0) != 1) return 1;
  if (ok_fn(2001, 2000, 0, 0, 1, 1, 2, 1) != 0) return 1;
  if (ok_fn(1000, 2000, 1, 0, 1, 1, 2, 1) != 0) return 1;
  if (ok_fn(1000, 2000, 0, 0, 1, 2, 2, 1) != 0) return 1;
  if (ok_fn(1000, 2000, 0, 0, 1, 0, 2, 1) != 0) return 1;
  if (ok_fn(1000, 2000, 0, 0, 1, 1, 0, 1) != 1) return 1;
  if (ok_fn(1000, 2000, 0, 0, 1, 1, 2, 2) != 0) return 1;
  if (ok_fn(1000, 2000, 0, 0, 1, 1, HOST_WAD, 1) != 0) return 1;
  if (next_auth(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 1;
  if (next_auth(1000, 2000, 0, 0, 1, 1, 2, 0) != 0) return 1;
  if (next_nonce(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 1;
  if (next_nonce(1000, 2000, 5, 5, 1, 1, 2, 1) != 6) return 1;
  if (next_nonce(2001, 2000, 0, 0, 1, 1, 2, 1) != 0) return 1;
  if (is_auth(1) != 1) return 1;
  if (is_auth(0) != 0) return 1;
  if (addr_ok(65535) != 1) return 1;
  if (addr_ok(65536) != 0) return 1;
  if (bool_ok(0) != 1) return 1;
  if (bool_ok(1) != 1) return 1;
  if (bool_ok(2) != 0) return 1;
  if (deadline_ok(I64MIN, 1000) != 0) return 1;
  if (ok_fn(I64MIN, 2000, 0, 0, 1, 1, 2, 1) != 0) return 1;
  if (ok_fn(1000, 2000, 0, 0, I64MIN, I64MIN, 2, 1) != 0) return 1;
  if (ok_fn(1000, 2000, 0, 0, 1, 1, I64MAX, 1) != 0) return 1;
  if (nonce_ok(I64MIN, I64MIN) != 0) return 1;
  if (next_auth_i128(1000, 2000, 0, 0, 1, 1, 2, 1) != 1) return 1;
  if (ok_i128(2001, 2000, 0, 0, 1, 1, 2, 1) != 0) return 1;
  if (ok_i128(1000, 2000, 0, 0, 1, 1, 2, 0) != 1) return 1;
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
  else if (strcmp(kind, "ts_ok") == 0)
    out = use_i128 ? ts_ok_i128(a[0]) : ts_ok(a[0]);
  else if (strcmp(kind, "deadline_ok") == 0)
    out = use_i128 ? deadline_ok_i128(a[0], a[1]) : deadline_ok(a[0], a[1]);
  else if (strcmp(kind, "nonce_ok") == 0)
    out = use_i128 ? nonce_ok_i128(a[0], a[1]) : nonce_ok(a[0], a[1]);
  else if (strcmp(kind, "sig_ok") == 0)
    out = use_i128 ? sig_ok_i128(a[0], a[1]) : sig_ok(a[0], a[1]);
  else if (strcmp(kind, "already") == 0)
    out = use_i128 ? already_i128(a[0], a[1]) : already_fn(a[0], a[1]);
  else if (strcmp(kind, "owner_ok") == 0)
    out = use_i128 ? owner_ok_i128() : owner_ok();
  else if (strcmp(kind, "anyone_ok") == 0)
    out = use_i128 ? anyone_ok_i128() : anyone_ok();
  else if (strcmp(kind, "zero_ok") == 0)
    out = use_i128 ? zero_ok_i128(a[0]) : zero_ok(a[0]);
  else if (strcmp(kind, "self_ok") == 0)
    out = use_i128 ? self_ok_i128() : self_ok();
  else if (strcmp(kind, "disable_ok") == 0)
    out = use_i128 ? disable_ok_i128() : disable_ok();
  else if (strcmp(kind, "sender_is_authorizer") == 0)
    out = use_i128 ? sender_is_authorizer_i128() : sender_is_authorizer();
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7])
                   : ok_fn(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
  else if (strcmp(kind, "next_auth") == 0)
    out = use_i128 ? next_auth_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7])
                   : next_auth(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
  else if (strcmp(kind, "next_nonce") == 0)
    out = use_i128 ? next_nonce_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7])
                   : next_nonce(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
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
