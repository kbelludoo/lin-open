/* Independent C11 oracle for LFJ TreeMath leftover.
 * Schoolbook int64 3-level 4-child packed tree plus optional __int128
 * path for pow2. Not eligible for lin_from_c (host stdio / __int128).
 * Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t ID_MAX = 62;
static const int64_t NONE_R = 63;
static const int64_t NONE_L = 0;
static const int64_t NONE_BIT = 4;
static const int64_t UINT24_MAX = 16777215;
static const int64_t POW62 = 4611686018427387904LL;

static int64_t pow2_school(int64_t n) {
  int64_t p = 1;
  int64_t i = 0;
  if (n < 0 || n > 62) return 0;
  while (i < n) {
    if (p > 4611686018427387903LL) return 0;
    p = p * 2;
    i = i + 1;
  }
  return p;
}

#ifdef __SIZEOF_INT128__
static int64_t pow2_i128(int64_t n) {
  __int128 p = 1;
  int64_t i = 0;
  if (n < 0 || n > 62) return 0;
  while (i < n) {
    p = p * 2;
    if (p > (__int128)I64MAX) return 0;
    i = i + 1;
  }
  return (int64_t)p;
}
#else
static int64_t pow2_i128(int64_t n) {
  return pow2_school(n);
}
#endif

static int64_t id_ok(int64_t id) {
  return id >= 0 && id <= ID_MAX;
}

static int64_t tree_ok(int64_t t) {
  return t >= 0 && t <= I64MAX;
}

static int64_t bit_school(int64_t t, int64_t id) {
  int64_t p;
  if (!tree_ok(t) || !id_ok(id)) return 0;
  p = pow2_school(id);
  if (p == 0) return 0;
  return (t / p) % 2;
}

static int64_t nibble_school(int64_t t, int64_t key2) {
  int64_t p;
  if (!tree_ok(t) || key2 < 0 || key2 > 15) return 0;
  p = pow2_school(key2 * 4);
  if (p == 0) return 0;
  return (t / p) % 16;
}

static int64_t l1_school(int64_t t) {
  int64_t v = 0;
  int64_t k = 0;
  if (!tree_ok(t)) return 0;
  while (k < 16) {
    if (nibble_school(t, k) != 0) v = v + pow2_school(k);
    k = k + 1;
  }
  return v;
}

static int64_t l1_nibble_school(int64_t t, int64_t key1) {
  int64_t p;
  int64_t L;
  if (!tree_ok(t) || key1 < 0 || key1 > 3) return 0;
  L = l1_school(t);
  p = pow2_school(key1 * 4);
  if (p == 0) return 0;
  return (L / p) % 16;
}

static int64_t l0_school(int64_t t) {
  int64_t v = 0;
  int64_t k = 0;
  if (!tree_ok(t)) return 0;
  while (k < 4) {
    if (l1_nibble_school(t, k) != 0) v = v + pow2_school(k);
    k = k + 1;
  }
  return v;
}

static int64_t msb4(int64_t x) {
  if (x >= 8) return 3;
  if (x >= 4) return 2;
  if (x >= 2) return 1;
  if (x >= 1) return 0;
  return 0;
}

static int64_t lsb4(int64_t x) {
  if (x < 1) return 0;
  if (x % 2 == 1) return 0;
  if ((x / 2) % 2 == 1) return 1;
  if ((x / 4) % 2 == 1) return 2;
  if ((x / 8) % 2 == 1) return 3;
  return 0;
}

static int64_t closest_right(int64_t leaves, int64_t bit) {
  int64_t p;
  int64_t masked;
  if (leaves < 0 || leaves > 15 || bit <= 0 || bit > 4) return NONE_BIT;
  p = pow2_school(bit);
  if (p == 0) return NONE_BIT;
  masked = leaves % p;
  if (masked == 0) return NONE_BIT;
  return msb4(masked);
}

static int64_t closest_left(int64_t leaves, int64_t bit) {
  int64_t p;
  int64_t shifted;
  if (leaves < 0 || leaves > 15 || bit < 0 || bit >= 3) return NONE_BIT;
  p = pow2_school(bit + 1);
  if (p == 0) return NONE_BIT;
  shifted = leaves / p;
  if (shifted == 0) return NONE_BIT;
  return lsb4(shifted) + bit + 1;
}

static int64_t add_ok(int64_t t, int64_t id) {
  return tree_ok(t) && id_ok(id);
}

static int64_t add_fresh(int64_t t, int64_t id) {
  if (!add_ok(t, id)) return 0;
  if (bit_school(t, id) == 1) return 0;
  return 1;
}

static int64_t add_school(int64_t t, int64_t id) {
  int64_t p;
  if (!add_ok(t, id)) return 0;
  if (bit_school(t, id) == 1) return t;
  p = pow2_school(id);
  if (p == 0) return 0;
  if (t > I64MAX - p) return 0;
  return t + p;
}

#ifdef __SIZEOF_INT128__
static int64_t add_i128(int64_t t, int64_t id) {
  __int128 p;
  if (!add_ok(t, id)) return 0;
  if (bit_school(t, id) == 1) return t;
  p = (__int128)pow2_i128(id);
  if (p == 0) return 0;
  if ((__int128)t + p > (__int128)I64MAX) return 0;
  return (int64_t)((__int128)t + p);
}
#else
static int64_t add_i128(int64_t t, int64_t id) {
  return add_school(t, id);
}
#endif

static int64_t remove_fresh(int64_t t, int64_t id) {
  if (!add_ok(t, id)) return 0;
  return bit_school(t, id) == 1;
}

static int64_t remove_school(int64_t t, int64_t id) {
  int64_t p;
  if (!add_ok(t, id)) return 0;
  if (bit_school(t, id) == 0) return t;
  p = pow2_school(id);
  if (p == 0) return 0;
  return t - p;
}

static int64_t find_right(int64_t t, int64_t id) {
  int64_t bit;
  int64_t key2;
  int64_t key1;
  int64_t leaves;
  int64_t c;
  int64_t key2p;
  if (!tree_ok(t) || !id_ok(id)) return NONE_R;
  bit = id % 4;
  key2 = id / 4;
  key1 = key2 / 4;
  if (bit != 0) {
    leaves = nibble_school(t, key2);
    c = closest_right(leaves, bit);
    if (c != 4) return key2 * 4 + c;
  }
  bit = key2 % 4;
  if (bit != 0) {
    leaves = l1_nibble_school(t, key1);
    c = closest_right(leaves, bit);
    if (c != 4) {
      key2p = key1 * 4 + c;
      return key2p * 4 + msb4(nibble_school(t, key2p));
    }
  }
  bit = key1 % 4;
  if (bit != 0) {
    leaves = l0_school(t);
    c = closest_right(leaves, bit);
    if (c != 4) {
      key2p = c * 4 + msb4(l1_nibble_school(t, c));
      return key2p * 4 + msb4(nibble_school(t, key2p));
    }
  }
  return NONE_R;
}

static int64_t find_left(int64_t t, int64_t id) {
  int64_t bit;
  int64_t key2;
  int64_t key1;
  int64_t leaves;
  int64_t c;
  int64_t key2p;
  if (!tree_ok(t) || !id_ok(id)) return NONE_L;
  bit = id % 4;
  key2 = id / 4;
  key1 = key2 / 4;
  if (bit != 3) {
    leaves = nibble_school(t, key2);
    c = closest_left(leaves, bit);
    if (c != 4) return key2 * 4 + c;
  }
  bit = key2 % 4;
  if (bit != 3) {
    leaves = l1_nibble_school(t, key1);
    c = closest_left(leaves, bit);
    if (c != 4) {
      key2p = key1 * 4 + c;
      return key2p * 4 + lsb4(nibble_school(t, key2p));
    }
  }
  bit = key1 % 4;
  if (bit != 3) {
    leaves = l0_school(t);
    c = closest_left(leaves, bit);
    if (c != 4) {
      key2p = c * 4 + lsb4(l1_nibble_school(t, c));
      return key2p * 4 + lsb4(nibble_school(t, key2p));
    }
  }
  return NONE_L;
}

static int64_t recon_ok(int64_t t, int64_t id) {
  int64_t z;
  if (!add_ok(t, id)) return 0;
  z = add_school(t, id);
  if (bit_school(z, id) != 1) return 0;
  if (add_fresh(t, id) == 1) {
    if (remove_school(z, id) != t) return 0;
  }
  return 1;
}

static int64_t parent_ok(int64_t t, int64_t id) {
  int64_t z;
  int64_t k2;
  int64_t after;
  int64_t p;
  if (!add_ok(t, id)) return 0;
  k2 = id / 4;
  z = add_school(t, id);
  if (bit_school(z, id) != 1) return 0;
  p = pow2_school(k2);
  if ((l1_school(z) / p) % 2 != 1) return 0;
  after = remove_school(z, id);
  if (bit_school(after, id) != 0) return 0;
  if (nibble_school(after, k2) == 0) {
    if ((l1_school(after) / p) % 2 != 0) return 0;
  }
  return 1;
}

static int selftest(void) {
  if (add_school(0, 5) != 32) return 1;
  if (bit_school(32, 5) != 1) return 1;
  if (bit_school(32, 4) != 0) return 1;
  if (find_right(32, 6) != 5) return 1;
  if (find_right(32, 5) != 63) return 1;
  if (find_left(32, 4) != 5) return 1;
  if (find_left(32, 5) != 0) return 1;
  if (add_school(32, 10) != 1056) return 1;
  if (find_right(1056, 10) != 5) return 1;
  if (find_left(1056, 6) != 10) return 1;
  if (add_school(0, 0) != 1) return 1;
  if (find_right(1, 0) != 63) return 1;
  if (find_left(1, 0) != 0) return 1;
  if (find_right(1, 1) != 0) return 1;
  if (remove_school(32, 5) != 0) return 1;
  if (add_fresh(32, 5) != 0) return 1;
  if (l1_school(32) != 2) return 1;
  if (l0_school(32) != 1) return 1;
  if (l1_school(1056) != 6) return 1;
  if (add_school(add_school(0, 4), 6) != 80) return 1;
  if (find_right(80, 6) != 4) return 1;
  if (find_left(80, 4) != 6) return 1;
  if (add_school(add_school(0, 5), 20) != 1048608) return 1;
  if (find_right(1048608, 20) != 5) return 1;
  if (find_left(1048608, 6) != 20) return 1;
  if (add_school(0, 62) != POW62) return 1;
  if (add_i128(0, 62) != POW62) return 1;
  if (id_ok(63) != 0) return 1;
  if (id_ok(UINT24_MAX) != 0) return 1;
  if (recon_ok(0, 5) != 1) return 1;
  if (parent_ok(0, 5) != 1) return 1;
  if (pow2_i128(10) != 1024) return 1;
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
  else if (strcmp(kind, "fanout") == 0) out = 4;
  else if (strcmp(kind, "id_max") == 0) out = ID_MAX;
  else if (strcmp(kind, "none_right") == 0) out = NONE_R;
  else if (strcmp(kind, "none_left") == 0) out = NONE_L;
  else if (strcmp(kind, "none_bit") == 0) out = NONE_BIT;
  else if (strcmp(kind, "uint24_max") == 0) out = UINT24_MAX;
  else if (strcmp(kind, "pow2") == 0)
    out = use_i128 ? pow2_i128(a[0]) : pow2_school(a[0]);
  else if (strcmp(kind, "id_ok") == 0) out = id_ok(a[0]);
  else if (strcmp(kind, "tree_ok") == 0) out = tree_ok(a[0]);
  else if (strcmp(kind, "bit") == 0) out = bit_school(a[0], a[1]);
  else if (strcmp(kind, "contains") == 0) out = bit_school(a[0], a[1]);
  else if (strcmp(kind, "nibble") == 0) out = nibble_school(a[0], a[1]);
  else if (strcmp(kind, "l1") == 0) out = l1_school(a[0]);
  else if (strcmp(kind, "l1_nibble") == 0) out = l1_nibble_school(a[0], a[1]);
  else if (strcmp(kind, "l0") == 0) out = l0_school(a[0]);
  else if (strcmp(kind, "msb4") == 0) out = msb4(a[0]);
  else if (strcmp(kind, "lsb4") == 0) out = lsb4(a[0]);
  else if (strcmp(kind, "closest_right") == 0) out = closest_right(a[0], a[1]);
  else if (strcmp(kind, "closest_left") == 0) out = closest_left(a[0], a[1]);
  else if (strcmp(kind, "add_ok") == 0) out = add_ok(a[0], a[1]);
  else if (strcmp(kind, "add_fresh") == 0) out = add_fresh(a[0], a[1]);
  else if (strcmp(kind, "add") == 0)
    out = use_i128 ? add_i128(a[0], a[1]) : add_school(a[0], a[1]);
  else if (strcmp(kind, "remove_ok") == 0) out = add_ok(a[0], a[1]);
  else if (strcmp(kind, "remove_fresh") == 0) out = remove_fresh(a[0], a[1]);
  else if (strcmp(kind, "remove") == 0) out = remove_school(a[0], a[1]);
  else if (strcmp(kind, "find_right") == 0) out = find_right(a[0], a[1]);
  else if (strcmp(kind, "find_left") == 0) out = find_left(a[0], a[1]);
  else if (strcmp(kind, "recon_ok") == 0) out = recon_ok(a[0], a[1]);
  else if (strcmp(kind, "parent_ok") == 0) out = parent_ok(a[0], a[1]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
