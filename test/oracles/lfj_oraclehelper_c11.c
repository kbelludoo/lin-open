/* Independent C11 oracle for LFJ OracleHelper leftover.
 * Schoolbook int64 plus optional __int128 path for checked sums.
 * Not eligible for lin_from_c (host stdio / __int128). Kernel is the sibling .c.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static const int64_t I64MAX = 9223372036854775807LL;
static const int64_t MAX_LIFE = 120;
static const int64_t MAX_LEN = 8;
static const int64_t MASK16 = 65535;
static const int64_t MASK8 = 255;
static const int64_t WAD = 1000000000000000000LL;

static int64_t id_ok(int64_t id) {
  return id >= 1 && id <= MAX_LEN;
}

static int64_t len_ok(int64_t length) {
  return length >= 1 && length <= MAX_LEN;
}

static int64_t life_ok(int64_t lifetime) {
  return lifetime >= 0 && lifetime <= MASK8;
}

static int64_t ts_ok(int64_t t) {
  return t >= 0;
}

static int64_t slot_of(int64_t oracle_id) {
  if (!id_ok(oracle_id)) return 0;
  return oracle_id - 1;
}

static int64_t next_id(int64_t oracle_id, int64_t length) {
  if (!id_ok(oracle_id) || !len_ok(length)) return 0;
  return (oracle_id % length) + 1;
}

static int64_t addmod_school(int64_t start, int64_t mid, int64_t length) {
  int64_t s;
  if (!len_ok(length) || start < 0 || mid < 0) return 0;
  if (start > I64MAX - mid) return 0;
  s = start + mid;
  return s % length;
}

#ifdef __SIZEOF_INT128__
static int64_t addmod_i128(int64_t start, int64_t mid, int64_t length) {
  __int128 s;
  if (!len_ok(length) || start < 0 || mid < 0) return 0;
  if (start > I64MAX - mid) return 0;
  s = (__int128)start + (__int128)mid;
  return (int64_t)(s % (__int128)length);
}
#else
static int64_t addmod_i128(int64_t start, int64_t mid, int64_t length) {
  return addmod_school(start, mid, length);
}
#endif

static int64_t mid_of(int64_t low, int64_t high) {
  if (low < 0 || high < 0 || low > high) return 0;
  if (low > I64MAX - high) return 0;
  return (low + high) / 2;
}

#ifdef __SIZEOF_INT128__
static int64_t mid_i128(int64_t low, int64_t high) {
  __int128 s;
  if (low < 0 || high < 0 || low > high) return 0;
  if (low > I64MAX - high) return 0;
  s = (__int128)low + (__int128)high;
  return (int64_t)(s / 2);
}
#else
static int64_t mid_i128(int64_t low, int64_t high) {
  return mid_of(low, high);
}
#endif

static int64_t active_size(int64_t oracle_id, int64_t sample_len, int64_t stored_len) {
  if (!id_ok(oracle_id) || sample_len < 0 || sample_len > MAX_LEN) return 0;
  if (stored_len < 0 || stored_len > MAX_LEN) return 0;
  if (oracle_id == sample_len) return sample_len;
  return oracle_id > stored_len ? oracle_id : stored_len;
}

static int64_t last_update(int64_t created, int64_t lifetime) {
  if (!ts_ok(created) || !life_ok(lifetime)) return 0;
  if (created > I64MAX - lifetime) return 0;
  return created + lifetime;
}

#ifdef __SIZEOF_INT128__
static int64_t last_update_i128(int64_t created, int64_t lifetime) {
  __int128 s;
  if (!ts_ok(created) || !life_ok(lifetime)) return 0;
  if (created > I64MAX - lifetime) return 0;
  s = (__int128)created + (__int128)lifetime;
  if (s > (__int128)I64MAX) return 0;
  return (int64_t)s;
}
#else
static int64_t last_update_i128(int64_t created, int64_t lifetime) {
  return last_update(created, lifetime);
}
#endif

static int64_t age_of(int64_t created, int64_t now) {
  if (!ts_ok(created) || !ts_ok(now) || now < created) return 0;
  return now - created;
}

static int64_t should_roll(int64_t created, int64_t now) {
  int64_t a;
  if (!ts_ok(created) || !ts_ok(now) || now < created) return 0;
  a = now - created;
  return a > MAX_LIFE ? 1 : 0;
}

static int64_t too_old(int64_t oldest, int64_t lookup) {
  if (!ts_ok(oldest) || !ts_ok(lookup)) return 0;
  return oldest > lookup ? 1 : 0;
}

static int64_t fresh_of(int64_t last, int64_t lookup) {
  if (!ts_ok(last) || !ts_ok(lookup)) return 0;
  return last <= lookup ? 1 : 0;
}

static int64_t w_prev(int64_t next_ts, int64_t lookup) {
  if (!ts_ok(next_ts) || !ts_ok(lookup) || next_ts < lookup) return 0;
  return next_ts - lookup;
}

static int64_t w_next(int64_t lookup, int64_t prev_ts) {
  if (!ts_ok(lookup) || !ts_ok(prev_ts) || lookup < prev_ts) return 0;
  return lookup - prev_ts;
}

static int64_t grow_ok(int64_t length, int64_t new_length) {
  if (!len_ok(length) || !len_ok(new_length)) return 0;
  return new_length > length ? 1 : 0;
}

static int64_t grow_fill(int64_t oracle_id, int64_t length, int64_t last_len) {
  int64_t size;
  if (!id_ok(oracle_id) || !len_ok(length) || last_len < 0 || last_len > MAX_LEN) return 0;
  size = length == oracle_id ? length : last_len;
  return oracle_id > size ? oracle_id : size;
}

static int64_t update_kind(int64_t created, int64_t lifetime, int64_t now) {
  int64_t last;
  if (!ts_ok(created) || !life_ok(lifetime) || !ts_ok(now)) return 0;
  if (created > I64MAX - lifetime) return 0;
  last = created + lifetime;
  if (now <= last) return 0;
  if (now < created) return 0;
  if (now - created > MAX_LIFE) return 2;
  return 1;
}

static int64_t update_id(int64_t created, int64_t lifetime, int64_t now, int64_t oracle_id, int64_t length) {
  int64_t k;
  if (!id_ok(oracle_id) || !len_ok(length)) return 0;
  k = update_kind(created, lifetime, now);
  if (k == 0 || k == 1) return oracle_id;
  if (k == 2) return next_id(oracle_id, length);
  return 0;
}

static int64_t recon_wrap_ok(int64_t oracle_id, int64_t length) {
  int64_t i;
  int64_t cur;
  if (!id_ok(oracle_id) || !len_ok(length)) return 0;
  cur = oracle_id;
  for (i = 0; i < length; i++) {
    cur = next_id(cur, length);
    if (cur < 1) return 0;
  }
  return cur == oracle_id;
}

static int64_t recon_addmod_ok(int64_t start, int64_t length) {
  int64_t z;
  int64_t full;
  if (start < 0 || !len_ok(length)) return 0;
  z = addmod_school(start, 0, length);
  full = addmod_school(start, length, length);
  return z == start % length && full == start % length;
}

static int64_t recon_weights_ok(int64_t prev_ts, int64_t lookup, int64_t next_ts) {
  int64_t wp;
  int64_t wn;
  if (!ts_ok(prev_ts) || !ts_ok(lookup) || !ts_ok(next_ts)) return 0;
  if (lookup < prev_ts || next_ts < lookup || next_ts < prev_ts) return 0;
  wp = w_prev(next_ts, lookup);
  wn = w_next(lookup, prev_ts);
  if (wp > I64MAX - wn) return 0;
  return wp + wn == next_ts - prev_ts;
}

static int64_t recon_last_ok(int64_t created, int64_t lifetime) {
  int64_t last;
  if (!ts_ok(created) || !life_ok(lifetime)) return 0;
  last = last_update(created, lifetime);
  if (created > I64MAX - lifetime) return 0;
  return last == created + lifetime;
}

static int selftest(void) {
  if (slot_of(1) != 0) return 1;
  if (slot_of(4) != 3) return 1;
  if (next_id(1, 4) != 2) return 1;
  if (next_id(3, 4) != 4) return 1;
  if (next_id(4, 4) != 1) return 1;
  if (addmod_school(1, 0, 4) != 1) return 1;
  if (addmod_school(1, 1, 4) != 2) return 1;
  if (addmod_school(1, 3, 4) != 0) return 1;
  if (addmod_i128(1, 3, 4) != 0) return 1;
  if (mid_of(0, 3) != 1) return 1;
  if (mid_of(0, 4) != 2) return 1;
  if (mid_i128(0, 4) != 2) return 1;
  if (active_size(3, 3, 8) != 3) return 1;
  if (active_size(3, 8, 4) != 4) return 1;
  if (active_size(5, 8, 4) != 5) return 1;
  if (last_update(1000, 30) != 1030) return 1;
  if (last_update_i128(1000, 30) != 1030) return 1;
  if (age_of(1000, 1120) != 120) return 1;
  if (age_of(1000, 1121) != 121) return 1;
  if (should_roll(1000, 1120) != 0) return 1;
  if (should_roll(1000, 1121) != 1) return 1;
  if (too_old(100, 99) != 1) return 1;
  if (too_old(100, 100) != 0) return 1;
  if (fresh_of(1030, 1030) != 1) return 1;
  if (fresh_of(1030, 1029) != 0) return 1;
  if (w_prev(1100, 1050) != 50) return 1;
  if (w_next(1050, 1000) != 50) return 1;
  if (grow_ok(4, 8) != 1) return 1;
  if (grow_ok(8, 8) != 0) return 1;
  if (grow_fill(3, 8, 4) != 4) return 1;
  if (grow_fill(5, 8, 4) != 5) return 1;
  if (grow_fill(3, 3, 8) != 3) return 1;
  if (update_kind(1000, 30, 1030) != 0) return 1;
  if (update_kind(1000, 30, 1031) != 1) return 1;
  if (update_kind(1000, 30, 1121) != 2) return 1;
  if (update_id(1000, 30, 1121, 4, 4) != 1) return 1;
  if (update_id(1000, 30, 1121, 1, 4) != 2) return 1;
  if (recon_wrap_ok(1, 4) != 1) return 1;
  if (recon_wrap_ok(4, 4) != 1) return 1;
  if (recon_addmod_ok(1, 4) != 1) return 1;
  if (recon_weights_ok(1000, 1050, 1100) != 1) return 1;
  if (recon_last_ok(1000, 30) != 1) return 1;
  if (id_ok(65535) != 0) return 1;
  if (next_id(0, 4) != 0) return 1;
  if (addmod_school(1, 0, 0) != 0) return 1;
  if (life_ok(256) != 0) return 1;
  if (age_of(1000, 999) != 0) return 1;
  if (w_prev(1000, 1100) != 0) return 1;
  if (too_old(-1, 100) != 0) return 1;
  if (grow_ok(4, 9) != 0) return 1;
  if (addmod_school(1, 0, WAD) != 0) return 1;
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
  else if (strcmp(kind, "max_life") == 0) out = MAX_LIFE;
  else if (strcmp(kind, "max_len") == 0) out = MAX_LEN;
  else if (strcmp(kind, "mask16") == 0) out = MASK16;
  else if (strcmp(kind, "mask8") == 0) out = MASK8;
  else if (strcmp(kind, "id_ok") == 0) out = id_ok(a[0]);
  else if (strcmp(kind, "len_ok") == 0) out = len_ok(a[0]);
  else if (strcmp(kind, "life_ok") == 0) out = life_ok(a[0]);
  else if (strcmp(kind, "ts_ok") == 0) out = ts_ok(a[0]);
  else if (strcmp(kind, "slot") == 0) out = slot_of(a[0]);
  else if (strcmp(kind, "next_id") == 0) out = next_id(a[0], a[1]);
  else if (strcmp(kind, "addmod") == 0)
    out = use_i128 ? addmod_i128(a[0], a[1], a[2]) : addmod_school(a[0], a[1], a[2]);
  else if (strcmp(kind, "mid") == 0)
    out = use_i128 ? mid_i128(a[0], a[1]) : mid_of(a[0], a[1]);
  else if (strcmp(kind, "active_size") == 0) out = active_size(a[0], a[1], a[2]);
  else if (strcmp(kind, "last_update") == 0)
    out = use_i128 ? last_update_i128(a[0], a[1]) : last_update(a[0], a[1]);
  else if (strcmp(kind, "age") == 0) out = age_of(a[0], a[1]);
  else if (strcmp(kind, "should_roll") == 0) out = should_roll(a[0], a[1]);
  else if (strcmp(kind, "too_old") == 0) out = too_old(a[0], a[1]);
  else if (strcmp(kind, "fresh") == 0) out = fresh_of(a[0], a[1]);
  else if (strcmp(kind, "w_prev") == 0) out = w_prev(a[0], a[1]);
  else if (strcmp(kind, "w_next") == 0) out = w_next(a[0], a[1]);
  else if (strcmp(kind, "grow_ok") == 0) out = grow_ok(a[0], a[1]);
  else if (strcmp(kind, "grow_fill") == 0) out = grow_fill(a[0], a[1], a[2]);
  else if (strcmp(kind, "update_kind") == 0) out = update_kind(a[0], a[1], a[2]);
  else if (strcmp(kind, "update_id") == 0) out = update_id(a[0], a[1], a[2], a[3], a[4]);
  else if (strcmp(kind, "recon_wrap_ok") == 0) out = recon_wrap_ok(a[0], a[1]);
  else if (strcmp(kind, "recon_addmod_ok") == 0) out = recon_addmod_ok(a[0], a[1]);
  else if (strcmp(kind, "recon_weights_ok") == 0) out = recon_weights_ok(a[0], a[1], a[2]);
  else if (strcmp(kind, "recon_last_ok") == 0) out = recon_last_ok(a[0], a[1]);
  else {
    fprintf(stderr, "unknown kind %s\n", kind);
    return 2;
  }
  printf("%lld\n", (long long)out);
  return 0;
}
