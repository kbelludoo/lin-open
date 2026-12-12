/* Independent C11 oracle for LFJ Encoded leftover.
 * Schoolbook int64 byte-aligned generic set/decode plus optional __int128
 * path for the placed field product. Not eligible for lin_from_c (host
 * stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t MASK1 = 1;
static const int64_t MASK8 = 255;
static const int64_t MASK12 = 4095;
static const int64_t MASK14 = 16383;
static const int64_t MASK16 = 65535;
static const int64_t MASK40 = 1099511627775LL;

static int64_t pow2_school(int64_t n) {
  if (n == 0) return 1;
  if (n == 8) return 256;
  if (n == 16) return 65536;
  if (n == 24) return 16777216;
  if (n == 32) return 4294967296LL;
  if (n == 40) return 1099511627776LL;
  if (n == 48) return 281474976710656LL;
  return 0;
}

static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b == 0) return 1;
  if (a > I64MAX / b) return 0;
  return 1;
}

static int64_t mask_ok(int64_t mask) {
  return mask == MASK1 || mask == MASK8 || mask == MASK12 || mask == MASK14 || mask == MASK16;
}

static int64_t offset_ok(int64_t offset) {
  return pow2_school(offset) != 0;
}

static int64_t decode_ok(int64_t encoded, int64_t mask, int64_t offset) {
  int64_t pow;
  if (encoded < 0) return 0;
  if (!mask_ok(mask) || !offset_ok(offset)) return 0;
  pow = pow2_school(offset);
  if (!mul_ok(mask, pow)) return 0;
  return 1;
}

static int64_t decode_school(int64_t encoded, int64_t mask, int64_t offset) {
  int64_t pow;
  int64_t q;
  int64_t width;
  if (!decode_ok(encoded, mask, offset)) return 0;
  pow = pow2_school(offset);
  q = encoded / pow;
  width = mask + 1;
  return q % width;
}

#ifdef __SIZEOF_INT128__
static int64_t decode_i128(int64_t encoded, int64_t mask, int64_t offset) {
  __int128 pow;
  __int128 q;
  __int128 width;
  if (!decode_ok(encoded, mask, offset)) return 0;
  pow = (__int128)pow2_school(offset);
  q = (__int128)encoded / pow;
  width = (__int128)mask + 1;
  return (int64_t)(q % width);
}
#else
static int64_t decode_i128(int64_t encoded, int64_t mask, int64_t offset) {
  return decode_school(encoded, mask, offset);
}
#endif

static int64_t set_ok(int64_t encoded, int64_t value, int64_t mask, int64_t offset) {
  int64_t pow;
  int64_t old;
  int64_t add;
  if (encoded < 0 || value < 0 || value > mask) return 0;
  if (!decode_ok(encoded, mask, offset)) return 0;
  pow = pow2_school(offset);
  old = decode_school(encoded, mask, offset);
  if (!mul_ok(value, pow) || !mul_ok(old, pow)) return 0;
  if (value >= old) {
    add = (value - old) * pow;
    if (encoded > I64MAX - add) return 0;
    return 1;
  }
  return 1;
}

static int64_t set_school(int64_t encoded, int64_t value, int64_t mask, int64_t offset) {
  int64_t pow;
  int64_t old;
  if (!set_ok(encoded, value, mask, offset)) return 0;
  pow = pow2_school(offset);
  old = decode_school(encoded, mask, offset);
  return encoded - (old * pow) + (value * pow);
}

#ifdef __SIZEOF_INT128__
static int64_t set_i128(int64_t encoded, int64_t value, int64_t mask, int64_t offset) {
  __int128 pow;
  __int128 old;
  if (!set_ok(encoded, value, mask, offset)) return 0;
  pow = (__int128)pow2_school(offset);
  old = (__int128)decode_i128(encoded, mask, offset);
  return (int64_t)((__int128)encoded - (old * pow) + ((__int128)value * pow));
}
#else
static int64_t set_i128(int64_t encoded, int64_t value, int64_t mask, int64_t offset) {
  return set_school(encoded, value, mask, offset);
}
#endif

static int64_t set_bool_ok(int64_t encoded, int64_t boolean, int64_t offset) {
  if (boolean != 0 && boolean != 1) return 0;
  return set_ok(encoded, boolean, MASK1, offset);
}

static int64_t set_bool_school(int64_t encoded, int64_t boolean, int64_t offset) {
  if (!set_bool_ok(encoded, boolean, offset)) return 0;
  return set_school(encoded, boolean, MASK1, offset);
}

static int64_t decode_bool_school(int64_t encoded, int64_t offset) {
  return decode_school(encoded, MASK1, offset);
}

static int64_t recon_ok(int64_t encoded, int64_t value, int64_t mask, int64_t offset) {
  int64_t z;
  if (!set_ok(encoded, value, mask, offset)) return 0;
  z = set_school(encoded, value, mask, offset);
  if (decode_school(z, mask, offset) != value) return 0;
  return 1;
}

static int64_t other_ok(int64_t encoded, int64_t value, int64_t mask, int64_t offset, int64_t mask2, int64_t offset2) {
  int64_t z;
  if (offset == offset2) return 0;
  if (!set_ok(encoded, value, mask, offset)) return 0;
  if (!decode_ok(encoded, mask2, offset2)) return 0;
  z = set_school(encoded, value, mask, offset);
  if (decode_school(z, mask2, offset2) != decode_school(encoded, mask2, offset2)) return 0;
  return 1;
}

static int selftest(void) {
  if (set_school(0, 1, 255, 0) != 1) return 1;
  if (decode_school(1, 255, 0) != 1) return 1;
  if (set_school(0, 2, 255, 8) != 512) return 1;
  if (decode_school(512, 255, 8) != 2) return 1;
  if (set_school(1, 2, 255, 8) != 513) return 1;
  if (decode_school(513, 255, 0) != 1) return 1;
  if (decode_school(513, 255, 8) != 2) return 1;
  if (set_school(513, 0, 255, 0) != 512) return 1;
  if (set_school(0, 100, 65535, 0) != 100) return 1;
  if (set_school(100, 200, 65535, 16) != 13107300) return 1;
  if (decode_school(13107300, 65535, 0) != 100) return 1;
  if (decode_school(13107300, 65535, 16) != 200) return 1;
  if (set_bool_school(0, 1, 0) != 1) return 1;
  if (decode_bool_school(1, 0) != 1) return 1;
  if (set_bool_school(0, 1, 8) != 256) return 1;
  if (decode_bool_school(256, 8) != 1) return 1;
  if (decode_bool_school(256, 0) != 0) return 1;
  if (set_school(0, 1000, 4095, 0) != 1000) return 1;
  if (set_school(0, 10000, 16383, 0) != 10000) return 1;
  if (set_ok(0, 7, 1, 0) != 0) return 1;
  if (recon_ok(1, 2, 255, 8) != 1) return 1;
  if (other_ok(1, 2, 255, 8, 255, 0) != 1) return 1;
  if (mask_ok(MASK40) != 0) return 1;
  if (offset_ok(1) != 0) return 1;
  if (set_ok(0, 256, 255, 0) != 0) return 1;
  if (set_ok(0, 1, 65535, 48) != 0) return 1;
  if (set_school(0, 1, 255, 48) != 281474976710656LL) return 1;
  if (decode_i128(513, 255, 8) != 2) return 1;
  if (set_i128(1, 2, 255, 8) != 513) return 1;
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
  else if (strcmp(kind, "mask1") == 0) out = MASK1;
  else if (strcmp(kind, "mask8") == 0) out = MASK8;
  else if (strcmp(kind, "mask12") == 0) out = MASK12;
  else if (strcmp(kind, "mask14") == 0) out = MASK14;
  else if (strcmp(kind, "mask16") == 0) out = MASK16;
  else if (strcmp(kind, "mask40") == 0) out = MASK40;
  else if (strcmp(kind, "pow2") == 0) out = pow2_school(a[0]);
  else if (strcmp(kind, "mul_ok") == 0) out = mul_ok(a[0], a[1]);
  else if (strcmp(kind, "mask_ok") == 0) out = mask_ok(a[0]);
  else if (strcmp(kind, "offset_ok") == 0) out = offset_ok(a[0]);
  else if (strcmp(kind, "decode_ok") == 0) out = decode_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "decode") == 0)
    out = use_i128 ? decode_i128(a[0], a[1], a[2]) : decode_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "set_ok") == 0) out = set_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "set") == 0)
    out = use_i128 ? set_i128(a[0], a[1], a[2], a[3]) : set_school(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "set_bool_ok") == 0) out = set_bool_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "set_bool") == 0) out = set_bool_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "decode_bool") == 0) out = decode_bool_school(a[0], a[1]);
  else if (strcmp(kind, "recon_ok") == 0) out = recon_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "other_ok") == 0) out = other_ok(a[0], a[1], a[2], a[3], a[4], a[5]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
