/* Independent C11 oracle for LFJ PairParameterHelper leftover.
 * Schoolbook int64 plus optional __int128 path for products.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t BASIS = 10000;
static const int64_t MASK16 = 65535;
static const int64_t MASK20 = 1048575;
static const int64_t MASK24 = 16777215;
static const int64_t MASK12 = 4095;
static const int64_t MAX_PS = 2500;
static const int64_t WAD = 1000000000000000000LL;

static int64_t id_ok(int64_t id) {
  return id >= 0 && id <= MASK24;
}

static int64_t vol_ok(int64_t v) {
  return v >= 0 && v <= MASK20;
}

static int64_t step_ok(int64_t s) {
  return s >= 0 && s <= MASK16;
}

static int64_t red_ok(int64_t r) {
  return r >= 0 && r <= BASIS;
}

static int64_t vfc_ok(int64_t v) {
  return v >= 0 && v <= MASK24;
}

static int64_t static_ok(int64_t filter, int64_t decay, int64_t reduction, int64_t ps, int64_t maxv) {
  if (filter < 0 || decay < 0 || filter > decay || decay > MASK12) return 0;
  if (!red_ok(reduction) || ps < 0 || ps > MAX_PS || !vol_ok(maxv)) return 0;
  return 1;
}

static int64_t get_delta(int64_t id, int64_t active) {
  if (!id_ok(id) || !id_ok(active)) return 0;
  return active > id ? active - id : id - active;
}

static int64_t vol_ref_school(int64_t vol_acc, int64_t reduction) {
  if (!vol_ok(vol_acc) || !red_ok(reduction) || reduction == 0 || vol_acc == 0) return 0;
  if (vol_acc > I64MAX / reduction) return 0;
  return (vol_acc * reduction) / BASIS;
}

#ifdef __SIZEOF_INT128__
static int64_t vol_ref_i128(int64_t vol_acc, int64_t reduction) {
  __int128 prod;
  if (!vol_ok(vol_acc) || !red_ok(reduction) || reduction == 0 || vol_acc == 0) return 0;
  if (vol_acc > I64MAX / reduction) return 0;
  prod = (__int128)vol_acc * (__int128)reduction;
  return (int64_t)(prod / BASIS);
}
#else
static int64_t vol_ref_i128(int64_t vol_acc, int64_t reduction) {
  return vol_ref_school(vol_acc, reduction);
}
#endif

static int64_t vol_ref_rem_school(int64_t vol_acc, int64_t reduction) {
  int64_t prod;
  int64_t q;
  if (!vol_ok(vol_acc) || !red_ok(reduction) || reduction == 0 || vol_acc == 0) return 0;
  if (vol_acc > I64MAX / reduction) return 0;
  prod = vol_acc * reduction;
  q = prod / BASIS;
  return prod - q * BASIS;
}

static int64_t vol_acc_school(int64_t vol_ref, int64_t id_ref, int64_t active, int64_t maxv) {
  int64_t d;
  int64_t add;
  int64_t acc;
  if (!vol_ok(vol_ref) || !id_ok(id_ref) || !id_ok(active) || !vol_ok(maxv)) return 0;
  d = get_delta(id_ref, active);
  if (d > 0 && d > I64MAX / BASIS) return 0;
  add = d * BASIS;
  if (vol_ref > I64MAX - add) return 0;
  acc = vol_ref + add;
  return acc > maxv ? maxv : acc;
}

static int64_t base_fee_school(int64_t base_factor, int64_t bin_step) {
  if (!step_ok(base_factor) || !step_ok(bin_step) || base_factor == 0 || bin_step == 0) return 0;
  if (base_factor > I64MAX / bin_step) return 0;
  return base_factor * bin_step;
}

#ifdef __SIZEOF_INT128__
static int64_t base_fee_i128(int64_t base_factor, int64_t bin_step) {
  __int128 prod;
  if (!step_ok(base_factor) || !step_ok(bin_step) || base_factor == 0 || bin_step == 0) return 0;
  if (base_factor > I64MAX / bin_step) return 0;
  prod = (__int128)base_factor * (__int128)bin_step;
  if (prod > (__int128)I64MAX) return 0;
  return (int64_t)prod;
}
#else
static int64_t base_fee_i128(int64_t base_factor, int64_t bin_step) {
  return base_fee_school(base_factor, bin_step);
}
#endif

static int64_t var_fee_school(int64_t vol_acc, int64_t bin_step, int64_t vfc) {
  int64_t prod;
  int64_t sq;
  int64_t num;
  if (!vol_ok(vol_acc) || !step_ok(bin_step) || !vfc_ok(vfc) || vfc == 0 || vol_acc == 0 || bin_step == 0) return 0;
  if (vol_acc > I64MAX / bin_step) return 0;
  prod = vol_acc * bin_step;
  if (prod > I64MAX / prod) return 0;
  sq = prod * prod;
  if (vfc > 0 && sq > I64MAX / vfc) return 0;
  num = sq * vfc;
  if (num > I64MAX - 99) return 0;
  return (num + 99) / 100;
}

#ifdef __SIZEOF_INT128__
static int64_t var_fee_i128(int64_t vol_acc, int64_t bin_step, int64_t vfc) {
  __int128 prod;
  __int128 sq;
  __int128 num;
  if (!vol_ok(vol_acc) || !step_ok(bin_step) || !vfc_ok(vfc) || vfc == 0 || vol_acc == 0 || bin_step == 0) return 0;
  if (vol_acc > I64MAX / bin_step) return 0;
  prod = (__int128)vol_acc * (__int128)bin_step;
  if (prod > (__int128)I64MAX / prod) return 0;
  sq = prod * prod;
  if (vfc > 0 && sq > (__int128)I64MAX / vfc) return 0;
  num = sq * (__int128)vfc;
  if (num > (__int128)I64MAX - 99) return 0;
  return (int64_t)((num + 99) / 100);
}
#else
static int64_t var_fee_i128(int64_t vol_acc, int64_t bin_step, int64_t vfc) {
  return var_fee_school(vol_acc, bin_step, vfc);
}
#endif

static int64_t total_fee_school(int64_t base_factor, int64_t bin_step, int64_t vol_acc, int64_t vfc) {
  int64_t b = base_fee_school(base_factor, bin_step);
  int64_t v = var_fee_school(vol_acc, bin_step, vfc);
  if (base_factor > 0 && bin_step > 0 && step_ok(base_factor) && step_ok(bin_step) && b == 0) return 0;
  if (vfc > 0 && vol_acc > 0 && bin_step > 0 && vol_ok(vol_acc) && vfc_ok(vfc) && v == 0) return 0;
  if (b > I64MAX - v) return 0;
  return b + v;
}

#ifdef __SIZEOF_INT128__
static int64_t total_fee_i128(int64_t base_factor, int64_t bin_step, int64_t vol_acc, int64_t vfc) {
  int64_t b = base_fee_i128(base_factor, bin_step);
  int64_t v = var_fee_i128(vol_acc, bin_step, vfc);
  if (base_factor > 0 && bin_step > 0 && step_ok(base_factor) && step_ok(bin_step) && b == 0) return 0;
  if (vfc > 0 && vol_acc > 0 && bin_step > 0 && vol_ok(vol_acc) && vfc_ok(vfc) && v == 0) return 0;
  if (b > I64MAX - v) return 0;
  return b + v;
}
#else
static int64_t total_fee_i128(int64_t base_factor, int64_t bin_step, int64_t vol_acc, int64_t vfc) {
  return total_fee_school(base_factor, bin_step, vol_acc, vfc);
}
#endif

static int64_t update_refs(int64_t dt, int64_t filter, int64_t decay) {
  if (dt < 0 || filter < 0 || decay < 0 || filter > decay || decay > MASK12) return 0;
  if (dt < filter) return 0;
  if (dt < decay) return 1;
  return 2;
}

static int64_t recon_vol_ref_ok(int64_t vol_acc, int64_t reduction) {
  int64_t q;
  int64_t rem;
  if (vol_acc <= 0 || !red_ok(reduction) || reduction == 0 || !vol_ok(vol_acc)) return 0;
  if (vol_acc > I64MAX / reduction) return 0;
  q = vol_ref_school(vol_acc, reduction);
  rem = vol_ref_rem_school(vol_acc, reduction);
  return q * BASIS + rem == vol_acc * reduction;
}

static int64_t recon_vol_acc_ok(int64_t vol_ref, int64_t id_ref, int64_t active, int64_t maxv) {
  int64_t d;
  int64_t unc;
  int64_t got;
  if (!vol_ok(vol_ref) || !id_ok(id_ref) || !id_ok(active) || !vol_ok(maxv)) return 0;
  d = get_delta(id_ref, active);
  if (d > 0 && d > I64MAX / BASIS) return 0;
  if (vol_ref > I64MAX - d * BASIS) return 0;
  unc = vol_ref + d * BASIS;
  got = vol_acc_school(vol_ref, id_ref, active, maxv);
  if (unc > maxv) return got == maxv;
  return got == unc;
}

static int64_t recon_total_ok(int64_t base_factor, int64_t bin_step, int64_t vol_acc, int64_t vfc) {
  int64_t b = base_fee_school(base_factor, bin_step);
  int64_t v = var_fee_school(vol_acc, bin_step, vfc);
  int64_t t = total_fee_school(base_factor, bin_step, vol_acc, vfc);
  if (b > I64MAX - v) return 0;
  return t == b + v;
}

static int selftest(void) {
  if (get_delta(100, 108) != 8) return 1;
  if (get_delta(108, 100) != 8) return 1;
  if (get_delta(100, 100) != 0) return 1;
  if (vol_ref_school(10000, 5000) != 5000) return 1;
  if (vol_ref_school(9999, 5000) != 4999) return 1;
  if (vol_ref_i128(9999, 5000) != 4999) return 1;
  if (vol_ref_rem_school(9999, 5000) != 5000) return 1;
  if (vol_acc_school(0, 100, 108, 1000000) != 80000) return 1;
  if (vol_acc_school(5000, 100, 100, 1000000) != 5000) return 1;
  if (vol_acc_school(0, 100, 200, 50000) != 50000) return 1;
  if (base_fee_school(5000, 25) != 125000) return 1;
  if (base_fee_i128(5000, 25) != 125000) return 1;
  if (var_fee_school(100, 25, 5000) != 312500000) return 1;
  if (var_fee_i128(100, 25, 5000) != 312500000) return 1;
  if (var_fee_school(10, 10, 10) != 1000) return 1;
  if (var_fee_school(1, 1, 1) != 1) return 1;
  if (var_fee_school(1, 1, 0) != 0) return 1;
  if (total_fee_school(5000, 25, 100, 5000) != 312625000) return 1;
  if (total_fee_i128(5000, 25, 100, 5000) != 312625000) return 1;
  if (total_fee_school(5000, 25, 100, 0) != 125000) return 1;
  if (update_refs(10, 30, 600) != 0) return 1;
  if (update_refs(30, 30, 600) != 1) return 1;
  if (update_refs(599, 30, 600) != 1) return 1;
  if (update_refs(600, 30, 600) != 2) return 1;
  if (static_ok(30, 600, 5000, 2500, 100000) != 1) return 1;
  if (static_ok(601, 600, 5000, 2500, 100000) != 0) return 1;
  if (recon_vol_ref_ok(9999, 5000) != 1) return 1;
  if (recon_vol_acc_ok(0, 100, 108, 1000000) != 1) return 1;
  if (recon_vol_acc_ok(0, 100, 200, 50000) != 1) return 1;
  if (recon_total_ok(5000, 25, 100, 5000) != 1) return 1;
  if (get_delta(16777216, 100) != 0) return 1;
  if (vol_ref_school(1048576, 5000) != 0) return 1;
  if (vol_ref_school(10000, 10001) != 0) return 1;
  if (var_fee_school(WAD, 25, 5000) != 0) return 1;
  if (base_fee_school(WAD, 25) != 0) return 1;
  if (get_delta(-1, 100) != 0) return 1;
  if (update_refs(10, 601, 600) != 0) return 1;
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
  else if (strcmp(kind, "basis") == 0) out = BASIS;
  else if (strcmp(kind, "mask16") == 0) out = MASK16;
  else if (strcmp(kind, "mask20") == 0) out = MASK20;
  else if (strcmp(kind, "mask24") == 0) out = MASK24;
  else if (strcmp(kind, "mask12") == 0) out = MASK12;
  else if (strcmp(kind, "max_ps") == 0) out = MAX_PS;
  else if (strcmp(kind, "id_ok") == 0) out = id_ok(a[0]);
  else if (strcmp(kind, "vol_ok") == 0) out = vol_ok(a[0]);
  else if (strcmp(kind, "step_ok") == 0) out = step_ok(a[0]);
  else if (strcmp(kind, "red_ok") == 0) out = red_ok(a[0]);
  else if (strcmp(kind, "vfc_ok") == 0) out = vfc_ok(a[0]);
  else if (strcmp(kind, "static_ok") == 0) out = static_ok(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "get_delta") == 0) out = get_delta(a[0], a[1]);
  else if (strcmp(kind, "vol_ref") == 0)
    out = use_i128 ? vol_ref_i128(a[0], a[1]) : vol_ref_school(a[0], a[1]);
  else if (strcmp(kind, "vol_ref_rem") == 0) out = vol_ref_rem_school(a[0], a[1]);
  else if (strcmp(kind, "vol_acc") == 0) out = vol_acc_school(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "base_fee") == 0)
    out = use_i128 ? base_fee_i128(a[0], a[1]) : base_fee_school(a[0], a[1]);
  else if (strcmp(kind, "var_fee") == 0)
    out = use_i128 ? var_fee_i128(a[0], a[1], a[2]) : var_fee_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "total_fee") == 0)
    out = use_i128 ? total_fee_i128(a[0], a[1], a[2], a[3]) : total_fee_school(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "update_refs") == 0) out = update_refs(a[0], a[1], a[2]);
  else if (strcmp(kind, "recon_vol_ref_ok") == 0) out = recon_vol_ref_ok(a[0], a[1]);
  else if (strcmp(kind, "recon_vol_acc_ok") == 0) out = recon_vol_acc_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "recon_total_ok") == 0) out = recon_total_ok(a[0], a[1], a[2], a[3]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
