/*
 * Pointer-free C11 kernel of LFJ Liquidity Book OracleHelper leftover:
 * MAX_SAMPLE_LIFETIME=120, ring length cap=8, 1-based wrap, checked add-mod.
 * Eligible for lin_from_c (no pointers, no record types, no float, no host
 * digest keys or 128-bit types). Original C; does not copy the upstream
 * Solidity (hash-pinned elsewhere). Packed-word encoding, host timestamps,
 * wrapping add-mod and host Yul wrap are not called.
 */
int lfor_i64_max(void) {
  return 9223372036854775807;
}

int lfor_max_life(void) {
  return 120;
}

int lfor_max_len(void) {
  return 8;
}

int lfor_mask16(void) {
  return 65535;
}

int lfor_mask8(void) {
  return 255;
}

int lfor_id_ok(int id) {
  if (id < 1) {
    return 0;
  }
  if (id > lfor_max_len()) {
    return 0;
  }
  return 1;
}

int lfor_len_ok(int length) {
  if (length < 1) {
    return 0;
  }
  if (length > lfor_max_len()) {
    return 0;
  }
  return 1;
}

int lfor_life_ok(int lifetime) {
  if (lifetime < 0) {
    return 0;
  }
  if (lifetime > lfor_mask8()) {
    return 0;
  }
  return 1;
}

int lfor_ts_ok(int t) {
  if (t < 0) {
    return 0;
  }
  return 1;
}

int lfor_slot(int oracle_id) {
  if (lfor_id_ok(oracle_id) == 0) {
    return 0;
  }
  return oracle_id - 1;
}

int lfor_next_id(int oracle_id, int length) {
  int r;
  if (lfor_id_ok(oracle_id) == 0) {
    return 0;
  }
  if (lfor_len_ok(length) == 0) {
    return 0;
  }
  r = oracle_id % length;
  return r + 1;
}

int lfor_addmod(int start, int mid, int length) {
  int s;
  if (lfor_len_ok(length) == 0) {
    return 0;
  }
  if (start < 0) {
    return 0;
  }
  if (mid < 0) {
    return 0;
  }
  if (start > lfor_i64_max() - mid) {
    return 0;
  }
  s = start + mid;
  return s % length;
}

int lfor_mid(int low, int high) {
  if (low < 0) {
    return 0;
  }
  if (high < 0) {
    return 0;
  }
  if (low > high) {
    return 0;
  }
  if (low > lfor_i64_max() - high) {
    return 0;
  }
  return (low + high) / 2;
}

int lfor_active_size(int oracle_id, int sample_len, int stored_len) {
  if (lfor_id_ok(oracle_id) == 0) {
    return 0;
  }
  if (sample_len < 0) {
    return 0;
  }
  if (sample_len > lfor_max_len()) {
    return 0;
  }
  if (stored_len < 0) {
    return 0;
  }
  if (stored_len > lfor_max_len()) {
    return 0;
  }
  if (oracle_id == sample_len) {
    return sample_len;
  }
  if (oracle_id > stored_len) {
    return oracle_id;
  }
  return stored_len;
}

int lfor_last_update(int created, int lifetime) {
  if (lfor_ts_ok(created) == 0) {
    return 0;
  }
  if (lfor_life_ok(lifetime) == 0) {
    return 0;
  }
  if (created > lfor_i64_max() - lifetime) {
    return 0;
  }
  return created + lifetime;
}

int lfor_age(int created, int now) {
  if (lfor_ts_ok(created) == 0) {
    return 0;
  }
  if (lfor_ts_ok(now) == 0) {
    return 0;
  }
  if (now < created) {
    return 0;
  }
  return now - created;
}

int lfor_should_roll(int created, int now) {
  int a;
  if (lfor_ts_ok(created) == 0) {
    return 0;
  }
  if (lfor_ts_ok(now) == 0) {
    return 0;
  }
  if (now < created) {
    return 0;
  }
  a = now - created;
  if (a > lfor_max_life()) {
    return 1;
  }
  return 0;
}

int lfor_too_old(int oldest, int lookup) {
  if (lfor_ts_ok(oldest) == 0) {
    return 0;
  }
  if (lfor_ts_ok(lookup) == 0) {
    return 0;
  }
  if (oldest > lookup) {
    return 1;
  }
  return 0;
}

int lfor_fresh(int last_update, int lookup) {
  if (lfor_ts_ok(last_update) == 0) {
    return 0;
  }
  if (lfor_ts_ok(lookup) == 0) {
    return 0;
  }
  if (last_update <= lookup) {
    return 1;
  }
  return 0;
}

