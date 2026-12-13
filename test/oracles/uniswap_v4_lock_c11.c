/* Independent C11 oracle for Uniswap v4 Lock leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t WAD = 1000000000000000000LL;

static int64_t state_ok(int64_t unlocked) { return unlocked >= 0 && unlocked <= 1; }
static int64_t is_unlocked(int64_t unlocked) { return state_ok(unlocked) ? unlocked : 0; }
static int64_t set_unlock(int64_t unlocked) { return state_ok(unlocked) ? 1 : 0; }
static int64_t set_lock(int64_t unlocked) { return state_ok(unlocked) ? 0 : 0; }
static int64_t unlock_ok(int64_t unlocked) { return state_ok(unlocked) && unlocked != 1; }
static int64_t unlock_enter(int64_t unlocked) { return unlock_ok(unlocked) ? 1 : 0; }
static int64_t require_ok(int64_t unlocked) { return state_ok(unlocked) && unlocked == 1; }
static int64_t require_unlocked(int64_t unlocked) { return require_ok(unlocked) ? 1 : 0; }
static int64_t exit_ok(int64_t unlocked, int64_t deltas) {
  return state_ok(unlocked) && unlocked == 1 && deltas >= 0 && deltas == 0;
}
static int64_t unlock_exit(int64_t unlocked, int64_t deltas) {
  if (!state_ok(unlocked)) return 0;
  if (!exit_ok(unlocked, deltas)) return unlocked;
  return 0;
}

static int64_t recon(void) {
  int64_t u;
  if (set_lock(set_unlock(0)) != 0) return 0;
  if (set_unlock(set_lock(1)) != 1) return 0;
  if (is_unlocked(set_unlock(0)) != 1) return 0;
  if (is_unlocked(set_lock(1)) != 0) return 0;
  u = unlock_enter(0);
  if (u != 1) return 0;
  if (unlock_exit(u, 0) != 0) return 0;
  return 1;
}

static int64_t swap_gate(void) {
  int64_t u = unlock_enter(0);
  if (u != 1) return 0;
  if (require_unlocked(u) != 1) return 0;
  u = unlock_exit(u, 0);
  if (u != 0) return 0;
  if (unlock_enter(1) != 0) return 0;
  if (require_unlocked(0) != 0) return 0;
  if (exit_ok(1, 2) != 0) return 0;
  if (unlock_exit(1, 2) != 1) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t state_ok_i128(int64_t unlocked) {
  if (unlocked < 0) return 0;
  {
    __int128 u = (__int128)unlocked;
    if (u > 1 || u > (__int128)I64MAX) return 0;
  }
  return 1;
}
static int64_t is_unlocked_i128(int64_t unlocked) {
  return state_ok_i128(unlocked) ? unlocked : 0;
}
static int64_t set_unlock_i128(int64_t unlocked) { return state_ok_i128(unlocked) ? 1 : 0; }
static int64_t set_lock_i128(int64_t unlocked) { return state_ok_i128(unlocked) ? 0 : 0; }
static int64_t unlock_ok_i128(int64_t unlocked) { return state_ok_i128(unlocked) && unlocked != 1; }
static int64_t unlock_enter_i128(int64_t unlocked) { return unlock_ok_i128(unlocked) ? 1 : 0; }
static int64_t require_ok_i128(int64_t unlocked) { return state_ok_i128(unlocked) && unlocked == 1; }
static int64_t require_unlocked_i128(int64_t unlocked) { return require_ok_i128(unlocked) ? 1 : 0; }
static int64_t exit_ok_i128(int64_t unlocked, int64_t deltas) {
  if (!state_ok_i128(unlocked) || unlocked != 1) return 0;
  if (deltas < 0) return 0;
  {
    __int128 d = (__int128)deltas;
    if (d != 0) return 0;
  }
  return 1;
}
static int64_t unlock_exit_i128(int64_t unlocked, int64_t deltas) {
  if (!state_ok_i128(unlocked)) return 0;
  if (!exit_ok_i128(unlocked, deltas)) return unlocked;
  return 0;
}
static int64_t recon_i128(void) {
  int64_t u;
  if (set_lock_i128(set_unlock_i128(0)) != 0) return 0;
  if (set_unlock_i128(set_lock_i128(1)) != 1) return 0;
  if (is_unlocked_i128(set_unlock_i128(0)) != 1) return 0;
  if (is_unlocked_i128(set_lock_i128(1)) != 0) return 0;
  u = unlock_enter_i128(0);
  if (u != 1) return 0;
  if (unlock_exit_i128(u, 0) != 0) return 0;
  return 1;
}
static int64_t swap_gate_i128(void) {
  int64_t u = unlock_enter_i128(0);
  if (u != 1) return 0;
  if (require_unlocked_i128(u) != 1) return 0;
  u = unlock_exit_i128(u, 0);
  if (u != 0) return 0;
  if (unlock_enter_i128(1) != 0) return 0;
  if (require_unlocked_i128(0) != 0) return 0;
  if (exit_ok_i128(1, 2) != 0) return 0;
  if (unlock_exit_i128(1, 2) != 1) return 0;
  return 1;
}
#else
static int64_t state_ok_i128(int64_t unlocked) { return state_ok(unlocked); }
static int64_t is_unlocked_i128(int64_t unlocked) { return is_unlocked(unlocked); }
static int64_t set_unlock_i128(int64_t unlocked) { return set_unlock(unlocked); }
static int64_t set_lock_i128(int64_t unlocked) { return set_lock(unlocked); }
static int64_t unlock_ok_i128(int64_t unlocked) { return unlock_ok(unlocked); }
static int64_t unlock_enter_i128(int64_t unlocked) { return unlock_enter(unlocked); }
static int64_t require_ok_i128(int64_t unlocked) { return require_ok(unlocked); }
static int64_t require_unlocked_i128(int64_t unlocked) { return require_unlocked(unlocked); }
static int64_t exit_ok_i128(int64_t unlocked, int64_t deltas) { return exit_ok(unlocked, deltas); }
static int64_t unlock_exit_i128(int64_t unlocked, int64_t deltas) { return unlock_exit(unlocked, deltas); }
static int64_t recon_i128(void) { return recon(); }
static int64_t swap_gate_i128(void) { return swap_gate(); }
#endif

static int selftest(void) {
  if (is_unlocked(0) != 0 || is_unlocked(1) != 1) return 1;
  if (is_unlocked_i128(0) != 0 || is_unlocked_i128(1) != 1) return 1;
  if (set_unlock(0) != 1 || set_lock(1) != 0) return 1;
  if (set_unlock_i128(0) != 1 || set_lock_i128(1) != 0) return 1;
  if (unlock_enter(0) != 1 || unlock_ok(1) != 0 || unlock_enter(1) != 0) return 1;
  if (unlock_enter_i128(0) != 1 || unlock_enter_i128(1) != 0) return 1;
  if (require_unlocked(0) != 0 || require_unlocked(1) != 1) return 1;
  if (require_unlocked_i128(0) != 0 || require_unlocked_i128(1) != 1) return 1;
  if (unlock_exit(1, 0) != 0 || exit_ok(1, 2) != 0 || unlock_exit(1, 2) != 1) return 1;
  if (unlock_exit_i128(1, 0) != 0 || exit_ok_i128(1, 2) != 0) return 1;
  if (state_ok(2) != 0 || state_ok(WAD) != 0 || state_ok(-1) != 0) return 1;
  if (state_ok_i128(2) != 0 || state_ok_i128(WAD) != 0) return 1;
  if (is_unlocked(2) != 0 || set_unlock(2) != 0) return 1;
  if (exit_ok(1, -1) != 0) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (swap_gate() != 1 || swap_gate_i128() != 1) return 1;
  if (require_ok(0) != 0 || unlock_ok(0) != 1) return 1;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) { return strtoll(s, NULL, 10); }

int main(int argc, char **argv) {
  const char *kind;
  int use_i128 = 0;
  int i;
  int64_t a[8];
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
  if (strcmp(kind, "state_ok") == 0)
    out = use_i128 ? state_ok_i128(a[0]) : state_ok(a[0]);
  else if (strcmp(kind, "is_unlocked") == 0)
    out = use_i128 ? is_unlocked_i128(a[0]) : is_unlocked(a[0]);
  else if (strcmp(kind, "set_unlock") == 0)
    out = use_i128 ? set_unlock_i128(a[0]) : set_unlock(a[0]);
  else if (strcmp(kind, "set_lock") == 0)
    out = use_i128 ? set_lock_i128(a[0]) : set_lock(a[0]);
  else if (strcmp(kind, "unlock_ok") == 0)
    out = use_i128 ? unlock_ok_i128(a[0]) : unlock_ok(a[0]);
  else if (strcmp(kind, "unlock_enter") == 0)
    out = use_i128 ? unlock_enter_i128(a[0]) : unlock_enter(a[0]);
  else if (strcmp(kind, "require_ok") == 0)
    out = use_i128 ? require_ok_i128(a[0]) : require_ok(a[0]);
  else if (strcmp(kind, "require_unlocked") == 0)
    out = use_i128 ? require_unlocked_i128(a[0]) : require_unlocked(a[0]);
  else if (strcmp(kind, "exit_ok") == 0)
    out = use_i128 ? exit_ok_i128(a[0], a[1]) : exit_ok(a[0], a[1]);
  else if (strcmp(kind, "unlock_exit") == 0)
    out = use_i128 ? unlock_exit_i128(a[0], a[1]) : unlock_exit(a[0], a[1]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "swap_gate") == 0)
    out = use_i128 ? swap_gate_i128() : swap_gate();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
