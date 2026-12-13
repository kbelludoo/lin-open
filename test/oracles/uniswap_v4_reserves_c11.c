/* Independent C11 oracle for Uniswap v4 CurrencyReserves leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t U16MAX = 65535;
static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t WAD = 1000000000000000000LL;

static int64_t currency_ok(int64_t currency) { return currency >= 0 && currency <= U16MAX; }
static int64_t reserves_ok(int64_t reserves) { return reserves >= 0; }
static int64_t is_native(int64_t currency) { return currency_ok(currency) && currency == 0; }
static int64_t sync_ok(int64_t currency, int64_t reserves) {
  return currency_ok(currency) && reserves_ok(reserves);
}
static int64_t get_currency(int64_t currency, int64_t reserves) {
  return sync_ok(currency, reserves) ? currency : 0;
}
static int64_t get_reserves_raw(int64_t currency, int64_t reserves) {
  return sync_ok(currency, reserves) ? reserves : 0;
}
static int64_t get_reserves(int64_t currency, int64_t reserves) {
  if (!sync_ok(currency, reserves)) return 0;
  if (is_native(currency)) return 0;
  return reserves;
}
static int64_t reset_currency(int64_t currency, int64_t reserves) {
  return sync_ok(currency, reserves) ? 0 : 0;
}
static int64_t reset_reserves(int64_t currency, int64_t reserves) {
  return sync_ok(currency, reserves) ? reserves : 0;
}
static int64_t sync_currency(int64_t currency, int64_t balance) {
  if (!sync_ok(currency, balance)) return 0;
  if (is_native(currency)) return 0;
  return currency;
}
static int64_t sync_reserves(int64_t currency, int64_t balance) {
  if (!sync_ok(currency, balance)) return 0;
  if (is_native(currency)) return 0;
  return balance;
}
static int64_t paid_ok(int64_t current, int64_t synced) {
  return current >= 0 && synced >= 0 && current >= synced;
}
static int64_t cr_paid(int64_t current, int64_t synced) {
  return paid_ok(current, synced) ? current - synced : 0;
}
static int64_t settle_native(int64_t msg_value) { return msg_value >= 0 ? msg_value : 0; }

static int64_t recon_paid(int64_t synced, int64_t x) {
  int64_t current;
  if (!reserves_ok(synced) || x < 0) return 0;
  if (x > 0 && synced > I64MAX - x) return 0;
  current = synced + x;
  if (current < synced) return 0;
  return cr_paid(current, synced) == x;
}

static int64_t swap_settle(void) {
  if (cr_paid(11000, 10000) != 1000) return 0;
  if (cr_paid(20997, 20000) != 997) return 0;
  if (get_reserves(1, 10000) != 10000) return 0;
  if (get_reserves(0, 10000) != 0) return 0;
  if (reset_currency(1, 10000) != 0) return 0;
  if (reset_reserves(1, 10000) != 10000) return 0;
  if (settle_native(1000) != 1000) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t paid_ok_i128(int64_t current, int64_t synced) {
  if (current < 0 || synced < 0) return 0;
  {
    __int128 d = (__int128)current - (__int128)synced;
    if (d < 0 || d > (__int128)I64MAX) return 0;
  }
  return 1;
}
static int64_t paid_i128(int64_t current, int64_t synced) {
  return paid_ok_i128(current, synced) ? current - synced : 0;
}
static int64_t recon_paid_i128(int64_t synced, int64_t x) {
  __int128 current;
  if (!reserves_ok(synced) || x < 0) return 0;
  current = (__int128)synced + (__int128)x;
  if (current > (__int128)I64MAX || current < 0) return 0;
  return paid_i128((int64_t)current, synced) == x;
}
#else
static int64_t paid_ok_i128(int64_t current, int64_t synced) { return paid_ok(current, synced); }
static int64_t paid_i128(int64_t current, int64_t synced) { return cr_paid(current, synced); }
static int64_t recon_paid_i128(int64_t synced, int64_t x) { return recon_paid(synced, x); }
#endif

static int selftest(void) {
  if (U16MAX != 65535) return 1;
  if (is_native(0) != 1 || is_native(1) != 0) return 1;
  if (get_currency(1, 10000) != 1) return 1;
  if (get_reserves(1, 10000) != 10000) return 1;
  if (get_reserves(0, 10000) != 0) return 1;
  if (get_reserves_raw(0, 10000) != 10000) return 1;
  if (cr_paid(11000, 10000) != 1000) return 1;
  if (paid_i128(11000, 10000) != 1000) return 1;
  if (cr_paid(10997, 10000) != 997) return 1;
  if (cr_paid(10000, 10000) != 0) return 1;
  if (paid_ok(9999, 10000) != 0 || cr_paid(9999, 10000) != 0) return 1;
  if (reset_currency(1, 10000) != 0) return 1;
  if (reset_reserves(1, 10000) != 10000) return 1;
  if (sync_currency(0, 5000) != 0 || sync_reserves(0, 5000) != 0) return 1;
  if (sync_currency(1, 10000) != 1 || sync_reserves(1, 10000) != 10000) return 1;
  if (settle_native(1000) != 1000 || settle_native(-1) != 0) return 1;
  if (currency_ok(65536) != 0 || currency_ok(WAD) != 0) return 1;
  if (reserves_ok(WAD) != 1 || reserves_ok(-1) != 0) return 1;
  if (get_reserves(1, WAD) != WAD) return 1;
  if (recon_paid(10000, 1000) != 1 || recon_paid_i128(10000, 1000) != 1) return 1;
  if (recon_paid(10000, 0) != 1) return 1;
  if (swap_settle() != 1) return 1;
  if (paid_ok(-1, 0) != 0 || currency_ok(-1) != 0) return 1;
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
  if (strcmp(kind, "u16_max") == 0)
    out = U16MAX;
  else if (strcmp(kind, "currency_ok") == 0)
    out = currency_ok(a[0]);
  else if (strcmp(kind, "reserves_ok") == 0)
    out = reserves_ok(a[0]);
  else if (strcmp(kind, "is_native") == 0)
    out = is_native(a[0]);
  else if (strcmp(kind, "sync_ok") == 0)
    out = sync_ok(a[0], a[1]);
  else if (strcmp(kind, "get_currency") == 0)
    out = get_currency(a[0], a[1]);
  else if (strcmp(kind, "get_reserves_raw") == 0)
    out = get_reserves_raw(a[0], a[1]);
  else if (strcmp(kind, "get_reserves") == 0)
    out = get_reserves(a[0], a[1]);
  else if (strcmp(kind, "reset_currency") == 0)
    out = reset_currency(a[0], a[1]);
  else if (strcmp(kind, "reset_reserves") == 0)
    out = reset_reserves(a[0], a[1]);
  else if (strcmp(kind, "sync_currency") == 0)
    out = sync_currency(a[0], a[1]);
  else if (strcmp(kind, "sync_reserves") == 0)
    out = sync_reserves(a[0], a[1]);
  else if (strcmp(kind, "paid_ok") == 0)
    out = use_i128 ? paid_ok_i128(a[0], a[1]) : paid_ok(a[0], a[1]);
  else if (strcmp(kind, "paid") == 0)
    out = use_i128 ? paid_i128(a[0], a[1]) : cr_paid(a[0], a[1]);
  else if (strcmp(kind, "settle_native") == 0)
    out = settle_native(a[0]);
  else if (strcmp(kind, "recon_paid") == 0)
    out = use_i128 ? recon_paid_i128(a[0], a[1]) : recon_paid(a[0], a[1]);
  else if (strcmp(kind, "swap_settle") == 0)
    out = swap_settle();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