int lfor_w_prev(int next_ts, int lookup) {
  if (lfor_ts_ok(next_ts) == 0) {
    return 0;
  }
  if (lfor_ts_ok(lookup) == 0) {
    return 0;
  }
  if (next_ts < lookup) {
    return 0;
  }
  return next_ts - lookup;
}

int lfor_w_next(int lookup, int prev_ts) {
  if (lfor_ts_ok(lookup) == 0) {
    return 0;
  }
  if (lfor_ts_ok(prev_ts) == 0) {
    return 0;
  }
  if (lookup < prev_ts) {
    return 0;
  }
  return lookup - prev_ts;
}

int lfor_grow_ok(int length, int new_length) {
  if (lfor_len_ok(length) == 0) {
    return 0;
  }
  if (lfor_len_ok(new_length) == 0) {
    return 0;
  }
  if (new_length > length) {
    return 1;
  }
  return 0;
}

int lfor_grow_fill(int oracle_id, int length, int last_len) {
  int size;
  if (lfor_id_ok(oracle_id) == 0) {
    return 0;
  }
  if (lfor_len_ok(length) == 0) {
    return 0;
  }
  if (last_len < 0) {
    return 0;
  }
  if (last_len > lfor_max_len()) {
    return 0;
  }
  if (length == oracle_id) {
    size = length;
  } else {
    size = last_len;
  }
  if (oracle_id > size) {
    return oracle_id;
  }
  return size;
}

int lfor_update_kind(int created, int lifetime, int now) {
  int last;
  if (lfor_ts_ok(created) == 0) {
    return 0;
  }
  if (lfor_life_ok(lifetime) == 0) {
    return 0;
  }
  if (lfor_ts_ok(now) == 0) {
    return 0;
  }
  if (created > lfor_i64_max() - lifetime) {
    return 0;
  }
  last = created + lifetime;
  if (now <= last) {
    return 0;
  }
  if (now < created) {
    return 0;
  }
  if (now - created > lfor_max_life()) {
    return 2;
  }
  return 1;
}

int lfor_update_id(int created, int lifetime, int now, int oracle_id, int length) {
  int k;
  if (lfor_id_ok(oracle_id) == 0) {
    return 0;
  }
  if (lfor_len_ok(length) == 0) {
    return 0;
  }
  k = lfor_update_kind(created, lifetime, now);
  if (k == 0) {
    return oracle_id;
  }
  if (k == 1) {
    return oracle_id;
  }
  if (k == 2) {
    return lfor_next_id(oracle_id, length);
  }
  return 0;
}

int lfor_recon_wrap_ok(int oracle_id, int length) {
  int i;
  int cur;
  if (lfor_id_ok(oracle_id) == 0) {
    return 0;
  }
  if (lfor_len_ok(length) == 0) {
    return 0;
  }
  cur = oracle_id;
  i = 0;
  while (i < length) {
    cur = lfor_next_id(cur, length);
    if (cur < 1) {
      return 0;
    }
    i = i + 1;
  }
  if (cur != oracle_id) {
    return 0;
  }
  return 1;
}

int lfor_recon_addmod_ok(int start, int length) {
  int z;
  int full;
  if (start < 0) {
    return 0;
  }
  if (lfor_len_ok(length) == 0) {
    return 0;
  }
  z = lfor_addmod(start, 0, length);
  full = lfor_addmod(start, length, length);
  if (z != start % length) {
    return 0;
  }
  if (full != start % length) {
    return 0;
  }
  return 1;
}

int lfor_recon_weights_ok(int prev_ts, int lookup, int next_ts) {
  int wp;
  int wn;
  if (lfor_ts_ok(prev_ts) == 0) {
    return 0;
  }
  if (lfor_ts_ok(lookup) == 0) {
    return 0;
  }
  if (lfor_ts_ok(next_ts) == 0) {
    return 0;
  }
  if (lookup < prev_ts) {
    return 0;
  }
  if (next_ts < lookup) {
    return 0;
  }
  if (next_ts < prev_ts) {
    return 0;
  }
  wp = lfor_w_prev(next_ts, lookup);
  wn = lfor_w_next(lookup, prev_ts);
  if (wp > lfor_i64_max() - wn) {
    return 0;
  }
  if (wp + wn != next_ts - prev_ts) {
    return 0;
  }
  return 1;
}

int lfor_recon_last_ok(int created, int lifetime) {
  int last;
  if (lfor_ts_ok(created) == 0) {
    return 0;
  }
  if (lfor_life_ok(lifetime) == 0) {
    return 0;
  }
  last = lfor_last_update(created, lifetime);
  if (created > lfor_i64_max() - lifetime) {
    return 0;
  }
  if (last != created + lifetime) {
    return 0;
  }
  return 1;
}
