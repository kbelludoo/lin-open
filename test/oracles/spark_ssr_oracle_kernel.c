/*
 * Pointer-free C11 kernel of Spark/Sky SSROracleBase APR + linear/binomial chi.
 * Eligible for lin_from_c (no pointers, no record types, no float, no goto, no wide int).
 * Original C; does not copy SSROracleBase.sol (hash-pinned elsewhere).
 * chi, ssr, rho and timestamp are arguments; host-width RAY, calendar
 * duration literals, wrap-on-underflow and packed storage are not called.
 */
int ssr_u_lt(int a, int b) {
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

int ssr_add_ok(int x, int y) {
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
  if (ssr_u_lt(z, x) == 1) {
    return 0;
  }
  return 1;
}

int ssr_sub_ok(int x, int y) {
  if (x < 0) {
    return 0;
  }
  if (y < 0) {
    return 0;
  }
  if (ssr_u_lt(x, y) == 1) {
    return 0;
  }
  return 1;
}

int ssr_mul_ok(int x, int y) {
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

int ssr_add(int x, int y) {
  if (ssr_add_ok(x, y) == 0) {
    return 0;
  }
  return x + y;
}

int ssr_sub(int x, int y) {
  if (ssr_sub_ok(x, y) == 0) {
    return 0;
  }
  return x - y;
}

int ssr_mul(int x, int y) {
  if (ssr_mul_ok(x, y) == 0) {
    return 0;
  }
  return x * y;
}

int ssr_div(int a, int d) {
  if (d <= 0) {
    return 0;
  }
  if (a < 0) {
    return 0;
  }
  return a / d;
}

int ssr_ray(void) {
  return 1000000000;
}

int ssr_year(void) {
  return 365;
}

int ssr_apr(int ssr) {
  int rate;
  if (ssr_u_lt(ssr, ssr_ray()) == 1) {
    return 0;
  }
  if (ssr_sub_ok(ssr, ssr_ray()) == 0) {
    return 0;
  }
  rate = ssr - ssr_ray();
  if (ssr_mul_ok(rate, ssr_year()) == 0) {
    return 0;
  }
  return rate * ssr_year();
}

int ssr_linear(int chi, int ssr, int duration) {
  int rate;
  int acc;
  if (chi <= 0) {
    return 0;
  }
  if (ssr_u_lt(ssr, ssr_ray()) == 1) {
    return 0;
  }
  if (duration < 0) {
    return 0;
  }
  if (ssr_sub_ok(ssr, ssr_ray()) == 0) {
    return 0;
  }
  rate = ssr - ssr_ray();
  if (ssr_mul_ok(rate, duration) == 0) {
    return 0;
  }
  acc = rate * duration;
  if (ssr_add_ok(acc, ssr_ray()) == 0) {
    return 0;
  }
  acc = acc + ssr_ray();
  if (ssr_mul_ok(acc, chi) == 0) {
    return 0;
  }
  return ssr_div(acc * chi, ssr_ray());
}

int ssr_binomial(int chi, int ssr, int duration) {
  int rate;
  int exp;
  int exp1;
  int exp2;
  int base2;
  int base3;
  int t2;
  int t3;
  int second;
  int third;
  int acc;
  int nxt;
  if (chi <= 0) {
    return 0;
  }
  if (ssr_u_lt(ssr, ssr_ray()) == 1) {
    return 0;
  }
  if (duration < 0) {
    return 0;
  }
  if (duration == 0) {
    return chi;
  }
  if (ssr_sub_ok(ssr, ssr_ray()) == 0) {
    return 0;
  }
  rate = ssr - ssr_ray();
  exp = duration;
  if (ssr_sub_ok(exp, 1) == 0) {
    return 0;
  }
  exp1 = exp - 1;
  exp2 = 0;
  if (ssr_u_lt(2, exp) == 1) {
    if (ssr_sub_ok(exp, 2) == 0) {
      return 0;
    }
    exp2 = exp - 2;
  }
  if (ssr_mul_ok(rate, rate) == 0) {
    return 0;
  }
  base2 = ssr_div(rate * rate, ssr_ray());
  if (ssr_mul_ok(base2, rate) == 0) {
    return 0;
  }
  base3 = ssr_div(base2 * rate, ssr_ray());
  if (ssr_mul_ok(exp, exp1) == 0) {
    return 0;
  }
  t2 = exp * exp1;
  if (ssr_mul_ok(t2, base2) == 0) {
    return 0;
  }
  second = ssr_div(t2 * base2, 2);
  if (ssr_mul_ok(t2, exp2) == 0) {
    return 0;
  }
  t3 = t2 * exp2;
  if (ssr_mul_ok(t3, base3) == 0) {
    return 0;
  }
  third = ssr_div(t3 * base3, 6);
  if (ssr_mul_ok(rate, exp) == 0) {
    return 0;
  }
  acc = ssr_ray();
  nxt = ssr_add(acc, rate * exp);
  if (nxt == 0) {
    if (acc != 0) {
      return 0;
    }
  }
  acc = nxt;
  nxt = ssr_add(acc, second);
  if (nxt == 0) {
    if (second != 0) {
      return 0;
    }
  }
  acc = nxt;
  nxt = ssr_add(acc, third);
  if (nxt == 0) {
    if (third != 0) {
      return 0;
    }
  }
  acc = nxt;
  if (ssr_mul_ok(chi, acc) == 0) {
    return 0;
  }
  return ssr_div(chi * acc, ssr_ray());
}

int ssr_conv_linear(int chi, int ssr, int rho, int ts) {
  if (chi <= 0) {
    return 0;
  }
  if (rho < 0) {
    return 0;
  }
  if (ts < 0) {
    return 0;
  }
  if (ts == rho) {
    return chi;
  }
  if (ssr_u_lt(ts, rho) == 1) {
    return 0;
  }
  return ssr_linear(chi, ssr, ssr_sub(ts, rho));
}

int ssr_conv_binomial(int chi, int ssr, int rho, int ts) {
  if (chi <= 0) {
    return 0;
  }
  if (rho < 0) {
    return 0;
  }
  if (ts < 0) {
    return 0;
  }
  if (ts == rho) {
    return chi;
  }
  if (ssr_u_lt(ts, rho) == 1) {
    return 0;
  }
  return ssr_binomial(chi, ssr, ssr_sub(ts, rho));
}
