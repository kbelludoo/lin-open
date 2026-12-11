/*
 * Pointer-free C11 kernel of uint64-scale Maker End snip/skip.
 * Eligible for lin_from_c (no pointers, struct, union, float, goto, wide int).
 * Original C; does not copy end.sol (hash-pinned elsewhere).
 * Parameter names avoid host Vat/Dog/Cat/Clip/Flip SLOADs; those stay arguments.
 */
int lesn_u_lt(int a, int b) {
  if (a < 0) {
    if (b >= 0) {
      return 0;
    }
  }
  if (a >= 0) {
    if (b < 0) {
      return 1;
    }
  }
  if (a < b) {
    return 1;
  }
  return 0;
}

int lesn_add_ok(int x, int y) {
  int z;
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  z = x + y;
  if (z < 0) {
    return 0;
  }
  if (lesn_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int lesn_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (lesn_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int lesn_mul_ok(int x, int y) {
  int z;
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (y == 0) {
    return 1;
  }
  if (x == 0) {
    return 1;
  }
  z = x * y;
  if (z < 0) {
    return 0;
  }
  if (z / y != x) {
    return 0;
  }
  return 1;
}

int lesn_add(int x, int y) {
  if (lesn_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int lesn_sub(int x, int y) {
  if (lesn_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int lesn_mul(int x, int y) {
  if (lesn_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int lesn_art(int tab, int rate) {
  if (tab < 0) {
    return 0;
  }
  if (rate <= 0) {
    return 0;
  }
  return tab / rate;
}

int lesn_snip_ok(int tag, int rate, int tab, int lot, int art_tot) {
  int art;
  if (tag <= 0) {
    return 0;
  }
  if (rate <= 0) {
    return 0;
  }
  if (tab < 0) {
    return 0;
  }
  if (lot < 0) {
    return 0;
  }
  if (art_tot < 0) {
    return 0;
  }
  art = tab / rate;
  if (lesn_add_ok(art_tot, art) == 0) {
    return 0;
  }
  return 1;
}

int lesn_snip_art(int tag, int rate, int tab, int lot, int art_tot) {
  if (lesn_snip_ok(tag, rate, tab, lot, art_tot) == 0) {
    return 0;
  }
  return tab / rate;
}

int lesn_snip_art_next(int tag, int rate, int tab, int lot, int art_tot) {
  if (lesn_snip_ok(tag, rate, tab, lot, art_tot) == 0) {
    return 0;
  }
  return lesn_add(art_tot, tab / rate);
}

int lesn_skip_ok(int tag, int rate, int tab, int lot, int art_tot, int bid) {
  if (bid < 0) {
    return 0;
  }
  return lesn_snip_ok(tag, rate, tab, lot, art_tot);
}

int lesn_skip_art(int tag, int rate, int tab, int lot, int art_tot, int bid) {
  if (lesn_skip_ok(tag, rate, tab, lot, art_tot, bid) == 0) {
    return 0;
  }
  return tab / rate;
}

int lesn_skip_art_next(int tag, int rate, int tab, int lot, int art_tot, int bid) {
  if (lesn_skip_ok(tag, rate, tab, lot, art_tot, bid) == 0) {
    return 0;
  }
  return lesn_add(art_tot, tab / rate);
}

int lesn_skip_bid(int tag, int rate, int tab, int lot, int art_tot, int bid) {
  if (lesn_skip_ok(tag, rate, tab, lot, art_tot, bid) == 0) {
    return 0;
  }
  return bid;
}

int lesn_skip_tab(int tag, int rate, int tab, int lot, int art_tot, int bid) {
  if (lesn_skip_ok(tag, rate, tab, lot, art_tot, bid) == 0) {
    return 0;
  }
  return tab;
}
