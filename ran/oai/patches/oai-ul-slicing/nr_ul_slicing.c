/*
 * Slice-aware uplink resource allocation for the OAI NR MAC.
 * See nr_ul_slicing.h for the design and for what is deliberately not done.
 */

#include "nr_ul_slicing.h"
#include "nr_mac_gNB.h"
#include "common/ran_context.h"
#include "common/utils/LOG/log.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>

extern RAN_CONTEXT_t RC;

void nr_ul_slicing_init(nr_ul_slice_state_t *st)
{
  memset(st, 0, sizeof(*st));
  st->enabled = false;
  st->residue_mode = NR_UL_RESIDUE_HARD;
}

/* ------------------------------------------------------------------ */
/* Scheduler side                                                      */
/* ------------------------------------------------------------------ */

void nr_ul_slicing_begin_slot(nr_ul_slice_state_t *st, int n_rb_total)
{
  if (!st->enabled)
    return;

  st->total_prb = (n_rb_total > 0) ? (uint16_t)n_rb_total : 0;

  /* A fractional policy is resolved against the cell every slot rather than
     once at configuration time, so it stays correct if the bandwidth changes. */
  for (int i = 0; i < st->num_slices; i++)
    if (st->s[i].in_use && st->s[i].quota_pct > 0.0f)
      st->s[i].quota_prb = (uint16_t)(st->s[i].quota_pct * (float)st->total_prb + 0.5f);

  uint32_t claimed = 0;
  for (int i = 0; i < st->num_slices; i++)
    if (st->s[i].in_use)
      claimed += st->s[i].quota_prb;

  if (claimed > st->total_prb && claimed > 0) {
    /* The RIC asked for more than the cell has. Rather than refuse the slot,
       scale every quota by the same factor so the ordering the policy intended
       is preserved, and count it so the condition is visible afterwards. */
    st->scaled_slots++;
    for (int i = 0; i < st->num_slices; i++) {
      if (!st->s[i].in_use)
        continue;
      st->s[i].remaining_prb = (uint16_t)(((uint32_t)st->s[i].quota_prb * st->total_prb) / claimed);
    }
    st->residue_prb = 0;
  } else {
    for (int i = 0; i < st->num_slices; i++)
      if (st->s[i].in_use)
        st->s[i].remaining_prb = st->s[i].quota_prb;
    st->residue_prb = (uint16_t)(st->total_prb - claimed);

    /* Under proportional handling the unclaimed blocks are distributed before
       any user is scheduled, in the same ratio as the quotas. The alternative
       is to leave them in a common pool, which lets whichever user the
       proportional fair ordering reaches first take all of them, and that
       inverts the ordering the policy asked for. */
    if (st->residue_mode == NR_UL_RESIDUE_PROPORTIONAL && st->residue_prb > 0 && claimed > 0) {
      uint16_t handed = 0;
      for (int i = 0; i < st->num_slices; i++) {
        if (!st->s[i].in_use)
          continue;
        uint16_t extra = (uint16_t)(((uint32_t)st->residue_prb * st->s[i].quota_prb) / claimed);
        st->s[i].remaining_prb = (uint16_t)(st->s[i].remaining_prb + extra);
        handed = (uint16_t)(handed + extra);
      }
      /* Integer division leaves a remainder of at most one block per slice.
         Keeping it in the residue rather than rounding it away means a user on
         no configured slice still has somewhere to draw from. */
      st->residue_prb = (uint16_t)(st->residue_prb - handed);
    }
  }
}

int nr_ul_slicing_index_for_ue(const nr_ul_slice_state_t *st, const struct NR_UE_info *UE)
{
  if (!st->enabled || UE == NULL)
    return NR_UL_SLICE_NO_MATCH;

  const NR_UE_sched_ctrl_t *sched_ctrl = &((const NR_UE_info_t *)UE)->UE_sched_ctrl;
  const seq_arr_t *lcs = &sched_ctrl->lc_config;
  const size_t n = seq_arr_size((seq_arr_t *)lcs);

  for (size_t j = 0; j < n; j++) {
    const nr_lc_config_t *lc = (const nr_lc_config_t *)seq_arr_at((seq_arr_t *)lcs, j);
    if (lc == NULL || lc->lcid < 4) /* signalling bearers carry no slice */
      continue;
    for (int i = 0; i < st->num_slices; i++) {
      if (!st->s[i].in_use)
        continue;
      if (st->s[i].sst == lc->nssai.sst && st->s[i].sd == lc->nssai.sd)
        return i;
    }
  }
  return NR_UL_SLICE_NO_MATCH;
}

uint16_t nr_ul_slicing_cap(nr_ul_slice_state_t *st, int idx, uint16_t max_rbSize)
{
  if (!st->enabled)
    return max_rbSize;

  uint16_t budget;
  if (idx == NR_UL_SLICE_NO_MATCH) {
    /* Traffic on no configured slice uses only what no slice claimed. */
    budget = st->residue_prb;
  } else {
    budget = st->s[idx].remaining_prb;
    if (st->residue_mode == NR_UL_RESIDUE_GREEDY)
      budget = (uint16_t)(budget + st->residue_prb);
  }
  return (budget < max_rbSize) ? budget : max_rbSize;
}

