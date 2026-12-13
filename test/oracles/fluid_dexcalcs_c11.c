/* Independent C11 oracle for Fluid DexCalcs leftover.
 * Schoolbook int64 plus optional __int128 path for the product overflow fence.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t FOUR = 10000;
static const int64_t HOSTX64 = 64;
static const int64_t WAD = 1000000000000000000LL;

static int64_t umul_ok(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  if (b == 0) return 1;
  return a <= I64MAX / b;
}

#ifdef __SIZEOF_INT128__
static int64_t umul_ok_i128(int64_t a, int64_t b) {
  if (a < 0 || b < 0) return 0;
  return ((__int128)a * (__int128)b) <= (__int128)I64MAX;
}
#else
static int64_t umul_ok_i128(int64_t a, int64_t b) { return umul_ok(a, b); }
#endif

static int64_t pct_ok(int64_t pct) { return pct >= 0 && pct <= FOUR; }

static int64_t max_withdrawable(int64_t supply, int64_t pct) {
  if (supply < 0 || !pct_ok(pct) || !umul_ok(supply, pct)) return 0;
  return (supply * pct) / FOUR;
}

static int64_t wdraw_before_ok(int64_t supply, int64_t last, int64_t pct,
                               int64_t dur, int64_t elapsed) {
  int64_t maxw;
  if (last == 0) return supply >= 0 && last >= 0;
  if (supply < 0 || last < 0 || elapsed < 0 || dur <= 0 || !pct_ok(pct))
    return 0;
  if (!umul_ok(supply, pct)) return 0;
  maxw = (supply * pct) / FOUR;
  return umul_ok(maxw, elapsed);
}

static int64_t wdraw_before(int64_t supply, int64_t last, int64_t pct,
                            int64_t dur, int64_t elapsed) {
  int64_t maxw, temp, current, minl;
  if (!wdraw_before_ok(supply, last, pct, dur, elapsed)) return 0;
  if (last == 0) return 0;
  maxw = (supply * pct) / FOUR;
  temp = (maxw * elapsed) / dur;
  current = last > temp ? last - temp : 0;
  minl = supply - maxw;
  return minl > current ? minl : current;
}

static int64_t wdraw_after_ok(int64_t supply, int64_t newl, int64_t pct,
                              int64_t base) {
  if (supply < 0 || newl < 0 || base < 0 || !pct_ok(pct)) return 0;
  return umul_ok(supply, pct);
}

static int64_t wdraw_after(int64_t supply, int64_t newl, int64_t pct,
                           int64_t base) {
  int64_t minl;
  if (!wdraw_after_ok(supply, newl, pct, base)) return 0;
  if (supply < base) return 0;
  minl = supply - ((supply * pct) / FOUR);
  return minl > newl ? minl : newl;
}

static int64_t borrow_before_ok(int64_t borrow, int64_t last, int64_t pct,
                                int64_t dur, int64_t elapsed, int64_t base,
                                int64_t hard) {
  int64_t maxe, expn;
  if (borrow < 0 || last < 0 || elapsed < 0 || base < 0 || hard < 0 ||
      dur <= 0 || !pct_ok(pct) || !umul_ok(borrow, pct))
    return 0;
  maxe = (borrow * pct) / FOUR;
  if (borrow > I64MAX - maxe) return 0;
  if (!umul_ok(maxe, elapsed)) return 0;
  expn = (maxe * elapsed) / dur;
  return last <= I64MAX - expn;
}

static int64_t borrow_before(int64_t borrow, int64_t last, int64_t pct,
                             int64_t dur, int64_t elapsed, int64_t base,
                             int64_t hard) {
  int64_t maxe, maxx, current;
  if (!borrow_before_ok(borrow, last, pct, dur, elapsed, base, hard)) return 0;
  maxe = (borrow * pct) / FOUR;
  maxx = borrow + maxe;
  current = ((maxe * elapsed) / dur) + last;
  if (current > maxx) current = maxx;
  if (current < base) return base;
  if (current > hard) return hard;
  return current;
}

static int64_t borrow_after_ok(int64_t borrow, int64_t newl, int64_t pct,
                               int64_t base, int64_t hard) {
  int64_t extra;
  if (borrow < 0 || newl < 0 || base < 0 || hard < 0 || !pct_ok(pct) ||
      !umul_ok(borrow, pct))
    return 0;
  extra = (borrow * pct) / FOUR;
  return borrow <= I64MAX - extra;
}

static int64_t borrow_after(int64_t borrow, int64_t newl, int64_t pct,
                            int64_t base, int64_t hard) {
  int64_t extra, fully;
  if (!borrow_after_ok(borrow, newl, pct, base, hard)) return 0;
  extra = (borrow * pct) / FOUR;
  fully = borrow + extra;
  if (fully < base) return base;
  if (fully > hard) fully = hard;
  return newl > fully ? fully : newl;
}

static int64_t recon_wdraw(int64_t supply, int64_t last, int64_t pct,
                           int64_t dur) {
  if (!wdraw_before_ok(supply, last, pct, dur, dur)) return 0;
  if (last == 0) return 1;
  return wdraw_before(supply, last, pct, dur, dur) ==
         (supply - ((supply * pct) / FOUR));
}

static int64_t recon_borrow(int64_t borrow, int64_t last, int64_t pct,
                            int64_t dur, int64_t base, int64_t hard) {
  int64_t extra, want;
  if (!borrow_before_ok(borrow, last, pct, dur, dur, base, hard)) return 0;
  extra = (borrow * pct) / FOUR;
  want = borrow + extra;
  if (want < base) want = base;
  if (want > hard) want = hard;
  return borrow_before(borrow, last, pct, dur, dur, base, hard) == want;
}

static int selftest(void) {
  if (FOUR != 10000 || HOSTX64 != 64 || I64MAX <= 0) return 1;
  if (wdraw_before(1000000, 0, 1000, 100, 60) != 0) return 1;
  if (wdraw_before(1000000, 1000000, 1000, 100, 60) != 940000) return 1;
  if (wdraw_before(1000000, 1000000, 1000, 100, 100) != 900000) return 1;
  if (wdraw_before(1000000, 1000000, 1000, 100, 1000) != 900000) return 1;
  if (wdraw_before(1000000, 1000000, 5000, 100, 50) != 750000) return 1;
  if (wdraw_after(500000, 940000, 1000, 1000000) != 0) return 1;
  if (wdraw_after(2000000, 940000, 1000, 100000) != 1800000) return 1;
  if (wdraw_after(1000000, 940000, 1000, 100000) != 940000) return 1;
  if (wdraw_after(8000, 0, 2500, 1) != 6000) return 1;
  if (borrow_before(500000, 500000, 1000, 100, 60, 100000, 5000000) != 530000)
    return 1;
  if (borrow_before(500000, 500000, 1000, 100, 1000, 100000, 5000000) != 550000)
    return 1;
  if (borrow_before(0, 0, 1000, 100, 1000, 100000, 5000000) != 100000) return 1;
  if (borrow_before(4900000, 4900000, 1000, 100, 100, 100000, 5000000) !=
      5000000)
    return 1;
  if (borrow_after(100000, 530000, 1000, 50000, 5000000) != 110000) return 1;
  if (borrow_after(0, 0, 1000, 100000, 5000000) != 100000) return 1;
  if (borrow_after(600000, 530000, 1000, 100000, 5000000) != 530000) return 1;
  if (wdraw_before(10000, 10000, 30, 100, 100) != 9970) return 1;
  if (wdraw_before(9999, 9999, 1, 100, 100) != 9999) return 1;
  if (wdraw_before_ok(1000000, 1000000, 1000, 0, 60) != 0) return 1;
  if (wdraw_before_ok(1000000, 1000000, 10001, 100, 60) != 0) return 1;
  if (umul_ok(WAD, 10000) != 0 || umul_ok_i128(WAD, 10000) != 0) return 1;
  if (umul_ok(1000, 1000) != umul_ok_i128(1000, 1000)) return 1;
  if (recon_wdraw(1000000, 1000000, 1000, 100) != 1) return 1;
  if (recon_borrow(500000, 500000, 1000, 100, 100000, 5000000) != 1) return 1;
  if (recon_borrow(0, 0, 1000, 100, 100000, 5000000) != 1) return 1;
  if (max_withdrawable(1000000, 1000) != 100000) return 1;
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
  if (strcmp(kind, "i64_max") == 0)
    out = I64MAX;
  else if (strcmp(kind, "four") == 0)
    out = FOUR;
  else if (strcmp(kind, "host_x64") == 0)
    out = HOSTX64;
  else if (strcmp(kind, "umul_ok") == 0)
    out = use_i128 ? umul_ok_i128(a[0], a[1]) : umul_ok(a[0], a[1]);
  else if (strcmp(kind, "pct_ok") == 0)
    out = pct_ok(a[0]);
  else if (strcmp(kind, "max_withdrawable") == 0)
    out = max_withdrawable(a[0], a[1]);
  else if (strcmp(kind, "wdraw_before_ok") == 0)
    out = wdraw_before_ok(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "wdraw_before") == 0)
    out = wdraw_before(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "wdraw_after_ok") == 0)
    out = wdraw_after_ok(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "wdraw_after") == 0)
    out = wdraw_after(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "borrow_before_ok") == 0)
    out = borrow_before_ok(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  else if (strcmp(kind, "borrow_before") == 0)
    out = borrow_before(a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  else if (strcmp(kind, "borrow_after_ok") == 0)
    out = borrow_after_ok(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "borrow_after") == 0)
    out = borrow_after(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "recon_wdraw") == 0)
    out = recon_wdraw(a[0], a[1], a[2], a[3]);
  else if (strcmp(kind, "recon_borrow") == 0)
    out = recon_borrow(a[0], a[1], a[2], a[3], a[4], a[5]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
