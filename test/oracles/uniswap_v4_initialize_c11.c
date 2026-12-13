/* Independent C11 oracle for Uniswap v4 Pool.initialize leftover.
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
static const int64_t SLOT0_COMPOSE = 844429225099264256LL;
static const int64_t INIT_ONE = 844424930131968256LL;
static const int64_t INIT_T1 = 844424930132033793LL;
static const int64_t INIT_TN1 = 844424934426870015LL;
static const int64_t INIT_TN16 = 844424934425886960LL;
static const int64_t INIT_T16 = 844424930133016848LL;
static const int64_t INIT_LP500 = 140737488355328256LL;

static int64_t already_fn(int64_t before) { return before != 0; }
static int64_t not_init_fn(int64_t before) { return before == 0; }
static int64_t check_fn(int64_t before) { return before != 0; }

static int64_t lp_ok(int64_t lp) {
  if (lp < 0 || lp > 32767) return 0;
  return 1;
}

static int64_t tick_at_ok(int64_t price) {
  return price == 256 || price == 257 || price == 255 || price == 240 || price == 272;
}

static int64_t tick_at(int64_t price) {
  if (!tick_at_ok(price)) return 0;
  if (price == 256) return 0;
  if (price == 257) return 1;
  if (price == 255) return -1;
  if (price == 240) return -16;
  if (price == 272) return 16;
  return 0;
}

static int64_t pack_ok(int64_t sp, int64_t t, int64_t lp) {
  if (sp < 0 || sp > 65535) return 0;
  if (t < -32768 || t > 32767) return 0;
  if (!lp_ok(lp)) return 0;
  return 1;
}

static int64_t pack_fn(int64_t sp, int64_t t, int64_t lp) {
  int64_t tu;
  if (!pack_ok(sp, t, lp)) return 0;
  tu = t >= 0 ? t : t + POW16;
  return sp + tu * POW16 + lp * POW48;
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

static int64_t protocol_fn(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return (slot / POW32) - (slot / POW48) * POW16;
}

static int64_t lp_fn(int64_t slot) {
  if (!unpack_ok(slot)) return 0;
  return slot / POW48;
}

static int64_t init_ok(int64_t before, int64_t price, int64_t lp) {
  int64_t t;
  if (already_fn(before)) return 0;
  if (!tick_at_ok(price)) return 0;
  if (!lp_ok(lp)) return 0;
  t = tick_at(price);
  if (!pack_ok(price, t, lp)) return 0;
  return 1;
}

static int64_t init_slot(int64_t before, int64_t price, int64_t lp) {
  if (!init_ok(before, price, lp)) return 0;
  return pack_fn(price, tick_at(price), lp);
}

static int64_t init_tick(int64_t before, int64_t price, int64_t lp) {
  if (!init_ok(before, price, lp)) return 0;
  return tick_at(price);
}

static int64_t pf_ok(int64_t pf) {
  if (pf < 0 || pf > 65535) return 0;
  return 1;
}

static int64_t set_protocol(int64_t before, int64_t slot, int64_t pf) {
  int64_t old;
  if (!check_fn(before)) return 0;
  if (!unpack_ok(slot)) return 0;
  if (!pf_ok(pf)) return 0;
  old = protocol_fn(slot);
  return (slot - old * POW32) + pf * POW32;
}

static int64_t set_lp(int64_t before, int64_t slot, int64_t lp) {
  int64_t old;
  if (!check_fn(before)) return 0;
  if (!unpack_ok(slot)) return 0;
  if (!lp_ok(lp)) return 0;
  old = lp_fn(slot);
  return (slot - old * POW48) + lp * POW48;
}

static int64_t recon(void) {
  int64_t s;
  int64_t n;
  if (init_ok(0, 256, 3000) != 1) return 0;
  s = init_slot(0, 256, 3000);
  if (sqrt_fn(s) != 256) return 0;
  if (tick_fn(s) != 0) return 0;
  if (protocol_fn(s) != 0) return 0;
  if (lp_fn(s) != 3000) return 0;
  if (init_tick(0, 256, 3000) != 0) return 0;
  n = set_protocol(256, s, 1000);
  if (n != SLOT0_COMPOSE) return 0;
  if (protocol_fn(n) != 1000) return 0;
  if (sqrt_fn(n) != 256) return 0;
  if (lp_fn(n) != 3000) return 0;
  if (already_fn(256) != 1) return 0;
  if (init_slot(256, 256, 3000) != 0) return 0;
  if (check_fn(0) != 0) return 0;
  if (not_init_fn(0) != 1) return 0;
  return 1;
}

static int64_t swap_gate(void) {
  int64_t s;
  if (check_fn(0) != 0) return 0;
  if (not_init_fn(0) != 1) return 0;
  s = init_slot(0, 256, 3000);
  if (sqrt_fn(s) != 256) return 0;
  if (check_fn(256) != 1) return 0;
  if (already_fn(256) != 1) return 0;
  if (init_ok(256, 256, 3000) != 0) return 0;
  if (set_protocol(0, s, 1000) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t already_i128(int64_t before) { return (__int128)before != 0; }
static int64_t not_init_i128(int64_t before) { return (__int128)before == 0; }
static int64_t check_i128(int64_t before) { return (__int128)before != 0; }
static int64_t lp_ok_i128(int64_t lp) {
  if ((__int128)lp < 0 || (__int128)lp > 32767) return 0;
  return 1;
}
static int64_t tick_at_ok_i128(int64_t price) { return tick_at_ok(price); }
static int64_t tick_at_i128(int64_t price) { return tick_at(price); }
static int64_t pack_ok_i128(int64_t sp, int64_t t, int64_t lp) {
  if ((__int128)sp < 0 || (__int128)sp > 65535) return 0;
  if ((__int128)t < -32768 || (__int128)t > 32767) return 0;
  if (!lp_ok_i128(lp)) return 0;
  return 1;
}
static int64_t pack_i128(int64_t sp, int64_t t, int64_t lp) {
  __int128 tu;
  if (!pack_ok_i128(sp, t, lp)) return 0;
  tu = (__int128)t >= 0 ? (__int128)t : (__int128)t + (__int128)POW16;
  return (int64_t)((__int128)sp + tu * (__int128)POW16 + (__int128)lp * (__int128)POW48);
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
static int64_t protocol_i128(int64_t slot) {
  if (!unpack_ok_i128(slot)) return 0;
  return (int64_t)(((__int128)slot / (__int128)POW32) - ((__int128)slot / (__int128)POW48) * (__int128)POW16);
}
static int64_t lp_i128(int64_t slot) {
  if (!unpack_ok_i128(slot)) return 0;
  return (int64_t)((__int128)slot / (__int128)POW48);
}
static int64_t init_ok_i128(int64_t before, int64_t price, int64_t lp) {
  int64_t t;
  if (already_i128(before)) return 0;
  if (!tick_at_ok_i128(price)) return 0;
  if (!lp_ok_i128(lp)) return 0;
  t = tick_at_i128(price);
  if (!pack_ok_i128(price, t, lp)) return 0;
  return 1;
}
static int64_t init_slot_i128(int64_t before, int64_t price, int64_t lp) {
  if (!init_ok_i128(before, price, lp)) return 0;
  return pack_i128(price, tick_at_i128(price), lp);
}
static int64_t init_tick_i128(int64_t before, int64_t price, int64_t lp) {
  if (!init_ok_i128(before, price, lp)) return 0;
  return tick_at_i128(price);
}
static int64_t pf_ok_i128(int64_t pf) {
  if ((__int128)pf < 0 || (__int128)pf > 65535) return 0;
  return 1;
}
static int64_t set_protocol_i128(int64_t before, int64_t slot, int64_t pf) {
  __int128 old;
  if (!check_i128(before)) return 0;
  if (!unpack_ok_i128(slot)) return 0;
  if (!pf_ok_i128(pf)) return 0;
  old = protocol_i128(slot);
  return (int64_t)((__int128)slot - old * (__int128)POW32 + (__int128)pf * (__int128)POW32);
}
static int64_t set_lp_i128(int64_t before, int64_t slot, int64_t lp) {
  __int128 old;
  if (!check_i128(before)) return 0;
  if (!unpack_ok_i128(slot)) return 0;
  if (!lp_ok_i128(lp)) return 0;
  old = lp_i128(slot);
  return (int64_t)((__int128)slot - old * (__int128)POW48 + (__int128)lp * (__int128)POW48);
}
static int64_t recon_i128(void) {
  int64_t s;
  int64_t n;
  if (init_ok_i128(0, 256, 3000) != 1) return 0;
  s = init_slot_i128(0, 256, 3000);
  if (sqrt_i128(s) != 256) return 0;
  if (tick_i128(s) != 0) return 0;
  if (protocol_i128(s) != 0) return 0;
  if (lp_i128(s) != 3000) return 0;
  if (init_tick_i128(0, 256, 3000) != 0) return 0;
  n = set_protocol_i128(256, s, 1000);
  if (n != SLOT0_COMPOSE) return 0;
  if (protocol_i128(n) != 1000) return 0;
  if (sqrt_i128(n) != 256) return 0;
  if (lp_i128(n) != 3000) return 0;
  if (already_i128(256) != 1) return 0;
  if (init_slot_i128(256, 256, 3000) != 0) return 0;
  if (check_i128(0) != 0) return 0;
  if (not_init_i128(0) != 1) return 0;
  return 1;
}
static int64_t swap_gate_i128(void) {
  int64_t s;
  if (check_i128(0) != 0) return 0;
  if (not_init_i128(0) != 1) return 0;
  s = init_slot_i128(0, 256, 3000);
  if (sqrt_i128(s) != 256) return 0;
  if (check_i128(256) != 1) return 0;
  if (already_i128(256) != 1) return 0;
  if (init_ok_i128(256, 256, 3000) != 0) return 0;
  if (set_protocol_i128(0, s, 1000) != 0) return 0;
  return 1;
}
#else
static int64_t already_i128(int64_t before) { return already_fn(before); }
static int64_t not_init_i128(int64_t before) { return not_init_fn(before); }
static int64_t check_i128(int64_t before) { return check_fn(before); }
static int64_t lp_ok_i128(int64_t lp) { return lp_ok(lp); }
static int64_t tick_at_ok_i128(int64_t price) { return tick_at_ok(price); }
static int64_t tick_at_i128(int64_t price) { return tick_at(price); }
static int64_t pack_ok_i128(int64_t sp, int64_t t, int64_t lp) { return pack_ok(sp, t, lp); }
static int64_t pack_i128(int64_t sp, int64_t t, int64_t lp) { return pack_fn(sp, t, lp); }
static int64_t unpack_ok_i128(int64_t slot) { return unpack_ok(slot); }
static int64_t sqrt_i128(int64_t slot) { return sqrt_fn(slot); }
static int64_t tick_i128(int64_t slot) { return tick_fn(slot); }
static int64_t protocol_i128(int64_t slot) { return protocol_fn(slot); }
static int64_t lp_i128(int64_t slot) { return lp_fn(slot); }
static int64_t init_ok_i128(int64_t before, int64_t price, int64_t lp) { return init_ok(before, price, lp); }
static int64_t init_slot_i128(int64_t before, int64_t price, int64_t lp) { return init_slot(before, price, lp); }
static int64_t init_tick_i128(int64_t before, int64_t price, int64_t lp) { return init_tick(before, price, lp); }
static int64_t pf_ok_i128(int64_t pf) { return pf_ok(pf); }
static int64_t set_protocol_i128(int64_t before, int64_t slot, int64_t pf) { return set_protocol(before, slot, pf); }
static int64_t set_lp_i128(int64_t before, int64_t slot, int64_t lp) { return set_lp(before, slot, lp); }
static int64_t recon_i128(void) { return recon(); }
static int64_t swap_gate_i128(void) { return swap_gate(); }
#endif

static int selftest(void) {
  int64_t s;
  int64_t n;
  if (already_fn(0) != 0) return 1;
  if (already_fn(256) != 1) return 1;
  if (not_init_fn(0) != 1) return 1;
  if (check_fn(0) != 0) return 1;
  if (tick_at(256) != 0) return 1;
  if (tick_at(257) != 1) return 1;
  if (tick_at(255) != -1) return 1;
  if (tick_at(240) != -16) return 1;
  if (tick_at(272) != 16) return 1;
  if (tick_at_ok(65536) != 0) return 1;
  if (tick_at_ok(0) != 0) return 1;
  if (tick_at_ok(WAD) != 0) return 1;
  s = init_slot(0, 256, 3000);
  if (s != INIT_ONE) return 1;
  if (sqrt_fn(s) != 256) return 1;
  if (tick_fn(s) != 0) return 1;
  if (protocol_fn(s) != 0) return 1;
  if (lp_fn(s) != 3000) return 1;
  if (init_slot(0, 257, 3000) != INIT_T1) return 1;
  if (init_tick(0, 257, 3000) != 1) return 1;
  if (init_slot(0, 255, 3000) != INIT_TN1) return 1;
  if (init_slot(0, 240, 3000) != INIT_TN16) return 1;
  if (init_slot(0, 272, 3000) != INIT_T16) return 1;
  if (init_slot(0, 256, 0) != 256) return 1;
  if (init_slot(256, 256, 3000) != 0) return 1;
  if (init_slot(0, WAD, 3000) != 0) return 1;
  if (init_slot(0, 256, 32768) != 0) return 1;
  if (init_slot(0, 0, 3000) != 0) return 1;
  if (init_ok(0, I64MIN, 3000) != 0) return 1;
  n = set_protocol(256, s, 1000);
  if (n != SLOT0_COMPOSE) return 1;
  if (set_protocol(0, s, 1000) != 0) return 1;
  n = set_lp(256, s, 500);
  if (n != INIT_LP500) return 1;
  if (lp_fn(n) != 500) return 1;
  if (set_lp(0, s, 500) != 0) return 1;
  if (init_slot_i128(0, 256, 3000) != INIT_ONE) return 1;
  if (set_protocol_i128(256, s, 1000) != SLOT0_COMPOSE) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (swap_gate() != 1 || swap_gate_i128() != 1) return 1;
  (void)I64MAX;
  (void)pack_ok_i128;
  (void)unpack_ok_i128;
  (void)lp_ok_i128;
  (void)pf_ok_i128;
  (void)sqrt_i128;
  (void)tick_i128;
  (void)protocol_i128;
  (void)lp_i128;
  (void)init_tick_i128;
  (void)set_lp_i128;
  (void)tick_at_i128;
  (void)not_init_i128;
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
  if (strcmp(kind, "already") == 0)
    out = use_i128 ? already_i128(a[0]) : already_fn(a[0]);
  else if (strcmp(kind, "not_init") == 0)
    out = use_i128 ? not_init_i128(a[0]) : not_init_fn(a[0]);
  else if (strcmp(kind, "check") == 0)
    out = use_i128 ? check_i128(a[0]) : check_fn(a[0]);
  else if (strcmp(kind, "lp_ok") == 0)
    out = use_i128 ? lp_ok_i128(a[0]) : lp_ok(a[0]);
  else if (strcmp(kind, "tick_at_ok") == 0)
    out = use_i128 ? tick_at_ok_i128(a[0]) : tick_at_ok(a[0]);
  else if (strcmp(kind, "tick_at") == 0)
    out = use_i128 ? tick_at_i128(a[0]) : tick_at(a[0]);
  else if (strcmp(kind, "pack_ok") == 0)
    out = use_i128 ? pack_ok_i128(a[0], a[1], a[2]) : pack_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "pack") == 0)
    out = use_i128 ? pack_i128(a[0], a[1], a[2]) : pack_fn(a[0], a[1], a[2]);
  else if (strcmp(kind, "sqrt") == 0)
    out = use_i128 ? sqrt_i128(a[0]) : sqrt_fn(a[0]);
  else if (strcmp(kind, "tick") == 0)
    out = use_i128 ? tick_i128(a[0]) : tick_fn(a[0]);
  else if (strcmp(kind, "protocol") == 0)
    out = use_i128 ? protocol_i128(a[0]) : protocol_fn(a[0]);
  else if (strcmp(kind, "lp") == 0)
    out = use_i128 ? lp_i128(a[0]) : lp_fn(a[0]);
  else if (strcmp(kind, "init_ok") == 0)
    out = use_i128 ? init_ok_i128(a[0], a[1], a[2]) : init_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "init_slot") == 0)
    out = use_i128 ? init_slot_i128(a[0], a[1], a[2]) : init_slot(a[0], a[1], a[2]);
  else if (strcmp(kind, "init_tick") == 0)
    out = use_i128 ? init_tick_i128(a[0], a[1], a[2]) : init_tick(a[0], a[1], a[2]);
  else if (strcmp(kind, "set_protocol") == 0)
    out = use_i128 ? set_protocol_i128(a[0], a[1], a[2]) : set_protocol(a[0], a[1], a[2]);
  else if (strcmp(kind, "set_lp") == 0)
    out = use_i128 ? set_lp_i128(a[0], a[1], a[2]) : set_lp(a[0], a[1], a[2]);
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
