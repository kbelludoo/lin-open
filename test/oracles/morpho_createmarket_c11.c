/* Independent C11 oracle for Morpho Blue createMarket leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 * lastUpdate leftover: 0 = not created; now leftover of timestamp > 0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t HOST_WAD = 1000000000000000000LL;

static int64_t flag_ok(int64_t en) { return en == 1; }
static int64_t irm_ok(int64_t en) { return flag_ok(en); }
static int64_t lltv_ok(int64_t en) { return flag_ok(en); }
static int64_t already_fn(int64_t last) {
  if (last < 0) return 0;
  return last != 0;
}
static int64_t now_ok(int64_t now) { return now > 0; }
static int64_t zero_irm_ok(int64_t irm) { return irm >= 0; }
static int64_t irm_init(int64_t irm) { return irm > 0; }
static int64_t anyone_ok(void) { return 1; }
static int64_t ok_fn(int64_t irm_en, int64_t lltv_en, int64_t last, int64_t now) {
  if (!irm_ok(irm_en)) return 0;
  if (!lltv_ok(lltv_en)) return 0;
  if (last < 0) return 0;
  if (already_fn(last)) return 0;
  if (!now_ok(now)) return 0;
  return 1;
}
static int64_t next_fn(int64_t irm_en, int64_t lltv_en, int64_t last, int64_t now) {
  if (!ok_fn(irm_en, lltv_en, last, now)) return 0;
  return now;
}
static int64_t is_created(int64_t last) { return last > 0; }
static int64_t recon(void) {
  if (irm_ok(0) != 0) return 0;
  if (irm_ok(1) != 1) return 0;
  if (lltv_ok(0) != 0) return 0;
  if (lltv_ok(1) != 1) return 0;
  if (already_fn(0) != 0) return 0;
  if (already_fn(1) != 1) return 0;
  if (already_fn(1000) != 1) return 0;
  if (zero_irm_ok(0) != 1) return 0;
  if (irm_init(0) != 0) return 0;
  if (irm_init(1) != 1) return 0;
  if (anyone_ok() != 1) return 0;
  if (now_ok(0) != 0) return 0;
  if (now_ok(1000) != 1) return 0;
  if (ok_fn(1, 1, 0, 1000) != 1) return 0;
  if (ok_fn(0, 1, 0, 1000) != 0) return 0;
  if (ok_fn(1, 0, 0, 1000) != 0) return 0;
  if (ok_fn(1, 1, 1, 1000) != 0) return 0;
  if (ok_fn(1, 1, 0, 0) != 0) return 0;
  if (next_fn(1, 1, 0, 1000) != 1000) return 0;
  if (next_fn(1, 1, 1, 1000) != 0) return 0;
  if (next_fn(0, 1, 0, 1000) != 0) return 0;
  if (next_fn(1, 0, 0, 1000) != 0) return 0;
  if (is_created(0) != 0) return 0;
  if (is_created(1000) != 1) return 0;
  return 1;
}
static int64_t gate_fn(void) {
  int64_t nxt = next_fn(1, 1, 0, 1000);
  if (irm_ok(0) != 0) return 0;
  if (lltv_ok(0) != 0) return 0;
  if (already_fn(0) != 0) return 0;
  if (anyone_ok() != 1) return 0;
  if (now_ok(0) != 0) return 0;
  if (zero_irm_ok(0) != 1) return 0;
  if (irm_init(0) != 0) return 0;
  if (nxt != 1000) return 0;
  if (next_fn(1, 1, 1, 1000) != 0) return 0;
  if (is_created(nxt) != 1) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t flag_ok_i128(int64_t en) { return (__int128)en == 1; }
static int64_t irm_ok_i128(int64_t en) { return flag_ok_i128(en); }
static int64_t lltv_ok_i128(int64_t en) { return flag_ok_i128(en); }
static int64_t already_i128(int64_t last) {
  if ((__int128)last < 0) return 0;
  return (__int128)last != 0;
}
static int64_t now_ok_i128(int64_t now) { return (__int128)now > 0; }
static int64_t zero_irm_ok_i128(int64_t irm) { return (__int128)irm >= 0; }
static int64_t irm_init_i128(int64_t irm) { return (__int128)irm > 0; }
static int64_t anyone_ok_i128(void) { return 1; }
static int64_t ok_i128(int64_t irm_en, int64_t lltv_en, int64_t last, int64_t now) {
  if (!irm_ok_i128(irm_en)) return 0;
  if (!lltv_ok_i128(lltv_en)) return 0;
  if ((__int128)last < 0) return 0;
  if (already_i128(last)) return 0;
  if (!now_ok_i128(now)) return 0;
  return 1;
}
static int64_t next_i128(int64_t irm_en, int64_t lltv_en, int64_t last, int64_t now) {
  if (!ok_i128(irm_en, lltv_en, last, now)) return 0;
  return now;
}
static int64_t is_created_i128(int64_t last) { return (__int128)last > 0; }
static int64_t recon_i128(void) {
  if (irm_ok_i128(0) != 0) return 0;
  if (irm_ok_i128(1) != 1) return 0;
  if (lltv_ok_i128(0) != 0) return 0;
  if (lltv_ok_i128(1) != 1) return 0;
  if (already_i128(0) != 0) return 0;
  if (already_i128(1) != 1) return 0;
  if (already_i128(1000) != 1) return 0;
  if (zero_irm_ok_i128(0) != 1) return 0;
  if (irm_init_i128(0) != 0) return 0;
  if (irm_init_i128(1) != 1) return 0;
  if (anyone_ok_i128() != 1) return 0;
  if (now_ok_i128(0) != 0) return 0;
  if (now_ok_i128(1000) != 1) return 0;
  if (ok_i128(1, 1, 0, 1000) != 1) return 0;
  if (ok_i128(0, 1, 0, 1000) != 0) return 0;
  if (ok_i128(1, 0, 0, 1000) != 0) return 0;
  if (ok_i128(1, 1, 1, 1000) != 0) return 0;
  if (ok_i128(1, 1, 0, 0) != 0) return 0;
  if (next_i128(1, 1, 0, 1000) != 1000) return 0;
  if (next_i128(1, 1, 1, 1000) != 0) return 0;
  if (next_i128(0, 1, 0, 1000) != 0) return 0;
  if (next_i128(1, 0, 0, 1000) != 0) return 0;
  if (is_created_i128(0) != 0) return 0;
  if (is_created_i128(1000) != 1) return 0;
  return 1;
}
static int64_t gate_i128(void) {
  int64_t nxt = next_i128(1, 1, 0, 1000);
  if (irm_ok_i128(0) != 0) return 0;
  if (lltv_ok_i128(0) != 0) return 0;
  if (already_i128(0) != 0) return 0;
  if (anyone_ok_i128() != 1) return 0;
  if (now_ok_i128(0) != 0) return 0;
  if (zero_irm_ok_i128(0) != 1) return 0;
  if (irm_init_i128(0) != 0) return 0;
  if (nxt != 1000) return 0;
  if (next_i128(1, 1, 1, 1000) != 0) return 0;
  if (is_created_i128(nxt) != 1) return 0;
  return 1;
}
#else
static int64_t irm_ok_i128(int64_t en) { return irm_ok(en); }
static int64_t lltv_ok_i128(int64_t en) { return lltv_ok(en); }
static int64_t already_i128(int64_t last) { return already_fn(last); }
static int64_t now_ok_i128(int64_t now) { return now_ok(now); }
static int64_t zero_irm_ok_i128(int64_t irm) { return zero_irm_ok(irm); }
static int64_t irm_init_i128(int64_t irm) { return irm_init(irm); }
static int64_t anyone_ok_i128(void) { return anyone_ok(); }
static int64_t ok_i128(int64_t irm_en, int64_t lltv_en, int64_t last, int64_t now) {
  return ok_fn(irm_en, lltv_en, last, now);
}
static int64_t next_i128(int64_t irm_en, int64_t lltv_en, int64_t last, int64_t now) {
  return next_fn(irm_en, lltv_en, last, now);
}
static int64_t is_created_i128(int64_t last) { return is_created(last); }
static int64_t recon_i128(void) { return recon(); }
static int64_t gate_i128(void) { return gate_fn(); }
#endif

static int selftest(void) {
  if (irm_ok(0) != 0) return 1;
  if (irm_ok(1) != 1) return 1;
  if (lltv_ok(0) != 0) return 1;
  if (lltv_ok(1) != 1) return 1;
  if (already_fn(0) != 0) return 1;
  if (already_fn(1) != 1) return 1;
  if (already_fn(1000) != 1) return 1;
  if (zero_irm_ok(0) != 1) return 1;
  if (irm_init(0) != 0) return 1;
  if (irm_init(1) != 1) return 1;
  if (anyone_ok() != 1) return 1;
  if (now_ok(0) != 0) return 1;
  if (now_ok(1000) != 1) return 1;
  if (ok_fn(1, 1, 0, 1000) != 1) return 1;
  if (ok_fn(0, 1, 0, 1000) != 0) return 1;
  if (ok_fn(1, 0, 0, 1000) != 0) return 1;
  if (ok_fn(1, 1, 1, 1000) != 0) return 1;
  if (ok_fn(1, 1, 0, 0) != 0) return 1;
  if (ok_fn(2, 1, 0, 1000) != 0) return 1;
  if (ok_fn(1, 2, 0, 1000) != 0) return 1;
  if (ok_fn(1, 1, HOST_WAD, 1000) != 0) return 1;
  if (next_fn(1, 1, 0, 1000) != 1000) return 1;
  if (next_fn(1, 1, 1, 1000) != 0) return 1;
  if (next_fn(0, 1, 0, 1000) != 0) return 1;
  if (next_fn(1, 0, 0, 1000) != 0) return 1;
  if (is_created(0) != 0) return 1;
  if (is_created(1000) != 1) return 1;
  if (already_fn(I64MIN) != 0) return 1;
  if (next_fn(1, 1, I64MIN, 1000) != 0) return 1;
  if (now_ok(I64MIN) != 0) return 1;
  if (zero_irm_ok(I64MIN) != 0) return 1;
  if (irm_init(I64MIN) != 0) return 1;
  if (next_i128(1, 1, 0, 1000) != 1000) return 1;
  if (ok_i128(0, 1, 0, 1000) != 0) return 1;
  if (ok_i128(1, 0, 0, 1000) != 0) return 1;
  if (ok_i128(1, 1, 1, 1000) != 0) return 1;
  if (now_ok_i128(0) != 0) return 1;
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
  if (strcmp(kind, "irm_ok") == 0)
    out = use_i128 ? irm_ok_i128(a[0]) : irm_ok(a[0]);
  else if (strcmp(kind, "lltv_ok") == 0)
    out = use_i128 ? lltv_ok_i128(a[0]) : lltv_ok(a[0]);
  else if (strcmp(kind, "already") == 0)
    out = use_i128 ? already_i128(a[0]) : already_fn(a[0]);
  else if (strcmp(kind, "now_ok") == 0)
    out = use_i128 ? now_ok_i128(a[0]) : now_ok(a[0]);
  else if (strcmp(kind, "zero_irm_ok") == 0)
    out = use_i128 ? zero_irm_ok_i128(a[0]) : zero_irm_ok(a[0]);
  else if (strcmp(kind, "irm_init") == 0)
    out = use_i128 ? irm_init_i128(a[0]) : irm_init(a[0]);
  else if (strcmp(kind, "anyone_ok") == 0)
    out = use_i128 ? anyone_ok_i128() : anyone_ok();
  else if (strcmp(kind, "ok") == 0)
    out = use_i128 ? ok_i128(a[0], a[1], a[2], a[3]) : ok_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "next") == 0)
    out = use_i128 ? next_i128(a[0], a[1], a[2], a[3]) : next_fn(a[0], a[1], a[2], a[3]);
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
