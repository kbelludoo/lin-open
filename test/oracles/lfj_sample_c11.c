/* Independent C11 oracle for LFJ SampleMath leftover.
 * Schoolbook int64 pack of four small oracle-sample fields plus floor
 * weighted average and checked cum+value*dt. Optional __int128 path for
 * the weighted product. Not eligible for lin_from_c (host stdio / __int128).
 * Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t POW_ID = 256;
static const int64_t POW_VOL = 16777216;
static const int64_t POW_LIFE = 1099511627776LL;
static const int64_t MASK_LEN = 255;
static const int64_t MASK_ID = 65535;
static const int64_t PACKED_MAX = 281474976710655LL;

static int64_t mul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b == 0) return 1;
  if (a > I64MAX / b) return 0;
  return 1;
}

static int64_t len_ok(int64_t x) {
  if (x < 0 || x > MASK_LEN) return 0;
  return 1;
}

static int64_t id_ok(int64_t x) {
  if (x < 0 || x > MASK_ID) return 0;
  return 1;
}

static int64_t encode_ok(int64_t length, int64_t cid, int64_t vol, int64_t life) {
  return len_ok(length) && id_ok(cid) && id_ok(vol) && len_ok(life);
}

static int64_t encode_school(int64_t length, int64_t cid, int64_t vol, int64_t life) {
  if (!encode_ok(length, cid, vol, life)) return 0;
  return length + (cid * POW_ID) + (vol * POW_VOL) + (life * POW_LIFE);
}

static int64_t packed_ok(int64_t z) {
  if (z < 0 || z > PACKED_MAX) return 0;
  return 1;
}

static int64_t life_of(int64_t z) {
  if (!packed_ok(z)) return 0;
  return z / POW_LIFE;
}

static int64_t vol_of(int64_t z) {
  int64_t rest;
  if (!packed_ok(z)) return 0;
  rest = z - (life_of(z) * POW_LIFE);
  return rest / POW_VOL;
}

static int64_t cid_of(int64_t z) {
  int64_t rest;
  if (!packed_ok(z)) return 0;
  rest = z - (life_of(z) * POW_LIFE);
  rest = rest - (vol_of(z) * POW_VOL);
  return rest / POW_ID;
}

static int64_t length_of(int64_t z) {
  int64_t rest;
  if (!packed_ok(z)) return 0;
  rest = z - (life_of(z) * POW_LIFE);
  rest = rest - (vol_of(z) * POW_VOL);
  rest = rest - (cid_of(z) * POW_ID);
  return rest;
}

static int64_t recon_ok(int64_t length, int64_t cid, int64_t vol, int64_t life) {
  int64_t z;
  if (!encode_ok(length, cid, vol, life)) return 0;
  z = encode_school(length, cid, vol, life);
  if (length_of(z) != length) return 0;
  if (cid_of(z) != cid) return 0;
  if (vol_of(z) != vol) return 0;
  if (life_of(z) != life) return 0;
  return 1;
}

static int64_t wavg_ok(int64_t c1, int64_t c2, int64_t w1, int64_t w2) {
  if (!id_ok(c1) || !id_ok(c2) || !id_ok(w1) || !id_ok(w2)) return 0;
  if (!mul_ok(c1, w1) || !mul_ok(c2, w2)) return 0;
  if (w1 > I64MAX - w2) return 0;
  return 1;
}

static int64_t wavg_school(int64_t c1, int64_t c2, int64_t w1, int64_t w2) {
  int64_t p1;
  int64_t p2;
  int64_t tw;
  if (!wavg_ok(c1, c2, w1, w2)) return 0;
  if (w2 == 0) return c1;
  if (w1 == 0) return c2;
  p1 = c1 * w1;
  p2 = c2 * w2;
  tw = w1 + w2;
  if (p1 > I64MAX - p2) return 0;
  return (p1 + p2) / tw;
}

#ifdef __SIZEOF_INT128__
static int64_t wavg_i128(int64_t c1, int64_t c2, int64_t w1, int64_t w2) {
  __int128 p1;
  __int128 p2;
  __int128 tw;
  if (!wavg_ok(c1, c2, w1, w2)) return 0;
  if (w2 == 0) return c1;
  if (w1 == 0) return c2;
  p1 = (__int128)c1 * (__int128)w1;
  p2 = (__int128)c2 * (__int128)w2;
  tw = (__int128)w1 + (__int128)w2;
  return (int64_t)((p1 + p2) / tw);
}
#else
static int64_t wavg_i128(int64_t c1, int64_t c2, int64_t w1, int64_t w2) {
  return wavg_school(c1, c2, w1, w2);
}
#endif

static int64_t wavg_rem(int64_t c1, int64_t c2, int64_t w1, int64_t w2) {
  int64_t p1;
  int64_t p2;
  int64_t tw;
  int64_t avg;
  if (!wavg_ok(c1, c2, w1, w2)) return 0;
  if (w2 == 0 || w1 == 0) return 0;
  p1 = c1 * w1;
  p2 = c2 * w2;
  tw = w1 + w2;
  if (p1 > I64MAX - p2) return 0;
  avg = (p1 + p2) / tw;
  return (p1 + p2) - (avg * tw);
}

static int64_t wavg_recon_ok(int64_t c1, int64_t c2, int64_t w1, int64_t w2) {
  int64_t avg;
  int64_t rem;
  int64_t tw;
  if (!wavg_ok(c1, c2, w1, w2)) return 0;
  if (w1 == 0 || w2 == 0) return 1;
  avg = wavg_school(c1, c2, w1, w2);
  rem = wavg_rem(c1, c2, w1, w2);
  tw = w1 + w2;
  if ((avg * tw) + rem != (c1 * w1) + (c2 * w2)) return 0;
  if (rem < 0 || rem >= tw) return 0;
  return 1;
}

static int64_t update_ok(int64_t cum, int64_t value, int64_t dt) {
  int64_t delta;
  if (!id_ok(cum) || !id_ok(value) || !id_ok(dt)) return 0;
  if (!mul_ok(value, dt)) return 0;
  delta = value * dt;
  if (cum > MASK_ID - delta) return 0;
  return 1;
}

static int64_t update_school(int64_t cum, int64_t value, int64_t dt) {
  if (!update_ok(cum, value, dt)) return 0;
  return cum + (value * dt);
}

static int64_t last_ok(int64_t life, int64_t created) {
  if (!len_ok(life) || !len_ok(created)) return 0;
  if (life > I64MAX - created) return 0;
  return 1;
}

static int64_t last_school(int64_t life, int64_t created) {
  if (!last_ok(life, created)) return 0;
  return life + created;
}

static int selftest(void) {
  if (encode_school(1, 100, 200, 8) != 8799448491009LL) return 1;
  if (length_of(8799448491009LL) != 1) return 1;
  if (cid_of(8799448491009LL) != 100) return 1;
  if (vol_of(8799448491009LL) != 200) return 1;
  if (life_of(8799448491009LL) != 8) return 1;
  if (encode_school(255, 65535, 65535, 255) != 281474976710655LL) return 1;
  if (recon_ok(1, 100, 200, 8) != 1) return 1;
  if (wavg_school(100, 200, 1, 1) != 150) return 1;
  if (wavg_school(100, 200, 3, 1) != 125) return 1;
  if (wavg_school(100, 200, 1, 0) != 100) return 1;
  if (wavg_school(100, 200, 0, 1) != 200) return 1;
  if (wavg_school(1, 0, 1, 1) != 0) return 1;
  if (wavg_rem(1, 0, 1, 1) != 1) return 1;
  if (wavg_school(200, 400, 1, 1) != 300) return 1;
  if (wavg_recon_ok(100, 200, 1, 1) != 1) return 1;
  if (update_school(1000, 50, 2) != 1100) return 1;
  if (update_ok(65535, 1, 1) != 0) return 1;
  if (last_school(8, 100) != 108) return 1;
  if (encode_ok(-1, 0, 0, 0) != 0) return 1;
  if (encode_ok(256, 0, 0, 0) != 0) return 1;
  if (wavg_i128(100, 200, 1, 1) != 150) return 1;
  if (wavg_i128(65535, 65535, 65535, 65535) != 65535) return 1;
  if (encode_school(0, 150, 300, 0) != 5033203200LL) return 1;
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
  else if (strcmp(kind, "pow_id") == 0) out = POW_ID;
  else if (strcmp(kind, "pow_vol") == 0) out = POW_VOL;
  else if (strcmp(kind, "pow_life") == 0) out = POW_LIFE;
  else if (strcmp(kind, "mask_len") == 0) out = MASK_LEN;
  else if (strcmp(kind, "mask_id") == 0) out = MASK_ID;
  else if (strcmp(kind, "packed_max") == 0) out = PACKED_MAX;
  else if (strcmp(kind, "mul_ok") == 0) out = mul_ok(a[0], a[1]);
  else if (strcmp(kind, "len_ok") == 0) out = len_ok(a[0]);
  else if (strcmp(kind, "id_ok") == 0) out = id_ok(a[0]);
  else if (strcmp(kind, "encode_ok") == 0) out = encode_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "encode") == 0) out = encode_school(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "packed_ok") == 0) out = packed_ok(a[0]);
  else if (strcmp(kind, "life") == 0) out = life_of(a[0]);
  else if (strcmp(kind, "vol") == 0) out = vol_of(a[0]);
  else if (strcmp(kind, "cid") == 0) out = cid_of(a[0]);
  else if (strcmp(kind, "length") == 0) out = length_of(a[0]);
  else if (strcmp(kind, "recon_ok") == 0) out = recon_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "wavg_ok") == 0) out = wavg_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "wavg") == 0)
    out = use_i128 ? wavg_i128(a[0], a[1], a[2], a[3]) : wavg_school(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "wavg_rem") == 0) out = wavg_rem(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "wavg_recon_ok") == 0) out = wavg_recon_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "update_ok") == 0) out = update_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "update") == 0) out = update_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "last_ok") == 0) out = last_ok(a[0], a[1]);
  else if (strcmp(kind, "last") == 0) out = last_school(a[0], a[1]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
