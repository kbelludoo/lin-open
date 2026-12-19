/* Independent C11 oracle for Morpho Blue flashLoan leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * assets leftover of ZERO_ASSETS; cash leftover of Morpho ERC20 balance;
 * repaid leftover of callback returning the same amount; next leftover of cash sandwich restore.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t HOST_WAD = 1000000000000000000LL;

static int64_t zero_fn(int64_t assets) {
  if (assets < 0) return 0;
  return assets == 0;
}
static int64_t zero_ok(int64_t assets) { return assets > 0; }
static int64_t market_ok(void) { return 1; }
static int64_t onb_ok(void) { return 1; }
static int64_t anyone_ok(void) { return 1; }
static int64_t accrue_fn(void) { return 0; }
static int64_t uses_shares(void) { return 0; }
static int64_t always_cb(void) { return 1; }
static int64_t token_ok(int64_t token) { return token >= 0; }
static int64_t cash_ok(int64_t cash, int64_t assets) {
  if (cash < 0) return 0;
  if (assets <= 0) return 0;
  if (cash < assets) return 0;
  return 1;
}
static int64_t repay_ok(int64_t assets, int64_t repaid) {
  if (assets <= 0) return 0;
  if (repaid < 0) return 0;
  if (repaid != assets) return 0;
  return 1;
}
static int64_t ok_fn(int64_t cash, int64_t assets, int64_t repaid) {
  if (!zero_ok(assets)) return 0;
  if (!cash_ok(cash, assets)) return 0;
  if (!repay_ok(assets, repaid)) return 0;
  return 1;
}
static int64_t next_fn(int64_t cash, int64_t assets, int64_t repaid) {
  if (!ok_fn(cash, assets, repaid)) return 0;
  return cash;
}
static int64_t is_cash(int64_t cash) { return cash > 0; }
static int64_t recon(void) {
  if (zero_fn(0) != 1) return 0;
  if (zero_fn(1000) != 0) return 0;
  if (zero_ok(0) != 0) return 0;
  if (zero_ok(1000) != 1) return 0;
  if (market_ok() != 1) return 0;
  if (onb_ok() != 1) return 0;
  if (anyone_ok() != 1) return 0;
  if (accrue_fn() != 0) return 0;
  if (uses_shares() != 0) return 0;
  if (always_cb() != 1) return 0;
  if (token_ok(0) != 1) return 0;
  if (token_ok(1) != 1) return 0;
  if (cash_ok(10000, 1000) != 1) return 0;
  if (cash_ok(999, 1000) != 0) return 0;
  if (cash_ok(1000, 1000) != 1) return 0;
  if (repay_ok(1000, 1000) != 1) return 0;
  if (repay_ok(1000, 999) != 0) return 0;
  if (ok_fn(10000, 1000, 1000) != 1) return 0;
  if (ok_fn(10000, 0, 0) != 0) return 0;
  if (ok_fn(999, 1000, 1000) != 0) return 0;
  if (ok_fn(10000, 1000, 999) != 0) return 0;
  if (next_fn(10000, 1000, 1000) != 10000) return 0;
  if (next_fn(10000, 0, 0) != 0) return 0;
  if (next_fn(999, 1000, 1000) != 0) return 0;
  if (next_fn(10000, 1000, 999) != 0) return 0;
  if (is_cash(0) != 0) return 0;
  if (is_cash(10000) != 1) return 0;
  return 1;
}
static int64_t gate_fn(void) {
  int64_t nxt = next_fn(10000, 1000, 1000);
  int64_t drain = next_fn(1000, 1000, 1000);
  if (zero_fn(0) != 1) return 0;
  if (market_ok() != 1) return 0;
  if (onb_ok() != 1) return 0;
  if (anyone_ok() != 1) return 0;
  if (accrue_fn() != 0) return 0;
  if (uses_shares() != 0) return 0;
  if (always_cb() != 1) return 0;
  if (token_ok(0) != 1) return 0;
  if (cash_ok(999, 1000) != 0) return 0;
  if (repay_ok(1000, 999) != 0) return 0;
  if (nxt != 10000) return 0;
  if (drain != 1000) return 0;
  if (ok_fn(10000, 0, 0) != 0) return 0;
  if (next_fn(10000, 1000, 999) != 0) return 0;
  if (is_cash(nxt) != 1) return 0;
  if (is_cash(drain) != 1) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t zero_i128(int64_t assets) {
  if ((__int128)assets < 0) return 0;
  return (__int128)assets == 0;
}
static int64_t zero_ok_i128(int64_t assets) { return (__int128)assets > 0; }
static int64_t market_ok_i128(void) { return 1; }
static int64_t onb_ok_i128(void) { return 1; }
static int64_t anyone_ok_i128(void) { return 1; }
static int64_t accrue_i128(void) { return 0; }
static int64_t uses_shares_i128(void) { return 0; }
static int64_t always_cb_i128(void) { return 1; }
static int64_t token_ok_i128(int64_t token) { return (__int128)token >= 0; }
static int64_t cash_ok_i128(int64_t cash, int64_t assets) {
  if ((__int128)cash < 0) return 0;
  if ((__int128)assets <= 0) return 0;
  if ((__int128)cash < (__int128)assets) return 0;
  return 1;
}
static int64_t repay_ok_i128(int64_t assets, int64_t repaid) {
  if ((__int128)assets <= 0) return 0;
  if ((__int128)repaid < 0) return 0;
  if ((__int128)repaid != (__int128)assets) return 0;
  return 1;
}
static int64_t ok_i128(int64_t cash, int64_t assets, int64_t repaid) {
  if (!zero_ok_i128(assets)) return 0;
  if (!cash_ok_i128(cash, assets)) return 0;
  if (!repay_ok_i128(assets, repaid)) return 0;
  return 1;
}
static int64_t next_i128(int64_t cash, int64_t assets, int64_t repaid) {
  if (!ok_i128(cash, assets, repaid)) return 0;
  return (int64_t)((__int128)cash);
}
static int64_t is_cash_i128(int64_t cash) { return (__int128)cash > 0; }
static int64_t recon_i128(void) {
  if (zero_i128(0) != 1) return 0;
  if (zero_i128(1000) != 0) return 0;
  if (zero_ok_i128(0) != 0) return 0;
  if (zero_ok_i128(1000) != 1) return 0;
  if (market_ok_i128() != 1) return 0;
  if (onb_ok_i128() != 1) return 0;
  if (anyone_ok_i128() != 1) return 0;
  if (accrue_i128() != 0) return 0;
  if (uses_shares_i128() != 0) return 0;
  if (always_cb_i128() != 1) return 0;
  if (token_ok_i128(0) != 1) return 0;
  if (token_ok_i128(1) != 1) return 0;
  if (cash_ok_i128(10000, 1000) != 1) return 0;
  if (cash_ok_i128(999, 1000) != 0) return 0;
  if (cash_ok_i128(1000, 1000) != 1) return 0;
  if (repay_ok_i128(1000, 1000) != 1) return 0;
  if (repay_ok_i128(1000, 999) != 0) return 0;
  if (ok_i128(10000, 1000, 1000) != 1) return 0;
  if (ok_i128(10000, 0, 0) != 0) return 0;
  if (ok_i128(999, 1000, 1000) != 0) return 0;
  if (ok_i128(10000, 1000, 999) != 0) return 0;
  if (next_i128(10000, 1000, 1000) != 10000) return 0;
  if (next_i128(10000, 0, 0) != 0) return 0;
  if (next_i128(999, 1000, 1000) != 0) return 0;
  if (next_i128(10000, 1000, 999) != 0) return 0;
  if (is_cash_i128(0) != 0) return 0;
  if (is_cash_i128(10000) != 1) return 0;
  return 1;
}
static int64_t gate_i128(void) {
  int64_t nxt = next_i128(10000, 1000, 1000);
  int64_t drain = next_i128(1000, 1000, 1000);
  if (zero_i128(0) != 1) return 0;
  if (market_ok_i128() != 1) return 0;
  if (onb_ok_i128() != 1) return 0;
  if (anyone_ok_i128() != 1) return 0;
  if (accrue_i128() != 0) return 0;
  if (uses_shares_i128() != 0) return 0;
  if (always_cb_i128() != 1) return 0;
  if (token_ok_i128(0) != 1) return 0;
  if (cash_ok_i128(999, 1000) != 0) return 0;
  if (repay_ok_i128(1000, 999) != 0) return 0;
  if (nxt != 10000) return 0;
  if (drain != 1000) return 0;
  if (ok_i128(10000, 0, 0) != 0) return 0;
  if (next_i128(10000, 1000, 999) != 0) return 0;
  if (is_cash_i128(nxt) != 1) return 0;
  if (is_cash_i128(drain) != 1) return 0;
  return 1;
}
#else
static int64_t zero_i128(int64_t assets) { return zero_fn(assets); }
static int64_t zero_ok_i128(int64_t assets) { return zero_ok(assets); }
static int64_t market_ok_i128(void) { return market_ok(); }
static int64_t onb_ok_i128(void) { return onb_ok(); }
static int64_t anyone_ok_i128(void) { return anyone_ok(); }
static int64_t accrue_i128(void) { return accrue_fn(); }
static int64_t uses_shares_i128(void) { return uses_shares(); }
static int64_t always_cb_i128(void) { return always_cb(); }
static int64_t token_ok_i128(int64_t token) { return token_ok(token); }
static int64_t cash_ok_i128(int64_t cash, int64_t assets) { return cash_ok(cash, assets); }
static int64_t repay_ok_i128(int64_t assets, int64_t repaid) { return repay_ok(assets, repaid); }
static int64_t ok_i128(int64_t cash, int64_t assets, int64_t repaid) {
  return ok_fn(cash, assets, repaid);
}
static int64_t next_i128(int64_t cash, int64_t assets, int64_t repaid) {
  return next_fn(cash, assets, repaid);
}
static int64_t is_cash_i128(int64_t cash) { return is_cash(cash); }
static int64_t recon_i128(void) { return recon(); }
static int64_t gate_i128(void) { return gate_fn(); }
#endif

static int selftest(void) {
  if (zero_fn(0) != 1) return 1;
  if (zero_fn(1000) != 0) return 1;
  if (zero_ok(0) != 0) return 1;
  if (zero_ok(1000) != 1) return 1;
  if (market_ok() != 1) return 1;
  if (onb_ok() != 1) return 1;
  if (anyone_ok() != 1) return 1;
  if (accrue_fn() != 0) return 1;
  if (uses_shares() != 0) return 1;
  if (always_cb() != 1) return 1;
  if (token_ok(0) != 1) return 1;
  if (token_ok(1) != 1) return 1;
  if (cash_ok(10000, 1000) != 1) return 1;
  if (cash_ok(999, 1000) != 0) return 1;
  if (cash_ok(1000, 1000) != 1) return 1;
  if (repay_ok(1000, 1000) != 1) return 1;
  if (repay_ok(1000, 999) != 0) return 1;
  if (ok_fn(10000, 1000, 1000) != 1) return 1;
  if (ok_fn(10000, 0, 0) != 0) return 1;
  if (ok_fn(999, 1000, 1000) != 0) return 1;
  if (ok_fn(10000, 1000, 999) != 0) return 1;
  if (ok_fn(HOST_WAD, 1000, 1000) != 1) return 1;
  if (ok_fn(1000, HOST_WAD, HOST_WAD) != 0) return 1;
  if (next_fn(10000, 1000, 1000) != 10000) return 1;
  if (next_fn(1000, 1000, 1000) != 1000) return 1;
  if (next_fn(10000, 0, 0) != 0) return 1;
  if (next_fn(999, 1000, 1000) != 0) return 1;
  if (next_fn(10000, 1000, 999) != 0) return 1;
  if (is_cash(0) != 0) return 1;
  if (is_cash(10000) != 1) return 1;
  if (zero_fn(I64MIN) != 0) return 1;
  if (zero_ok(I64MIN) != 0) return 1;
  if (token_ok(I64MIN) != 0) return 1;
  if (cash_ok(I64MIN, 1000) != 0) return 1;
  if (repay_ok(1000, I64MIN) != 0) return 1;
  if (ok_fn(I64MIN, 1000, 1000) != 0) return 1;
  if (next_fn(I64MIN, 1000, 1000) != 0) return 1;
  if (ok_fn(I64MAX, 1, 1) != 1) return 1;
  if (next_i128(10000, 1000, 1000) != 10000) return 1;
  if (ok_i128(10000, 0, 0) != 0) return 1;
  if (ok_i128(999, 1000, 1000) != 0) return 1;
  if (ok_i128(10000, 1000, 999) != 0) return 1;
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
  if (strcmp(kind, "zero") == 0)
    out = use_i128 ? zero_i128(a[0]) : zero_fn(a[0]);
  else if (strcmp(kind, "zero_ok") == 0)
    out = use_i128 ? zero_ok_i128(a[0]) : zero_ok(a[0]);
  else if (strcmp(kind, "market_ok") == 0)
    out = use_i128 ? market_ok_i128() : market_ok();
  else if (strcmp(kind, "onb_ok") == 0)
    out = use_i128 ? onb_ok_i128() : onb_ok();
  else if (strcmp(kind, "anyone_ok") == 0)
    out = use_i128 ? anyone_ok_i128() : anyone_ok();
  else if (strcmp(kind, "accrue") == 0)
    out = use_i128 ? accrue_i128() : accrue_fn();
  else if (strcmp(kind, "uses_shares") == 0)
    out = use_i128 ? uses_shares_i128() : uses_shares();
  else if (strcmp(kind, "always_cb") == 0)
    out = use_i128 ? always_cb_i128() : always_cb();
  else if (strcmp(kind, "token_ok") == 0)
    out = use_i128 ? token_ok_i128(a[0]) : token_ok(a[0]);
  else if (strcmp(kind, "cash_ok") == 0)
    out = use_i128 ? cash_ok_i128(a[0], a[1]) : cash_ok(a[0], a[1]);
  else if (strcmp(kind, "repay_ok") == 0)
    out = use_i128 ? repay_ok_i128(a[0], a[1]) : repay_ok(a[0], a[1]);
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1], a[2]) : ok_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "next") == 0)
    out = use_i128 ? next_i128(a[0], a[1], a[2]) : next_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "is_cash") == 0)
    out = use_i128 ? is_cash_i128(a[0]) : is_cash(a[0]);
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
