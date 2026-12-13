/* Independent C11 oracle for LFJ FeeHelper getFeeAmount leftover.
 * Schoolbook int64 bps plus optional __int128 path for products.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t PRECISION = 10000;
static const int64_t MAX_FEE = 1000;
static const int64_t SQ = 100000000;
static const int64_t BASIS = 10000;
static const int64_t MAX_PS = 2500;
static const int64_t WAD = 1000000000000000000LL;

static int64_t fee_ok(int64_t fee) {
  return fee >= 0 && fee <= MAX_FEE;
}

static int64_t proto_ok(int64_t ps) {
  return ps >= 0 && ps <= MAX_PS;
}

static int64_t get_from_school(int64_t amount_with, int64_t fee) {
  int64_t prod;
  if (amount_with < 0 || !fee_ok(fee) || fee == 0 || amount_with == 0) return 0;
  if (amount_with > I64MAX / fee) return 0;
  prod = amount_with * fee;
  return (prod + PRECISION - 1) / PRECISION;
}

#ifdef __SIZEOF_INT128__
static int64_t get_from_i128(int64_t amount_with, int64_t fee) {
  __int128 prod;
  if (amount_with < 0 || !fee_ok(fee) || fee == 0 || amount_with == 0) return 0;
  if (amount_with > I64MAX / fee) return 0;
  prod = (__int128)amount_with * (__int128)fee;
  if (prod / PRECISION > (__int128)I64MAX) return 0;
  return (int64_t)((prod + PRECISION - 1) / PRECISION);
}
#else
static int64_t get_from_i128(int64_t amount_with, int64_t fee) {
  return get_from_school(amount_with, fee);
}
#endif

static int64_t get_from_floor_school(int64_t amount_with, int64_t fee) {
  int64_t prod;
  if (amount_with < 0 || !fee_ok(fee) || fee == 0 || amount_with == 0) return 0;
  if (amount_with > I64MAX / fee) return 0;
  prod = amount_with * fee;
  return prod / PRECISION;
}

static int64_t get_from_rem_school(int64_t amount_with, int64_t fee) {
  int64_t prod;
  int64_t q;
  if (amount_with < 0 || !fee_ok(fee) || fee == 0 || amount_with == 0) return 0;
  if (amount_with > I64MAX / fee) return 0;
  prod = amount_with * fee;
  q = prod / PRECISION;
  return prod - q * PRECISION;
}

static int64_t get_fee_school(int64_t amount, int64_t fee) {
  int64_t prod;
  int64_t denom;
  if (amount < 0 || !fee_ok(fee) || fee == 0 || amount == 0) return 0;
  denom = PRECISION - fee;
  if (denom <= 0) return 0;
  if (amount > I64MAX / fee) return 0;
  prod = amount * fee;
  return (prod + denom - 1) / denom;
}

#ifdef __SIZEOF_INT128__
static int64_t get_fee_i128(int64_t amount, int64_t fee) {
  __int128 prod;
  int64_t denom;
  if (amount < 0 || !fee_ok(fee) || fee == 0 || amount == 0) return 0;
  denom = PRECISION - fee;
  if (denom <= 0) return 0;
  if (amount > I64MAX / fee) return 0;
  prod = (__int128)amount * (__int128)fee;
  return (int64_t)((prod + denom - 1) / denom);
}
#else
static int64_t get_fee_i128(int64_t amount, int64_t fee) {
  return get_fee_school(amount, fee);
}
#endif

static int64_t get_fee_rem_school(int64_t amount, int64_t fee) {
  int64_t prod;
  int64_t denom;
  int64_t q;
  if (amount < 0 || !fee_ok(fee) || fee == 0 || amount == 0) return 0;
  denom = PRECISION - fee;
  if (denom <= 0) return 0;
  if (amount > I64MAX / fee) return 0;
  prod = amount * fee;
  q = prod / denom;
  return prod - q * denom;
}

static int64_t get_comp_school(int64_t amount_with, int64_t fee) {
  int64_t p1;
  int64_t t2;
  if (amount_with < 0 || !fee_ok(fee) || fee == 0 || amount_with == 0) return 0;
  if (amount_with > I64MAX / fee) return 0;
  p1 = amount_with * fee;
  t2 = fee + PRECISION;
  if (p1 > 0 && t2 > I64MAX / p1) return 0;
  return (p1 * t2) / SQ;
}

#ifdef __SIZEOF_INT128__
static int64_t get_comp_i128(int64_t amount_with, int64_t fee) {
  __int128 p1;
  __int128 t2;
  __int128 p2;
  if (amount_with < 0 || !fee_ok(fee) || fee == 0 || amount_with == 0) return 0;
  if (amount_with > I64MAX / fee) return 0;
  p1 = (__int128)amount_with * (__int128)fee;
  t2 = (__int128)fee + PRECISION;
  if (p1 > 0 && t2 > (__int128)I64MAX / p1) return 0;
  p2 = p1 * t2;
  if (p2 / SQ > (__int128)I64MAX) return 0;
  return (int64_t)(p2 / SQ);
}
#else
static int64_t get_comp_i128(int64_t amount_with, int64_t fee) {
  return get_comp_school(amount_with, fee);
}
#endif

static int64_t get_proto_school(int64_t fee_amount, int64_t ps) {
  if (fee_amount < 0 || !proto_ok(ps) || fee_amount == 0 || ps == 0) return 0;
  if (fee_amount > I64MAX / ps) return 0;
  return (fee_amount * ps) / BASIS;
}

#ifdef __SIZEOF_INT128__
static int64_t get_proto_i128(int64_t fee_amount, int64_t ps) {
  __int128 prod;
  if (fee_amount < 0 || !proto_ok(ps) || fee_amount == 0 || ps == 0) return 0;
  if (fee_amount > I64MAX / ps) return 0;
  prod = (__int128)fee_amount * (__int128)ps;
  return (int64_t)(prod / BASIS);
}
#else
static int64_t get_proto_i128(int64_t fee_amount, int64_t ps) {
  return get_proto_school(fee_amount, ps);
}
#endif

static int64_t get_proto_rem_school(int64_t fee_amount, int64_t ps) {
  int64_t prod;
  int64_t q;
  if (fee_amount < 0 || !proto_ok(ps) || fee_amount == 0 || ps == 0) return 0;
  if (fee_amount > I64MAX / ps) return 0;
  prod = fee_amount * ps;
  q = prod / BASIS;
  return prod - q * BASIS;
}

static int64_t recon_from_ok(int64_t amount_with, int64_t fee) {
  int64_t ceilq;
  int64_t floorq;
  int64_t rem;
  int64_t prod;
  if (amount_with <= 0 || !fee_ok(fee) || fee == 0) return 0;
  if (amount_with > I64MAX / fee) return 0;
  prod = amount_with * fee;
  ceilq = get_from_school(amount_with, fee);
  floorq = get_from_floor_school(amount_with, fee);
  rem = get_from_rem_school(amount_with, fee);
  if (floorq * PRECISION + rem != prod) return 0;
  if (rem == 0) {
    if (ceilq != floorq) return 0;
  } else {
    if (ceilq != floorq + 1) return 0;
  }
  return 1;
}

static int64_t recon_roundtrip_ok(int64_t amount, int64_t fee) {
  int64_t fa;
  int64_t aw;
  if (amount < 0 || !fee_ok(fee)) return 0;
  if (fee == 0) {
    return get_fee_school(amount, 0) == 0;
  }
  fa = get_fee_school(amount, fee);
  if (amount > I64MAX - fa) return 0;
  aw = amount + fa;
  return get_from_school(aw, fee) == fa;
}

static int64_t recon_proto_ok(int64_t fee_amount, int64_t ps) {
  int64_t q;
  int64_t rem;
  if (fee_amount <= 0 || !proto_ok(ps) || ps == 0) return 0;
  if (fee_amount > I64MAX / ps) return 0;
  q = get_proto_school(fee_amount, ps);
  rem = get_proto_rem_school(fee_amount, ps);
  return q * BASIS + rem == fee_amount * ps;
}

static int selftest(void) {
  if (get_from_school(10000, 30) != 30) return 1;
  if (get_from_school(9999, 1) != 1) return 1;
  if (get_from_school(1, 1) != 1) return 1;
  if (get_from_school(10000, 0) != 0) return 1;
  if (get_from_school(10000, 1000) != 1000) return 1;
  if (get_from_school(9999, 30) != 30) return 1;
  if (get_from_floor_school(9999, 1) != 0) return 1;
  if (get_from_rem_school(9999, 1) != 9999) return 1;
  if (get_from_i128(10000, 30) != 30) return 1;
  if (get_from_i128(9999, 1) != 1) return 1;
  if (get_fee_school(10000, 30) != 31) return 1;
  if (get_fee_school(9970, 30) != 30) return 1;
  if (get_fee_school(9000, 1000) != 1000) return 1;
  if (get_fee_i128(10000, 30) != 31) return 1;
  if (get_fee_rem_school(10000, 30) != 900) return 1;
  if (get_comp_school(10000, 30) != 30) return 1;
  if (get_comp_school(10000, 1000) != 1100) return 1;
  if (get_comp_i128(10000, 1000) != 1100) return 1;
  if (get_proto_school(30, 2500) != 7) return 1;
  if (get_proto_school(10000, 2500) != 2500) return 1;
  if (get_proto_school(1, 1) != 0) return 1;
  if (get_proto_i128(30, 2500) != 7) return 1;
  if (get_proto_rem_school(30, 2500) != 5000) return 1;
  if (get_proto_rem_school(1, 1) != 1) return 1;
  if (recon_from_ok(10000, 30) != 1) return 1;
  if (recon_from_ok(9999, 1) != 1) return 1;
  if (recon_roundtrip_ok(9970, 30) != 1) return 1;
  if (recon_roundtrip_ok(9000, 1000) != 1) return 1;
  if (recon_roundtrip_ok(10000, 30) != 1) return 1;
  if (recon_proto_ok(30, 2500) != 1) return 1;
  if (fee_ok(1001) != 0) return 1;
  if (proto_ok(2501) != 0) return 1;
  if (get_from_school(10000, 1001) != 0) return 1;
  if (get_from_school(WAD, 30) != 0) return 1;
  if (get_comp_school(WAD, 30) != 0) return 1;
  if (get_from_school(-1, 30) != 0) return 1;
  puts("PASS");
  return 0;
}

static int64_t parse_i64(const char *s) {
  return strtoll(s, NULL, 10);
}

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
  if (strcmp(kind, "i64_max") == 0) out = I64MAX;
  else if (strcmp(kind, "precision") == 0) out = PRECISION;
  else if (strcmp(kind, "max_fee") == 0) out = MAX_FEE;
  else if (strcmp(kind, "squared_precision") == 0) out = SQ;
  else if (strcmp(kind, "basis") == 0) out = BASIS;
  else if (strcmp(kind, "max_protocol_share") == 0) out = MAX_PS;
  else if (strcmp(kind, "fee_ok") == 0) out = fee_ok(a[0]);
  else if (strcmp(kind, "proto_ok") == 0) out = proto_ok(a[0]);
  else if (strcmp(kind, "get_from") == 0)
    out = use_i128 ? get_from_i128(a[0], a[1]) : get_from_school(a[0], a[1]);
  else if (strcmp(kind, "get_from_floor") == 0) out = get_from_floor_school(a[0], a[1]);
  else if (strcmp(kind, "get_from_rem") == 0) out = get_from_rem_school(a[0], a[1]);
  else if (strcmp(kind, "get_fee") == 0)
    out = use_i128 ? get_fee_i128(a[0], a[1]) : get_fee_school(a[0], a[1]);
  else if (strcmp(kind, "get_fee_rem") == 0) out = get_fee_rem_school(a[0], a[1]);
  else if (strcmp(kind, "get_comp") == 0)
    out = use_i128 ? get_comp_i128(a[0], a[1]) : get_comp_school(a[0], a[1]);
  else if (strcmp(kind, "get_proto") == 0)
    out = use_i128 ? get_proto_i128(a[0], a[1]) : get_proto_school(a[0], a[1]);
  else if (strcmp(kind, "get_proto_rem") == 0) out = get_proto_rem_school(a[0], a[1]);
  else if (strcmp(kind, "recon_from_ok") == 0) out = recon_from_ok(a[0], a[1]);
  else if (strcmp(kind, "recon_roundtrip_ok") == 0) out = recon_roundtrip_ok(a[0], a[1]);
  else if (strcmp(kind, "recon_proto_ok") == 0) out = recon_proto_ok(a[0], a[1]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
