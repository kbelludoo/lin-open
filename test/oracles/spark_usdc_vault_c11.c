/*
 * Independent C11 oracle for Spark UsdcVault USDC 6-dec convert + PSM tin/tout.
 *
 * mul two implementations:
 *   1. wrapping-detect unsigned product (z / y == x, z <= INT64_MAX)
 *   2. __int128 product in [0, INT64_MAX]
 *
 * Consensus of wrap-detect XOR __int128 is required before any LIN comparison.
 * Not linked into the LIN compiler TCB.
 *
 * Upstream algorithm: sparkdotfi/spark-vaults src/UsdcVault.sol
 * convertToShares / convertToAssets / previewDeposit / previewMint /
 * previewWithdraw / previewRedeem / _psmGemInToUsdsOut /
 * _psmUsdsOutToGemInRoundingUp / _divup (AGPL-3.0-or-later).
 * Original C11. UUPS / ecrecover / IERC1271 / 1e18 WAD / 10**12 /
 * uint192 chi / type(uint256).max are arguments or sentinels, not executed.
 * Solidity source is not vendored.
 */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define I64MAX ((uint64_t)INT64_MAX)
#define SCALE 1000ULL
#define WAD 1000000000ULL
#define RAY 1000000000ULL
#define GEM_MUL 1000000ULL
#define HALTED I64MAX

static int use_i128 = 0;

static int u_add_ok_wrap(uint64_t a, uint64_t b) {
  uint64_t z;
  if (a > I64MAX || b > I64MAX) return 0;
  z = a + b;
  if (z > I64MAX) return 0;
  return z >= a;
}

static int u_add_ok_i128(uint64_t a, uint64_t b) {
  __int128 z;
  if (a > I64MAX || b > I64MAX) return 0;
  z = (__int128)a + (__int128)b;
  return z >= 0 && z <= (__int128)I64MAX;
}

static int u_add_ok(uint64_t a, uint64_t b) {
  return use_i128 ? u_add_ok_i128(a, b) : u_add_ok_wrap(a, b);
}

static int u_sub_ok(uint64_t a, uint64_t b) {
  if (a > I64MAX || b > I64MAX) return 0;
  return a >= b;
}

static int u_mul_ok_wrap(uint64_t a, uint64_t b) {
  uint64_t z;
  if (a > I64MAX || b > I64MAX) return 0;
  if (b == 0 || a == 0) return 1;
  z = a * b;
  if (z > I64MAX) return 0;
  return z / b == a;
}

static int u_mul_ok_i128(uint64_t a, uint64_t b) {
  __int128 z;
  if (a > I64MAX || b > I64MAX) return 0;
  z = (__int128)a * (__int128)b;
  return z >= 0 && z <= (__int128)I64MAX;
}

static int u_mul_ok(uint64_t a, uint64_t b) {
  return use_i128 ? u_mul_ok_i128(a, b) : u_mul_ok_wrap(a, b);
}

static uint64_t u_div(uint64_t a, uint64_t d) {
  if (d == 0) return 0;
  return a / d;
}

static uint64_t u_divup(uint64_t x, uint64_t y) {
  uint64_t q;
  if (y == 0) return 0;
  if (x == 0) return 0;
  if (!u_sub_ok(x, 1)) return 0;
  q = (x - 1) / y;
  if (!u_add_ok(q, 1)) return 0;
  return q + 1;
}

static int64_t gem_in_to_usds_out(int64_t gem, int64_t tin) {
  uint64_t usds, fee;
  if (gem < 0 || tin < 0) return 0;
  if ((uint64_t)tin >= WAD) return 0;
  if (!u_mul_ok((uint64_t)gem, SCALE)) return 0;
  usds = (uint64_t)gem * SCALE;
  if (!u_mul_ok(usds, (uint64_t)tin)) return 0;
  fee = u_div(usds * (uint64_t)tin, WAD);
  if (!u_sub_ok(usds, fee)) return 0;
  return (int64_t)(usds - fee);
}

