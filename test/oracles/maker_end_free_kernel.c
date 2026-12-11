/*
 * Pointer-free C11 kernel of MakerDAO End.free leftover ink.
 * Eligible for lin_from_c (no pointers, no record types, no float, no goto, no wide int).
 * Original C; does not copy end.sol (hash-pinned elsewhere).
 * live, ink and art are arguments; host urn lookup and grab are not called.
 */
int lefr_wad(void) { return 1000000; }

int lefr_u_lt(int a, int b) {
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

int lefr_add_ok(int x, int y) {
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
  if (lefr_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int lefr_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (lefr_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int lefr_mul_ok(int x, int y) {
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

int lefr_add(int x, int y) {
  if (lefr_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int lefr_sub(int x, int y) {
  if (lefr_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int lefr_mul(int x, int y) {
  if (lefr_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int lefr_ok(int live, int ink, int art) {
  if (live != 0) {
    return 0;
  }
  if (art != 0) {
    return 0;
  }
  if (ink < 0) {
    return 0;
  }
  return 1;
}

int lefr_ink(int live, int ink, int art) {
  if (lefr_ok(live, ink, art) == 0) {
    return 0;
  }
  return ink;
}

int lefr_dink(int live, int ink, int art) {
  if (lefr_ok(live, ink, art) == 0) {
    return 0;
  }
  return 0 - ink;
}

int lefr_dart(int live, int ink, int art) {
  if (lefr_ok(live, ink, art) == 0) {
    return 0;
  }
  return 0;
}
