/*
 * Pointer-free C11 kernel of LFJ Liquidity Book PairParameterHelper leftover:
 * BASIS=10000, MASK16=65535, MASK20=1048575, MASK24=16777215.
 * Eligible for lin_from_c (no pointers, no record types, no float, no host
 * digest keys or 128-bit types). Original C; does not copy the upstream
 * Solidity (hash-pinned elsewhere). Packed-word encoding, wide host ints,
 * wrapping products and ten-billion base-fee scale are not called.
 */
int lfpp_i64_max(void) {
  return 9223372036854775807;
}

int lfpp_basis(void) {
  return 10000;
}

int lfpp_mask16(void) {
  return 65535;
}

int lfpp_mask20(void) {
  return 1048575;
}

int lfpp_mask24(void) {
  return 16777215;
}

int lfpp_mask12(void) {
  return 4095;
}

int lfpp_max_ps(void) {
  return 2500;
}

int lfpp_id_ok(int id) {
  if (id < 0) {
    return 0;
  }
  if (id > lfpp_mask24()) {
    return 0;
  }
  return 1;
}

int lfpp_vol_ok(int v) {
  if (v < 0) {
    return 0;
  }
  if (v > lfpp_mask20()) {
    return 0;
  }
  return 1;
}

int lfpp_step_ok(int s) {
  if (s < 0) {
    return 0;
  }
  if (s > lfpp_mask16()) {
    return 0;
  }
  return 1;
}

int lfpp_red_ok(int r) {
  if (r < 0) {
    return 0;
  }
  if (r > lfpp_basis()) {
    return 0;
  }
  return 1;
}

int lfpp_vfc_ok(int v) {
  if (v < 0) {
    return 0;
  }
  if (v > lfpp_mask24()) {
    return 0;
  }
  return 1;
}

int lfpp_static_ok(int filter, int decay, int reduction, int ps, int maxv) {
  if (filter < 0) {
    return 0;
  }
  if (decay < 0) {
    return 0;
  }
  if (filter > decay) {
    return 0;
  }
  if (decay > lfpp_mask12()) {
    return 0;
  }
  if (lfpp_red_ok(reduction) == 0) {
    return 0;
  }
  if (ps < 0) {
    return 0;
  }
  if (ps > lfpp_max_ps()) {
    return 0;
  }
  if (lfpp_vol_ok(maxv) == 0) {
    return 0;
  }
  return 1;
}

int lfpp_get_delta(int id, int active) {
  if (lfpp_id_ok(id) == 0) {
    return 0;
  }
  if (lfpp_id_ok(active) == 0) {
    return 0;
  }
  if (active > id) {
    return active - id;
  }
  return id - active;
}

int lfpp_vol_ref(int vol_acc, int reduction) {
  if (lfpp_vol_ok(vol_acc) == 0) {
    return 0;
  }
  if (lfpp_red_ok(reduction) == 0) {
    return 0;
  }
  if (reduction == 0) {
    return 0;
  }
  if (vol_acc == 0) {
    return 0;
  }
  if (vol_acc > lfpp_i64_max() / reduction) {
    return 0;
  }
  return (vol_acc * reduction) / lfpp_basis();
}

int lfpp_vol_ref_rem(int vol_acc, int reduction) {
  int prod;
  int q;
  if (lfpp_vol_ok(vol_acc) == 0) {
    return 0;
  }
  if (lfpp_red_ok(reduction) == 0) {
    return 0;
  }
  if (reduction == 0) {
    return 0;
  }
  if (vol_acc == 0) {
    return 0;
  }
  if (vol_acc > lfpp_i64_max() / reduction) {
    return 0;
  }
  prod = vol_acc * reduction;
  q = prod / lfpp_basis();
  return prod - q * lfpp_basis();
}

int lfpp_vol_acc(int vol_ref, int id_ref, int active, int maxv) {
  int d;
  int add;
  int acc;
  if (lfpp_vol_ok(vol_ref) == 0) {
    return 0;
  }
  if (lfpp_id_ok(id_ref) == 0) {
    return 0;
  }
  if (lfpp_id_ok(active) == 0) {
    return 0;
  }
  if (lfpp_vol_ok(maxv) == 0) {
    return 0;
  }
  d = lfpp_get_delta(id_ref, active);
  if (d > 0) {
    if (d > lfpp_i64_max() / lfpp_basis()) {
      return 0;
    }
  }
  add = d * lfpp_basis();
  if (vol_ref > lfpp_i64_max() - add) {
    return 0;
  }
  acc = vol_ref + add;
  if (acc > maxv) {
    return maxv;
  }
  return acc;
}

int lfpp_base_fee(int base_factor, int bin_step) {
  if (lfpp_step_ok(base_factor) == 0) {
    return 0;
  }
  if (lfpp_step_ok(bin_step) == 0) {
    return 0;
  }
  if (base_factor == 0) {
    return 0;
  }
  if (bin_step == 0) {
    return 0;
  }
  if (base_factor > lfpp_i64_max() / bin_step) {
    return 0;
  }
  return base_factor * bin_step;
}

