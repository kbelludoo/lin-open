/* Independent C11 oracle for Uniswap v4 CurrencyDelta leftover.
 * Schoolbook int64 plus optional __int128 path for the signed-add overflow fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t MASK16 = 65535;
static const int64_t WAD = 1000000000000000000LL;

static int64_t add_ok(int64_t prev, int64_t d) {
  if (d > 0) {
    if (prev > I64MAX - d) return 0;
    return 1;
  }
  if (d < 0) {
    if (d == I64MIN) return prev >= 0;
    if (prev < I64MIN - d) return 0;
    return 1;
  }
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t add_ok_i128(int64_t prev, int64_t d) {
  __int128 n = (__int128)prev + (__int128)d;
  return n >= (__int128)I64MIN && n <= (__int128)I64MAX;
}
#else
static int64_t add_ok_i128(int64_t prev, int64_t d) { return add_ok(prev, d); }
#endif

static int64_t apply_ok(int64_t prev, int64_t d) { return add_ok(prev, d); }

static int64_t apply_fn(int64_t prev, int64_t d) {
  if (!add_ok(prev, d)) return 0;
  return prev + d;
}

static int64_t apply_prev(int64_t prev, int64_t d) {
  if (!add_ok(prev, d)) return 0;
  return prev;
}

static int64_t settled(int64_t next) { return next == 0; }

static int64_t pack_ok(int64_t account, int64_t currency) {
  return account >= 0 && currency >= 0 && account <= MASK16 &&
         currency <= MASK16;
}

static int64_t pack_fn(int64_t account, int64_t currency) {
  if (!pack_ok(account, currency)) return 0;
  return account + (currency * 65536);
}

static int64_t unpack_ok(int64_t slot) {
  return slot >= 0 && slot <= 4294967295LL;
}

static int64_t unpack_account(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return slot - ((slot / 65536) * 65536);
}

static int64_t unpack_currency(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return slot / 65536;
}

static int64_t get_fn(int64_t c0, int64_t d0, int64_t c1, int64_t d1,
                      int64_t currency) {
  if (currency < 0) return 0;
  if (currency == c0) return d0;
  if (currency == c1) return d1;
  return 0;
}

static int64_t apply_pair_ok(int64_t c0, int64_t d0, int64_t c1, int64_t d1,
                             int64_t currency, int64_t d) {
  int64_t prev;
  if (currency < 0) return 0;
  if (currency == c0)
    prev = d0;
  else if (currency == c1)
    prev = d1;
  else
    prev = 0;
  return add_ok(prev, d);
}

static int64_t apply_pair(int64_t c0, int64_t d0, int64_t c1, int64_t d1,
                          int64_t currency, int64_t d) {
  int64_t prev;
  if (!apply_pair_ok(c0, d0, c1, d1, currency, d)) return 0;
  if (currency == c0)
    prev = d0;
  else if (currency == c1)
    prev = d1;
  else
    prev = 0;
  return prev + d;
}

static int64_t recon(int64_t prev, int64_t d) {
  int64_t nxt, back;
  if (!add_ok(prev, d)) return 0;
  nxt = prev + d;
  if (!add_ok(nxt, -d)) return 0;
  back = nxt + (-d);
  return back == prev;
}

static int64_t recon_pack(int64_t account, int64_t currency) {
  int64_t slot;
  if (!pack_ok(account, currency)) return 0;
  slot = account + (currency * 65536);
  return unpack_account(slot) == account && unpack_currency(slot) == currency;
}

static int selftest(void) {
  if (MASK16 != 65535 || I64MAX <= 0 || I64MIN >= 0) return 1;
  if (pack_fn(1, 2) != 131073) return 1;
  if (unpack_account(131073) != 1 || unpack_currency(131073) != 2) return 1;
  if (pack_fn(0, 0) != 0 || pack_ok(0, 0) != 1) return 1;
  if (apply_fn(0, 1000) != 1000) return 1;
  if (apply_prev(0, 1000) != 0) return 1;
  if (apply_fn(1000, -400) != 600) return 1;
  if (apply_fn(1000, -1000) != 0) return 1;
  if (settled(0) != 1 || settled(1000) != 0) return 1;
  if (apply_fn(0, -500) != -500) return 1;
  if (apply_fn(-500, 500) != 0) return 1;
  if (get_fn(0, 1000, 1, -500, 0) != 1000) return 1;
  if (get_fn(0, 1000, 1, -500, 1) != -500) return 1;
  if (get_fn(0, 1000, 1, -500, 2) != 0) return 1;
  if (apply_pair(0, 0, 1, 0, 0, 1000) != 1000) return 1;
  if (apply_pair(0, 1000, 1, 0, 1, -500) != -500) return 1;
  if (apply_pair(0, 1000, 1, -500, 2, 50) != 50) return 1;
  if (recon(1000, -400) != 1) return 1;
  if (recon(0, -500) != 1) return 1;
  if (recon(-500, 500) != 1) return 1;
  if (recon_pack(1, 2) != 1) return 1;
  if (recon_pack(0, 0) != 1) return 1;
  if (recon_pack(65535, 65535) != 1) return 1;
  if (pack_ok(65536, 0) != 0 || pack_fn(65536, 0) != 0) return 1;
  if (pack_ok(0, 65536) != 0) return 1;
  if (pack_ok(-1, 0) != 0) return 1;
  if (pack_ok(WAD, 0) != 0) return 1;
  if (apply_ok(I64MAX, 1) != 0 || apply_fn(I64MAX, 1) != 0) return 1;
  if (apply_ok(I64MIN, -1) != 0 || apply_fn(I64MIN, -1) != 0) return 1;
  if (apply_ok(0, I64MIN) != 1 || apply_fn(0, I64MIN) != I64MIN) return 1;
  if (apply_ok(-1, I64MIN) != 0) return 1;
  if (add_ok(I64MAX, 1) != add_ok_i128(I64MAX, 1)) return 1;
  if (add_ok(0, 1000) != add_ok_i128(0, 1000)) return 1;
  if (add_ok(I64MIN, -1) != add_ok_i128(I64MIN, -1)) return 1;
  if (add_ok(0, I64MIN) != add_ok_i128(0, I64MIN)) return 1;
  if (unpack_ok(-1) != 0) return 1;
  if (get_fn(0, 1000, 1, -500, -1) != 0) return 1;
  if (apply_pair_ok(0, 1000, 1, 0, -1, 1) != 0) return 1;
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
  if (strcmp(kind, "i64_max") == 0)
    out = I64MAX;
  else if (strcmp(kind, "i64_min") == 0)
    out = I64MIN;
  else if (strcmp(kind, "mask16") == 0)
    out = MASK16;
  else if (strcmp(kind, "add_ok") == 0)
    out = use_i128 ? add_ok_i128(a[0], a[1]) : add_ok(a[0], a[1]);
  else if (strcmp(kind, "apply_ok") == 0)
    out = use_i128 ? add_ok_i128(a[0], a[1]) : apply_ok(a[0], a[1]);
  else if (strcmp(kind, "apply") == 0)
    out = apply_fn(a[0], a[1]);
  else if (strcmp(kind, "apply_prev") == 0)
    out = apply_prev(a[0], a[1]);
  else if (strcmp(kind, "settled") == 0)
    out = settled(a[0]);
  else if (strcmp(kind, "pack_ok") == 0)
    out = pack_ok(a[0], a[1]);
  else if (strcmp(kind, "pack") == 0)
    out = pack_fn(a[0], a[1]);
  else if (strcmp(kind, "unpack_ok") == 0)
    out = unpack_ok(a[0]);
  else if (strcmp(kind, "unpack_account") == 0)
    out = unpack_account(a[0]);
  else if (strcmp(kind, "unpack_currency") == 0)
    out = unpack_currency(a[0]);
  else if (strcmp(kind, "get") == 0)
    out = get_fn(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "apply_pair_ok") == 0)
    out = apply_pair_ok(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "apply_pair") == 0)
    out = apply_pair(a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (strcmp(kind, "recon") == 0)
    out = recon(a[0], a[1]);
  else if (strcmp(kind, "recon_pack") == 0)
    out = recon_pack(a[0], a[1]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
