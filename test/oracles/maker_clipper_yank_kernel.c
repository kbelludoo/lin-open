/* Pointer-free C kernel: Maker Clipper auction-cancel leftover
 * (experimental 64-bit scale). Eligible for lin_from_c. No pointers, no
 * wide ints, no asm. usr leftover of the liquidated vault as an argument
 * (host uses an auction map). ward leftover of the caller being authorized
 * as an argument (host uses an auth map). tab leftover of remaining debt
 * as an argument (host writes the liquidation accumulator). lot leftover of
 * remaining collateral as an argument (host moves gem to the caller).
 */
int cy_wad(void) {
  return 1000;
}

int cy_ray(void) {
  return 10000;
}

int cy_mul(int a, int b) {
  int q;
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (a == 0) { return 0; }
  if (b == 0) { return 0; }
  q = 9223372036854775807 / b;
  if (a > q) { return 0; }
  return a * b;
}

int cy_add(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (a > 9223372036854775807 - b) { return 0; }
  return a + b;
}

int cy_sub(int a, int b) {
  if (a < 0) { return 0; }
  if (b < 0) { return 0; }
  if (b > a) { return 0; }
  return a - b;
}

int cy_running(int usr) {
  if (usr <= 0) { return 0; }
  if (usr > 65535) { return 0; }
  return 1;
}

int cy_auth_ok(int ward) {
  if (ward < 0) { return 0; }
  if (ward > 65535) { return 0; }
  if (ward != 1) { return 0; }
  return 1;
}

int cy_anyone_ok(void) {
  return 0;
}

int cy_stopped_ok(int stopped) {
  if (stopped < 0) { return 0; }
  if (stopped > 65535) { return 0; }
  return 1;
}

int cy_is_stopped_gate(void) {
  return 0;
}

int cy_kicks_inc(void) {
  return 0;
}

int cy_coin(void) {
  return 0;
}

int cy_done_required(void) {
  return 0;
}

int cy_needs_reset(void) {
  return 0;
}

int cy_flux_to_usr(void) {
  return 0;
}

int cy_flux_to_sender(void) {
  return 1;
}

int cy_digs_tab(int tab) {
  if (tab < 0) { return 0; }
  return tab;
}

int cy_ok(int usr, int ward, int tab, int lot) {
  if (cy_running(usr) == 0) { return 0; }
  if (cy_auth_ok(ward) == 0) { return 0; }
  if (tab < 0) { return 0; }
  if (lot < 0) { return 0; }
  return 1;
}

int cy_next_usr(int usr, int ward, int tab, int lot) {
  if (cy_ok(usr, ward, tab, lot) == 0) { return 0; }
  return 0;
}

int cy_next_tab(int usr, int ward, int tab, int lot) {
  if (cy_ok(usr, ward, tab, lot) == 0) { return 0; }
  return 0;
}

int cy_next_lot(int usr, int ward, int tab, int lot) {
  if (cy_ok(usr, ward, tab, lot) == 0) { return 0; }
  return 0;
}

int cy_same_id(int id) {
  if (id <= 0) { return 0; }
  if (id > 65535) { return 0; }
  return id;
}

int cy_recon(void) {
  if (cy_running(0) != 0) { return 0; }
  if (cy_running(1) != 1) { return 0; }
  if (cy_auth_ok(1) != 1) { return 0; }
  if (cy_auth_ok(0) != 0) { return 0; }
  if (cy_anyone_ok() != 0) { return 0; }
  if (cy_stopped_ok(0) != 1) { return 0; }
  if (cy_stopped_ok(1) != 1) { return 0; }
  if (cy_stopped_ok(2) != 1) { return 0; }
  if (cy_stopped_ok(3) != 1) { return 0; }
  if (cy_is_stopped_gate() != 0) { return 0; }
  if (cy_kicks_inc() != 0) { return 0; }
  if (cy_coin() != 0) { return 0; }
  if (cy_done_required() != 0) { return 0; }
  if (cy_needs_reset() != 0) { return 0; }
  if (cy_flux_to_usr() != 0) { return 0; }
  if (cy_flux_to_sender() != 1) { return 0; }
  if (cy_digs_tab(50000) != 50000) { return 0; }
  if (cy_ok(1, 1, 50000, 1000) != 1) { return 0; }
  if (cy_ok(0, 1, 50000, 1000) != 0) { return 0; }
  if (cy_ok(1, 0, 50000, 1000) != 0) { return 0; }
  if (cy_next_usr(1, 1, 50000, 1000) != 0) { return 0; }
  if (cy_next_tab(1, 1, 50000, 1000) != 0) { return 0; }
  if (cy_next_lot(1, 1, 50000, 1000) != 0) { return 0; }
  if (cy_same_id(8) != 8) { return 0; }
  return 1;
}

int cy_gate(void) {
  int first;
  int again;
  int nxtu;
  int nxtt;
  int nxtl;
  first = cy_ok(1, 1, 50000, 1000);
  again = cy_ok(1, 1, 50000, 1000);
  nxtu = cy_next_usr(1, 1, 50000, 1000);
  nxtt = cy_next_tab(1, 1, 50000, 1000);
  nxtl = cy_next_lot(1, 1, 50000, 1000);
  if (cy_running(0) != 0) { return 0; }
  if (cy_running(1) != 1) { return 0; }
  if (first != 1) { return 0; }
  if (again != 1) { return 0; }
  if (cy_kicks_inc() != 0) { return 0; }
  if (cy_auth_ok(1) != 1) { return 0; }
  if (cy_anyone_ok() != 0) { return 0; }
  if (cy_stopped_ok(3) != 1) { return 0; }
  if (cy_is_stopped_gate() != 0) { return 0; }
  if (cy_coin() != 0) { return 0; }
  if (cy_flux_to_sender() != 1) { return 0; }
  if (cy_flux_to_usr() != 0) { return 0; }
  if (nxtu != 0) { return 0; }
  if (nxtt != 0) { return 0; }
  if (nxtl != 0) { return 0; }
  if (cy_same_id(8) != 8) { return 0; }
  if (cy_digs_tab(50000) != 50000) { return 0; }
  return 1;
}
