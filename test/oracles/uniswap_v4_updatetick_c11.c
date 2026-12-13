/* Independent C11 oracle for Uniswap v4 Pool.updateTick leftover.
 * Schoolbook int64 plus optional __int128 path for the range fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <limits.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t I64MIN = (-9223372036854775807LL - 1);
static const int64_t WAD = 1000000000000000000LL;

static int64_t add_ok(int64_t x, int64_t y) {
  int64_t mag;
  if (x < 0) return 0;
  if (y < -I64MAX) return 0;
  if (y >= 0) {
    if (x > (I64MAX - y)) return 0;
    return 1;
  }
  mag = -y;
  if (mag > x) return 0;
  return 1;
}

static int64_t after_fn(int64_t x, int64_t y) {
  if (!add_ok(x, y)) return 0;
  return x + y;
}

static int64_t flipped(int64_t x, int64_t y) {
  int64_t a;
  int64_t a0;
  int64_t x0;
  if (!add_ok(x, y)) return 0;
  a = after_fn(x, y);
  a0 = a == 0;
  x0 = x == 0;
  return a0 != x0;
}

static int64_t copy_fo(int64_t before, int64_t tick, int64_t current, int64_t glo, int64_t prev) {
  if (before < 0 || glo < 0 || prev < 0) return 0;
  if (before == 0) {
    if (tick <= current) return glo;
    return 0;
  }
  return prev;
}

static int64_t net_ok(int64_t nb, int64_t delta, int64_t upper) {
  int64_t mag;
  if (upper != 0 && upper != 1) return 0;
  if (delta < -I64MAX) return 0;
  if (upper == 1) {
    if (delta >= 0) {
      if (nb < (-I64MAX + delta)) return 0;
      return 1;
    }
    mag = -delta;
    if (nb > (I64MAX - mag)) return 0;
    return 1;
  }
  if (delta >= 0) {
    if (nb > (I64MAX - delta)) return 0;
    return 1;
  }
  mag = -delta;
  if (nb < (-I64MAX + mag)) return 0;
  return 1;
}

static int64_t net_fn(int64_t nb, int64_t delta, int64_t upper) {
  if (!net_ok(nb, delta, upper)) return 0;
  if (upper == 1) return nb - delta;
  return nb + delta;
}

static int64_t recon(void) {
  if (after_fn(0, 1000) != 1000) return 0;
  if (flipped(0, 1000) != 1) return 0;
  if (after_fn(1000, -1000) != 0) return 0;
  if (flipped(1000, -1000) != 1) return 0;
  if (after_fn(1000, 500) != 1500) return 0;
  if (flipped(1000, 500) != 0) return 0;
  if ((net_fn(0, 1000, 0) + net_fn(0, 1000, 1)) != 0) return 0;
  if (copy_fo(0, 0, 0, 100, 0) != 100) return 0;
  if (copy_fo(0, 10, 0, 100, 0) != 0) return 0;
  if (add_ok(0, -1) != 0) return 0;
  return 1;
}

static int64_t swap_gate(void) {
  if (after_fn(0, 1000) != 1000) return 0;
  if (flipped(0, 1000) != 1) return 0;
  if (copy_fo(0, 0, 0, 100, 0) != 100) return 0;
  if (net_fn(0, 1000, 0) != 1000) return 0;
  if (net_fn(0, 1000, 1) != -1000) return 0;
  if (add_ok(0, -1) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t add_ok_i128(int64_t x, int64_t y) {
  __int128 mag;
  if ((__int128)x < 0) return 0;
  if ((__int128)y < -(__int128)I64MAX) return 0;
  if ((__int128)y >= 0) {
    if ((__int128)x > ((__int128)I64MAX - (__int128)y)) return 0;
    return 1;
  }
  mag = -(__int128)y;
  if (mag > (__int128)x) return 0;
  return 1;
}
static int64_t after_i128(int64_t x, int64_t y) {
  if (!add_ok_i128(x, y)) return 0;
  return (int64_t)((__int128)x + (__int128)y);
}
static int64_t flipped_i128(int64_t x, int64_t y) {
  int64_t a;
  if (!add_ok_i128(x, y)) return 0;
  a = after_i128(x, y);
  return (int64_t)((a == 0) != (x == 0));
}
static int64_t copy_fo_i128(int64_t before, int64_t tick, int64_t current, int64_t glo, int64_t prev) {
  if ((__int128)before < 0 || (__int128)glo < 0 || (__int128)prev < 0) return 0;
  if (before == 0) {
    if ((__int128)tick <= (__int128)current) return glo;
    return 0;
  }
  return prev;
}
static int64_t net_ok_i128(int64_t nb, int64_t delta, int64_t upper) {
  __int128 mag;
  if (upper != 0 && upper != 1) return 0;
  if ((__int128)delta < -(__int128)I64MAX) return 0;
  if (upper == 1) {
    if ((__int128)delta >= 0) {
      if ((__int128)nb < (-(__int128)I64MAX + (__int128)delta)) return 0;
      return 1;
    }
    mag = -(__int128)delta;
    if ((__int128)nb > ((__int128)I64MAX - mag)) return 0;
    return 1;
  }
  if ((__int128)delta >= 0) {
    if ((__int128)nb > ((__int128)I64MAX - (__int128)delta)) return 0;
    return 1;
  }
  mag = -(__int128)delta;
  if ((__int128)nb < (-(__int128)I64MAX + mag)) return 0;
  return 1;
}
static int64_t net_i128(int64_t nb, int64_t delta, int64_t upper) {
  if (!net_ok_i128(nb, delta, upper)) return 0;
  if (upper == 1) return (int64_t)((__int128)nb - (__int128)delta);
  return (int64_t)((__int128)nb + (__int128)delta);
}
static int64_t recon_i128(void) {
  if (after_i128(0, 1000) != 1000) return 0;
  if (flipped_i128(0, 1000) != 1) return 0;
  if (after_i128(1000, -1000) != 0) return 0;
  if (flipped_i128(1000, -1000) != 1) return 0;
  if (after_i128(1000, 500) != 1500) return 0;
  if (flipped_i128(1000, 500) != 0) return 0;
  if ((__int128)net_i128(0, 1000, 0) + net_i128(0, 1000, 1) != 0) return 0;
  if (copy_fo_i128(0, 0, 0, 100, 0) != 100) return 0;
  if (copy_fo_i128(0, 10, 0, 100, 0) != 0) return 0;
  if (add_ok_i128(0, -1) != 0) return 0;
  return 1;
}
static int64_t swap_gate_i128(void) {
  if (after_i128(0, 1000) != 1000) return 0;
  if (flipped_i128(0, 1000) != 1) return 0;
  if (copy_fo_i128(0, 0, 0, 100, 0) != 100) return 0;
  if (net_i128(0, 1000, 0) != 1000) return 0;
  if (net_i128(0, 1000, 1) != -1000) return 0;
  if (add_ok_i128(0, -1) != 0) return 0;
  return 1;
}
#else
static int64_t add_ok_i128(int64_t x, int64_t y) { return add_ok(x, y); }
static int64_t after_i128(int64_t x, int64_t y) { return after_fn(x, y); }
static int64_t flipped_i128(int64_t x, int64_t y) { return flipped(x, y); }
static int64_t copy_fo_i128(int64_t before, int64_t tick, int64_t current, int64_t glo, int64_t prev) {
  return copy_fo(before, tick, current, glo, prev);
}
static int64_t net_ok_i128(int64_t nb, int64_t delta, int64_t upper) { return net_ok(nb, delta, upper); }
static int64_t net_i128(int64_t nb, int64_t delta, int64_t upper) { return net_fn(nb, delta, upper); }
static int64_t recon_i128(void) { return recon(); }
static int64_t swap_gate_i128(void) { return swap_gate(); }
#endif

static int selftest(void) {
  if (after_fn(0, 1000) != 1000) return 1;
  if (after_i128(0, 1000) != 1000) return 1;
  if (flipped(0, 1000) != 1) return 1;
  if (after_fn(1000, 500) != 1500) return 1;
  if (flipped(1000, 500) != 0) return 1;
  if (after_fn(1000, -1000) != 0) return 1;
  if (flipped(1000, -1000) != 1) return 1;
  if (after_fn(1000, -500) != 500) return 1;
  if (flipped(1000, -500) != 0) return 1;
  if (after_fn(0, -1) != 0) return 1;
  if (add_ok(0, -1) != 0) return 1;
  if (after_fn(0, 0) != 0) return 1;
  if (flipped(0, 0) != 0) return 1;
  if (copy_fo(0, 0, 0, 100, 0) != 100) return 1;
  if (copy_fo(0, 10, 0, 100, 0) != 0) return 1;
  if (copy_fo(1000, 0, 0, 100, 40) != 40) return 1;
  if (net_fn(0, 1000, 0) != 1000) return 1;
  if (net_fn(0, 1000, 1) != -1000) return 1;
  if (net_fn(1000, -1000, 0) != 0) return 1;
  if (net_fn(-1000, -1000, 1) != 0) return 1;
  if (after_fn(0, WAD) != WAD) return 1;
  if (flipped(0, WAD) != 1) return 1;
  if (add_ok(-1, 1000) != 0) return 1;
  if (net_ok(0, 1000, 2) != 0) return 1;
  if (add_ok(0, I64MIN) != 0) return 1;
  if (after_fn(1000, I64MIN) != 0) return 1;
  if (net_fn(0, I64MIN, 0) != 0) return 1;
  if (after_fn(0, 997) != 997) return 1;
  if (flipped(997, -997) != 1) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (swap_gate() != 1 || swap_gate_i128() != 1) return 1;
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
  if (strcmp(kind, "add_ok") == 0)
    out = use_i128 ? add_ok_i128(a[0], a[1]) : add_ok(a[0], a[1]);
  else if (strcmp(kind, "after") == 0)
    out = use_i128 ? after_i128(a[0], a[1]) : after_fn(a[0], a[1]);
  else if (strcmp(kind, "flipped") == 0)
    out = use_i128 ? flipped_i128(a[0], a[1]) : flipped(a[0], a[1]);
  else if (strcmp(kind, "copy_fo") == 0)
    out = use_i128 ? copy_fo_i128(a[0], a[1], a[2], a[3], a[4]) : copy_fo(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "net_ok") == 0)
    out = use_i128 ? net_ok_i128(a[0], a[1], a[2]) : net_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "net") == 0)
    out = use_i128 ? net_i128(a[0], a[1], a[2]) : net_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "recon") == 0)
    out = use_i128 ? recon_i128() : recon();
  else if (strcmp(kind, "swap_gate") == 0)
    out = use_i128 ? swap_gate_i128() : swap_gate();
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
