/*
 * Licensed to the OpenAirInterface (OAI) Software Alliance under one or more
 * contributor license agreements.  See the NOTICE file distributed with
 * this work for additional information regarding copyright ownership.
 * The OpenAirInterface Software Alliance licenses this file to You under
 * the OAI Public License, Version 1.1  (the "License"); you may not use this file
 * except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *      http://www.openairinterface.org/?page_id=698
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 *-------------------------------------------------------------------------------
 * For more information about the OpenAirInterface (OAI) Software Alliance:
 *      contact@openairinterface.org
 */

/*
 * SLICE service model handler.
 *
 * Upstream this file is a stub. read_slice_sm filled its indication from
 * FlexRIC's random test data generator, and write_ctrl_slice_sm printed the
 * requested operation and returned success without touching the scheduler.
 * The control path now reaches the uplink scheduler through nr_ul_slicing.
 *
 * The read path is left as it was. Reporting real per-slice statistics is a
 * separate change, and leaving the generator in place makes it obvious that
 * the numbers are not yet real rather than quietly plausible.
 */

#include "ran_func_slice.h"
#include "../../flexric/test/rnd/fill_rnd_data_slice.h"
#include "openair2/LAYER2/NR_MAC_gNB/nr_ul_slicing.h"
#include "common/utils/LOG/log.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

bool read_slice_sm(void* data)
{
  assert(data != NULL);
  slice_ind_data_t* slice = (slice_ind_data_t*)data;
  fill_slice_ind_data(slice);
  return true;
}

void read_slice_setup_sm(void* data)
{
  assert(data != NULL);
  assert(0 != 0 && "Not supported");
}

/* The service model carries a slice id and a free-form label but no S-NSSAI.
   A label of the form "sst=N" names the service type; anything else defaults
   to 1, which is what every slice on this testbed uses. */
static uint8_t sst_from_label(fr_slice_t const* s)
{
  /* The label is NOT null terminated. FlexRIC's own senders allocate exactly
     len_label bytes and memcpy into them, so strstr and atoi would both read
     past the end. Scan within the declared length and copy out. */
  if (s->label == NULL || s->len_label == 0)
    return 1;
  char buf[32];
  uint32_t n = s->len_label < sizeof(buf) - 1 ? s->len_label : (uint32_t)sizeof(buf) - 1;
  memcpy(buf, s->label, n);
  buf[n] = '\0';
  char const* p = strstr(buf, "sst=");
  if (p != NULL) {
    int v = atoi(p + 4);
    if (v > 0 && v < 256)
      return (uint8_t)v;
  }
  return 1;
}

static bool translate_ul_slices(ul_dl_slice_conf_t const* ul,
                                uint32_t* ids,
                                uint8_t* ssts,
                                uint16_t* quotas,
                                float* pcts,
                                uint8_t* out_n)
{
  uint8_t n = 0;
  for (uint32_t i = 0; i < ul->len_slices && n < NR_MAX_UL_SLICES; i++) {
    fr_slice_t const* s = &ul->slices[i];
    uint16_t q = 0;
    float pct = 0.0f;

    switch (s->params.type) {
      case SLICE_ALG_SM_V0_STATIC: {
        /* The width of the range becomes the quota. The absolute positions are
           not honoured, because the uplink allocator places each grant at the
           first free block it finds rather than at a fixed offset. */
        uint32_t lo = s->params.u.sta.pos_low;
        uint32_t hi = s->params.u.sta.pos_high;
        q = (hi >= lo) ? (uint16_t)(hi - lo + 1) : 0;
        break;
      }
      case SLICE_ALG_SM_V0_NVS: {
        if (s->params.u.nvs.conf != SLICE_SM_NVS_V0_CAPACITY) {
          LOG_W(NR_MAC, "[SLICE] slice %u uses NVS rate, which needs a rate to PRB model "
                        "this build does not have. Use NVS capacity or static.\n", s->id);
          return false;
        }
        pct = s->params.u.nvs.u.capacity.u.pct_reserved;
        if (pct > 1.0f)
          pct /= 100.0f; /* accept a reserved capacity given either way */
        if (pct < 0.0f || pct > 1.0f) {
          LOG_W(NR_MAC, "[SLICE] slice %u reserved capacity out of range\n", s->id);
          return false;
        }
        break;
      }
      default:
        LOG_W(NR_MAC, "[SLICE] slice %u uses algorithm %d, which this build does not "
                      "implement. Supported: static and NVS capacity.\n",
              s->id, (int)s->params.type);
        return false;
    }

    ids[n] = s->id;
    ssts[n] = sst_from_label(s);
    quotas[n] = q;
    pcts[n] = pct;
    n++;
  }
  *out_n = n;
  return true;
}

