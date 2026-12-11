/*
 * Pointer-free C11 kernel of Chainlink OCR OffchainAggregator median.
 * Eligible for lin_from_c (no pointers, no record types, no float, no goto, no wide int).
 * Original C; does not copy OffchainAggregator.sol (hash-pinned elsewhere).
 * Observations, threshold, minAnswer and maxAnswer are arguments;
 * host report signatures and digest checks are not called.
 */
int oag_u_lt(int a, int b) {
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

int oag_add_ok(int x, int y) {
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
  if (oag_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int oag_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (oag_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int oag_mul_ok(int x, int y) {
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

int oag_add(int x, int y) {
  if (oag_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int oag_sub(int x, int y) {
  if (oag_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int oag_mul(int x, int y) {
  if (oag_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int oag_sorted5(int a, int b, int c, int d, int e) {
  if (a > b) {
    return 0;
  }
  if (b > c) {
    return 0;
  }
  if (c > d) {
    return 0;
  }
  if (d > e) {
    return 0;
  }
  return 1;
}

int oag_sorted4(int a, int b, int c, int d) {
  if (a > b) {
    return 0;
  }
  if (b > c) {
    return 0;
  }
  if (c > d) {
    return 0;
  }
  return 1;
}

int oag_sorted3(int a, int b, int c) {
  if (a > b) {
    return 0;
  }
  if (b > c) {
    return 0;
  }
  return 1;
}

int oag_median5(int a, int b, int c, int d, int e) {
  if (oag_sorted5(a, b, c, d, e) == 0) {
    return 0;
  }
  return c;
}

int oag_median4(int a, int b, int c, int d) {
  if (oag_sorted4(a, b, c, d) == 0) {
    return 0;
  }
  return c;
}

int oag_median3(int a, int b, int c) {
  if (oag_sorted3(a, b, c) == 0) {
    return 0;
  }
  return b;
}

int oag_too_few(int n, int f) {
  int two_f;
  if (n < 0) {
    return 1;
  }
  if (f < 0) {
    return 1;
  }
  if (oag_mul_ok(2, f) == 0) {
    return 1;
  }
  two_f = oag_mul(2, f);
  if (n > two_f) {
    return 0;
  }
  return 1;
}

int oag_in_range(int median, int min_a, int max_a) {
  if (min_a > max_a) {
    return 0;
  }
  if (median < min_a) {
    return 0;
  }
  if (median > max_a) {
    return 0;
  }
  return 1;
}

int oag_ok(int n, int f, int median, int min_a, int max_a) {
  if (f <= 0) {
    return 0;
  }
  if (oag_too_few(n, f) == 1) {
    return 0;
  }
  if (oag_in_range(median, min_a, max_a) == 0) {
    return 0;
  }
  return 1;
}

int oag_transmit5(int a, int b, int c, int d, int e, int f, int min_a, int max_a) {
  if (oag_sorted5(a, b, c, d, e) == 0) {
    return 0;
  }
  if (oag_ok(5, f, c, min_a, max_a) == 0) {
    return 0;
  }
  return c;
}
