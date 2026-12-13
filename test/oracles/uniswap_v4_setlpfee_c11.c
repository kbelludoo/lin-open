/* Independent C11 oracle for Uniswap v4 Pool.setLPFee leftover.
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
static const int64_t POW16 = 65536LL;
static const int64_t POW32 = 4294967296LL;
static const int64_t POW48 = 281474976710656LL;
static const int64_t PACK_TINY = 1125912791875585LL;
static const int64_t PACK_INIT0 = 256LL;
static const int64_t PACK_LP3000 = 844424930131968256LL;
static const int64_t PACK_LP1000 = 281474976710656256LL;
static const int64_t PACK_PROTO = 844429225099264256LL;
static const int64_t PACK_PROTO500 = 140741783322624256LL;

static int64_t price_ok(int64_t p) {
  if (p < 1 || p > 65535) return 0;
  return 1;
}
static int64_t tick_ok(int64_t t) {
  if (t < -32768 || t > 32767) return 0;
  return 1;
}
static int64_t proto_ok(int64_t f) {
  if (f < 0 || f > 65535) return 0;
  return 1;
}
static int64_t lp_ok(int64_t f) {
  if (f < 0 || f > 32767) return 0;
  return 1;
}
static int64_t key_ok(int64_t fee) {
  if (fee < 0 || fee > 32768) return 0;
  return 1;
}
static int64_t id_ok(int64_t x) {
  if (x < 1 || x > 65535) return 0;
  return 1;
}
static int64_t pack_ok(int64_t sqrtp, int64_t tick, int64_t proto, int64_t lp) {
  return price_ok(sqrtp) && tick_ok(tick) && proto_ok(proto) && lp_ok(lp);
}
static int64_t pack_fn(int64_t sqrtp, int64_t tick, int64_t proto, int64_t lp) {
  int64_t tu;
  if (!pack_ok(sqrtp, tick, proto, lp)) return 0;
  tu = tick >= 0 ? tick : tick + POW16;
  return sqrtp + tu * POW16 + proto * POW32 + lp * POW48;
}
static int64_t unpack_ok(int64_t slot) { return slot >= 0; }
static int64_t sqrt_fn(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return slot - (slot / POW16) * POW16;
}
static int64_t tick_fn(int64_t slot) {
  int64_t u;
  if (!unpack_ok(slot)) return 0;
  u = (slot / POW16) - (slot / POW32) * POW16;
  return u < 32768 ? u : u - POW16;
}
static int64_t proto_fn(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return (slot / POW32) - (slot / POW48) * POW16;
}
static int64_t lp_fn(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return slot / POW48;
}
static int64_t is_init(int64_t price) {
  if (price == 0) return 0;
  if (!price_ok(price)) return 0;
  return 1;
}
static int64_t is_dynamic(int64_t key_fee) {
  if (!key_ok(key_fee)) return 0;
  return key_fee == 32768;
}
static int64_t validate_fn(int64_t fee) { return lp_ok(fee); }
static int64_t auth_fn(int64_t sender, int64_t hooks) {
  if (!id_ok(sender) || !id_ok(hooks)) return 0;
  return sender == hooks;
}
static int64_t set_lp(int64_t slot, int64_t new_fee) {
  if (!unpack_ok(slot) || !lp_ok(new_fee)) return 0;
  return pack_fn(sqrt_fn(slot), tick_fn(slot), proto_fn(slot), new_fee);
}
static int64_t gate_ok(int64_t key_fee, int64_t sender, int64_t hooks, int64_t slot, int64_t new_fee) {
  if (!unpack_ok(slot)) return 0;
  if (!is_init(sqrt_fn(slot))) return 0;
  if (!is_dynamic(key_fee)) return 0;
  if (!auth_fn(sender, hooks)) return 0;
  if (!validate_fn(new_fee)) return 0;
  return 1;
}
static int64_t apply_fn(int64_t key_fee, int64_t sender, int64_t hooks, int64_t slot, int64_t new_fee) {
  if (!gate_ok(key_fee, sender, hooks, slot, new_fee)) return 0;
  return set_lp(slot, new_fee);
}
static int64_t recon(void) {
  int64_t s;
  int64_t n;
  if (pack_ok(256, 0, 1000, 0) != 1) return 0;
  s = pack_fn(256, 0, 1000, 0);
  if (sqrt_fn(s) != 256) return 0;
  if (tick_fn(s) != 0) return 0;
  if (proto_fn(s) != 1000) return 0;
  if (lp_fn(s) != 0) return 0;
  if (is_init(256) != 1) return 0;
  if (is_dynamic(32768) != 1) return 0;
  if (is_dynamic(3000) != 0) return 0;
  if (validate_fn(32767) != 1) return 0;
  if (validate_fn(32768) != 0) return 0;
  n = set_lp(s, 3000);
  if (sqrt_fn(n) != 256) return 0;
  if (tick_fn(n) != 0) return 0;
  if (proto_fn(n) != 1000) return 0;
  if (lp_fn(n) != 3000) return 0;
  if (apply_fn(32768, 1, 1, s, 3000) != n) return 0;
  if (apply_fn(3000, 1, 1, s, 3000) != 0) return 0;
  if (apply_fn(32768, 2, 1, s, 3000) != 0) return 0;
  if (apply_fn(32768, 1, 1, 0, 3000) != 0) return 0;
  return 1;
}
static int64_t swap_gate(void) {
  int64_t s0;
  int64_t s1;
  int64_t s2;
  s0 = pack_fn(256, 0, 0, 0);
  if (lp_fn(s0) != 0) return 0;
  s1 = apply_fn(32768, 1, 1, s0, 3000);
  if (lp_fn(s1) != 3000) return 0;
  if (sqrt_fn(s1) != 256) return 0;
  if (apply_fn(3000, 1, 1, s1, 1000) != 0) return 0;
  if (apply_fn(32768, 2, 1, s1, 1000) != 0) return 0;
  if (apply_fn(0, 1, 1, s0, 3000) != 0) return 0;
  s2 = apply_fn(32768, 1, 1, s1, 1000);
  if (lp_fn(s2) != 1000) return 0;
  if (proto_fn(s2) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t price_ok_i128(int64_t p) {
  if ((__int128)p < 1 || (__int128)p > 65535) return 0;
  return 1;
}
static int64_t tick_ok_i128(int64_t t) {
  if ((__int128)t < -32768 || (__int128)t > 32767) return 0;
  return 1;
}
static int64_t proto_ok_i128(int64_t f) {
  if ((__int128)f < 0 || (__int128)f > 65535) return 0;
  return 1;
}
static int64_t lp_ok_i128(int64_t f) {
  if ((__int128)f < 0 || (__int128)f > 32767) return 0;
  return 1;
}
static int64_t key_ok_i128(int64_t fee) {
  if ((__int128)fee < 0 || (__int128)fee > 32768) return 0;
  return 1;
}
static int64_t id_ok_i128(int64_t x) {
  if ((__int128)x < 1 || (__int128)x > 65535) return 0;
  return 1;
}
static int64_t pack_ok_i128(int64_t sqrtp, int64_t tick, int64_t proto, int64_t lp) {
  return price_ok_i128(sqrtp) && tick_ok_i128(tick) && proto_ok_i128(proto) && lp_ok_i128(lp);
}
static int64_t pack_i128(int64_t sqrtp, int64_t tick, int64_t proto, int64_t lp) {
  __int128 tu;
  if (!pack_ok_i128(sqrtp, tick, proto, lp)) return 0;
  tu = (__int128)tick >= 0 ? (__int128)tick : (__int128)tick + (__int128)POW16;
  return (int64_t)((__int128)sqrtp + tu * (__int128)POW16 + (__int128)proto * (__int128)POW32 + (__int128)lp * (__int128)POW48);
}
static int64_t unpack_ok_i128(int64_t slot) { return (__int128)slot >= 0; }
static int64_t sqrt_i128(int64_t slot) {
  __int128 s;
  if (!unpack_ok_i128(slot)) return 0;
  s = slot;
  return (int64_t)(s - (s / (__int128)POW16) * (__int128)POW16);
}
static int64_t tick_i128(int64_t slot) {
  __int128 u;
  if (!unpack_ok_i128(slot)) return 0;
  u = ((__int128)slot / (__int128)POW16) - ((__int128)slot / (__int128)POW32) * (__int128)POW16;
  return (int64_t)(u < 32768 ? u : u - (__int128)POW16);
}
static int64_t proto_i128(int64_t slot) {
  if (!unpack_ok_i128(slot)) return 0;
  return (int64_t)(((__int128)slot / (__int128)POW32) - ((__int128)slot / (__int128)POW48) * (__int128)POW16);
}
static int64_t lp_i128(int64_t slot) {
  if (!unpack_ok_i128(slot)) return 0;
  return (int64_t)((__int128)slot / (__int128)POW48);
}
static int64_t is_init_i128(int64_t price) {
  if ((__int128)price == 0) return 0;
  if (!price_ok_i128(price)) return 0;
  return 1;
}
static int64_t is_dynamic_i128(int64_t key_fee) {
  if (!key_ok_i128(key_fee)) return 0;
  return (__int128)key_fee == 32768;
}
static int64_t validate_i128(int64_t fee) { return lp_ok_i128(fee); }
static int64_t auth_i128(int64_t sender, int64_t hooks) {
  if (!id_ok_i128(sender) || !id_ok_i128(hooks)) return 0;
  return (__int128)sender == (__int128)hooks;
}
static int64_t set_lp_i128(int64_t slot, int64_t new_fee) {
  if (!unpack_ok_i128(slot) || !lp_ok_i128(new_fee)) return 0;
  return pack_i128(sqrt_i128(slot), tick_i128(slot), proto_i128(slot), new_fee);
}
static int64_t gate_ok_i128(int64_t key_fee, int64_t sender, int64_t hooks, int64_t slot, int64_t new_fee) {
  if (!unpack_ok_i128(slot)) return 0;
  if (!is_init_i128(sqrt_i128(slot))) return 0;
  if (!is_dynamic_i128(key_fee)) return 0;
  if (!auth_i128(sender, hooks)) return 0;
  if (!validate_i128(new_fee)) return 0;
  return 1;
}
static int64_t apply_i128(int64_t key_fee, int64_t sender, int64_t hooks, int64_t slot, int64_t new_fee) {
  if (!gate_ok_i128(key_fee, sender, hooks, slot, new_fee)) return 0;
  return set_lp_i128(slot, new_fee);
}
static int64_t recon_i128(void) {
  int64_t s;
  int64_t n;
  if (pack_ok_i128(256, 0, 1000, 0) != 1) return 0;
  s = pack_i128(256, 0, 1000, 0);
  if (sqrt_i128(s) != 256) return 0;
  if (tick_i128(s) != 0) return 0;
  if (proto_i128(s) != 1000) return 0;
  if (lp_i128(s) != 0) return 0;
  if (is_init_i128(256) != 1) return 0;
  if (is_dynamic_i128(32768) != 1) return 0;
  if (is_dynamic_i128(3000) != 0) return 0;
  if (validate_i128(32767) != 1) return 0;
  if (validate_i128(32768) != 0) return 0;
  n = set_lp_i128(s, 3000);
  if (sqrt_i128(n) != 256) return 0;
  if (tick_i128(n) != 0) return 0;
  if (proto_i128(n) != 1000) return 0;
  if (lp_i128(n) != 3000) return 0;
  if (apply_i128(32768, 1, 1, s, 3000) != n) return 0;
  if (apply_i128(3000, 1, 1, s, 3000) != 0) return 0;
  if (apply_i128(32768, 2, 1, s, 3000) != 0) return 0;
  if (apply_i128(32768, 1, 1, 0, 3000) != 0) return 0;
  return 1;
}
static int64_t swap_gate_i128(void) {
  int64_t s0;
  int64_t s1;
  int64_t s2;
  s0 = pack_i128(256, 0, 0, 0);
  if (lp_i128(s0) != 0) return 0;
  s1 = apply_i128(32768, 1, 1, s0, 3000);
  if (lp_i128(s1) != 3000) return 0;
  if (sqrt_i128(s1) != 256) return 0;
  if (apply_i128(3000, 1, 1, s1, 1000) != 0) return 0;
  if (apply_i128(32768, 2, 1, s1, 1000) != 0) return 0;
  if (apply_i128(0, 1, 1, s0, 3000) != 0) return 0;
  s2 = apply_i128(32768, 1, 1, s1, 1000);
  if (lp_i128(s2) != 1000) return 0;
  if (proto_i128(s2) != 0) return 0;
  return 1;
}
#else
static int64_t price_ok_i128(int64_t p) { return price_ok(p); }
static int64_t tick_ok_i128(int64_t t) { return tick_ok(t); }
static int64_t proto_ok_i128(int64_t f) { return proto_ok(f); }
static int64_t lp_ok_i128(int64_t f) { return lp_ok(f); }
static int64_t key_ok_i128(int64_t fee) { return key_ok(fee); }
static int64_t id_ok_i128(int64_t x) { return id_ok(x); }
static int64_t pack_ok_i128(int64_t sqrtp, int64_t tick, int64_t proto, int64_t lp) { return pack_ok(sqrtp, tick, proto, lp); }
static int64_t pack_i128(int64_t sqrtp, int64_t tick, int64_t proto, int64_t lp) { return pack_fn(sqrtp, tick, proto, lp); }
static int64_t unpack_ok_i128(int64_t slot) { return unpack_ok(slot); }
static int64_t sqrt_i128(int64_t slot) { return sqrt_fn(slot); }
static int64_t tick_i128(int64_t slot) { return tick_fn(slot); }
static int64_t proto_i128(int64_t slot) { return proto_fn(slot); }
static int64_t lp_i128(int64_t slot) { return lp_fn(slot); }
static int64_t is_init_i128(int64_t price) { return is_init(price); }
static int64_t is_dynamic_i128(int64_t key_fee) { return is_dynamic(key_fee); }
static int64_t validate_i128(int64_t fee) { return validate_fn(fee); }
static int64_t auth_i128(int64_t sender, int64_t hooks) { return auth_fn(sender, hooks); }
static int64_t set_lp_i128(int64_t slot, int64_t new_fee) { return set_lp(slot, new_fee); }
static int64_t gate_ok_i128(int64_t key_fee, int64_t sender, int64_t hooks, int64_t slot, int64_t new_fee) {
  return gate_ok(key_fee, sender, hooks, slot, new_fee);
}
static int64_t apply_i128(int64_t key_fee, int64_t sender, int64_t hooks, int64_t slot, int64_t new_fee) {
  return apply_fn(key_fee, sender, hooks, slot, new_fee);
}
static int64_t recon_i128(void) { return recon(); }
static int64_t swap_gate_i128(void) { return swap_gate(); }
#endif

static int selftest(void) {
  int64_t s0;
  int64_t s;
  int64_t n;
  if (is_dynamic(32768) != 1) return 1;
  if (is_dynamic(3000) != 0) return 1;
  if (is_dynamic(0) != 0) return 1;
  if (validate_fn(3000) != 1) return 1;
  if (validate_fn(32767) != 1) return 1;
  if (validate_fn(32768) != 0) return 1;
  if (is_init(0) != 0) return 1;
  if (is_init(256) != 1) return 1;
  if (auth_fn(1, 1) != 1) return 1;
  if (auth_fn(1, 2) != 0) return 1;
  s0 = pack_fn(256, 0, 0, 0);
  if (s0 != PACK_INIT0) return 1;
  s = pack_fn(256, 0, 0, 3000);
  if (s != PACK_LP3000) return 1;
  if (sqrt_fn(s) != 256 || tick_fn(s) != 0 || proto_fn(s) != 0 || lp_fn(s) != 3000) return 1;
  n = pack_fn(256, 0, 1000, 3000);
  if (n != PACK_PROTO) return 1;
  if (apply_fn(32768, 1, 1, s0, 3000) != s) return 1;
  if (apply_fn(32768, 1, 1, s, 1000) != PACK_LP1000) return 1;
  if (apply_fn(3000, 1, 1, s, 1000) != 0) return 1;
  if (apply_fn(32768, 2, 1, s, 1000) != 0) return 1;
  if (apply_fn(32768, 1, 1, 0, 3000) != 0) return 1;
  if (apply_fn(32768, 1, 1, s0, 32768) != 0) return 1;
  if (pack_fn(WAD, 0, 0, 0) != 0) return 1;
  if (pack_ok(WAD, 0, 0, 0) != 0) return 1;
  if (is_dynamic(WAD) != 0) return 1;
  if (validate_fn(WAD) != 0) return 1;
  if (auth_fn(I64MIN, 1) != 0) return 1;
  if (set_lp(n, 500) != PACK_PROTO500) return 1;
  if (pack_fn(1, 2, 3, 4) != PACK_TINY) return 1;
  if (pack_i128(256, 0, 0, 3000) != PACK_LP3000) return 1;
  if (apply_i128(32768, 1, 1, s0, 3000) != PACK_LP3000) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (swap_gate() != 1 || swap_gate_i128() != 1) return 1;
  (void)I64MAX;
  (void)unpack_ok_i128;
  (void)tick_ok_i128;
  (void)proto_ok_i128;
  (void)lp_ok_i128;
  (void)key_ok_i128;
  (void)id_ok_i128;
  (void)gate_ok_i128;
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
  if (strcmp(kind, "price_ok") == 0)
    out = use_i128 ? price_ok_i128(a[0]) : price_ok(a[0]);
  else if (strcmp(kind, "tick_ok") == 0)
    out = use_i128 ? tick_ok_i128(a[0]) : tick_ok(a[0]);
  else if (strcmp(kind, "pack_ok") == 0)
    out = use_i128 ? pack_ok_i128(a[0], a[1], a[2], a[3]) : pack_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "pack") == 0)
    out = use_i128 ? pack_i128(a[0], a[1], a[2], a[3]) : pack_fn(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "sqrt") == 0)
    out = use_i128 ? sqrt_i128(a[0]) : sqrt_fn(a[0]);
  else if (strcmp(kind, "tick") == 0)
    out = use_i128 ? tick_i128(a[0]) : tick_fn(a[0]);
  else if (strcmp(kind, "proto") == 0)
    out = use_i128 ? proto_i128(a[0]) : proto_fn(a[0]);
  else if (strcmp(kind, "lp") == 0)
    out = use_i128 ? lp_i128(a[0]) : lp_fn(a[0]);
  else if (strcmp(kind, "is_init") == 0)
    out = use_i128 ? is_init_i128(a[0]) : is_init(a[0]);
  else if (strcmp(kind, "is_dynamic") == 0)
    out = use_i128 ? is_dynamic_i128(a[0]) : is_dynamic(a[0]);
  else if (strcmp(kind, "validate") == 0)
    out = use_i128 ? validate_i128(a[0]) : validate_fn(a[0]);
  else if (strcmp(kind, "auth") == 0)
    out = use_i128 ? auth_i128(a[0], a[1]) : auth_fn(a[0], a[1]);
  else if (strcmp(kind, "set_lp") == 0)
    out = use_i128 ? set_lp_i128(a[0], a[1]) : set_lp(a[0], a[1]);
  else if (strcmp(kind, "gate_ok") == 0)
    out = use_i128 ? gate_ok_i128(a[0], a[1], a[2], a[3], a[4]) : gate_ok(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "apply") == 0)
    out = use_i128 ? apply_i128(a[0], a[1], a[2], a[3], a[4]) : apply_fn(a[0], a[1], a[2], a[3], a[4]);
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