static int64_t gem_out_to_usds_in(int64_t gem, int64_t tout) {
  uint64_t usds, fee;
  if (gem < 0 || tout < 0) return 0;
  if ((uint64_t)tout == HALTED) return 0;
  if (!u_mul_ok((uint64_t)gem, SCALE)) return 0;
  usds = (uint64_t)gem * SCALE;
  if (!u_mul_ok(usds, (uint64_t)tout)) return 0;
  fee = u_div(usds * (uint64_t)tout, WAD);
  if (!u_add_ok(usds, fee)) return 0;
  return (int64_t)(usds + fee);
}

static int64_t usds_in_to_gem_out(int64_t usds, int64_t tout) {
  uint64_t den;
  if (usds < 0 || tout < 0) return 0;
  if ((uint64_t)tout == HALTED) return 0;
  if (!u_add_ok(WAD, (uint64_t)tout)) return 0;
  den = WAD + (uint64_t)tout;
  if (!u_mul_ok((uint64_t)usds, GEM_MUL)) return 0;
  return (int64_t)u_div((uint64_t)usds * GEM_MUL, den);
}

static int64_t usds_out_to_gem_in_up(int64_t usds, int64_t tin) {
  uint64_t den;
  if (usds < 0 || tin < 0) return 0;
  if ((uint64_t)tin >= WAD) return 0;
  if (!u_sub_ok(WAD, (uint64_t)tin)) return 0;
  den = WAD - (uint64_t)tin;
  if (!u_mul_ok((uint64_t)usds, GEM_MUL)) return 0;
  return (int64_t)u_divup((uint64_t)usds * GEM_MUL, den);
}

static int64_t usds_out_to_gem_in_down(int64_t usds, int64_t tin) {
  uint64_t den;
  if (usds < 0 || tin < 0) return 0;
  if ((uint64_t)tin >= WAD) return 0;
  if (!u_sub_ok(WAD, (uint64_t)tin)) return 0;
  den = WAD - (uint64_t)tin;
  if (!u_mul_ok((uint64_t)usds, GEM_MUL)) return 0;
  return (int64_t)u_div((uint64_t)usds * GEM_MUL, den);
}

static int64_t to_shares(int64_t usds, int64_t chi) {
  if (usds < 0 || chi <= 0) return 0;
  if (!u_mul_ok((uint64_t)usds, RAY)) return 0;
  return (int64_t)u_div((uint64_t)usds * RAY, (uint64_t)chi);
}

static int64_t to_assets(int64_t shares, int64_t chi) {
  if (shares < 0 || chi <= 0) return 0;
  if (!u_mul_ok((uint64_t)shares, (uint64_t)chi)) return 0;
  return (int64_t)u_div((uint64_t)shares * (uint64_t)chi, RAY);
}

static int64_t preview_mint_usds(int64_t shares, int64_t chi) {
  if (shares < 0 || chi <= 0) return 0;
  if (!u_mul_ok((uint64_t)shares, (uint64_t)chi)) return 0;
  return (int64_t)u_divup((uint64_t)shares * (uint64_t)chi, RAY);
}

static int64_t preview_withdraw_shares(int64_t usds, int64_t chi) {
  if (usds < 0 || chi <= 0) return 0;
  if (!u_mul_ok((uint64_t)usds, RAY)) return 0;
  return (int64_t)u_divup((uint64_t)usds * RAY, (uint64_t)chi);
}

static int64_t convert_to_shares(int64_t assets, int64_t chi) {
  if (assets < 0) return 0;
  if (!u_mul_ok((uint64_t)assets, SCALE)) return 0;
  return to_shares((int64_t)((uint64_t)assets * SCALE), chi);
}

static int64_t convert_to_assets(int64_t shares, int64_t chi) {
  int64_t usds = to_assets(shares, chi);
  return (int64_t)u_div((uint64_t)usds, SCALE);
}

