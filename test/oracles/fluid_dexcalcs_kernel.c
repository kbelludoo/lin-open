/*
 * Pointer-free C11 kernel of Fluid DexCalcs leftover:
 * i64-scale withdrawal floor and borrow ceiling with FOUR=10000 leftover
 * of 10000, expandPercent leftover of 14-bit 100, expandDuration leftover of
 * 24-bit seconds. Eligible for lin_from_c (no pointers, no record types, no
 * float, no host digest keys or 128-bit types). Original C; does not copy
 * the upstream Solidity (hash-pinned elsewhere). Packed host integers,
 * wide unpack and host clocks are not called.
 */
int fdc_i64_max(void) {
  return 9223372036854775807;
}

int fdc_four(void) {
  return 10000;
}

int fdc_host_x64(void) {
  return 64;
}

int fdc_umul_ok(int a, int b) {
  if (a < 0) {
    return 0;
  }
  if (b < 0) {
    return 0;
  }
  if (b == 0) {
    return 1;
  }
  if (a > 9223372036854775807 / b) {
    return 0;
  }
  return 1;
}

int fdc_pct_ok(int pct) {
  if (pct < 0) {
    return 0;
  }
  if (pct > 10000) {
    return 0;
  }
  return 1;
}

int fdc_max_withdrawable(int supply, int pct) {
  if (supply < 0) {
    return 0;
  }
  if (fdc_pct_ok(pct) == 0) {
    return 0;
  }
  if (fdc_umul_ok(supply, pct) == 0) {
    return 0;
  }
  return (supply * pct) / 10000;
}

int fdc_wdraw_before_ok(int supply, int last, int pct, int dur, int elapsed) {
  int maxw;
  if (last == 0) {
    if (supply < 0) {
      return 0;
    }
    if (last < 0) {
      return 0;
    }
    return 1;
  }
  if (supply < 0) {
    return 0;
  }
  if (last < 0) {
    return 0;
  }
  if (elapsed < 0) {
    return 0;
  }
  if (dur <= 0) {
    return 0;
  }
  if (fdc_pct_ok(pct) == 0) {
    return 0;
  }
  if (fdc_umul_ok(supply, pct) == 0) {
    return 0;
  }
  maxw = (supply * pct) / 10000;
  if (fdc_umul_ok(maxw, elapsed) == 0) {
    return 0;
  }
  return 1;
}

int fdc_wdraw_before(int supply, int last, int pct, int dur, int elapsed) {
  int maxw;
  int temp;
  int current;
  int minl;
  if (fdc_wdraw_before_ok(supply, last, pct, dur, elapsed) == 0) {
    return 0;
  }
  if (last == 0) {
    return 0;
  }
  maxw = (supply * pct) / 10000;
  temp = (maxw * elapsed) / dur;
  if (last > temp) {
    current = last - temp;
  } else {
    current = 0;
  }
  minl = supply - maxw;
  if (minl > current) {
    return minl;
  }
  return current;
}

int fdc_wdraw_after_ok(int supply, int newl, int pct, int base) {
  if (supply < 0) {
    return 0;
  }
  if (newl < 0) {
    return 0;
  }
  if (base < 0) {
    return 0;
  }
  if (fdc_pct_ok(pct) == 0) {
    return 0;
  }
  if (fdc_umul_ok(supply, pct) == 0) {
    return 0;
  }
  return 1;
}

int fdc_wdraw_after(int supply, int newl, int pct, int base) {
  int minl;
  if (fdc_wdraw_after_ok(supply, newl, pct, base) == 0) {
    return 0;
  }
  if (supply < base) {
    return 0;
  }
  minl = supply - ((supply * pct) / 10000);
  if (minl > newl) {
    return minl;
  }
  return newl;
}

int fdc_borrow_before_ok(int borrow, int last, int pct, int dur, int elapsed,
                         int base, int hard) {
  int maxe;
  int expn;
  if (borrow < 0) {
    return 0;
  }
  if (last < 0) {
    return 0;
  }
  if (elapsed < 0) {
    return 0;
  }
  if (base < 0) {
    return 0;
  }
  if (hard < 0) {
    return 0;
  }
  if (dur <= 0) {
    return 0;
  }
  if (fdc_pct_ok(pct) == 0) {
    return 0;
  }
  if (fdc_umul_ok(borrow, pct) == 0) {
    return 0;
  }
  maxe = (borrow * pct) / 10000;
  if (borrow > 9223372036854775807 - maxe) {
    return 0;
  }
  if (fdc_umul_ok(maxe, elapsed) == 0) {
    return 0;
  }
  expn = (maxe * elapsed) / dur;
  if (last > 9223372036854775807 - expn) {
    return 0;
  }
  return 1;
}

int fdc_borrow_before(int borrow, int last, int pct, int dur, int elapsed,
                      int base, int hard) {
  int maxe;
  int maxx;
  int current;
  if (fdc_borrow_before_ok(borrow, last, pct, dur, elapsed, base, hard) == 0) {
    return 0;
  }
  maxe = (borrow * pct) / 10000;
  maxx = borrow + maxe;
  current = ((maxe * elapsed) / dur) + last;
  if (current > maxx) {
    current = maxx;
  }
  if (current < base) {
    return base;
  }
  if (current > hard) {
    return hard;
  }
  return current;
}

int fdc_borrow_after_ok(int borrow, int newl, int pct, int base, int hard) {
  int extra;
  if (borrow < 0) {
    return 0;
  }
  if (newl < 0) {
    return 0;
  }
  if (base < 0) {
    return 0;
  }
  if (hard < 0) {
    return 0;
  }
  if (fdc_pct_ok(pct) == 0) {
    return 0;
  }
  if (fdc_umul_ok(borrow, pct) == 0) {
    return 0;
  }
  extra = (borrow * pct) / 10000;
  if (borrow > 9223372036854775807 - extra) {
    return 0;
  }
  return 1;
}

int fdc_borrow_after(int borrow, int newl, int pct, int base, int hard) {
  int extra;
  int fully;
  if (fdc_borrow_after_ok(borrow, newl, pct, base, hard) == 0) {
    return 0;
  }
  extra = (borrow * pct) / 10000;
  fully = borrow + extra;
  if (fully < base) {
    return base;
  }
  if (fully > hard) {
    fully = hard;
  }
  if (newl > fully) {
    return fully;
  }
  return newl;
}

int fdc_recon_wdraw(int supply, int last, int pct, int dur) {
  if (fdc_wdraw_before_ok(supply, last, pct, dur, dur) == 0) {
    return 0;
  }
  if (last == 0) {
    return 1;
  }
  if (fdc_wdraw_before(supply, last, pct, dur, dur) !=
      (supply - ((supply * pct) / 10000))) {
    return 0;
  }
  return 1;
}

int fdc_recon_borrow(int borrow, int last, int pct, int dur, int base,
                     int hard) {
  int want;
  int extra;
  if (fdc_borrow_before_ok(borrow, last, pct, dur, dur, base, hard) == 0) {
    return 0;
  }
  extra = (borrow * pct) / 10000;
  want = borrow + extra;
  if (want < base) {
    want = base;
  }
  if (want > hard) {
    want = hard;
  }
  if (fdc_borrow_before(borrow, last, pct, dur, dur, base, hard) != want) {
    return 0;
  }
  return 1;
}
