/* Independent C11 oracle for Uniswap v4 NonzeroDeltaCount leftover.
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

static int64_t count_ok(int64_t count) { return count >= 0 && count <= U16MAX; }
static int64_t ndc_read(int64_t count) { return count_ok(count) ? count : 0; }
static int64_t inc_ok(int64_t count) { return count_ok(count) && count < U16MAX; }
static int64_t ndc_inc(int64_t count) { return inc_ok(count) ? count + 1 : 0; }
static int64_t dec_ok(int64_t count) { return count_ok(count) && count > 0; }
static int64_t ndc_dec(int64_t count) { return dec_ok(count) ? count - 1 : 0; }
static int64_t lock_ok(int64_t count) { return count_ok(count) && count == 0; }

static int64_t add_ok(int64_t a, int64_t b) {
  if (b > 0 && a > 0 && a > (I64MAX - b)) return 0;
  if (b < 0 && a < 0 && a < ((-I64MAX) - b)) return 0;
  return 1;
}
static int64_t next_ok(int64_t prev, int64_t delta) { return add_ok(prev, delta); }
static int64_t ndc_next(int64_t prev, int64_t delta) {
  return next_ok(prev, delta) ? prev + delta : 0;
}

static int64_t apply_ok(int64_t count, int64_t prev, int64_t delta) {
  int64_t next;
  if (!count_ok(count)) return 0;
  if (delta == 0) return 1;
  if (!next_ok(prev, delta)) return 0;
  next = prev + delta;
  if (next == 0) return dec_ok(count);
  if (prev == 0) return inc_ok(count);
  return 1;
}

static int64_t apply_count(int64_t count, int64_t prev, int64_t delta) {
  int64_t next;
  if (!apply_ok(count, prev, delta)) return 0;
  if (delta == 0) return count;
  next = prev + delta;
  if (next == 0) return ndc_dec(count);
  if (prev == 0) return ndc_inc(count);
  return count;
}

static int64_t recon_inc_dec(int64_t n) {
  int64_t c = 0;
  int64_t i;
  if (n < 0 || n > U16MAX) return 0;
  for (i = 0; i < n; i++) {
    if (!inc_ok(c)) return 0;
    c = ndc_inc(c);
  }
  for (i = 0; i < n; i++) {
    if (!dec_ok(c)) return 0;
    c = ndc_dec(c);
  }
  return c == 0 && lock_ok(c);
}

static int64_t swap_settle(void) {
  int64_t c = apply_count(0, 0, 1000);
  if (c != 1) return 0;
  c = apply_count(c, 0, -997);
  if (c != 2) return 0;
  c = apply_count(c, 1000, -1000);
  if (c != 1) return 0;
  c = apply_count(c, -997, 997);
  if (c != 0) return 0;
  return lock_ok(c);
}

#ifdef __SIZEOF_INT128__
static int64_t add_ok_i128(int64_t a, int64_t b) {
  __int128 s = (__int128)a + (__int128)b;
  if (s > (__int128)I64MAX || s < -(__int128)I64MAX) return 0;
  if (b > 0 && a > 0 && (__int128)a > (__int128)I64MAX - (__int128)b) return 0;
  if (b < 0 && a < 0 && (__int128)a < -(__int128)I64MAX - (__int128)b) return 0;
  return 1;
}
static int64_t apply_count_i128(int64_t count, int64_t prev, int64_t delta) {
  if (!count_ok(count)) return 0;
  if (delta == 0) return count;
  if (!add_ok_i128(prev, delta)) return 0;
  {
    __int128 next = (__int128)prev + (__int128)delta;
    if (next > (__int128)INT64_MAX || next < (__int128)INT64_MIN) return 0;
    if (next == 0) return ndc_dec(count);
    if (prev == 0) return ndc_inc(count);
    return count;
  }
}
#else
static int64_t add_ok_i128(int64_t a, int64_t b) { return add_ok(a, b); }
static int64_t apply_count_i128(int64_t count, int64_t prev, int64_t delta) {
  return apply_count(count, prev, delta);
}
#endif

static int selftest(void) {
  if (U16MAX != 65535) return 1;
  if (ndc_inc(0) != 1 || ndc_inc(1) != 2) return 1;
  if (ndc_dec(1) != 0 || ndc_dec(2) != 1) return 1;
  if (lock_ok(0) != 1 || lock_ok(1) != 0) return 1;
  if (inc_ok(65535) != 0 || ndc_inc(65535) != 0) return 1;
  if (dec_ok(0) != 0 || ndc_dec(0) != 0) return 1;
  if (count_ok(WAD) != 0 || count_ok(-1) != 0) return 1;
  if (apply_count(0, 0, 1000) != 1) return 1;
  if (apply_count_i128(0, 0, 1000) != 1) return 1;
  if (apply_count(1, 1000, -1000) != 0) return 1;
  if (apply_count(1, 0, -997) != 2) return 1;
  if (apply_count(2, 1000, -1000) != 1) return 1;
  if (apply_count(1, -997, 997) != 0) return 1;
  if (apply_count(5, 100, 0) != 5) return 1;
  if (apply_count(1, 1000, 500) != 1) return 1;
  if (apply_ok(0, 1000, -1000) != 0) return 1;
  if (apply_count(0, 0, -500) != 1) return 1;
  if (recon_inc_dec(3) != 1 || recon_inc_dec(0) != 1) return 1;
  if (swap_settle() != 1) return 1;
  if (add_ok(1000, 500) != 1 || add_ok_i128(1000, 500) != 1) return 1;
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
  else if (strcmp(kind, "count_ok") == 0)
    out = count_ok(a[0]);
  else if (strcmp(kind, "read") == 0)
    out = ndc_read(a[0]);
  else if (strcmp(kind, "inc_ok") == 0)
    out = inc_ok(a[0]);
  else if (strcmp(kind, "inc") == 0)
    out = ndc_inc(a[0]);
  else if (strcmp(kind, "dec_ok") == 0)
    out = dec_ok(a[0]);
  else if (strcmp(kind, "dec") == 0)
    out = ndc_dec(a[0]);
  else if (strcmp(kind, "lock_ok") == 0)
    out = lock_ok(a[0]);
  else if (strcmp(kind, "add_ok") == 0)
    out = use_i128 ? add_ok_i128(a[0], a[1]) : add_ok(a[0], a[1]);
  else if (strcmp(kind, "next_ok") == 0)
    out = next_ok(a[0], a[1]);
  else if (strcmp(kind, "next") == 0)
    out = ndc_next(a[0], a[1]);
  else if (strcmp(kind, "apply_ok") == 0)
    out = apply_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "apply_count") == 0)
    out = use_i128 ? apply_count_i128(a[0], a[1], a[2]) : apply_count(a[0], a[1], a[2]);
  else if (strcmp(kind, "recon_inc_dec") == 0)
    out = recon_inc_dec(a[0]);
  else if (strcmp(kind, "swap_settle") == 0)
    out = swap_settle();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
