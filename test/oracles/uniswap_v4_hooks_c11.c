/* Independent C11 oracle for Uniswap v4 Hooks leftover.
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
static const int64_t ALL_MASK = 16383LL;
static const int64_t DYN = 8388608LL;
static const int64_t U24MAX = 16777215LL;

static int64_t addr_ok(int64_t addr) { return addr >= 0; }
static int64_t fee_ok(int64_t fee) { return fee >= 0 && fee <= U24MAX; }
static int64_t flag_ok(int64_t flag) { return flag > 0; }

static int64_t mask(int64_t addr) {
  if (!addr_ok(addr)) return 0;
  return addr & ALL_MASK;
}

static int64_t has_perm(int64_t addr, int64_t flag) {
  if (!addr_ok(addr) || !flag_ok(flag)) return 0;
  return (addr & flag) != 0;
}

static int64_t is_dynamic(int64_t fee) {
  if (!fee_ok(fee)) return 0;
  return fee == DYN;
}

static int64_t is_valid(int64_t addr, int64_t fee) {
  int64_t dyn;
  if (!addr_ok(addr) || !fee_ok(fee)) return 0;
  if (has_perm(addr, 8) && !has_perm(addr, 128)) return 0;
  if (has_perm(addr, 4) && !has_perm(addr, 64)) return 0;
  if (has_perm(addr, 2) && !has_perm(addr, 1024)) return 0;
  if (has_perm(addr, 1) && !has_perm(addr, 256)) return 0;
  dyn = is_dynamic(fee);
  if (addr == 0) return dyn ? 0 : 1;
  if (mask(addr) > 0) return 1;
  return dyn ? 1 : 0;
}

static int64_t validate(int64_t addr, int64_t expected) {
  if (!addr_ok(addr) || !addr_ok(expected)) return 0;
  if (expected > ALL_MASK) return 0;
  return mask(addr) == expected;
}

static int64_t should_call(int64_t addr, int64_t flag, int64_t sender) {
  if (!addr_ok(addr) || !addr_ok(sender) || !flag_ok(flag)) return 0;
  if (sender == addr) return 0;
  return has_perm(addr, flag);
}

static int64_t recon(void) {
  if (has_perm(9216, 8192) != 1) return 0;
  if (has_perm(9216, 1024) != 1) return 0;
  if (has_perm(9216, 128) != 0) return 0;
  if (is_valid(0, 0) != 1) return 0;
  if (is_valid(0, DYN) != 0) return 0;
  if (is_valid(8, 0) != 0) return 0;
  if (is_valid(136, 0) != 1) return 0;
  if (validate(9216, 9216) != 1) return 0;
  if (is_valid(16383, 0) != 1) return 0;
  return 1;
}

static int64_t swap_gate(void) {
  if (is_valid(128, 0) != 1) return 0;
  if (is_valid(64, 0) != 1) return 0;
  if (is_valid(8, 0) != 0) return 0;
  if (is_valid(136, 0) != 1) return 0;
  if (is_valid(4, 0) != 0) return 0;
  if (is_valid(68, 0) != 1) return 0;
  if (should_call(128, 128, 0) != 1) return 0;
  if (should_call(128, 128, 128) != 0) return 0;
  return 1;
}

#ifdef __SIZEOF_INT128__
static int64_t addr_ok_i128(int64_t addr) {
  if (addr < 0) return 0;
  if ((__int128)addr > (__int128)I64MAX) return 0;
  return 1;
}
static int64_t fee_ok_i128(int64_t fee) {
  if (fee < 0) return 0;
  if ((__int128)fee > (__int128)U24MAX) return 0;
  return 1;
}
static int64_t flag_ok_i128(int64_t flag) { return flag > 0; }
static int64_t mask_i128(int64_t addr) {
  if (!addr_ok_i128(addr)) return 0;
  return (int64_t)((__int128)addr & (__int128)ALL_MASK);
}
static int64_t has_perm_i128(int64_t addr, int64_t flag) {
  if (!addr_ok_i128(addr) || !flag_ok_i128(flag)) return 0;
  return ((__int128)addr & (__int128)flag) != 0;
}
static int64_t is_dynamic_i128(int64_t fee) {
  if (!fee_ok_i128(fee)) return 0;
  return (__int128)fee == (__int128)DYN;
}
static int64_t is_valid_i128(int64_t addr, int64_t fee) {
  int64_t dyn;
  if (!addr_ok_i128(addr) || !fee_ok_i128(fee)) return 0;
  if (has_perm_i128(addr, 8) && !has_perm_i128(addr, 128)) return 0;
  if (has_perm_i128(addr, 4) && !has_perm_i128(addr, 64)) return 0;
  if (has_perm_i128(addr, 2) && !has_perm_i128(addr, 1024)) return 0;
  if (has_perm_i128(addr, 1) && !has_perm_i128(addr, 256)) return 0;
  dyn = is_dynamic_i128(fee);
  if (addr == 0) return dyn ? 0 : 1;
  if (mask_i128(addr) > 0) return 1;
  return dyn ? 1 : 0;
}
static int64_t validate_i128(int64_t addr, int64_t expected) {
  if (!addr_ok_i128(addr) || !addr_ok_i128(expected)) return 0;
  if ((__int128)expected > (__int128)ALL_MASK) return 0;
  return mask_i128(addr) == expected;
}
static int64_t should_call_i128(int64_t addr, int64_t flag, int64_t sender) {
  if (!addr_ok_i128(addr) || !addr_ok_i128(sender) || !flag_ok_i128(flag)) return 0;
  if (sender == addr) return 0;
  return has_perm_i128(addr, flag);
}
static int64_t recon_i128(void) {
  if (has_perm_i128(9216, 8192) != 1) return 0;
  if (has_perm_i128(9216, 1024) != 1) return 0;
  if (has_perm_i128(9216, 128) != 0) return 0;
  if (is_valid_i128(0, 0) != 1) return 0;
  if (is_valid_i128(0, DYN) != 0) return 0;
  if (is_valid_i128(8, 0) != 0) return 0;
  if (is_valid_i128(136, 0) != 1) return 0;
  if (validate_i128(9216, 9216) != 1) return 0;
  if (is_valid_i128(16383, 0) != 1) return 0;
  return 1;
}
static int64_t swap_gate_i128(void) {
  if (is_valid_i128(128, 0) != 1) return 0;
  if (is_valid_i128(64, 0) != 1) return 0;
  if (is_valid_i128(8, 0) != 0) return 0;
  if (is_valid_i128(136, 0) != 1) return 0;
  if (is_valid_i128(4, 0) != 0) return 0;
  if (is_valid_i128(68, 0) != 1) return 0;
  if (should_call_i128(128, 128, 0) != 1) return 0;
  if (should_call_i128(128, 128, 128) != 0) return 0;
  return 1;
}
#else
static int64_t addr_ok_i128(int64_t addr) { return addr_ok(addr); }
static int64_t fee_ok_i128(int64_t fee) { return fee_ok(fee); }
static int64_t flag_ok_i128(int64_t flag) { return flag_ok(flag); }
static int64_t mask_i128(int64_t addr) { return mask(addr); }
static int64_t has_perm_i128(int64_t addr, int64_t flag) { return has_perm(addr, flag); }
static int64_t is_dynamic_i128(int64_t fee) { return is_dynamic(fee); }
static int64_t is_valid_i128(int64_t addr, int64_t fee) { return is_valid(addr, fee); }
static int64_t validate_i128(int64_t addr, int64_t expected) { return validate(addr, expected); }
static int64_t should_call_i128(int64_t addr, int64_t flag, int64_t sender) {
  return should_call(addr, flag, sender);
}
static int64_t recon_i128(void) { return recon(); }
static int64_t swap_gate_i128(void) { return swap_gate(); }
#endif

static int selftest(void) {
  if (has_perm(9216, 8192) != 1) return 1;
  if (has_perm_i128(9216, 8192) != 1) return 1;
  if (has_perm(9216, 1024) != 1) return 1;
  if (has_perm(9216, 128) != 0) return 1;
  if (is_valid(0, 0) != 1) return 1;
  if (is_valid(0, DYN) != 0) return 1;
  if (is_valid_i128(0, DYN) != 0) return 1;
  if (is_valid(9216, 0) != 1) return 1;
  if (is_valid(16384, 0) != 0) return 1;
  if (is_valid(16384, DYN) != 1) return 1;
  if (is_valid(8, 0) != 0) return 1;
  if (is_valid(136, 0) != 1) return 1;
  if (is_valid(4, 0) != 0) return 1;
  if (is_valid(68, 0) != 1) return 1;
  if (is_valid(2, 0) != 0) return 1;
  if (is_valid(1026, 0) != 1) return 1;
  if (is_valid(1, 0) != 0) return 1;
  if (is_valid(257, 0) != 1) return 1;
  if (validate(9216, 9216) != 1) return 1;
  if (validate(9216, 8192) != 0) return 1;
  if (is_valid(16383, 0) != 1) return 1;
  if (should_call(9216, 8192, 0) != 1) return 1;
  if (should_call(9216, 8192, 9216) != 0) return 1;
  if (is_valid(WAD, 0) != 0) return 1;
  if (is_valid(WAD, DYN) != 1) return 1;
  if (fee_ok(WAD) != 0) return 1;
  if (addr_ok(-1) != 0) return 1;
  if (addr_ok(I64MIN) != 0) return 1;
  if (is_dynamic(DYN) != 1) return 1;
  if (is_dynamic(8388609LL) != 0) return 1;
  if (recon() != 1 || recon_i128() != 1) return 1;
  if (swap_gate() != 1 || swap_gate_i128() != 1) return 1;
  if (mask(9216) != 9216) return 1;
  if (has_perm(0, 8192) != 0) return 1;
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
  if (strcmp(kind, "addr_ok") == 0)
    out = use_i128 ? addr_ok_i128(a[0]) : addr_ok(a[0]);
  else if (strcmp(kind, "fee_ok") == 0)
    out = use_i128 ? fee_ok_i128(a[0]) : fee_ok(a[0]);
  else if (strcmp(kind, "flag_ok") == 0)
    out = use_i128 ? flag_ok_i128(a[0]) : flag_ok(a[0]);
  else if (strcmp(kind, "mask") == 0)
    out = use_i128 ? mask_i128(a[0]) : mask(a[0]);
  else if (strcmp(kind, "has_perm") == 0)
    out = use_i128 ? has_perm_i128(a[0], a[1]) : has_perm(a[0], a[1]);
  else if (strcmp(kind, "is_dynamic") == 0)
    out = use_i128 ? is_dynamic_i128(a[0]) : is_dynamic(a[0]);
  else if (strcmp(kind, "is_valid") == 0)
    out = use_i128 ? is_valid_i128(a[0], a[1]) : is_valid(a[0], a[1]);
  else if (strcmp(kind, "validate") == 0)
    out = use_i128 ? validate_i128(a[0], a[1]) : validate(a[0], a[1]);
  else if (strcmp(kind, "should_call") == 0)
    out = use_i128 ? should_call_i128(a[0], a[1], a[2]) : should_call(a[0], a[1], a[2]);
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
