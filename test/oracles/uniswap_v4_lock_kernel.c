/*
 * Pointer-free C11 kernel of Uniswap v4 Lock leftover:
 * i64-scale unlocked in {0,1} leftover of the unlocked slot read
 * (0 = locked leftover of cold transient zero), set_unlock leftover of
 * Lock.unlock store true, set_lock leftover of Lock.lock store false,
 * is_unlocked leftover of Lock.isUnlocked, unlock_enter leftover of
 * PoolManager.unlock AlreadyUnlocked gate then store true,
 * require_unlocked leftover of onlyWhenUnlocked ManagerLocked,
 * unlock_exit leftover of CurrencyNotSettled then Lock.lock.
 * Eligible for lin_from_c (no pointers, no record types, no float, no
 * host digest keys or 128-bit types). Original C; does not copy the
 * upstream Solidity (hash-pinned elsewhere). Host transient load/store,
 * wide ints, packed slots and wrapping are not called. Distinct from
 * NonzeroDeltaCount leftover lock_ok which is count==0.
 */
int lk_state_ok(int unlocked) {
  if (unlocked < 0) {
    return 0;
  }
  if (unlocked > 1) {
    return 0;
  }
  return 1;
}

int lk_is_unlocked(int unlocked) {
  if (lk_state_ok(unlocked) == 0) {
    return 0;
  }
  return unlocked;
}

int lk_set_unlock(int unlocked) {
  if (lk_state_ok(unlocked) == 0) {
    return 0;
  }
  return 1;
}

int lk_set_lock(int unlocked) {
  if (lk_state_ok(unlocked) == 0) {
    return 0;
  }
  return 0;
}

int lk_unlock_ok(int unlocked) {
  if (lk_state_ok(unlocked) == 0) {
    return 0;
  }
  if (unlocked == 1) {
    return 0;
  }
  return 1;
}

int lk_unlock_enter(int unlocked) {
  if (lk_unlock_ok(unlocked) == 0) {
    return 0;
  }
  return 1;
}

int lk_require_ok(int unlocked) {
  if (lk_state_ok(unlocked) == 0) {
    return 0;
  }
  if (unlocked != 1) {
    return 0;
  }
  return 1;
}

int lk_require_unlocked(int unlocked) {
  if (lk_require_ok(unlocked) == 0) {
    return 0;
  }
  return 1;
}

int lk_exit_ok(int unlocked, int deltas) {
  if (lk_state_ok(unlocked) == 0) {
    return 0;
  }
  if (unlocked != 1) {
    return 0;
  }
  if (deltas < 0) {
    return 0;
  }
  if (deltas != 0) {
    return 0;
  }
  return 1;
}

int lk_unlock_exit(int unlocked, int deltas) {
  if (lk_state_ok(unlocked) == 0) {
    return 0;
  }
  if (lk_exit_ok(unlocked, deltas) == 0) {
    return unlocked;
  }
  return 0;
}

int lk_recon(void) {
  int u;
  if (lk_set_lock(lk_set_unlock(0)) != 0) {
    return 0;
  }
  if (lk_set_unlock(lk_set_lock(1)) != 1) {
    return 0;
  }
  if (lk_is_unlocked(lk_set_unlock(0)) != 1) {
    return 0;
  }
  if (lk_is_unlocked(lk_set_lock(1)) != 0) {
    return 0;
  }
  u = lk_unlock_enter(0);
  if (u != 1) {
    return 0;
  }
  if (lk_unlock_exit(u, 0) != 0) {
    return 0;
  }
  return 1;
}

int lk_swap_gate(void) {
  int u;
  u = lk_unlock_enter(0);
  if (u != 1) {
    return 0;
  }
  if (lk_require_unlocked(u) != 1) {
    return 0;
  }
  u = lk_unlock_exit(u, 0);
  if (u != 0) {
    return 0;
  }
  if (lk_unlock_enter(1) != 0) {
    return 0;
  }
  if (lk_require_unlocked(0) != 0) {
    return 0;
  }
  if (lk_exit_ok(1, 2) != 0) {
    return 0;
  }
  if (lk_unlock_exit(1, 2) != 1) {
    return 0;
  }
  return 1;
}