static int64_t preview_deposit(int64_t assets, int64_t tin, int64_t chi) {
  int64_t usds = gem_in_to_usds_out(assets, tin);
  if (usds == 0 && assets != 0) return 0;
  return to_shares(usds, chi);
}

static int64_t preview_mint(int64_t shares, int64_t tin, int64_t chi) {
  int64_t usds = preview_mint_usds(shares, chi);
  if (usds == 0 && shares != 0) return 0;
  return usds_out_to_gem_in_up(usds, tin);
}

static int64_t preview_withdraw(int64_t assets, int64_t tout, int64_t chi) {
  int64_t usds = gem_out_to_usds_in(assets, tout);
  if (usds == 0 && assets != 0) return 0;
  return preview_withdraw_shares(usds, chi);
}

static int64_t preview_redeem(int64_t shares, int64_t tout, int64_t chi) {
  int64_t usds = to_assets(shares, chi);
  if (usds == 0 && shares != 0) return 0;
  return usds_in_to_gem_out(usds, tout);
}

static int selftest(void) {
  int64_t w;
  use_i128 = 0;
  if (u_add_ok_wrap(7000000000000000000ULL, 3000000000000000000ULL)) return 1;
  if (u_mul_ok_wrap(7000000000000000000ULL, 2ULL)) return 1;
  use_i128 = 1;
  if (u_add_ok_i128(7000000000000000000ULL, 3000000000000000000ULL)) return 1;
  if (u_mul_ok_i128(7000000000000000000ULL, 2ULL)) return 1;
  use_i128 = 0;
  if (convert_to_shares(1000000, 1000000000) != 1000000000) return 1;
  if (convert_to_shares(1000000, 1050000000) != 952380952) return 1;
  if (convert_to_assets(1000000000, 1050000000) != 1050000) return 1;
  if (convert_to_assets(1000000000, 1000000000) != 1000000) return 1;
  if (preview_deposit(1000000, 0, 1000000000) != 1000000000) return 1;
  if (preview_deposit(1000000, 1000000, 1000000000) != 999000000) return 1;
  if (preview_deposit(1000000, 1000000, 1050000000) != 951428571) return 1;
  if (preview_mint(1000000000, 0, 1000000000) != 1000000) return 1;
  if (preview_mint(1000000000, 1000000, 1000000000) != 1001002) return 1;
  if (preview_mint(1000000000, 1000000, 1050000000) != 1051052) return 1;
  if (preview_redeem(1000000000, 0, 1000000000) != 1000000) return 1;
  if (preview_redeem(1000000000, 1000000, 1000000000) != 999000) return 1;
  if (preview_redeem(1000000000, 1000000, 1050000000) != 1048951) return 1;
  if (preview_withdraw(1000000, 0, 1000000000) != 1000000000) return 1;
  if (preview_withdraw(1000000, 1000000, 1000000000) != 1001000000) return 1;
  if (usds_out_to_gem_in_down(1000000000, 1000000) != 1001001) return 1;
  if (preview_deposit(1000000, 1000000000, 1000000000) != 0) return 1;
  if (preview_redeem(1000000000, (int64_t)HALTED, 1000000000) != 0) return 1;
  if (convert_to_shares(0, 1000000000) != 0) return 1;
  if (convert_to_shares(1000000, 0) != 0) return 1;
  if (!u_mul_ok(10000000000ULL, 1000ULL)) return 1;
  if (u_mul_ok(10000000000000ULL, 1000000000ULL)) return 1;
  if (convert_to_shares(10000000000LL, 1000000000) != 0) return 1;
  use_i128 = 1;
  if (convert_to_shares(1000000, 1050000000) != 952380952) return 1;
  if (preview_mint(1000000000, 1000000, 1000000000) != 1001002) return 1;
  w = (int64_t)(7000000000000000000ULL + 3000000000000000000ULL);
  if (w != -8446744073709551616LL) return 1;
  puts("PASS");
  return 0;
}