int lfpp_var_fee(int vol_acc, int bin_step, int vfc) {
  int prod;
  int sq;
  int num;
  if (lfpp_vol_ok(vol_acc) == 0) {
    return 0;
  }
  if (lfpp_step_ok(bin_step) == 0) {
    return 0;
  }
  if (lfpp_vfc_ok(vfc) == 0) {
    return 0;
  }
  if (vfc == 0) {
    return 0;
  }
  if (vol_acc == 0) {
    return 0;
  }
  if (bin_step == 0) {
    return 0;
  }
  if (vol_acc > lfpp_i64_max() / bin_step) {
    return 0;
  }
  prod = vol_acc * bin_step;
  if (prod > lfpp_i64_max() / prod) {
    return 0;
  }
  sq = prod * prod;
  if (vfc > 0) {
    if (sq > lfpp_i64_max() / vfc) {
      return 0;
    }
  }
  num = sq * vfc;
  if (num > lfpp_i64_max() - 99) {
    return 0;
  }
  return (num + 99) / 100;
}

int lfpp_total_fee(int base_factor, int bin_step, int vol_acc, int vfc) {
  int b;
  int v;
  b = lfpp_base_fee(base_factor, bin_step);
  v = lfpp_var_fee(vol_acc, bin_step, vfc);
  if (base_factor > 0) {
    if (bin_step > 0) {
      if (lfpp_step_ok(base_factor) == 1) {
        if (lfpp_step_ok(bin_step) == 1) {
          if (b == 0) {
            return 0;
          }
        }
      }
    }
  }
  if (vfc > 0) {
    if (vol_acc > 0) {
      if (bin_step > 0) {
        if (lfpp_vol_ok(vol_acc) == 1) {
          if (lfpp_vfc_ok(vfc) == 1) {
            if (v == 0) {
              return 0;
            }
          }
        }
      }
    }
  }
  if (b > lfpp_i64_max() - v) {
    return 0;
  }
  return b + v;
}

int lfpp_update_refs(int dt, int filter, int decay) {
  if (dt < 0) {
    return 0;
  }
  if (filter < 0) {
    return 0;
  }
  if (decay < 0) {
    return 0;
  }
  if (filter > decay) {
    return 0;
  }
  if (decay > lfpp_mask12()) {
    return 0;
  }
  if (dt < filter) {
    return 0;
  }
  if (dt < decay) {
    return 1;
  }
  return 2;
}

int lfpp_recon_vol_ref_ok(int vol_acc, int reduction) {
  int q;
  int rem;
  if (vol_acc <= 0) {
    return 0;
  }
  if (lfpp_red_ok(reduction) == 0) {
    return 0;
  }
  if (reduction == 0) {
    return 0;
  }
  if (lfpp_vol_ok(vol_acc) == 0) {
    return 0;
  }
  if (vol_acc > lfpp_i64_max() / reduction) {
    return 0;
  }
  q = lfpp_vol_ref(vol_acc, reduction);
  rem = lfpp_vol_ref_rem(vol_acc, reduction);
  if (q * lfpp_basis() + rem != vol_acc * reduction) {
    return 0;
  }
  return 1;
}

int lfpp_recon_vol_acc_ok(int vol_ref, int id_ref, int active, int maxv) {
  int d;
  int unc;
  int got;
  if (lfpp_vol_ok(vol_ref) == 0) {
    return 0;
  }
  if (lfpp_id_ok(id_ref) == 0) {
    return 0;
  }
  if (lfpp_id_ok(active) == 0) {
    return 0;
  }
  if (lfpp_vol_ok(maxv) == 0) {
    return 0;
  }
  d = lfpp_get_delta(id_ref, active);
  if (d > 0) {
    if (d > lfpp_i64_max() / lfpp_basis()) {
      return 0;
    }
  }
  if (vol_ref > lfpp_i64_max() - d * lfpp_basis()) {
    return 0;
  }
  unc = vol_ref + d * lfpp_basis();
  got = lfpp_vol_acc(vol_ref, id_ref, active, maxv);
  if (unc > maxv) {
    if (got != maxv) {
      return 0;
    }
  }
  if (unc <= maxv) {
    if (got != unc) {
      return 0;
    }
  }
  return 1;
}

int lfpp_recon_total_ok(int base_factor, int bin_step, int vol_acc, int vfc) {
  int b;
  int v;
  int t;
  b = lfpp_base_fee(base_factor, bin_step);
  v = lfpp_var_fee(vol_acc, bin_step, vfc);
  t = lfpp_total_fee(base_factor, bin_step, vol_acc, vfc);
  if (b > lfpp_i64_max() - v) {
    return 0;
  }
  if (t != b + v) {
    return 0;
  }
  return 1;
}
