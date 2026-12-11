/*
 * Pointer-free C11 kernel of uint64-scale DssLitePsm.file (tin/tout/buf).
 * Eligible for lin_from_c (no pointers, no record types, no float, no goto, no wide int).
 * Original C; does not copy DssLitePsm.sol (hash-pinned elsewhere).
 * Auth/what/data are arguments; host mapping, events, and max-uint are not called.
 */
int psmf_wad(void) { return 1000000000; }

int psmf_halted(void) { return -1; }

int psmf_u_lt(int a, int b) {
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

int psmf_add_ok(int x, int y) {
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
  if (psmf_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int psmf_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (psmf_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int psmf_mul_ok(int x, int y) {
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

int psmf_add(int x, int y) {
  if (psmf_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int psmf_sub(int x, int y) {
  if (psmf_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int psmf_mul(int x, int y) {
  if (psmf_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int psmf_is_halted(int data) {
  if (data == -1) {
    return 1;
  }
  return 0;
}

int psmf_fee_in_range(int data) {
  if (data == -1) {
    return 1;
  }
  if (data < 0) {
    return 0;
  }
  if (data > 1000000000) {
    return 0;
  }
  return 1;
}

int psmf_buf_in_range(int data) {
  if (data < 0) {
    return 0;
  }
  return 1;
}

int psmf_file_ok(int auth, int what, int data) {
  if (auth != 1) {
    return 0;
  }
  if (what == 1) {
    return psmf_fee_in_range(data);
  }
  if (what == 2) {
    return psmf_fee_in_range(data);
  }
  if (what == 3) {
    return psmf_buf_in_range(data);
  }
  return 0;
}

int psmf_tin_next(int auth, int what, int data, int tin_cur) {
  if (psmf_file_ok(auth, what, data) == 0) {
    return 0;
  }
  if (what == 1) {
    return data;
  }
  return tin_cur;
}

int psmf_tout_next(int auth, int what, int data, int tout_cur) {
  if (psmf_file_ok(auth, what, data) == 0) {
    return 0;
  }
  if (what == 2) {
    return data;
  }
  return tout_cur;
}

int psmf_buf_next(int auth, int what, int data, int buf_cur) {
  if (psmf_file_ok(auth, what, data) == 0) {
    return 0;
  }
  if (what == 3) {
    return data;
  }
  return buf_cur;
}
