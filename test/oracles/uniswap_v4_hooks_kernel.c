/*
 * Pointer-free C11 kernel of Uniswap v4 Hooks leftover:
 * i64-scale 14 permission bits leftover of ALL_HOOK_MASK=(1<<14)-1 and
 * hasPermission leftover of (hook_id & flag) != 0,
 * is_valid leftover of isValidHookAddress (delta-return flags require the
 * matching action flag; id 0 is valid iff fee is not the DYNAMIC_FEE
 * equality leftover of isDynamicFee; nonzero id needs at least one
 * flag or dynamic fee), validate leftover of validateHookPermissions
 * (packed 14-bit expected == mask), should_call leftover of hasPermission
 * && noSelfCall.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host digest keys or 128-bit types). Original C; does not copy the
 * upstream Solidity (hash-pinned elsewhere). Host wide ids, fee widths,
 * hook interfaces, Yul call and abi packing are not called. Distinct
 * from LPFeeLibrary leftover (dynamic-flag + override strip) and
 * ProtocolFeeLibrary leftover (12+12 split + compose).
 */
int hk_addr_ok(int addr) {
  if (addr < 0) {
    return 0;
  }
  return 1;
}

int hk_fee_ok(int fee) {
  if (fee < 0) {
    return 0;
  }
  if (fee > 16777215) {
    return 0;
  }
  return 1;
}

int hk_flag_ok(int flag) {
  if (flag <= 0) {
    return 0;
  }
  return 1;
}

int hk_mask(int addr) {
  if (hk_addr_ok(addr) == 0) {
    return 0;
  }
  return addr & 16383;
}

int hk_has_perm(int addr, int flag) {
  if (hk_addr_ok(addr) == 0) {
    return 0;
  }
  if (hk_flag_ok(flag) == 0) {
    return 0;
  }
  if ((addr & flag) != 0) {
    return 1;
  }
  return 0;
}

int hk_is_dynamic(int fee) {
  if (hk_fee_ok(fee) == 0) {
    return 0;
  }
  if (fee == 8388608) {
    return 1;
  }
  return 0;
}

int hk_is_valid(int addr, int fee) {
  int dyn;
  if (hk_addr_ok(addr) == 0) {
    return 0;
  }
  if (hk_fee_ok(fee) == 0) {
    return 0;
  }
  if (hk_has_perm(addr, 8) == 1) {
    if (hk_has_perm(addr, 128) == 0) {
      return 0;
    }
  }
  if (hk_has_perm(addr, 4) == 1) {
    if (hk_has_perm(addr, 64) == 0) {
      return 0;
    }
  }
  if (hk_has_perm(addr, 2) == 1) {
    if (hk_has_perm(addr, 1024) == 0) {
      return 0;
    }
  }
  if (hk_has_perm(addr, 1) == 1) {
    if (hk_has_perm(addr, 256) == 0) {
      return 0;
    }
  }
  dyn = hk_is_dynamic(fee);
  if (addr == 0) {
    if (dyn == 1) {
      return 0;
    }
    return 1;
  }
  if (hk_mask(addr) > 0) {
    return 1;
  }
  if (dyn == 1) {
    return 1;
  }
  return 0;
}

int hk_validate(int addr, int expected) {
  if (hk_addr_ok(addr) == 0) {
    return 0;
  }
  if (hk_addr_ok(expected) == 0) {
    return 0;
  }
  if (expected > 16383) {
    return 0;
  }
  if (hk_mask(addr) != expected) {
    return 0;
  }
  return 1;
}

int hk_should_call(int addr, int flag, int sender) {
  if (hk_addr_ok(addr) == 0) {
    return 0;
  }
  if (hk_addr_ok(sender) == 0) {
    return 0;
  }
  if (hk_flag_ok(flag) == 0) {
    return 0;
  }
  if (sender == addr) {
    return 0;
  }
  return hk_has_perm(addr, flag);
}

int hk_recon(void) {
  if (hk_has_perm(9216, 8192) != 1) {
    return 0;
  }
  if (hk_has_perm(9216, 1024) != 1) {
    return 0;
  }
  if (hk_has_perm(9216, 128) != 0) {
    return 0;
  }
  if (hk_is_valid(0, 0) != 1) {
    return 0;
  }
  if (hk_is_valid(0, 8388608) != 0) {
    return 0;
  }
  if (hk_is_valid(8, 0) != 0) {
    return 0;
  }
  if (hk_is_valid(136, 0) != 1) {
    return 0;
  }
  if (hk_validate(9216, 9216) != 1) {
    return 0;
  }
  if (hk_is_valid(16383, 0) != 1) {
    return 0;
  }
  return 1;
}

int hk_swap_gate(void) {
  if (hk_is_valid(128, 0) != 1) {
    return 0;
  }
  if (hk_is_valid(64, 0) != 1) {
    return 0;
  }
  if (hk_is_valid(8, 0) != 0) {
    return 0;
  }
  if (hk_is_valid(136, 0) != 1) {
    return 0;
  }
  if (hk_is_valid(4, 0) != 0) {
    return 0;
  }
  if (hk_is_valid(68, 0) != 1) {
    return 0;
  }
  if (hk_should_call(128, 128, 0) != 1) {
    return 0;
  }
  if (hk_should_call(128, 128, 128) != 0) {
    return 0;
  }
  return 1;
}