static void usage(void) {
  fputs("usage: spark_usdc_vault_c11 selftest\n", stderr);
  fputs("  add X Y [--i128]\n", stderr);
  fputs("  sub X Y [--i128]\n", stderr);
  fputs("  mul X Y [--i128]\n", stderr);
  fputs("  divup X Y [--i128]\n", stderr);
  fputs("  gem_in GEM TIN [--i128]\n", stderr);
  fputs("  gem_out GEM TOUT [--i128]\n", stderr);
  fputs("  usds_in USDS TOUT [--i128]\n", stderr);
  fputs("  usds_up USDS TIN [--i128]\n", stderr);
  fputs("  usds_down USDS TIN [--i128]\n", stderr);
  fputs("  to_shares USDS CHI [--i128]\n", stderr);
  fputs("  to_assets SHARES CHI [--i128]\n", stderr);
  fputs("  convert_to_shares ASSETS CHI [--i128]\n", stderr);
  fputs("  convert_to_assets SHARES CHI [--i128]\n", stderr);
  fputs("  preview_deposit ASSETS TIN CHI [--i128]\n", stderr);
  fputs("  preview_mint SHARES TIN CHI [--i128]\n", stderr);
  fputs("  preview_withdraw ASSETS TOUT CHI [--i128]\n", stderr);
  fputs("  preview_redeem SHARES TOUT CHI [--i128]\n", stderr);
  fputs("  naive_add A B\n", stderr);
}

static int last_i128(int argc, char **argv) {
  int i;
  for (i = 2; i < argc; i++)
    if (strcmp(argv[i], "--i128") == 0) return 1;
  return 0;
}

int main(int argc, char **argv) {
  const char *cmd;
  if (argc < 2) {
    usage();
    return 2;
  }
  use_i128 = last_i128(argc, argv);
  cmd = argv[1];
  if (strcmp(cmd, "selftest") == 0) return selftest();
  if (strcmp(cmd, "add") == 0 && argc >= 4) {
    printf("%d\n", u_add_ok(strtoull(argv[2], NULL, 10), strtoull(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "sub") == 0 && argc >= 4) {
    printf("%d\n", u_sub_ok(strtoull(argv[2], NULL, 10), strtoull(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "mul") == 0 && argc >= 4) {
    printf("%d\n", u_mul_ok(strtoull(argv[2], NULL, 10), strtoull(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "divup") == 0 && argc >= 4) {
    printf("%" PRIu64 "\n", u_divup(strtoull(argv[2], NULL, 10), strtoull(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "gem_in") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", gem_in_to_usds_out(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "gem_out") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", gem_out_to_usds_in(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "usds_in") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", usds_in_to_gem_out(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "usds_up") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", usds_out_to_gem_in_up(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "usds_down") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", usds_out_to_gem_in_down(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "to_shares") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", to_shares(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "to_assets") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", to_assets(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "convert_to_shares") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", convert_to_shares(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "convert_to_assets") == 0 && argc >= 4) {
    printf("%" PRId64 "\n", convert_to_assets(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "preview_deposit") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           preview_deposit(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                           strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "preview_mint") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           preview_mint(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                        strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "preview_withdraw") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           preview_withdraw(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                            strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "preview_redeem") == 0 && argc >= 5) {
    printf("%" PRId64 "\n",
           preview_redeem(strtoll(argv[2], NULL, 10), strtoll(argv[3], NULL, 10),
                          strtoll(argv[4], NULL, 10)));
    return 0;
  }
  if (strcmp(cmd, "naive_add") == 0 && argc >= 4) {
    uint64_t a = strtoull(argv[2], NULL, 10);
    uint64_t b = strtoull(argv[3], NULL, 10);
    printf("%" PRId64 "\n", (int64_t)(a + b));
    return 0;
  }
  usage();
  return 2;
}
