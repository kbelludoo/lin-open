/* Independent C11 oracle for LFJ PackedUint128Math leftover.
 * Schoolbook int64 pack of two uint16 halves plus per-half add/sub and
 * floor(half*m/10000). Optional __int128 path for the scalar product.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t OFFSET = 65536;
static const int64_t MASK = 65535;
static const int64_t BPS = 10000;
static const int64_t PACKED_MAX = 4294967295LL;

static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b == 0) return 1;
  if (a > I64MAX / b) return 0;
  return 1;
}

static int64_t half_ok(int64_t x) {
  if (x < 0 || x > MASK) return 0;
  return 1;
}

static int64_t encode_ok(int64_t x1, int64_t x2) {
  return half_ok(x1) && half_ok(x2);
}

static int64_t encode_school(int64_t x1, int64_t x2) {
  if (!encode_ok(x1, x2)) return 0;
  return x1 + (x2 * OFFSET);
}

static int64_t packed_ok(int64_t z) {
  if (z < 0 || z > PACKED_MAX) return 0;
  return 1;
}

static int64_t decode_y(int64_t z) {
  if (!packed_ok(z)) return 0;
  return z / OFFSET;
}

static int64_t decode_x(int64_t z) {
  if (!packed_ok(z)) return 0;
  return z - (decode_y(z) * OFFSET);
}

static int64_t recon_ok(int64_t x1, int64_t x2) {
  int64_t z;
  if (!encode_ok(x1, x2)) return 0;
  z = encode_school(x1, x2);
  if (decode_x(z) != x1) return 0;
  if (decode_y(z) != x2) return 0;
  return 1;
}

static int64_t add_ok(int64_t x1, int64_t x2, int64_t y1, int64_t y2) {
  if (!encode_ok(x1, x2) || !encode_ok(y1, y2)) return 0;
  if (x1 > MASK - y1) return 0;
  if (x2 > MASK - y2) return 0;
  return 1;
}

static int64_t add_school(int64_t x1, int64_t x2, int64_t y1, int64_t y2) {
  if (!add_ok(x1, x2, y1, y2)) return 0;
  return encode_school(x1 + y1, x2 + y2);
}

static int64_t sub_ok(int64_t x1, int64_t x2, int64_t y1, int64_t y2) {
  if (!encode_ok(x1, x2) || !encode_ok(y1, y2)) return 0;
  if (x1 < y1 || x2 < y2) return 0;
  return 1;
}

static int64_t sub_school(int64_t x1, int64_t x2, int64_t y1, int64_t y2) {
  if (!sub_ok(x1, x2, y1, y2)) return 0;
  return encode_school(x1 - y1, x2 - y2);
}

static int64_t lt_school(int64_t x1, int64_t x2, int64_t y1, int64_t y2) {
  if (!encode_ok(x1, x2) || !encode_ok(y1, y2)) return 0;
  return (x1 < y1 || x2 < y2) ? 1 : 0;
}

static int64_t gt_school(int64_t x1, int64_t x2, int64_t y1, int64_t y2) {
  if (!encode_ok(x1, x2) || !encode_ok(y1, y2)) return 0;
  return (x1 > y1 || x2 > y2) ? 1 : 0;
}

static int64_t scalar_ok(int64_t x1, int64_t x2, int64_t m) {
  if (!encode_ok(x1, x2)) return 0;
  if (m < 0 || m > BPS) return 0;
  if (!mul_ok(x1, m) || !mul_ok(x2, m)) return 0;
  return 1;
}

static int64_t scalar_school(int64_t x1, int64_t x2, int64_t m) {
  int64_t p1;
  int64_t p2;
  if (!scalar_ok(x1, x2, m)) return 0;
  if (m == 0) return 0;
  p1 = (x1 * m) / BPS;
  p2 = (x2 * m) / BPS;
  return encode_school(p1, p2);
}

#ifdef __SIZEOF_INT128__
static int64_t scalar_i128(int64_t x1, int64_t x2, int64_t m) {
  int64_t p1;
  int64_t p2;
  if (!scalar_ok(x1, x2, m)) return 0;
  if (m == 0) return 0;
  p1 = (int64_t)(((__int128)x1 * (__int128)m) / (__int128)BPS);
  p2 = (int64_t)(((__int128)x2 * (__int128)m) / (__int128)BPS);
  return encode_school(p1, p2);
}
#else
static int64_t scalar_i128(int64_t x1, int64_t x2, int64_t m) {
  return scalar_school(x1, x2, m);
}
#endif

static int64_t scalar_rem(int64_t x1, int64_t x2, int64_t m) {
  int64_t p1;
  int64_t p2;
  int64_t r1;
  int64_t r2;
  if (!scalar_ok(x1, x2, m)) return 0;
  p1 = (x1 * m) / BPS;
  p2 = (x2 * m) / BPS;
  r1 = (x1 * m) - (p1 * BPS);
  r2 = (x2 * m) - (p2 * BPS);
  return encode_school(r1, r2);
}

static int64_t scalar_recon_ok(int64_t x1, int64_t x2, int64_t m) {
  int64_t z;
  int64_t rz;
  int64_t p1;
  int64_t p2;
  int64_t r1;
  int64_t r2;
  if (!scalar_ok(x1, x2, m)) return 0;
  z = scalar_school(x1, x2, m);
  rz = scalar_rem(x1, x2, m);
  p1 = decode_x(z);
  p2 = decode_y(z);
  r1 = decode_x(rz);
  r2 = decode_y(rz);
  if ((p1 * BPS) + r1 != x1 * m) return 0;
  if ((p2 * BPS) + r2 != x2 * m) return 0;
  if (r1 < 0 || r1 >= BPS || r2 < 0 || r2 >= BPS) return 0;
  return 1;
}

static int selftest(void) {
  if (encode_school(1, 2) != 131073) return 1;
  if (decode_x(131073) != 1 || decode_y(131073) != 2) return 1;
  if (encode_school(65535, 65535) != 4294967295LL) return 1;
  if (recon_ok(1, 2) != 1) return 1;
  if (add_school(100, 200, 3, 4) != 13369447) return 1;
  if (sub_school(103, 204, 3, 4) != 13107300) return 1;
  if (add_ok(65535, 0, 1, 0) != 0) return 1;
  if (add_ok(0, 65535, 0, 1) != 0) return 1;
  if (sub_ok(0, 0, 1, 0) != 0) return 1;
  if (lt_school(1, 5, 2, 4) != 1) return 1;
  if (gt_school(5, 1, 4, 2) != 1) return 1;
  if (scalar_school(100, 200, 10000) != 13107300) return 1;
  if (scalar_school(100, 200, 5000) != 6553650) return 1;
  if (scalar_school(10000, 2000, 30) != 393246) return 1;
  if (scalar_school(9999, 1, 1) != 0) return 1;
  if (scalar_rem(9999, 1, 1) != 75535) return 1;
  if (scalar_ok(100, 200, 10001) != 0) return 1;
  if (encode_ok(-1, 0) != 0) return 1;
  if (encode_ok(65536, 0) != 0) return 1;
  if (scalar_recon_ok(10000, 2000, 30) != 1) return 1;
  if (scalar_i128(10000, 2000, 30) != 393246) return 1;
  if (scalar_i128(65535, 65535, 1) != 393222) return 1;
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
  else if (strcmp(kind, "offset") == 0) out = OFFSET;
  else if (strcmp(kind, "mask") == 0) out = MASK;
  else if (strcmp(kind, "bps") == 0) out = BPS;
  else if (strcmp(kind, "packed_max") == 0) out = PACKED_MAX;
  else if (strcmp(kind, "mul_ok") == 0) out = mul_ok(a[0], a[1]);
  else if (strcmp(kind, "half_ok") == 0) out = half_ok(a[0]);
  else if (strcmp(kind, "encode_ok") == 0) out = encode_ok(a[0], a[1]);
  else if (strcmp(kind, "encode") == 0) out = encode_school(a[0], a[1]);
  else if (strcmp(kind, "packed_ok") == 0) out = packed_ok(a[0]);
  else if (strcmp(kind, "decode_y") == 0) out = decode_y(a[0]);
  else if (strcmp(kind, "decode_x") == 0) out = decode_x(a[0]);
  else if (strcmp(kind, "recon_ok") == 0) out = recon_ok(a[0], a[1]);
  else if (strcmp(kind, "add_ok") == 0) out = add_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "add") == 0) out = add_school(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "sub_ok") == 0) out = sub_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "sub") == 0) out = sub_school(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "lt") == 0) out = lt_school(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "gt") == 0) out = gt_school(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "scalar_ok") == 0) out = scalar_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "scalar") == 0)
    out = use_i128 ? scalar_i128(a[0], a[1], a[2]) : scalar_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "scalar_rem") == 0) out = scalar_rem(a[0], a[1], a[2]);
  else if (strcmp(kind, "scalar_recon_ok") == 0) out = scalar_recon_ok(a[0], a[1], a[2]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
