/*
 * Slice-aware uplink resource allocation for the OAI NR MAC.
 *
 * OpenAirInterface's 5G scheduler has no notion of slices. The only slicing
 * implementation in the tree is under the LTE MAC, and neither
 * nr_schedule_ulsch nor nr_schedule_dlsch consults it. This module adds a
 * per-slice uplink physical resource block quota that the near-real-time RIC
 * can set over E2 using the SLICE service model, and that pf_ul honours when
 * it allocates uplink grants.
 *
 * Design notes that matter when reading pf_ul alongside this:
 *
 *  - The quota binds the allocation rather than trimming it afterwards. It is
 *    applied to max_rbSize before the available_rb search runs, so the
 *    allocator never sizes a grant it then has to give back.
 *
 *  - Uplink HARQ retransmissions are deliberately exempt. They are allocated
 *    in the first loop of pf_ul, before any new transmission is considered,
 *    and refusing one wastes the grant that was already spent on the initial
 *    transmission. A retransmission therefore spends resource blocks that no
 *    slice is charged for. This is stated rather than hidden because it puts
 *    a floor on how exactly a quota can be honoured under load.
 *
 *  - With slicing disabled, which is the default, every entry point here is a
 *    no-op and the scheduler behaves bit for bit as it did before.
 *
 * Slice identity. The SLICE service model carries a numeric slice id and an
 * optional label, but no S-NSSAI field. This implementation maps a slice id
 * directly onto the slice differentiator of the S-NSSAI, and takes the slice
 * service type from the label when the label is of the form "sst=N", falling
 * back to 1. A UE's S-NSSAI is read from its first data radio bearer, which
 * the MAC already holds in nr_lc_config_t.
 */

#ifndef NR_UL_SLICING_H
#define NR_UL_SLICING_H

#include <stdbool.h>
#include <stdint.h>

#define NR_MAX_UL_SLICES 8

typedef enum {
  NR_UL_RESIDUE_HARD = 0,
  NR_UL_RESIDUE_PROPORTIONAL,
  NR_UL_RESIDUE_GREEDY,
} nr_ul_residue_e;
#define NR_UL_SLICE_NO_MATCH (-1)

typedef struct {
  uint32_t id;            /* slice id as the RIC knows it */
  bool in_use;
  uint8_t sst;            /* slice service type this slice serves */
  uint32_t sd;            /* slice differentiator, normally equal to id */
  uint16_t quota_prb;     /* resource blocks per uplink slot, as configured */
  float quota_pct;        /* if above zero, quota_prb is re-derived from this
                             every slot, so a fractional policy survives a
                             change of cell bandwidth without being restated */
  uint16_t remaining_prb; /* working counter, reset every call to pf_ul */
  uint64_t granted_prb;   /* cumulative, for the report path and for logs */
  uint64_t denied_grants; /* times a UE was skipped because the quota was spent */
} nr_ul_slice_t;

typedef struct {
  /* False until the RIC configures at least one slice. While false this module
     changes nothing, which keeps the patch inert on an unconfigured gNB. */
  bool enabled;

  /* How unclaimed resource blocks are treated.
     HARD        a slice may never exceed its quota, even with the cell idle.
     PROPORTIONAL the unclaimed blocks are added to each slice up front, in
                 proportion to its quota, so the ordering the policy asked for
                 is preserved.
     GREEDY      any slice that has spent its quota may take from the residue,
                 first come first served. This is work conservation in the
                 textbook sense and it can invert the intended ordering, which
                 was observed on 1 September 2026 when a ten block tenant took
                 28 blocks while a twenty block tenant took 24.
     Traffic on no configured slice always draws from the residue. */
  nr_ul_residue_e residue_mode;

  uint8_t num_slices;
  nr_ul_slice_t s[NR_MAX_UL_SLICES];

  uint16_t residue_prb;   /* unclaimed blocks this slot */
  uint16_t total_prb;     /* what begin_slot was told the cell has */

  uint64_t ctrl_applied;  /* control messages accepted */
  uint64_t ctrl_rejected; /* control messages refused, see the diagnostic */
  uint64_t scaled_slots;  /* slots where the quotas oversubscribed the cell */
} nr_ul_slice_state_t;

struct NR_UE_info;

/* Lifecycle. Called once from the MAC initialisation. */
void nr_ul_slicing_init(nr_ul_slice_state_t *st);

/* Scheduler side. All three are called with sched_lock already held, which
   pf_ul and nr_schedule_ulsch both guarantee. */
void nr_ul_slicing_begin_slot(nr_ul_slice_state_t *st, int n_rb_total);
int nr_ul_slicing_index_for_ue(const nr_ul_slice_state_t *st, const struct NR_UE_info *UE);
uint16_t nr_ul_slicing_cap(nr_ul_slice_state_t *st, int idx, uint16_t max_rbSize);
void nr_ul_slicing_charge(nr_ul_slice_state_t *st, int idx, uint16_t rbSize);

/* Control side, called from the E2 agent's slice handler. Takes sched_lock
   itself, so it must not be called from inside the scheduler. Returns false and
   sets *diag to a malloc'd human-readable reason on refusal. */
bool nr_ul_slicing_set_quotas(uint32_t module_id,
                              const uint32_t *ids,
                              const uint8_t *ssts,
                              const uint16_t *quotas, /* absolute PRB, or 0 */
                              const float *pcts,      /* fraction of the cell, or 0 */
                              nr_ul_residue_e residue_mode,
                              uint8_t n,
                              char **diag);
bool nr_ul_slicing_delete(uint32_t module_id, const uint32_t *ids, uint32_t n, char **diag);

/* For logs and for the indication path once it is written. */
void nr_ul_slicing_dump(const nr_ul_slice_state_t *st, char *buf, int len);

#endif /* NR_UL_SLICING_H */
