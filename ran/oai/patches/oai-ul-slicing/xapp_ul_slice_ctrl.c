/*
 * Uplink slice control xApp.
 *
 * FlexRIC's own xapp_slice_moni_ctrl hardcodes its slice configuration and
 * fills only the downlink section, setting add_ul->len_slices = 0. This one
 * takes the uplink allocation from the environment so an allocation vector can
 * be driven from a shell, a script or a policy without recompiling between
 * runs, which is what makes a sweep possible.
 *
 * Usage
 *   UL_SLICES="1:12 2:20 3:8"      absolute resource blocks per slice
 *   UL_SLICES="1:0.25 2:0.40"      fraction of the cell per slice
 *   UL_SLICE_DELETE="1 2 3"        remove these slices instead
 *   UL_SLICE_SST=1                 service type written into each label
 *   UL_SLICE_MONITOR=1             also subscribe to slice indications
 *
 * A value containing a decimal point is sent as NVS reserved capacity, and an
 * integer is sent as a static range whose width is the requested block count.
 * The ranges are laid out contiguously so the request reads as a genuine
 * partition in a packet capture, even though the gNB honours only the width.
 *
 * Slice indications are NOT subscribed to by default. The OAI agent still
 * fills them from FlexRIC's random test data generator, so the numbers would
 * be synthetic. Set UL_SLICE_MONITOR=1 if you want to see them anyway.
 */

#include "../../../../src/xApp/e42_xapp_api.h"
#include "../../../../src/util/alg_ds/alg/defer.h"
#include "../../../../src/util/time_now_us.h"
#include "../../../../src/sm/slice_sm/slice_sm_id.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define MAX_UL_SLICES 8

typedef struct {
  uint32_t id;
  bool fractional;
  uint32_t prb;   /* when absolute */
  float pct;      /* when fractional */
} req_slice_t;

static int parse_slices(const char *spec, req_slice_t *out, int max)
{
  int n = 0;
  char *dup = strdup(spec);
  assert(dup != NULL);
  for (char *tok = strtok(dup, " ,\t"); tok != NULL && n < max; tok = strtok(NULL, " ,\t")) {
    char *colon = strchr(tok, ':');
    if (colon == NULL) {
      fprintf(stderr, "skipping '%s', expected <id>:<value>\n", tok);
      continue;
    }
    *colon = '\0';
    out[n].id = (uint32_t)strtoul(tok, NULL, 0);
    const char *v = colon + 1;
    if (strchr(v, '.') != NULL) {
      out[n].fractional = true;
      out[n].pct = strtof(v, NULL);
    } else {
      out[n].fractional = false;
      out[n].prb = (uint32_t)strtoul(v, NULL, 0);
    }
    n++;
  }
  free(dup);
  return n;
}

/* Match FlexRIC's own allocation convention exactly: len bytes, no terminator,
   so that free_slice_ctrl_msg frees what it expects to free. */
static void set_str(char **dst, uint32_t *len, const char *src)
{
  *len = (uint32_t)strlen(src);
  *dst = malloc(*len);
  assert(*dst != NULL && "memory exhausted");
  memcpy(*dst, src, *len);
}

static void fill_ul_slices(slice_conf_t *add, const req_slice_t *req, int n, uint8_t sst,
                           const char *sched)
{
  /* Downlink is left empty. This gNB implements uplink slicing only, and
     sending a downlink section it would ignore would misrepresent the request. */
  ul_dl_slice_conf_t *dl = &add->dl;
  set_str(&dl->sched_name, &dl->len_sched_name, "PF");
  dl->len_slices = 0;

  ul_dl_slice_conf_t *ul = &add->ul;
  /* The scheduler name carries the work-conserving choice to the gNB. */
  set_str(&ul->sched_name, &ul->len_sched_name, sched);
  ul->len_slices = (uint32_t)n;
  ul->slices = calloc(ul->len_slices, sizeof(fr_slice_t));
  assert(ul->slices != NULL && "memory exhausted");

  uint32_t cursor = 0;
  for (int i = 0; i < n; i++) {
    fr_slice_t *s = &ul->slices[i];
    s->id = req[i].id;

    char label[32];
    snprintf(label, sizeof(label), "sst=%u", sst);
    set_str(&s->label, &s->len_label, label);
    set_str(&s->sched, &s->len_sched, "PF");

    if (req[i].fractional) {
      s->params.type = SLICE_ALG_SM_V0_NVS;
      s->params.u.nvs.conf = SLICE_SM_NVS_V0_CAPACITY;
      s->params.u.nvs.u.capacity.u.pct_reserved = req[i].pct;
      printf("  UL slice %u  sst %u  reserved capacity %.3f\n", s->id, sst, req[i].pct);
    } else {
      s->params.type = SLICE_ALG_SM_V0_STATIC;
      s->params.u.sta.pos_low = cursor;
      s->params.u.sta.pos_high = cursor + (req[i].prb > 0 ? req[i].prb - 1 : 0);
      cursor += req[i].prb;
      printf("  UL slice %u  sst %u  PRB [%u, %u]  width %u\n",
             s->id, sst, s->params.u.sta.pos_low, s->params.u.sta.pos_high, req[i].prb);
    }
  }
}

static void fill_ul_delete(del_slice_conf_t *del, const char *spec)
{
  uint32_t ids[MAX_UL_SLICES];
  uint32_t n = 0;
  char *dup = strdup(spec);
  assert(dup != NULL);
  for (char *tok = strtok(dup, " ,\t"); tok != NULL && n < MAX_UL_SLICES; tok = strtok(NULL, " ,\t"))
    ids[n++] = (uint32_t)strtoul(tok, NULL, 0);
  free(dup);

  del->len_dl = 0;
  del->len_ul = n;
  if (n > 0) {
    del->ul = calloc(n, sizeof(uint32_t));
    assert(del->ul != NULL);
    for (uint32_t i = 0; i < n; i++) {
      del->ul[i] = ids[i];
      printf("  remove UL slice %u\n", ids[i]);
    }
  }
}