sm_ag_if_ans_t write_ctrl_slice_sm(void const* data)
{
  assert(data != NULL);
  slice_ctrl_req_data_t const* slice_req_ctrl = (slice_ctrl_req_data_t const*)data;
  slice_ctrl_msg_t const* msg = &slice_req_ctrl->msg;

  char* diag = NULL;
  bool ok = false;

  if (msg->type == SLICE_CTRL_SM_V0_ADD) {
    ul_dl_slice_conf_t const* ul = &msg->u.add_mod_slice.ul;
    uint32_t ids[NR_MAX_UL_SLICES];
    uint8_t ssts[NR_MAX_UL_SLICES];
    uint16_t quotas[NR_MAX_UL_SLICES];
    float pcts[NR_MAX_UL_SLICES];
    uint8_t n = 0;

    /* The uplink section names its scheduler. That field exists to say which
       scheduler the slices run under, so it is the natural place to carry the
       work-conserving choice rather than inventing a side channel. A name
       containing WC lets a slice that has spent its quota draw on blocks no
       slice claimed; anything else keeps the partition hard. The name is not
       null terminated, so it is copied out under its declared length. */
    nr_ul_residue_e mode = NR_UL_RESIDUE_HARD;
    char sn[32] = "";
    if (ul->sched_name != NULL && ul->len_sched_name > 0) {
      uint32_t k = ul->len_sched_name < sizeof(sn) - 1 ? ul->len_sched_name : (uint32_t)sizeof(sn) - 1;
      memcpy(sn, ul->sched_name, k);
      sn[k] = '\0';
      if (strstr(sn, "PROP") || strstr(sn, "prop"))
        mode = NR_UL_RESIDUE_PROPORTIONAL;
      else if (strstr(sn, "WC") || strstr(sn, "wc") || strstr(sn, "GREEDY"))
        mode = NR_UL_RESIDUE_GREEDY;
    }
    static const char *mode_name[] = {"hard", "proportional", "greedy"};

    if (translate_ul_slices(ul, ids, ssts, quotas, pcts, &n))
      ok = nr_ul_slicing_set_quotas(0, ids, ssts, quotas, pcts, mode, n, &diag);

    LOG_I(NR_MAC, "[SLICE] CONTROL ADD, %u uplink slice(s), residue %s (sched \"%s\"), %s%s%s\n",
          n, mode_name[mode], sn, ok ? "applied" : "refused",
          diag ? ": " : "", diag ? diag : "");

    if (msg->u.add_mod_slice.dl.len_slices > 0)
      LOG_W(NR_MAC, "[SLICE] %u downlink slice(s) in the request were ignored. "
                    "Only uplink slicing is implemented.\n",
            msg->u.add_mod_slice.dl.len_slices);

  } else if (msg->type == SLICE_CTRL_SM_V0_DEL) {
    del_slice_conf_t const* del = &msg->u.del_slice;
    ok = nr_ul_slicing_delete(0, del->ul, del->len_ul, &diag);
    LOG_I(NR_MAC, "[SLICE] CONTROL DEL, %u uplink slice(s), %s%s%s\n",
          del->len_ul, ok ? "applied" : "refused",
          diag ? ": " : "", diag ? diag : "");

  } else if (msg->type == SLICE_CTRL_SM_V0_UE_SLICE_ASSOC) {
    /* UEs reach their slice through the S-NSSAI on their data radio bearer,
       which the MAC already holds, so an explicit association by RNTI is not
       needed here. Accepting it silently would be misleading. */
    LOG_W(NR_MAC, "[SLICE] CONTROL ASSOC received and ignored. UEs are mapped to "
                  "slices by S-NSSAI, not by RNTI, in this build.\n");
    ok = false;

  } else {
    LOG_E(NR_MAC, "[SLICE] unknown control message type %d\n", (int)msg->type);
    ok = false;
  }

  free(diag);

  /* The answer is built exactly as upstream built it. Returning a CONTROL
     FAILURE with a diagnostic to the RIC needs the outcome union populated,
     which is a separate change; for now a refusal is visible in the gNB log
     rather than at the xApp. */
  sm_ag_if_ans_t ans = {.type = CTRL_OUTCOME_SM_AG_IF_ANS_V0};
  ans.ctrl_out.type = SLICE_AGENT_IF_CTRL_ANS_V0;
  return ans;
}
