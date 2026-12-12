/* Independent C11 oracle for Uniswap v4 Pool.crossTick leftover.
 * Schoolbook int64 checked flip + signed addDelta.
 * Optional __int128 path for the same flip/add formulas.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (int64_t)((uint64_t)1 << 63);

static int64_t growth_ok(int64_t x) {
  return x < 0 ? 0 : 1;
}

static int64_t sub_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0 || a < b) return 0;
  return 1;
}

static int64_t flip_ok(int64_t glo, int64_t fo) {
  return sub_ok(glo, fo);
}

static int64_t flip_school(int64_t glo, int64_t fo) {
  if (!flip_ok(glo, fo)) return 0;
  return glo - fo;
}

#ifdef __SIZEOF_INT128__
static int64_t flip_i128(int64_t glo, int64_t fo) {
  if (!flip_ok(glo, fo)) return 0;
  return (int64_t)((__int128)glo - fo);
}
#else
static int64_t flip_i128(int64_t glo, int64_t fo) {
  return flip_school(glo, fo);
}
#endif

static int64_t recon(int64_t glo, int64_t fo) {
  int64_t z;
  if (!flip_ok(glo, fo)) return 0;
  z = flip_school(glo, fo);
  if (!flip_ok(glo, z)) return 0;
  return flip_school(glo, z);
}

static int64_t dir_ok(int64_t zfo) {
  return (zfo == 0 || zfo == 1) ? 1 : 0;
}

static int64_t neg_ok(int64_t net, int64_t zfo) {
  if (!dir_ok(zfo)) return 0;
  if (zfo == 1 && net == I64MIN) return 0;
  return 1;
}

static int64_t signed_net(int64_t net, int64_t zfo) {
  if (!neg_ok(net, zfo)) return 0;
  if (zfo == 0) return net;
  return -net;
}

static int64_t add_ok(int64_t x, int64_t y) {
  if (x < 0) return 0;
  if (y == I64MIN) return 0;
  if (y > 0) {
    if (x > I64MAX - y) return 0;
    return 1;
  }
  if (x + y < 0) return 0;
  return 1;
}

static int64_t add_school(int64_t x, int64_t y) {
  if (!add_ok(x, y)) return 0;
  return x + y;
}

#ifdef __SIZEOF_INT128__
static int64_t add_i128(int64_t x, int64_t y) {
  __int128 z;
  if (!add_ok(x, y)) return 0;
  z = (__int128)x + y;
  if (z < 0 || z > (__int128)I64MAX) return 0;
  return (int64_t)z;
}
#else
static int64_t add_i128(int64_t x, int64_t y) {
  return add_school(x, y);
}
#endif

static int64_t cross_ok(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                       int64_t liq, int64_t net, int64_t zfo) {
  int64_t y;
  if (!flip_ok(glo0, fo0) || !flip_ok(glo1, fo1)) return 0;
  if (!neg_ok(net, zfo)) return 0;
  y = signed_net(net, zfo);
  return add_ok(liq, y);
}

static int64_t cross_fo0(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                        int64_t liq, int64_t net, int64_t zfo) {
  if (!cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo)) return 0;
  return flip_school(glo0, fo0);
}

static int64_t cross_fo1(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                        int64_t liq, int64_t net, int64_t zfo) {
  if (!cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo)) return 0;
  return flip_school(glo1, fo1);
}

static int64_t cross_net(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                        int64_t liq, int64_t net, int64_t zfo) {
  if (!cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo)) return 0;
  return signed_net(net, zfo);
}

static int64_t cross_liq_school(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                               int64_t liq, int64_t net, int64_t zfo) {
  int64_t y;
  if (!cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo)) return 0;
  y = signed_net(net, zfo);
  return add_school(liq, y);
}

#ifdef __SIZEOF_INT128__
static int64_t cross_liq_i128(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                             int64_t liq, int64_t net, int64_t zfo) {
  int64_t y;
  if (!cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo)) return 0;
  y = signed_net(net, zfo);
  return add_i128(liq, y);
}
static int64_t cross_fo0_i128(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                             int64_t liq, int64_t net, int64_t zfo) {
  if (!cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo)) return 0;
  return flip_i128(glo0, fo0);
}
static int64_t cross_fo1_i128(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                             int64_t liq, int64_t net, int64_t zfo) {
  if (!cross_ok(glo0, fo0, glo1, fo1, liq, net, zfo)) return 0;
  return flip_i128(glo1, fo1);
}
#else
static int64_t cross_liq_i128(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                             int64_t liq, int64_t net, int64_t zfo) {
  return cross_liq_school(glo0, fo0, glo1, fo1, liq, net, zfo);
}
static int64_t cross_fo0_i128(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                             int64_t liq, int64_t net, int64_t zfo) {
  return cross_fo0(glo0, fo0, glo1, fo1, liq, net, zfo);
}
static int64_t cross_fo1_i128(int64_t glo0, int64_t fo0, int64_t glo1, int64_t fo1,
                             int64_t liq, int64_t net, int64_t zfo) {
  return cross_fo1(glo0, fo0, glo1, fo1, liq, net, zfo);
}
#endif

static int selftest(void) {
  if (flip_school(100, 10) != 90) return 1;
  if (recon(100, 10) != 10) return 1;
  if (flip_school(80, 40) != 40) return 1;
  if (flip_ok(10, 20) != 0) return 1;
  if (signed_net(500, 0) != 500) return 1;
  if (signed_net(500, 1) != -500) return 1;
  if (add_school(1000, 500) != 1500) return 1;
  if (add_school(1500, -500) != 1000) return 1;
  if (add_school(1000, -1000) != 0) return 1;
  if (add_ok(I64MAX, 1) != 0) return 1;
  if (cross_liq_school(100, 10, 80, 40, 1000, 500, 0) != 1500) return 1;
  if (cross_fo0(100, 10, 80, 40, 1000, 500, 0) != 90) return 1;
  if (cross_fo1(100, 10, 80, 40, 1000, 500, 0) != 40) return 1;
  if (cross_liq_school(100, 10, 80, 40, 1500, 500, 1) != 1000) return 1;
  if (cross_liq_school(100, 10, 80, 40, 1000, -1000, 0) != 0) return 1;
  if (cross_ok(10, 20, 80, 40, 1000, 500, 0) != 0) return 1;
  if (cross_ok(100, 10, 10, 20, 1000, 500, 0) != 0) return 1;
  if (flip_i128(100, 10) != 90) return 1;
  if (add_i128(1000, 500) != 1500) return 1;
  if (cross_liq_i128(100, 10, 80, 40, 1000, 500, 0) != 1500) return 1;
  if (dir_ok(2) != 0) return 1;
  if (neg_ok(I64MIN, 1) != 0) return 1;
  (void)growth_ok;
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
  else if (strcmp(kind, "i64_min") == 0) out = I64MIN;
  else if (strcmp(kind, "growth_ok") == 0) out = growth_ok(a[0]);
  else if (strcmp(kind, "sub_ok") == 0) out = sub_ok(a[0], a[1]);
  else if (strcmp(kind, "flip_ok") == 0) out = flip_ok(a[0], a[1]);
  else if (strcmp(kind, "flip") == 0)
    out = use_i128 ? flip_i128(a[0], a[1]) : flip_school(a[0], a[1]);
  else if (strcmp(kind, "recon") == 0) out = recon(a[0], a[1]);
  else if (strcmp(kind, "dir_ok") == 0) out = dir_ok(a[0]);
  else if (strcmp(kind, "neg_ok") == 0) out = neg_ok(a[0], a[1]);
  else if (strcmp(kind, "signed_net") == 0) out = signed_net(a[0], a[1]);
  else if (strcmp(kind, "add_ok") == 0) out = add_ok(a[0], a[1]);
  else if (strcmp(kind, "add") == 0)
    out = use_i128 ? add_i128(a[0], a[1]) : add_school(a[0], a[1]);
  else if (strcmp(kind, "cross_ok") == 0)
    out = cross_ok(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  else if (strcmp(kind, "cross_fo0") == 0)
    out = use_i128 ? cross_fo0_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6])
                   : cross_fo0(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  else if (strcmp(kind, "cross_fo1") == 0)
    out = use_i128 ? cross_fo1_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6])
                   : cross_fo1(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  else if (strcmp(kind, "cross_net") == 0)
    out = cross_net(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  else if (strcmp(kind, "cross_liq") == 0)
    out = use_i128 ? cross_liq_i128(a[0], a[1], a[2], a[3], a[4], a[5], a[6])
                   : cross_liq_school(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
