/* Independent C11 oracle for Maker Clipper yank leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * usr leftover of the liquidated vault as an argument; ward leftover of
 * the caller being authorized as an argument; tab leftover of remaining
 * debt as an argument; lot leftover of remaining collateral as an argument.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t HOST_WAD = 1000000000000000000LL;
static int g_wide = 0;

static int64_t mul_fn(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (a == 0 || b == 0) return 0;
#ifdef __SIZEOF_INT128__
  if (g_wide) {
    __int128 p = (__int128)a * (__int128)b;
    if (p > I64MAX) return 0;
    return (int64_t)p;
  }
#endif
  if (a > I64MAX / b) return 0;
  return a * b;
}

static int64_t add_fn(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
#ifdef __SIZEOF_INT128__
  if (g_wide) {
    __int128 s = (__int128)a + (__int128)b;
    if (s > I64MAX) return 0;
    return (int64_t)s;
  }
#endif
  if (a > I64MAX - b) return 0;
  return a + b;
}

static int64_t sub_fn(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b > a) return 0;
  return a - b;
}

static int64_t uses_uint256(void) { return 0; }
static int64_t uses_uint128(void) { return 0; }
static int64_t uses_keccak(void) { return 0; }
static int64_t uses_ecrecover(void) { return 0; }
static int64_t uses_mapping(void) { return 0; }
static int64_t uses_yul(void) { return 0; }
static int64_t uses_unchecked(void) { return 0; }
static int64_t uses_address(void) { return 0; }
static int64_t uses_auth(void) { return 0; }
static int64_t uses_emit(void) { return 0; }
static int64_t uses_abacus(void) { return 0; }
static int64_t uses_osm(void) { return 0; }
static int64_t uses_suck(void) { return 0; }
static int64_t uses_digs(void) { return 0; }
static int64_t uses_flux(void) { return 0; }
static int64_t uses_remove(void) { return 0; }
static int64_t wad_fn(void) { return 1000; }
static int64_t ray_fn(void) { return 10000; }

static int64_t running_fn(int64_t usr) {
  if (usr <= 0) return 0;
  if (usr > 65535) return 0;
  return 1;
}

static int64_t auth_ok(int64_t ward) {
  if (ward < 0) return 0;
  if (ward > 65535) return 0;
  if (ward != 1) return 0;
  return 1;
}

static int64_t anyone_ok(void) { return 0; }

static int64_t stopped_ok(int64_t stopped) {
  if (stopped < 0) return 0;
  if (stopped > 65535) return 0;
  return 1;
}

static int64_t is_stopped_gate(void) { return 0; }
static int64_t kicks_inc(void) { return 0; }
static int64_t coin_fn(void) { return 0; }
static int64_t done_required(void) { return 0; }
static int64_t needs_reset(void) { return 0; }
static int64_t flux_to_usr(void) { return 0; }
static int64_t flux_to_sender(void) { return 1; }

static int64_t digs_tab(int64_t tab) {
  if (tab < 0) return 0;
  return tab;
}

static int64_t ok_fn(int64_t usr, int64_t ward, int64_t tab, int64_t lot) {
  if (running_fn(usr) == 0) return 0;
  if (auth_ok(ward) == 0) return 0;
  if (tab < 0) return 0;
  if (lot < 0) return 0;
  return 1;
}

static int64_t next_usr(int64_t usr, int64_t ward, int64_t tab, int64_t lot) {
  if (ok_fn(usr, ward, tab, lot) == 0) return 0;
  return 0;
}

static int64_t next_tab(int64_t usr, int64_t ward, int64_t tab, int64_t lot) {
  if (ok_fn(usr, ward, tab, lot) == 0) return 0;
  return 0;
}

static int64_t next_lot(int64_t usr, int64_t ward, int64_t tab, int64_t lot) {
  if (ok_fn(usr, ward, tab, lot) == 0) return 0;
  return 0;
}

static int64_t same_id(int64_t id) {
  if (id <= 0) return 0;
  if (id > 65535) return 0;
  return id;
}

static int64_t recon(void) {
  if (running_fn(0) != 0) return 0;
  if (running_fn(1) != 1) return 0;
  if (auth_ok(1) != 1) return 0;
  if (auth_ok(0) != 0) return 0;
  if (anyone_ok() != 0) return 0;
  if (stopped_ok(0) != 1) return 0;
  if (stopped_ok(1) != 1) return 0;
  if (stopped_ok(2) != 1) return 0;
  if (stopped_ok(3) != 1) return 0;
  if (is_stopped_gate() != 0) return 0;
  if (kicks_inc() != 0) return 0;
  if (coin_fn() != 0) return 0;
  if (done_required() != 0) return 0;
  if (needs_reset() != 0) return 0;
  if (flux_to_usr() != 0) return 0;
  if (flux_to_sender() != 1) return 0;
  if (digs_tab(50000) != 50000) return 0;
  if (ok_fn(1, 1, 50000, 1000) != 1) return 0;
  if (ok_fn(0, 1, 50000, 1000) != 0) return 0;
  if (ok_fn(1, 0, 50000, 1000) != 0) return 0;
  if (next_usr(1, 1, 50000, 1000) != 0) return 0;
  if (next_tab(1, 1, 50000, 1000) != 0) return 0;
  if (next_lot(1, 1, 50000, 1000) != 0) return 0;
  if (same_id(8) != 8) return 0;
  return 1;
}

static int64_t gate_fn(void) {
  int64_t first = ok_fn(1, 1, 50000, 1000);
  int64_t again = ok_fn(1, 1, 50000, 1000);
  int64_t nxtu = next_usr(1, 1, 50000, 1000);
  int64_t nxtt = next_tab(1, 1, 50000, 1000);
  int64_t nxtl = next_lot(1, 1, 50000, 1000);
  if (running_fn(0) != 0) return 0;
  if (running_fn(1) != 1) return 0;
  if (first != 1) return 0;
  if (again != 1) return 0;
  if (kicks_inc() != 0) return 0;
  if (auth_ok(1) != 1) return 0;
  if (anyone_ok() != 0) return 0;
  if (stopped_ok(3) != 1) return 0;
  if (is_stopped_gate() != 0) return 0;
  if (coin_fn() != 0) return 0;
  if (flux_to_sender() != 1) return 0;
  if (flux_to_usr() != 0) return 0;
  if (nxtu != 0) return 0;
  if (nxtt != 0) return 0;
  if (nxtl != 0) return 0;
  if (same_id(8) != 8) return 0;
  if (digs_tab(50000) != 50000) return 0;
  return 1;
}

static int selftest(void) {
  g_wide = 0;
  if (running_fn(0) != 0) return 1;
  if (running_fn(1) != 1) return 1;
  if (running_fn(I64MIN) != 0) return 1;
  if (running_fn(HOST_WAD) != 0) return 1;
  if (auth_ok(1) != 1) return 1;
  if (auth_ok(0) != 0) return 1;
  if (anyone_ok() != 0) return 1;
  if (stopped_ok(0) != 1) return 1;
  if (stopped_ok(3) != 1) return 1;
  if (is_stopped_gate() != 0) return 1;
  if (kicks_inc() != 0) return 1;
  if (coin_fn() != 0) return 1;
  if (done_required() != 0) return 1;
  if (needs_reset() != 0) return 1;
  if (flux_to_usr() != 0) return 1;
  if (flux_to_sender() != 1) return 1;
  if (digs_tab(50000) != 50000) return 1;
  if (ok_fn(1, 1, 50000, 1000) != 1) return 1;
  if (ok_fn(0, 1, 50000, 1000) != 0) return 1;
  if (ok_fn(1, 0, 50000, 1000) != 0) return 1;
  if (next_usr(1, 1, 50000, 1000) != 0) return 1;
  if (next_tab(1, 1, 50000, 1000) != 0) return 1;
  if (next_lot(1, 1, 50000, 1000) != 0) return 1;
  if (same_id(8) != 8) return 1;
  if (mul_fn(7000000000LL, 3000000000LL) != 0) return 1;
  if (recon() != 1) return 1;
  if (gate_fn() != 1) return 1;
  g_wide = 1;
  if (ok_fn(1, 1, 50000, 1000) != 1) return 1;
  if (digs_tab(50000) != 50000) return 1;
  if (mul_fn(7000000000LL, 3000000000LL) != 0) return 1;
  if (recon() != 1) return 1;
  if (gate_fn() != 1) return 1;
  (void)I64MAX;
  (void)add_fn;
  (void)sub_fn;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) { return strtoll(s, NULL, 10); }

int main(int argc, char **argv) {
  const char *kind;
  int i;
  int64_t a[16] = {0};
  int n = 0;
  int64_t out = 0;

  if (argc < 2) {
    fprintf(stderr, "usage: %s selftest | KIND ARGS... [--i128]\n", argv[0]);
    return 2;
  }
  if (strcmp(argv[1], "selftest") == 0) return selftest();
  kind = argv[1];
  for (i = 2; i < argc; i++) {
    if (strcmp(argv[i], "--i128") == 0) {
      g_wide = 1;
      continue;
    }
    if (n < 16) a[n++] = parse_i64(argv[i]);
  }
  if (strcmp(kind, "mul") == 0) out = mul_fn(a[0], a[1]);
  else if (strcmp(kind, "add") == 0) out = add_fn(a[0], a[1]);
  else if (strcmp(kind, "sub") == 0) out = sub_fn(a[0], a[1]);
  else if (strcmp(kind, "wad") == 0) out = wad_fn();
  else if (strcmp(kind, "ray") == 0) out = ray_fn();
  else if (strcmp(kind, "running") == 0) out = running_fn(a[0]);
  else if (strcmp(kind, "auth_ok") == 0) out = auth_ok(a[0]);
  else if (strcmp(kind, "anyone_ok") == 0) out = anyone_ok();
  else if (strcmp(kind, "stopped_ok") == 0) out = stopped_ok(a[0]);
  else if (strcmp(kind, "is_stopped_gate") == 0) out = is_stopped_gate();
  else if (strcmp(kind, "kicks_inc") == 0) out = kicks_inc();
  else if (strcmp(kind, "coin") == 0) out = coin_fn();
  else if (strcmp(kind, "done_required") == 0) out = done_required();
  else if (strcmp(kind, "needs_reset") == 0) out = needs_reset();
  else if (strcmp(kind, "flux_to_usr") == 0) out = flux_to_usr();
  else if (strcmp(kind, "flux_to_sender") == 0) out = flux_to_sender();
  else if (strcmp(kind, "digs_tab") == 0) out = digs_tab(a[0]);
  else if (strcmp(kind, "ok") == 0) out = ok_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "next_usr") == 0) out = next_usr(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "next_tab") == 0) out = next_tab(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "next_lot") == 0) out = next_lot(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "same_id") == 0) out = same_id(a[0]);
  else if (strcmp(kind, "recon") == 0) out = recon();
  else if (strcmp(kind, "gate") == 0) out = gate_fn();
  else if (strcmp(kind, "uses_uint256") == 0) out = uses_uint256();
  else if (strcmp(kind, "uses_digs") == 0) out = uses_digs();
  else if (strcmp(kind, "uses_flux") == 0) out = uses_flux();
  else if (strcmp(kind, "uses_remove") == 0) out = uses_remove();
  else if (strcmp(kind, "uses_auth") == 0) out = uses_auth();
  else if (strcmp(kind, "uses_abacus") == 0) out = uses_abacus();
  else if (strcmp(kind, "uses_osm") == 0) out = uses_osm();
  else if (strcmp(kind, "uses_suck") == 0) out = uses_suck();
  else if (strcmp(kind, "uses_uint128") == 0) out = uses_uint128();
  else if (strcmp(kind, "uses_keccak") == 0) out = uses_keccak();
  else if (strcmp(kind, "uses_ecrecover") == 0) out = uses_ecrecover();
  else if (strcmp(kind, "uses_mapping") == 0) out = uses_mapping();
  else if (strcmp(kind, "uses_yul") == 0) out = uses_yul();
  else if (strcmp(kind, "uses_unchecked") == 0) out = uses_unchecked();
  else if (strcmp(kind, "uses_address") == 0) out = uses_address();
  else if (strcmp(kind, "uses_emit") == 0) out = uses_emit();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