void nr_ul_slicing_charge(nr_ul_slice_state_t *st, int idx, uint16_t rbSize)
{
  if (!st->enabled || rbSize == 0)
    return;

  if (idx == NR_UL_SLICE_NO_MATCH) {
    st->residue_prb = (rbSize >= st->residue_prb) ? 0 : (uint16_t)(st->residue_prb - rbSize);
    return;
  }

  nr_ul_slice_t *sl = &st->s[idx];
  sl->granted_prb += rbSize;

  /* Spend the slice's own quota first, then the residue when work conserving.
     Charging in that order keeps the residue available to whoever needs it
     rather than letting the first slice scheduled absorb it. */
  if (rbSize <= sl->remaining_prb) {
    sl->remaining_prb = (uint16_t)(sl->remaining_prb - rbSize);
    return;
  }
  const uint16_t over = (uint16_t)(rbSize - sl->remaining_prb);
  sl->remaining_prb = 0;
  st->residue_prb = (over >= st->residue_prb) ? 0 : (uint16_t)(st->residue_prb - over);
}

/* ------------------------------------------------------------------ */
/* Control side                                                        */
/* ------------------------------------------------------------------ */

static char *diag_printf(const char *fmt, ...)
{
  char buf[256];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(buf, sizeof(buf), fmt, ap);
  va_end(ap);
  return strdup(buf);
}

bool nr_ul_slicing_set_quotas(uint32_t module_id,
                              const uint32_t *ids,
                              const uint8_t *ssts,
                              const uint16_t *quotas,
                              const float *pcts,
                              nr_ul_residue_e residue_mode,
                              uint8_t n,
                              char **diag)
{
  if (n > NR_MAX_UL_SLICES) {
    if (diag)
      *diag = diag_printf("%u slices requested, this build supports %d", n, NR_MAX_UL_SLICES);
    return false;
  }
  gNB_MAC_INST *mac = RC.nrmac[module_id];
  if (mac == NULL) {
    if (diag)
      *diag = diag_printf("no MAC instance %u", module_id);
    return false;
  }

  NR_SCHED_LOCK(&mac->sched_lock);
  nr_ul_slice_state_t *st = &mac->ul_slice;
  for (uint8_t i = 0; i < n; i++) {
    st->s[i].id = ids[i];
    st->s[i].sst = ssts[i];
    st->s[i].sd = ids[i]; /* see the identity note in the header */
    st->s[i].quota_prb = quotas ? quotas[i] : 0;
    st->s[i].quota_pct = pcts ? pcts[i] : 0.0f;
    st->s[i].in_use = true;
  }
  for (uint8_t i = n; i < NR_MAX_UL_SLICES; i++)
    st->s[i].in_use = false;
  st->num_slices = n;
  st->enabled = (n > 0);
  st->residue_mode = residue_mode;
  st->ctrl_applied++;
  NR_SCHED_UNLOCK(&mac->sched_lock);

  static const char *mode_name[] = {"hard", "proportional", "greedy"};
  LOG_I(NR_MAC, "[SLICE] uplink quotas applied, %u slice(s), residue %s\n",
        n, mode_name[residue_mode]);
  return true;
}

bool nr_ul_slicing_delete(uint32_t module_id, const uint32_t *ids, uint32_t n, char **diag)
{
  gNB_MAC_INST *mac = RC.nrmac[module_id];
  if (mac == NULL) {
    if (diag)
      *diag = diag_printf("no MAC instance %u", module_id);
    return false;
  }

  NR_SCHED_LOCK(&mac->sched_lock);
  nr_ul_slice_state_t *st = &mac->ul_slice;
  uint32_t removed = 0;
  for (uint32_t k = 0; k < n; k++)
    for (int i = 0; i < st->num_slices; i++)
      if (st->s[i].in_use && st->s[i].id == ids[k]) {
        st->s[i].in_use = false;
        removed++;
      }
  bool any = false;
  for (int i = 0; i < st->num_slices; i++)
    any |= st->s[i].in_use;
  st->enabled = any;
  NR_SCHED_UNLOCK(&mac->sched_lock);

  LOG_I(NR_MAC, "[SLICE] %u uplink slice(s) removed, slicing now %s\n",
        removed, any ? "active" : "inactive");
  return true;
}

void nr_ul_slicing_dump(const nr_ul_slice_state_t *st, char *buf, int len)
{
  int o = 0;
  static const char *mn[] = {"hard", "proportional", "greedy"};
  o += snprintf(buf + o, len - o, "UL slicing %s, residue %s, cell %u PRB\n",
                st->enabled ? "on" : "off", mn[st->residue_mode], st->total_prb);
  for (int i = 0; i < st->num_slices && o < len; i++) {
    if (!st->s[i].in_use)
      continue;
    o += snprintf(buf + o, len - o,
                  "  slice %u (sst %u sd %u): quota %u, left %u, granted %llu, denied %llu\n",
                  st->s[i].id, st->s[i].sst, st->s[i].sd, st->s[i].quota_prb,
                  st->s[i].remaining_prb, (unsigned long long)st->s[i].granted_prb,
                  (unsigned long long)st->s[i].denied_grants);
  }
  if (o < len)
    snprintf(buf + o, len - o, "  residue %u, oversubscribed slots %llu\n",
             st->residue_prb, (unsigned long long)st->scaled_slots);
}