static void sm_cb_slice(sm_ag_if_rd_t const *rd)
{
  assert(rd != NULL);
  assert(rd->type == INDICATION_MSG_AGENT_IF_ANS_V0);
  assert(rd->ind.type == SLICE_STATS_V0);
  printf("SLICE indication, latency %ld us. NOTE: the OAI agent still fills "
         "these from a test data generator, so treat them as synthetic.\n",
         time_now_us() - rd->ind.slice.msg.tstamp);
}

int main(int argc, char *argv[])
{
  const char *spec = getenv("UL_SLICES");
  const char *del_spec = getenv("UL_SLICE_DELETE");
  const char *sst_env = getenv("UL_SLICE_SST");
  const bool monitor = getenv("UL_SLICE_MONITOR") != NULL;
  /* UL_SLICE_RESIDUE selects how unclaimed blocks are treated.
     hard (default), prop, or greedy. UL_SLICE_WC=1 still selects greedy. */
  const char *rm = getenv("UL_SLICE_RESIDUE");
  const char *sched = "PF";
  if (rm && (strstr(rm, "prop") || strstr(rm, "PROP"))) sched = "PF_PROP";
  else if (rm && (strstr(rm, "greedy") || strstr(rm, "hard") == NULL && strstr(rm, "wc"))) sched = "PF_WC";
  else if (getenv("UL_SLICE_WC")) sched = "PF_WC";
  const uint8_t sst = sst_env ? (uint8_t)strtoul(sst_env, NULL, 0) : 1;

  if (spec == NULL && del_spec == NULL) {
    fprintf(stderr,
            "Nothing to do. Set one of:\n"
            "  UL_SLICES=\"1:12 2:20\"      absolute resource blocks\n"
            "  UL_SLICES=\"1:0.25 2:0.40\"  fraction of the cell\n"
            "  UL_SLICE_DELETE=\"1 2\"      remove slices\n");
    return 1;
  }

  fr_args_t args = init_fr_args(argc, argv);
  init_xapp_api(&args);
  sleep(1);

  e2_node_arr_xapp_t nodes = e2_nodes_xapp_api();
  defer({ free_e2_node_arr_xapp(&nodes); });
  assert(nodes.len > 0 && "no E2 node connected");
  printf("Connected E2 nodes = %d\n", nodes.len);

  sm_ans_xapp_t *handle = NULL;
  if (monitor) {
    handle = calloc(nodes.len, sizeof(sm_ans_xapp_t));
    assert(handle != NULL);
  }

  for (size_t i = 0; i < nodes.len; i++) {
    bool has_slice_sm = false;
    for (size_t j = 0; j < nodes.n[i].len_rf; j++)
      if (nodes.n[i].rf[j].id == SM_SLICE_ID)
        has_slice_sm = true;
    if (!has_slice_sm) {
      printf("node %zu does not declare RAN function %d, skipping\n", i, SM_SLICE_ID);
      continue;
    }

    if (monitor) {
      const char *inter_t = "5_ms";
      handle[i] = report_sm_xapp_api(&nodes.n[i].id, SM_SLICE_ID, (void *)inter_t, sm_cb_slice);
      assert(handle[i].success == true);
      sleep(1);
    }

    if (spec != NULL) {
      req_slice_t req[MAX_UL_SLICES];
      int n = parse_slices(spec, req, MAX_UL_SLICES);
      if (n == 0) {
        fprintf(stderr, "no usable slice specifications in UL_SLICES\n");
        break;
      }
      printf("sending SLICE CONTROL ADD to node %zu, scheduler \"%s\"\n", i, sched);
      slice_ctrl_req_data_t msg = {0};
      msg.msg.type = SLICE_CTRL_SM_V0_ADD;
      fill_ul_slices(&msg.msg.u.add_mod_slice, req, n, sst, sched);
      control_sm_xapp_api(&nodes.n[i].id, SM_SLICE_ID, &msg);
      free_slice_ctrl_msg(&msg.msg);
      sleep(1);
    }

    if (del_spec != NULL) {
      printf("sending SLICE CONTROL DEL to node %zu\n", i);
      slice_ctrl_req_data_t msg = {0};
      msg.msg.type = SLICE_CTRL_SM_V0_DEL;
      fill_ul_delete(&msg.msg.u.del_slice, del_spec);
      control_sm_xapp_api(&nodes.n[i].id, SM_SLICE_ID, &msg);
      /* free_slice_ctrl_msg is deliberately NOT called on the delete message.
         It segfaults on a del_slice_conf_t carrying an uplink list and an empty
         downlink one, which is the reverse of the shape FlexRIC's own example
         builds and evidently the only shape its free path was tested against.
         The message has already been sent and acknowledged by this point and
         the process exits moments later, so the kernel reclaims the memory.
         Crashing after a successful control action is far worse than leaking
         a few bytes at exit. */
      sleep(1);
    }
  }

  if (monitor) {
    sleep(5);
    for (int i = 0; i < nodes.len; i++)
      if (handle[i].success)
        rm_report_sm_xapp_api(handle[i].u.handle);
    free(handle);
  }

  sleep(1);
  while (try_stop_xapp_api() == false)
    usleep(1000);

  printf("done. Check the gNB log for [SLICE] CONTROL ADD.\n");
  return 0;
}
