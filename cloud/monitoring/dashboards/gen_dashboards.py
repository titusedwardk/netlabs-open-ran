#!/usr/bin/env python3
"""Generate the netLabs!UG-5G Grafana dashboards (JSON) into this directory:
  netlabs5g-overview.json  Network overview (home dashboard)
  netlabs5g-sites.json     Cells and backhaul, per site
  netlabs5g-core.json      Core network functions (Open5GS AMF/SMF/UPF/PCF, pods)
  netlabs5g-e2.json        RAN control (E2): per-tenant uplink PRBs vs quota, control loop health; emulation vs over the air
  netlabs5g-ran.json       RAN (E2): near-RT RIC telemetry per cell (phones, throughput, PRB use, CQI/MCS/BLER, RLC buffer) and E2 connection state
  netlabs5g-latency.json   Network paths and latency: per-site latency budget (where the milliseconds go), path strip,
                           per-segment heatmaps and loss, hop-by-hop internet path, site network, capacity, phones, IMS
  netlabs5g-alerts.json    Alerts and events (firing alerts, alert timeline, reboots / power cuts, gNB and core restarts)
  netlabs5g-logs.json      Logs (Loki): gNB and 5g-up per site, core and IMS pods, error / reject rates
  netlabs5g-phones.json    One phone: identity, cell, round trip and wake-up time, sessions, its core log lines
  netlabs5g-slo.json       Service levels: cell and backhaul availability, latency objective, registration / session success
  netlabs5g-public.json    Public aggregate overview, without variables, links or annotations
Internal dashboards carry event annotations: firing alerts, site reboots (power cuts), gNB up/down, core pod restarts.
Metric sources: Open5GS 2.7.5 NF metrics (fivegs_*, gnb, ran_ue, ...), netlabs5g hub exporter (netlabs5g_backhaul_*),
netlabs5g site exporters (netlabs5g_gnb_*, netlabs5g_cell_*, netlabs5g_ue_*, netlabs5g_host_*), netlabs5g ops (netlabs5g_subscribers_total),
kube-state-metrics and cAdvisor. Run after changing: python3 gen_dashboards.py && ../deploy.sh
"""
import argparse, json, pathlib
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output-dir", type=pathlib.Path, default=pathlib.Path(__file__).parent,
                    help="write generated dashboards here (use a temporary directory for offline checks)")
D = parser.parse_args().output_dir
D.mkdir(parents=True, exist_ok=True)
DS = {"type": "prometheus", "uid": "prometheus"}
LOKI = {"type": "loki", "uid": "loki"}
ANNOTATIONS = [
    {"datasource": DS, "enable": True, "name": "Alerts", "iconColor": "#d44a3a", "step": "60s", "useValueForTime": True,
     "expr": "ALERTS_FOR_STATE * 1000", "titleFormat": "{{alertname}}", "textFormat": "{{site}} {{target}} {{pod}}", "tagKeys": "severity,site"},
    {"datasource": DS, "enable": True, "name": "Reboots / power cuts", "iconColor": "#8f3bb8", "step": "60s",
     "expr": "changes(netlabs5g_host_boot_time_seconds[2m]) > 0", "titleFormat": "{{site}} rebooted", "tagKeys": "site"},
    {"datasource": DS, "enable": True, "name": "gNB up/down", "iconColor": "#e0a526", "step": "60s",
     "expr": "changes(netlabs5g_gnb_up[2m]) > 0", "titleFormat": "{{site}} gNB started or stopped", "tagKeys": "site"},
    {"datasource": DS, "enable": True, "name": "Core restarts", "iconColor": "#1f78c1", "step": "60s",
     "expr": 'increase(kube_pod_container_status_restarts_total{namespace=~"open5gs|ims"}[2m]) > 0', "titleFormat": "{{pod}} restarted", "tagKeys": "namespace"},
]

class Dash:
    def __init__(self, uid, title, desc):
        self.d = {"uid": uid, "title": title, "description": desc, "tags": ["netlabs5g"], "timezone": "Etc/UTC", "editable": False,
                  "schemaVersion": 39, "version": 1, "refresh": "30s", "time": {"from": "now-6h", "to": "now"},
                  "graphTooltip": 1, "panels": [], "templating": {"list": []}, "annotations": {"list": [dict(a) for a in ANNOTATIONS]},
                  "links": [{"title": "netLabs!UG-5G dashboards", "type": "dashboards", "tags": ["netlabs5g"], "asDropdown": True},
                            {"title": "Ops (subscribers)", "type": "link", "url": "http://10.10.0.245/", "targetBlank": True}]}
        self.y = 0; self.id = 0
    def row(self, title):
        self.id += 1; self.d["panels"].append({"id": self.id, "type": "row", "title": title, "collapsed": False,
                                                "gridPos": {"h": 1, "w": 24, "x": 0, "y": self.y}, "panels": []}); self.y += 1
    def add(self, panels, h):
        x = 0
        for p in panels:
            self.id += 1; p["id"] = self.id; p["gridPos"] = {"h": h, "w": p.pop("_w"), "x": x, "y": self.y}; x += p["gridPos"]["w"]
            self.d["panels"].append(p)
        self.y += h
    def var(self, name, query, label, multi=True):
        self.d["templating"]["list"].append({"name": name, "label": label, "type": "query", "datasource": DS, "refresh": 2,
            "query": {"query": query, "refId": "v"}, "definition": query, "includeAll": multi, "multi": multi, "sort": 1,
            "current": {"text": "All", "value": "$__all"} if multi else {}})
    def save(self):
        (D / f"{self.d['uid']}.json").write_text(json.dumps(self.d, indent=1)); print("wrote", self.d["uid"])

def t(expr, legend="", instant=False, table=False):
    return {"datasource": DS, "expr": expr, "legendFormat": legend, "instant": instant or table, "range": not (instant or table),
            **({"format": "table"} if table else {})}
def refs(ts):
    for i, x in enumerate(ts): x["refId"] = chr(65 + i)
    return ts
def stat(title, ts, w=3, unit="none", desc="", thresholds=None, decimals=None, mapping=None, color="value"):
    fc = {"unit": unit, "color": {"mode": "thresholds"},
          "thresholds": {"mode": "absolute", "steps": thresholds or [{"color": "#0f6e6e", "value": None}]}}
    if decimals is not None: fc["decimals"] = decimals
    if mapping: fc["mappings"] = mapping
    return {"_w": w, "type": "stat", "title": title, "description": desc, "datasource": DS, "targets": refs(ts),
            "fieldConfig": {"defaults": fc, "overrides": []},
            "options": {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}, "colorMode": color,
                        "graphMode": "area", "textMode": "auto", "justifyMode": "center"}}
def ts(title, targets, w=12, unit="none", desc="", stack=False, minv=None):
    custom = {"drawStyle": "line", "lineWidth": 1, "fillOpacity": 12, "showPoints": "never", "spanNulls": True,
              "stacking": {"mode": "normal" if stack else "none", "group": "A"}}
    fc = {"unit": unit, "custom": custom, "color": {"mode": "palette-classic"}}
    if minv is not None: fc["min"] = minv
    return {"_w": w, "type": "timeseries", "title": title, "description": desc, "datasource": DS, "targets": refs(targets),
            "fieldConfig": {"defaults": fc, "overrides": []},
            "options": {"legend": {"displayMode": "list", "placement": "bottom", "showLegend": True}, "tooltip": {"mode": "multi", "sort": "desc"}}}
def table(title, targets, rename, w=24, desc="", units=None, join=None, numeric=(), sort=None, order=None, hide=()):
    ov = [{"matcher": {"id": "byName", "options": n}, "properties": [{"id": "unit", "value": u}]} for n, u in (units or {}).items()]
    tr = [{"id": "joinByField", "options": {"byField": join, "mode": "outer"}} if join else {"id": "merge", "options": {}}]
    if numeric:
        tr.append({"id": "convertFieldType", "options": {"conversions": [{"targetField": f, "destinationType": "number"} for f in numeric]}})
    org = {"excludeByName": {k: True for k in ("Time", "__name__", "job", "instance")} | {f"Time {i}": True for i in range(1, 6)}
                                | {f"__name__ {i}": True for i in range(1, 6)} | {h: True for h in hide}, "renameByName": rename}
    if order: org["indexByName"] = {n: i for i, n in enumerate(order)}
    tr.append({"id": "organize", "options": org})
    opts = {"showHeader": True}
    if sort: opts["sortBy"] = [{"displayName": sort, "desc": False}]
    return {"_w": w, "type": "table", "title": title, "description": desc, "datasource": DS, "targets": refs(targets), "transformations": tr,
            "fieldConfig": {"defaults": {"custom": {"align": "auto"}}, "overrides": ov}, "options": opts}
def heatmap(title, expr, w=8, desc=""):
    return {"_w": w, "type": "heatmap", "title": title, "description": desc, "datasource": DS,
            "targets": refs([{"datasource": DS, "expr": expr, "format": "heatmap", "legendFormat": "{{le}}", "range": True, "instant": False}]),
            "fieldConfig": {"defaults": {"custom": {"scaleDistribution": {"type": "linear"}, "hideFrom": {"legend": False, "tooltip": False, "viz": False}}}, "overrides": []},
            "options": {"calculate": False, "yAxis": {"unit": "ms", "axisPlacement": "left"}, "cellGap": 1, "rowsFrame": {"layout": "auto"},
                        "color": {"mode": "scheme", "scheme": "Oranges", "steps": 64, "exponent": 0.5, "fill": "dark-orange", "reverse": False},
                        "filterValues": {"le": 1e-9}, "tooltip": {"mode": "single", "yHistogram": True, "showColorScale": False},
                        "legend": {"show": True}, "showValue": "never", "exemplars": {"color": "rgba(255,0,255,0.7)"}}}
def budget_bars(title, w=24, desc=""):
    return {"_w": w, "type": "barchart", "title": title, "description": desc, "datasource": DS,
            "targets": refs([t('netlabs5g:latency_budget_ms{site=~"$site"}', table=True)]),
            "transformations": [{"id": "groupingToMatrix", "options": {"columnField": "part", "rowField": "site", "valueField": "Value", "emptyValue": "zero"}},
                                {"id": "organize", "options": {"indexByName": {"site\\part": 0, "1 site LAN/Wi-Fi": 1, "2 internet path + WireGuard": 2,
                                    "3 hub to core node": 3, "4 core node to UPF pod": 4, "5 radio (gNB + air)": 5, "6 UPF to internet (N6)": 6}}}],
            "fieldConfig": {"defaults": {"unit": "ms", "decimals": 1, "color": {"mode": "palette-classic"},
                                         "custom": {"fillOpacity": 85, "lineWidth": 0, "gradientMode": "none"}}, "overrides": []},
            "options": {"orientation": "horizontal", "stacking": "normal", "showValue": "never", "groupWidth": 0.7, "barWidth": 0.9,
                        "xTickLabelRotation": 0, "legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
                        "tooltip": {"mode": "multi", "sort": "none"}, "text": {"valueSize": 12}}}
def logs(title, expr, w=24, desc=""):
    return {"_w": w, "type": "logs", "title": title, "description": desc, "datasource": LOKI,
            "targets": refs([{"datasource": LOKI, "expr": expr, "queryType": "range"}]),
            "options": {"showTime": True, "wrapLogMessage": True, "sortOrder": "Descending", "enableLogDetails": True,
                        "dedupStrategy": "none", "prettifyLogMessage": False, "showLabels": False, "showCommonLabels": False}}
def lts(title, targets, w=12, unit="none", desc=""):
    p = ts(title, [], w=w, unit=unit, desc=desc); p["datasource"] = LOKI
    p["targets"] = refs([{"datasource": LOKI, "expr": e, "legendFormat": l, "queryType": "range"} for e, l in targets]); return p
def timeline(title, targets, w=24, desc="", mapping=None):
    return {"_w": w, "type": "state-timeline", "title": title, "description": desc, "datasource": DS, "targets": refs(targets),
            "fieldConfig": {"defaults": {"color": {"mode": "thresholds"}, "mappings": mapping or [],
                                         "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": None}, {"color": "red", "value": 1}]},
                                         "custom": {"fillOpacity": 80, "lineWidth": 0}}, "overrides": []},
            "options": {"showValue": "never", "mergeValues": True, "alignValue": "left", "rowHeight": 0.8,
                        "legend": {"displayMode": "list", "placement": "bottom", "showLegend": False}, "tooltip": {"mode": "single", "sort": "none"}}}
LAT = [{"color": "green", "value": None}, {"color": "#e0a526", "value": 15}, {"color": "red", "value": 50}]
E2E = [{"color": "green", "value": None}, {"color": "#e0a526", "value": 80}, {"color": "red", "value": 200}]
INET = 'namespace="open5gs",pod=~"open5gs-upf-.*",interface="ogstun"'
IMSUP = 'namespace="ims",pod=~"ims-core-.*",interface="ogstun2"'
def up_rate(sel, d): return f"sum(rate(container_network_{d}_bytes_total{{{sel}}}[2m])) * 8"
UP_DESC = ("User traffic through each UPF's TUN device (cAdvisor): receive = uplink from UEs, transmit = downlink to UEs. "
           "Open5GS 2.7.5 compiles its own N3 packet/volume counters out (#if 0, upstream issue #2210), so they stay 0.")
UPDOWN = [{"type": "value", "options": {"0": {"text": "DOWN", "color": "red"}, "1": {"text": "UP", "color": "green"}}}]
RED0 = [{"color": "red", "value": None}, {"color": "green", "value": 1}]

# ======================================================================= overview
o = Dash("netlabs5g-overview", "netLabs!UG-5G — Network overview",
         "Whole-network view: cells, sites, UEs, sessions, subscribers, traffic. Core counters need Open5GS metrics enabled.")
o.row("Health")
o.add([stat("Alerts firing", [t('count(ALERTS{alertstate="firing"}) or vector(0)')], w=4, decimals=0,
            thresholds=[{"color": "green", "value": None}, {"color": "#e0a526", "value": 1}, {"color": "red", "value": 3}],
            desc="Prometheus alerts firing now; details on the Alerts and events dashboard. SMS go to the recipients set in Ops -> Messages"),
       stat("Phone ↔ internet round trip, per site", [t("netlabs5g:latency_e2e_ms", "{{site}}")], w=10, unit="ms", decimals=0, thresholds=E2E,
            desc="Sum of the latency budget (medians): site LAN, internet path, hub, core, radio, N6. Breakdown on Network paths and latency"),
       table("Bottleneck per site", [t("netlabs5g:latency_bottleneck", table=True)], {"Value": "ms", "part": "largest part"}, w=10,
             desc="The part of the round trip that takes longest at each site")], 5)
o.row("Now")
o.add([stat("gNBs at the AMF", [t("max(gnb)")], desc="gNBs with an NG association at the AMF (Open5GS metric gnb), emulated (RF-simulator) gNBs included", thresholds=RED0),
       stat("Cells on air (sites)", [t("sum(netlabs5g_gnb_up)")], thresholds=RED0,
            desc="over-the-air nr-softmodem processes reported by the site exporters (RF-simulator gNBs are counted as emulation, not here). "
                 "Scheduler health per site is on the Cells and backhaul dashboard"),
       stat("Sites reachable", [t("sum(netlabs5g_backhaul_up{kind=`site`})")], desc="WireGuard handshake < 180 s and ping OK, seen at the hub"),
       stat("Cells not at the AMF", [t("clamp_min(sum(netlabs5g_gnb_up) + (sum(netlabs5g_gnb_emulation_up) or vector(0)) - max(gnb), 0)")],
            desc="cells on air that the AMF does not know (e.g. after an AMF restart the gNB keeps transmitting): restart that gNB",
            thresholds=[{"color": "green", "value": None}, {"color": "red", "value": 1}]),
       stat("UEs connected (RAN)", [t("max(ran_ue)")], desc="UEs with a RAN context at the AMF (Open5GS metric ran_ue)"),
       stat("UEs on cells", [t("sum(netlabs5g_cell_connected_ues)")], desc="UEs with MAC statistics at the gNBs"),
       stat("PDU sessions", [t("sum(fivegs_smffunction_sm_sessionnbr)")]),
       stat("QoS flows", [t("sum(fivegs_smffunction_sm_qos_flow_nbr)")], desc="incl. N5-created 5QI 1/2 flows during calls")], 4)
o.add([stat("Viewer PCs", [t("max(netlabs5g_clients_registered)")], w=3, desc="PCs with tunnel access to Grafana/Ops (core/site-admin.py add-client)"),
       stat("Subscribers", [t("max(netlabs5g_subscribers_total)")], w=3, desc="Open5GS subscriber database (manage at http://10.10.0.245)"),
       stat("IMS profiles", [t("max(netlabs5g_ims_subscribers_total)")], w=3, desc="PyHSS IMS subscribers (VoNR/ViNR)"),
       stat("UE registrations (1 h)", [t("sum(increase(fivegs_amffunction_rm_reginitsucc[1h]))")], w=3, decimals=0),
       stat("Registration failures (1 h)", [t("sum(increase(fivegs_amffunction_rm_reginitfail[1h]))")], w=4, decimals=0,
            thresholds=[{"color": "green", "value": None}, {"color": "#c8641e", "value": 1}]),
       stat("Core pods not ready", [t('count(kube_pod_status_ready{namespace=~"open5gs|ims",condition="false"} == 1) or vector(0)')], w=4,
            thresholds=[{"color": "green", "value": None}, {"color": "red", "value": 1}]),
       stat("Core restarts (24 h)", [t('sum(increase(kube_pod_container_status_restarts_total{namespace=~"open5gs|ims"}[24h]))')], w=4, decimals=0,
            thresholds=[{"color": "green", "value": None}, {"color": "#c8641e", "value": 1}])], 4)
o.row("Traffic")
o.add([ts("User plane at the UPFs", [t(up_rate(INET, "receive"), "internet UPF uplink"), t(up_rate(INET, "transmit"), "internet UPF downlink"),
                                     t(up_rate(IMSUP, "receive"), "ims UPF uplink (SIP + RTP)"), t(up_rate(IMSUP, "transmit"), "ims UPF downlink (SIP + RTP)")],
          unit="bps", desc=UP_DESC),
       ts("Backhaul per site (at the hub)", [t('rate(netlabs5g_backhaul_rx_bytes_total{kind=`site`}[2m]) * 8', "{{site}} from site"),
                                             t('rate(netlabs5g_backhaul_tx_bytes_total{kind=`site`}[2m]) * 8', "{{site}} to site")], unit="bps",
          desc="All traffic of a site (N2 + N3 + Xn) inside its WireGuard tunnel, measured at the hub")], 8)
o.add([ts("Radio throughput per cell (MAC)", [t('rate(netlabs5g_cell_dl_bytes_total[1m]) * 8', "{{site}} DL"),
                                              t('rate(netlabs5g_cell_ul_bytes_total[1m]) * 8', "{{site}} UL")], unit="bps"),
       ts("UEs per cell", [t("netlabs5g_cell_connected_ues", "{{site}}")], minv=0)], 8)
o.row("Sites")
o.add([table("Sites", [t("max by (site) (netlabs5g_backhaul_up{kind=`site`})", table=True), t('max by (site) (netlabs5g_backhaul_rtt_ms{kind=`site`,stat="avg"})', table=True),
                       t("max by (site) (netlabs5g_backhaul_loss_ratio{kind=`site`})", table=True), t("max by (site) (netlabs5g_backhaul_handshake_age_seconds{kind=`site`})", table=True),
                       t("max by (site) (netlabs5g_gnb_up)", table=True), t("max by (site) (netlabs5g_gnb_ng_setup)", table=True),
                       t("max by (site) (netlabs5g_gnb_scheduler_alive)", table=True), t("max by (site) (netlabs5g_cell_connected_ues)", table=True),
                       t('min by (site) (netlabs5g_host_cpu_mhz{stat="min"})', table=True)],
             {"Value #A": "backhaul up", "Value #B": "RTT avg", "Value #C": "loss", "Value #D": "handshake age",
              "Value #E": "gNB up", "Value #F": "NG setup", "Value #G": "scheduler", "Value #H": "UEs", "Value #I": "CPU min MHz"},
             units={"RTT avg": "ms", "loss": "percentunit", "handshake age": "s"})], 7)
o.row("Signalling")
o.add([ts("Registrations (per min)", [t("sum(rate(fivegs_amffunction_rm_reginitreq[5m])) * 60", "initial requests"),
                                      t("sum(rate(fivegs_amffunction_rm_reginitsucc[5m])) * 60", "initial accepted"),
                                      t("sum(rate(fivegs_amffunction_rm_regmobreq[5m])) * 60", "mobility requests"),
                                      t("sum(rate(fivegs_amffunction_rm_reginitfail[5m])) * 60", "initial failed")], w=8),
       ts("PDU sessions (per min)", [t("sum(rate(fivegs_smffunction_sm_pdusessioncreationreq{snssai!=``}[5m])) * 60", "requests"),
                                     t("sum(rate(fivegs_smffunction_sm_pdusessioncreationsucc[5m])) * 60", "created"),
                                     t("sum(rate(fivegs_smffunction_sm_pdusessioncreationfail[5m])) * 60", "failed")], w=8),
       ts("Paging and N5 policy (per min)", [t("sum(rate(fivegs_amffunction_mm_paging5greq[5m])) * 60", "paging requests"),
                                             t("sum(rate(fivegs_amffunction_mm_paging5gsucc[5m])) * 60", "paging success"),
                                             t("sum(rate(fivegs_pcffunction_pa_policysmassoreq[5m])) * 60", "SM policy associations")], w=8)], 8)
o.save()

# ======================================================================= sites
s = Dash("netlabs5g-sites", "netLabs!UG-5G — Cells and backhaul", "Per gNB site: radio (from the site exporter) and backhaul (from the hub exporter).")
s.var("site", "label_values(netlabs5g_site_info{kind!=`client`}, site)", "Site")
S = 'site=~"$site"'
s.row("State")
s.add([stat("gNB", [t(f"max(netlabs5g_gnb_up{{{S}}})")], mapping=UPDOWN, thresholds=RED0),
       stat("NG to AMF", [t(f"max(netlabs5g_gnb_ng_setup{{{S}}})")], mapping=UPDOWN, thresholds=RED0,
            desc="DOWN while the gNB runs = the AMF association was lost (e.g. AMF restart): restart the gNB (5g-down; 5g-up)"),
       stat("Scheduler", [t(f"max(netlabs5g_gnb_scheduler_alive{{{S}}})")], mapping=UPDOWN, thresholds=RED0),
       stat("Backhaul", [t(f"max(netlabs5g_backhaul_up{{{S}}})")], mapping=UPDOWN, thresholds=RED0),
       stat("UEs", [t(f"sum(netlabs5g_cell_connected_ues{{{S}}})")]),
       stat("RTT (avg)", [t(f'avg(netlabs5g_backhaul_rtt_ms{{{S},stat="avg"}})')], unit="ms",
            thresholds=[{"color": "green", "value": None}, {"color": "#c8641e", "value": 100}, {"color": "red", "value": 250}]),
       stat("Watchdog restarts", [t(f"max(netlabs5g_gnb_watchdog_restarts{{{S}}})")],
            thresholds=[{"color": "green", "value": None}, {"color": "#c8641e", "value": 1}]),
       stat("CPU clock (min)", [t(f'min(netlabs5g_host_cpu_mhz{{{S},stat="min"}})')], unit="MHz",
            desc="below ~1500 MHz under load the gNB cannot keep real time", thresholds=[{"color": "red", "value": None}, {"color": "green", "value": 1500}])], 4)
TUNNEL = [{"type": "value", "options": {"0": {"text": "no fallback", "color": "#8e8e8e"}, "1": {"text": "UDP", "color": "green"},
                                        "2": {"text": "TCP fallback", "color": "#e0a526"}}}]
s.add([table("Station builds", [t(f"netlabs5g_build_info{{{S}}}", table=True)],
             {"site": "Station", "release": "Release", "oai": "OAI", "patches": "Patches", "e2": "E2"},
             hide=("Value",), order=("site", "release", "oai", "patches", "e2"), w=16,
             desc="Installed portable build (native means no BUILD_INFO). StationBuildMismatch compares on-air stations with bootstrap.sh's release pin."),
       stat("Tunnel path", [t(f'max by (site) (netlabs5g_tunnel_transport{{{S},transport="tcp"}}) + 1 '
                              f'or max by (site) (netlabs5g_tunnel_fallback_installed{{{S}}}) * 0', "{{site}}")], w=8, mapping=TUNNEL,
            thresholds=[{"color": "#8e8e8e", "value": None}, {"color": "green", "value": 1}, {"color": "#e0a526", "value": 2}],
            desc="How each station's WireGuard reaches the hub. UDP: normal. TCP fallback: UDP to the hub is blocked, so the tunnel runs "
                 "through SSH (cell OK, higher latency; alert TunnelOnTcpFallback after 30 min). No fallback: the netlabs5g-tunnel-tcp "
                 "service is not installed or not running (sudo netlabs5g-site tunnel-tcp on). TunnelFallbackNotReady: SSH to the hub is down.")], 5)
s.row("Backhaul (site ↔ core, at the hub)")
s.add([ts("Backhaul throughput", [t(f"rate(netlabs5g_backhaul_rx_bytes_total{{{S}}}[1m]) * 8", "{{site}} uplink (site → core)"),
                                  t(f"rate(netlabs5g_backhaul_tx_bytes_total{{{S}}}[1m]) * 8", "{{site}} downlink (core → site)")], w=8, unit="bps"),
       ts("Backhaul round-trip time", [t(f"netlabs5g_backhaul_rtt_ms{{{S}}}", "{{site}} {{stat}}")], w=8, unit="ms"),
       ts("Backhaul loss and handshake age", [t(f"netlabs5g_backhaul_loss_ratio{{{S}}} * 100", "{{site}} loss %"),
                                              t(f"netlabs5g_backhaul_handshake_age_seconds{{{S}}}", "{{site}} handshake age s")], w=8)], 8)
s.row("Radio (cell)")
s.add([ts("Radio throughput (MAC)", [t(f"rate(netlabs5g_cell_dl_bytes_total{{{S}}}[1m]) * 8", "{{site}} DL"),
                                     t(f"rate(netlabs5g_cell_ul_bytes_total{{{S}}}[1m]) * 8", "{{site}} UL")], w=8, unit="bps"),
       ts("Connected UEs", [t(f"netlabs5g_cell_connected_ues{{{S}}}", "{{site}}")], w=8, minv=0),
       ts("Random access and connections (per min)", [t(f"rate(netlabs5g_cell_ra_attempts_total{{{S}}}[2m]) * 60", "{{site}} RA attempts"),
                                                     t(f"rate(netlabs5g_cell_ra_failures_total{{{S}}}[2m]) * 60", "{{site}} RA failures"),
                                                     t(f"rate(netlabs5g_cell_rrc_connections_total{{{S}}}[5m]) * 60", "{{site}} RRC connections")], w=8,
          desc="High RA failures with few connections = interference or a co-channel neighbour (report 13.10)")], 8)
s.row("Per UE")
s.add([ts("RSRP (UE-reported)", [t(f"netlabs5g_ue_rsrp_dbm{{{S}}}", "{{site}} {{rnti}}")], w=8, unit="dBm"),
       ts("PUSCH SNR (gNB)", [t(f"netlabs5g_ue_pusch_snr_db{{{S}}}", "{{site}} {{rnti}}")], w=8, unit="dB"),
       ts("BLER", [t(f"netlabs5g_ue_dl_bler{{{S}}}", "{{site}} {{rnti}} DL"), t(f"netlabs5g_ue_ul_bler{{{S}}}", "{{site}} {{rnti}} UL")], w=8, unit="percentunit")], 8)
s.add([ts("MCS", [t(f"netlabs5g_ue_dl_mcs{{{S}}}", "{{site}} {{rnti}} DL"), t(f"netlabs5g_ue_ul_mcs{{{S}}}", "{{site}} {{rnti}} UL")], w=8),
       ts("Per-UE throughput (MAC)", [t(f"rate(netlabs5g_ue_dl_bytes_total{{{S}}}[1m]) * 8", "{{site}} {{rnti}} DL"),
                                      t(f"rate(netlabs5g_ue_ul_bytes_total{{{S}}}[1m]) * 8", "{{site}} {{rnti}} UL")], w=8, unit="bps"),
       ts("Host CPU clock and load", [t(f"netlabs5g_host_cpu_mhz{{{S}}}", "{{site}} MHz {{stat}}"), t(f"netlabs5g_host_load1{{{S}}} * 100", "{{site}} load ×100")], w=8)], 8)
s.save()

# ======================================================================= core
c = Dash("netlabs5g-core", "netLabs!UG-5G — Core network functions", "Open5GS 2.7.5 NF counters (need metrics enabled) and pod resources.")
N = 'namespace=~"open5gs|ims"'
c.row("AMF")
c.add([stat("gNBs", [t("max(gnb)")], w=4), stat("UEs (RAN context)", [t("max(ran_ue)")], w=4), stat("AMF sessions", [t("max(amf_session)")], w=4),
       stat("Registered subscribers", [t("sum(fivegs_amffunction_rm_registeredsubnbr)")], w=4),
       stat("Auth rejects (24 h)", [t("sum(increase(fivegs_amffunction_amf_authreject[24h]))")], w=4, decimals=0),
       stat("Auth failures (24 h)", [t("sum(increase(fivegs_amffunction_amf_authfail[24h]))")], w=4, decimals=0)], 4)
c.add([ts("Registrations by type (per min)", [t(f"sum(rate(fivegs_amffunction_rm_reg{k}req[5m])) * 60", f"{k} req") for k in ("init", "mob", "period")] +
                                             [t(f"sum(rate(fivegs_amffunction_rm_reg{k}succ[5m])) * 60", f"{k} ok") for k in ("init", "mob", "period")]),
       ts("Authentication and configuration update (per min)", [t("sum(rate(fivegs_amffunction_amf_authreq[5m])) * 60", "auth requests"),
                                                                t("sum(rate(fivegs_amffunction_amf_authreject[5m])) * 60", "auth rejects"),
                                                                t("sum(rate(fivegs_amffunction_mm_confupdate[5m])) * 60", "config updates")])], 8)
c.row("SMF / PCF")
c.add([stat("UEs active (SMF)", [t("max(ues_active)")], w=4), stat("PDU sessions", [t("sum(fivegs_smffunction_sm_sessionnbr)")], w=4),
       stat("QoS flows", [t("sum(fivegs_smffunction_sm_qos_flow_nbr)")], w=4), stat("PFCP peers (SMF)", [t('max(pfcp_peers_active{nf="smf"})')], w=4,
       desc="UPFs associated: 2 expected (internet + ims)"), stat("PCF SM sessions", [t("sum(fivegs_pcffunction_pa_sessionnbr)")], w=4),
       stat("N4 establishment failures (24 h)", [t("sum(increase(fivegs_smffunction_sm_n4sessionestabfail[24h]))")], w=4, decimals=0)], 4)
c.add([ts("PDU sessions and QoS flows", [t("sum(fivegs_smffunction_sm_sessionnbr)", "PDU sessions"), t("sum(fivegs_smffunction_sm_qos_flow_nbr)", "QoS flows")]),
       ts("N5 / policy (per min)", [t("sum(rate(fivegs_pcffunction_pa_policysmassoreq[5m])) * 60", "SM policy assoc req"),
                                    t("sum(rate(fivegs_pcffunction_pa_policysmassosucc[5m])) * 60", "SM policy assoc ok"),
                                    t("sum(rate(fivegs_pcffunction_pa_policyamassoreq[5m])) * 60", "AM policy assoc req")])], 8)
c.row("UPF")
c.add([ts("User plane per UPF", [t(up_rate(INET, "receive"), "internet UL"), t(up_rate(INET, "transmit"), "internet DL"),
                                 t(up_rate(IMSUP, "receive"), "ims UL"), t(up_rate(IMSUP, "transmit"), "ims DL")], unit="bps", desc=UP_DESC),
       ts("UPF sessions and PFCP", [t("sum by (nf) (fivegs_upffunction_upf_sessionnbr)", "{{nf}} sessions"),
                                    t("sum by (nf) (pfcp_peers_active)", "{{nf}} PFCP peers")], minv=0)], 8)
c.row("Pods")
c.add([ts("CPU by pod", [t(f'sum by (pod) (rate(container_cpu_usage_seconds_total{{{N},container!=""}}[5m]))', "{{pod}}")], w=8, unit="short"),
       ts("Memory by pod", [t(f'sum by (pod) (container_memory_working_set_bytes{{{N},container!=""}})', "{{pod}}")], w=8, unit="bytes"),
       table("Pod readiness and restarts", [t(f'max by (namespace, pod) (kube_pod_status_ready{{{N},condition="true"}})', table=True),
                                            t(f'sum by (namespace, pod) (kube_pod_container_status_restarts_total{{{N}}})', table=True)],
             {"Value #A": "ready", "Value #B": "restarts"}, w=8)], 9)
c.save()


# ------------------------------------------------------------------------------------------ RAN control (E2)
e = Dash("netlabs5g-e2", "netLabs!UG-5G — RAN control (E2)",
         "Near-RT RIC control of uplink slice quotas: the uplink-slice controller's MAC service-model telemetry and control actions "
         "(e2_exporter on each controller host). mode=emulation is an RF-simulator cell, mode=ota a cell on air.")
e.var("mode", "label_values(netlabs5g_e2_up, mode)", "mode", multi=True)
E = 'mode=~"$mode"'
e.row("Cells: over the air vs emulation")
e.add([stat("Cells on air", [t("sum(netlabs5g_gnb_up)")], w=4, desc="nr-softmodem with a radio (site exporters)"),
       stat("Emulated cells", [t("sum(netlabs5g_gnb_emulation_up)")], w=4, desc="RF-simulator nr-softmodem on a site host: not on air"),
       stat("gNBs at the AMF", [t("max(gnb)")], w=4, desc="includes emulated gNBs (own gNB IDs, e.g. 0xe10 on site-a)"),
       stat("E2 agents", [t(f"sum(netlabs5g_e2_agents_connected{{{E}}})")], w=2,
            desc="gNB E2 associations (SCTP 36421) to a RIC, counted on each controller host"),
       stat("xApps live", [t(f"sum(max by (site, mode) (max_over_time(netlabs5g_e2_up{{{E}}}[2m])))")], w=2,
            desc="uplink-slice controller xApps whose MAC telemetry arrived in the last 90 s"),
       stat("RAN slots per ms", [t(f"max(netlabs5g_e2_sim_speed_ratio{{{E}}})")], w=4, decimals=2,
            desc="1 = real time (on air); an RF simulator free-runs faster, so compare per slot, never per second"),
       stat("Deadline misses", [t(f"sum(netlabs5g_e2_deadline_misses_total{{{E}}})")], w=4, decimals=0)], 4)
e.row("Per tenant uplink (MAC service model)")
e.add([ts("Delivered uplink PRBs per slot, and requested quota", [t(f"sum by (tenant) (netlabs5g_e2_ul_prb_per_slot{{{E},tenant!=\"\"}})", "tenant {{tenant}} delivered"),
                                                                  t(f"max by (tenant) (netlabs5g_e2_quota_requested_prb{{{E}}})", "tenant {{tenant}} quota")],
          w=12, desc="Delivered = PRBs of new transmissions per slot from the gNB's MAC counters; quota = what the xApp last requested"),
       ts("Uplink bytes per slot", [t(f"sum by (tenant) (netlabs5g_e2_ul_bytes_per_slot{{{E},tenant!=\"\"}})", "tenant {{tenant}}")], w=12, unit="decbytes")], 9)
e.row("Control loop")
e.add([ts("Control actions per minute", [t(f"sum(rate(netlabs5g_e2_control_actions_total{{{E}}}[1m])) * 60", "actions"),
                                          t(f"sum(rate(netlabs5g_e2_control_timeouts_total{{{E}}}[1m])) * 60", "timeouts")], w=8),
       ts("Control ACK time (xApp call to acknowledgement)", [t(f"max(netlabs5g_e2_control_ack_seconds{{{E}}})", "last action")], w=8, unit="s"),
       ts("Telemetry age at the xApp", [t(f"max(netlabs5g_e2_telemetry_age_seconds{{{E}}})", "MAC indication age")], w=8, unit="s")], 8)
e.save()


# ------------------------------------------------------------------------------------------ RAN telemetry (E2, near-RT RIC)
R = Dash("netlabs5g-ran", "netLabs!UG-5G — RAN (E2)",
         "What the cloud near-RT RIC (FlexRIC, namespace ric) sees in each cell through E2: connection state, phones, MAC throughput, "
         "PRB use of the monitored slice, per-phone CQI / MCS / BLER and RLC buffer. Monitoring only: no control actions. An idle cell "
         "sends no reports, so its throughput and phone count read 0; a cell that left the RIC shows no series at all.")
R.var("site", "label_values(netlabs5g_e2_node_connected, site)", "Cell")
RS = 'site=~"$site"'
CONNECTED = [{"type": "value", "options": {"0": {"text": "connected", "color": "green"}, "1": {"text": "NOT connected", "color": "red"}}}]
R.row("Near-RT RIC")
R.add([stat("E2 nodes connected", [t("sum(netlabs5g_e2_node_connected)")], w=4, decimals=0,
            desc="Cells with an E2 association to the RIC (10.10.0.247:36421, SCTP, through the WireGuard tunnel)"),
       stat("Cells on air", [t("sum(netlabs5g_gnb_up)")], w=4, decimals=0, desc="nr-softmodem with a radio (site exporters)"),
       stat("E2 associations", [t("max(netlabs5g_ric_e2_associations)")], w=4, decimals=0,
            desc="Established SCTP associations on the RIC's E2 port, counted in the RIC pod; fewer than the nodes it lists means a cell vanished without a shutdown"),
       stat("RIC exporter", [t('max(up{job="ric"})')], w=4, mapping=UPDOWN, thresholds=RED0, desc="Prometheus scrape of the RIC exporter (cloud/ric)"),
       stat("xApp databases", [t('min(netlabs5g_ric_xapp_db_up)')], w=4, mapping=[{"type": "value", "options": {"0": {"text": "missing", "color": "red"}, "1": {"text": "present", "color": "green"}}}],
            thresholds=RED0, desc="Both monitor xApps (KPM; MAC/RLC/PDCP/GTP) have created their database file; 'missing' while no cell is connected is normal"),
       stat("RIC restarts (1 h)", [t('sum(increase(kube_pod_container_status_restarts_total{namespace="ric", container="ric"}[1h]))')], w=4, decimals=0,
            thresholds=[{"color": "green", "value": None}, {"color": "#e0a526", "value": 1}],
            desc="FlexRIC asserts on some E2 disconnect cases; Kubernetes restarts it and the cells register again within seconds")], 4)
R.add([timeline("E2 connection per cell", [t("1 - netlabs5g_e2_node_connected", "{{site}}")], w=14, mapping=CONNECTED,
                desc="Per cell: connected to the near-RT RIC or not (every cell in sites/registry.json)"),
       table("Cells", [t("max by (site) (netlabs5g_e2_node_connected)", table=True), t("max by (site) (netlabs5g_gnb_up)", table=True),
                       t("max by (site) (time() - netlabs5g_e2_last_indication_timestamp_seconds)", table=True)],
             {"Value #A": "E2 connected", "Value #B": "on air", "Value #C": "last report ago"}, w=10, join="site",
             units={"last report ago": "s"}, desc="Last report = last MAC / RLC / KPM indication the RIC received from the cell (none while it is idle)")], 7)
R.row("Cell $site")
R.d["panels"][-1]["repeat"] = "site"
R.add([ts("Phones in the cell", [t(f"netlabs5g_ran_cell_ues{{{RS}}}", "{{site}}")], w=6, minv=0, desc="Phones in the MAC scheduler"),
       ts("Throughput", [t(f'netlabs5g_ran_cell_throughput_bps{{{RS},dir="dl"}}', "DL MAC (all phones)"),
                         t(f'netlabs5g_ran_cell_throughput_bps{{{RS},dir="ul"}}', "UL MAC (all phones)"),
                         t(f'netlabs5g_ran_cell_slice_throughput_bps{{{RS},dir="dl"}}', "DL RLC (slice 1/1, KPM)"),
                         t(f'netlabs5g_ran_cell_slice_throughput_bps{{{RS},dir="ul"}}', "UL RLC (slice 1/1, KPM)")], w=9, unit="bps", minv=0,
          desc="MAC: transport-block bytes between two reports, every phone. RLC (KPM DRB.UEThpDl/Ul): phones of slice SST 1 / SD 1 only"),
       ts("PRB use (slice 1/1, KPM)", [t(f'netlabs5g_ran_cell_prb_ratio{{{RS},dir="dl"}}', "DL"), t(f'netlabs5g_ran_cell_prb_ratio{{{RS},dir="ul"}}', "UL")],
          w=9, unit="percentunit", minv=0,
          desc="KPM RRU.PrbTotDl/Ul: each phone's share of the cell's PRBs in whole percent, summed. Absent when phones are attached but none is on the monitored slice")], 8)
R.add([ts("CQI per phone", [t(f"netlabs5g_ran_ue_cqi{{{RS}}}", "{{site}} rnti {{rnti}}")], w=6, minv=0, desc="Wideband CQI the phone reports (0 to 15)"),
       ts("MCS per phone", [t(f"netlabs5g_ran_ue_dl_mcs{{{RS}}}", "DL rnti {{rnti}}"), t(f"netlabs5g_ran_ue_ul_mcs{{{RS}}}", "UL rnti {{rnti}}")], w=6, minv=0),
       ts("BLER per phone", [t(f"netlabs5g_ran_ue_dl_bler{{{RS}}}", "DL rnti {{rnti}}"), t(f"netlabs5g_ran_ue_ul_bler{{{RS}}}", "UL rnti {{rnti}}")],
          w=6, unit="percentunit", minv=0, desc="Block error rate the scheduler tracks for link adaptation"),
       ts("RLC buffer per phone", [t(f"netlabs5g_ran_ue_rlc_buffer_bytes{{{RS}}}", "rnti {{rnti}}")], w=6, unit="bytes", minv=0,
          desc="Bytes queued for transmission to the phone (RLC service model); persistently high means the radio is the bottleneck")], 8)
R.save()


# ======================================================================= network paths and latency
L = Dash("netlabs5g-latency", "netLabs!UG-5G — Network paths and latency",
         "Where the milliseconds of a phone's round trip go, per site: site LAN / Wi-Fi, campus/ISP path + WireGuard, hub to core "
         "node, Kubernetes to the UPF pod, radio (gNB + air), and the UPF's internet (N6). ICMP probes from each site, the hub, inside "
         "the UPF and the SMSC (SIP). Hop times in the trace tables are router replies (slow path): indicative only.")
L.var("site", "label_values(netlabs5g_site_info{kind!=`client`}, site)", "Site")
S = 'site=~"$site"'
L.row("Where the time goes (medians of the last 5 min)")
L.add([budget_bars("Latency budget per site: phone ↔ internet round trip, by part", w=14,
                   desc="Stacked medians; the parts add up to the phone ↔ internet round trip. Radio needs a phone on the site's cell "
                        "(probed from the UPF every 5 min). An empty part = that probe has no data yet."),
       table("Bottleneck and total per site", [t("netlabs5g:latency_bottleneck", table=True), t("netlabs5g:latency_e2e_ms", table=True)],
             {"part": "largest part", "Value #A": "its ms", "Value #B": "total ms"}, w=10, join="site",
             order=["site", "Value #B", "part", "Value #A"], units={"its ms": "ms", "total ms": "ms"})], 9)
parts = [("① LAN", "1 site LAN/Wi-Fi", "this machine → its gateway"),
         ("② Internet", "2 internet path + WireGuard", "gateway → hub (campus / ISP path; WireGuard itself < 1 ms)"),
         ("③ Hub→core", "3 hub to core node", "hub (control-plane) → worker node, where the UPF runs"),
         ("④ UPF pod", "4 core node to UPF pod", "Kubernetes / Calico networking to the UPF"),
         ("⑤ Radio", "5 radio (gNB + air)", "UPF → phone minus UPF → site: gNB processing, scheduling, HARQ, air"),
         ("⑥ N6", "6 UPF to internet (N6)", "the core's internet breakout")]
L.row("Path strip for the selected site (left to right = the order a packet travels)")
L.add([stat(n, [t(f'max(netlabs5g:latency_budget_ms{{{S},part="{p}"}})')], w=3, unit="ms", decimals=1, thresholds=LAT, desc=d) for n, p, d in parts] +
      [stat("= Phone ↔ internet", [t(f'max(netlabs5g:latency_e2e_ms{{{S}}})')], w=6, unit="ms", decimals=0, thresholds=E2E,
            desc="sum of the six parts (median round trip)")], 4)
L.row("Round trips by segment, from the site (median and 95th percentile)")
L.add([ts("Site → gateway, hub, core node, UPF pod (median)", [t(f'netlabs5g:path_rtt_ms:p50_5m{{vantage="site",{S},segment=~"lan|tunnel|core-lan|core-pod"}}', "{{site}} {{segment}} {{target}}")], w=12, unit="ms"),
       ts("Same, 95th percentile (jitter, spikes)", [t(f'netlabs5g:path_rtt_ms:p95_5m{{vantage="site",{S},segment=~"lan|tunnel|core-lan|core-pod"}}', "{{site}} {{segment}} {{target}}")], w=12, unit="ms")], 8)
L.add([heatmap("Site LAN / Wi-Fi round trip distribution", f'sum by (le) (increase(netlabs5g_path_rtt_ms_bucket{{vantage="site",{S},segment="lan"}}[$__rate_interval]))'),
       heatmap("Tunnel (site → hub) round trip distribution", f'sum by (le) (increase(netlabs5g_path_rtt_ms_bucket{{vantage="site",{S},segment="tunnel"}}[$__rate_interval]))'),
       heatmap("Phone round trip distribution (UPF → phone)", f'sum by (le) (increase(netlabs5g_path_rtt_ms_bucket{{vantage="upf",{S},segment="ue"}}[$__rate_interval]))')], 8)
L.add([ts("Packet loss by segment", [t(f'netlabs5g:path_loss:ratio_5m{{vantage="site",{S}}}', "{{site}} {{segment}} {{target}}"),
                                     t(f'netlabs5g:path_loss:ratio_5m{{vantage="hub",{S}}}', "hub → {{target}}"),
                                     t(f'netlabs5g:path_loss:ratio_5m{{vantage="upf",{S}}}', "UPF → {{target}}")], w=12, unit="percentunit"),
       ts("Site's own internet vs the core's (median)", [t(f'netlabs5g:path_rtt_ms:p50_5m{{vantage="site",{S},segment="internet"}}', "{{site}} → {{target}} (direct)"),
                                                          t('netlabs5g:path_rtt_ms:p50_5m{vantage="upf",segment="n6"}', "UPF → {{target}} (N6)")], w=12, unit="ms")], 8)
L.row("Internet path hop by hop (router replies: indicative)")
L.add([table("Path to the hub's public address", [t(f'max by (site, hop, addr) (netlabs5g_path_hop_rtt_ms{{{S},target="hub-public"}})', table=True)],
             {"Value": "ms"}, w=12, units={"ms": "ms"}, numeric=("hop",), sort="hop", order=["site", "hop", "addr", "Value"]),
       table("Path to 1.1.1.1 (the site's own internet)", [t(f'max by (site, hop, addr) (netlabs5g_path_hop_rtt_ms{{{S},target="internet"}})', table=True)],
             {"Value": "ms"}, w=12, units={"ms": "ms"}, numeric=("hop",), sort="hop", order=["site", "hop", "addr", "Value"])], 9)
L.row("Site network (where the cell is: matters for the mobile cell)")
L.add([table("Network in use", [t(f'max by (site, kind, iface, ssid, gateway, metered, edge_hop) (netlabs5g_site_network_info{{{S}}})', table=True),
                                t(f'max by (site, endpoint) (netlabs5g_site_info{{job="hub",{S}}})', table=True)],
             {"kind": "link", "ssid": "Wi-Fi network", "edge_hop": "last router before the hub", "endpoint": "public address"}, w=12, join="site",
             order=["site", "kind", "ssid", "gateway", "endpoint", "metered", "iface", "edge_hop"]),
       ts("Wi-Fi signal", [t(f"netlabs5g_site_wifi_signal_dbm{{{S}}}", "{{site}} {{iface}}")], w=6, unit="dBm"),
       ts("Interface errors and drops (per min)", [t(f"rate(netlabs5g_site_iface_errors_total{{{S}}}[5m]) * 60", "{{site}} {{dir}} errors"),
                                                   t(f"rate(netlabs5g_site_iface_dropped_total{{{S}}}[5m]) * 60", "{{site}} {{dir}} drops")], w=6)], 7)
L.add([stat("Tunnel capacity up (site → hub)", [t(f'max(netlabs5g_capacity_mbps{{{S},dir="up"}})')], w=4, unit="Mbits", decimals=1,
            desc="4 s TCP test every 6 h on fixed sites (never on the mobile laptop or a metered link)"),
       stat("Tunnel capacity down (hub → site)", [t(f'max(netlabs5g_capacity_mbps{{{S},dir="down"}})')], w=4, unit="Mbits", decimals=1),
       ts("Capacity tests", [t(f"netlabs5g_capacity_mbps{{{S}}}", "{{site}} {{dir}}")], w=8, unit="Mbits"),
       ts("Hub view: hub → site round trip and loss", [t(f'netlabs5g:path_rtt_ms:p50_5m{{vantage="hub",segment="site",{S}}}', "{{site}} median ms"),
                                                       t(f'netlabs5g:path_loss:ratio_5m{{vantage="hub",segment="site",{S}}} * 100', "{{site}} loss %")], w=8)], 7)
L.row("Phones (probed from inside the UPF every 5 min)")
UEJ = ' * on (imsi) group_left (msisdn, name) max by (imsi, msisdn, name) (netlabs5g_subscriber_info)'
L.add([table("Phones: connected round trip and wake-up time",
             [t(f'max by (imsi, site) (netlabs5g:path_rtt_ms:p50_5m{{vantage="upf",segment="ue",{S}}}){UEJ}', table=True),
              t(f'max by (imsi, site) (netlabs5g:path_rtt_ms:p95_5m{{vantage="upf",segment="ue",{S}}}){UEJ}', table=True),
              t(f'max by (imsi, site) (netlabs5g:path_loss:ratio_5m{{vantage="upf",segment="ue",{S}}}){UEJ}', table=True),
              t(f'max by (imsi, site) (netlabs5g_ue_wakeup_ms{{{S}}}){UEJ}', table=True)],
             {"Value #A": "median ms", "Value #B": "p95 ms", "Value #C": "loss", "Value #D": "wake-up ms (1st echo)"}, w=12,
             units={"median ms": "ms", "p95 ms": "ms", "loss": "percentunit", "wake-up ms (1st echo)": "ms"},
             desc="Connected round trip = echoes 2-6 (UPF → gNB → air → phone and back). Wake-up = the first echo: if the phone "
                  "was idle it includes paging and RRC set-up. Phones without an internet session are probed on their IMS session."),
       ts("Phone round trip (median)", [t(f'netlabs5g:path_rtt_ms:p50_5m{{vantage="upf",segment="ue",{S}}}', "{{msisdn}} {{imsi}} on {{site}}")], w=6, unit="ms"),
       ts("Phone wake-up time", [t(f'netlabs5g_ue_wakeup_ms{{{S}}}', "{{msisdn}} on {{site}}")], w=6, unit="ms")], 8)
L.row("IMS signalling and the core, from the hub")
L.add([ts("SIP OPTIONS round trip from the SMSC (median)", [t('netlabs5g:path_rtt_ms:p50_5m{vantage="smsc",segment="ims-sip"}', "{{target}}")], w=8, unit="ms"),
       ts("Hub → core node and pods (median)", [t('netlabs5g:path_rtt_ms:p50_5m{vantage="hub",segment=~"core-lan|core-pod"}', "{{target}}")], w=8, unit="ms"),
       ts("UPF → sites over the user plane (median)", [t(f'netlabs5g:path_rtt_ms:p50_5m{{vantage="upf",segment="site",{S}}}', "{{site}}")], w=8, unit="ms")], 8)
L.save()

# ======================================================================= alerts and events
A = Dash("netlabs5g-alerts", "netLabs!UG-5G — Alerts and events",
         "Prometheus alerts (rules in cloud/monitoring/rules/alerts.yml; Alertmanager sends an SMS to the recipients set in Ops -> Messages) "
         "and network events: site reboots / power cuts, gNB starts and stops, backhaul changes, core pod restarts.")
A.d["time"] = {"from": "now-24h", "to": "now"}
A.row("Now")
A.add([stat("Firing", [t('count(ALERTS{alertstate="firing"}) or vector(0)')], w=4, decimals=0,
            thresholds=[{"color": "green", "value": None}, {"color": "#e0a526", "value": 1}, {"color": "red", "value": 3}]),
       stat("Critical", [t('count(ALERTS{alertstate="firing",severity="critical"}) or vector(0)')], w=4, decimals=0,
            thresholds=[{"color": "green", "value": None}, {"color": "red", "value": 1}]),
       stat("Alert SMS sent (24 h)", [t('sum(increase(alertmanager_notifications_total[24h])) or vector(0)')], w=4, decimals=0),
       stat("Alert SMS failed (24 h)", [t('sum(increase(alertmanager_notifications_failed_total[24h])) or vector(0)')], w=4, decimals=0,
            thresholds=[{"color": "green", "value": None}, {"color": "red", "value": 1}]),
       table("Firing now", [t('max by (alertname, severity, site, target, pod, deployment) (ALERTS{alertstate="firing"})', table=True)],
             {}, w=8, hide=("Value",))], 6)
A.row("Timeline")
A.add([timeline("Alerts over time", [t('max by (alertname, site) (ALERTS{alertstate="firing"})', "{{alertname}} {{site}}")],
                mapping=[{"type": "value", "options": {"1": {"text": "firing", "color": "red"}}}])], 9)
A.add([timeline("Cells on air", [t("netlabs5g:cell_up", "{{site}}")], w=12, mapping=UPDOWN),
       timeline("Backhaul (site reachable)", [t("netlabs5g:backhaul_up", "{{site}}")], w=12, mapping=UPDOWN)], 6)
for p_ in A.d["panels"][-2:]:
    p_["fieldConfig"]["defaults"]["thresholds"]["steps"] = [{"color": "red", "value": None}, {"color": "green", "value": 1}]
A.row("Events")
A.add([ts("Site reboots / power cuts", [t("changes(netlabs5g_host_boot_time_seconds[5m]) > 0", "{{site}}")], w=8,
          desc="a change of the host's boot time: the machine restarted (power cut, crash or reboot)"),
       ts("gNB watchdog restarts", [t("delta(netlabs5g_gnb_watchdog_restarts[10m]) > 0", "{{site}}")], w=8),
       ts("Core pod restarts", [t('increase(kube_pod_container_status_restarts_total{namespace=~"open5gs|ims"}[10m]) > 0', "{{pod}}")], w=8)], 7)
A.save()

# ======================================================================= logs
G = Dash("netlabs5g-logs", "netLabs!UG-5G — Logs",
         "Loki: each site's gNB log and its 5g-up / watchdog journal (pushed by the site exporter, rate-capped), and the core, IMS and "
         "monitoring pods (Grafana Alloy). Use Explore for free search: {site=\"site-b\", source=\"gnb\"} |= \"RX overrun\".")
G.d["time"] = {"from": "now-1h", "to": "now"}
G.d["templating"]["list"] += [
    {"name": "site", "label": "Site", "type": "query", "datasource": LOKI, "refresh": 2, "query": {"label": "site", "stream": "", "type": 1, "refId": "v"},
     "definition": "label_values(site)", "includeAll": True, "multi": True, "current": {"text": "All", "value": "$__all"}},
    {"name": "app", "label": "Core function", "type": "query", "datasource": LOKI, "refresh": 2, "query": {"label": "app", "stream": "", "type": 1, "refId": "v"},
     "definition": "label_values(app)", "includeAll": True, "multi": True, "current": {"text": "All", "value": "$__all"}},
    {"name": "search", "label": "Contains", "type": "textbox", "query": "", "current": {"text": "", "value": ""}}]
G.row("Rates")
G.add([lts("Log lines per second", [('sum by (site, source) (rate({job="netlabs5g-site", site=~"$site"}[1m]))', "{{site}} {{source}}"),
                                    ('sum by (app) (rate({job="netlabs5g-core", app=~"$app"}[1m]))', "{{app}}")], w=12,
           desc="a gNB stuck in a loop shows as a jump here (the site caps what it sends; its exporter counts dropped lines)"),
       lts("Errors, rejects and radio trouble (per min)",
           [('sum by (app) (count_over_time({job="netlabs5g-core", app=~"$app"} |~ "(?i)error|reject|fail" [1m]))', "{{app}} error/reject/fail"),
            ('sum by (site) (count_over_time({job="netlabs5g-site", site=~"$site", source="gnb"} |~ "RX overrun|Assert|ERROR" [1m]))', "{{site}} gNB overrun/assert/error")], w=12)], 8)
G.row("gNB and 5g-up per site")
G.add([logs("gNB log", '{job="netlabs5g-site", site=~"$site", source="gnb"} |= "$search" != "Frame.Slot"', w=14),
       logs("5g-up and the watchdog (sites running the cell as a service)", '{job="netlabs5g-site", site=~"$site", source="5g-up"} |= "$search"', w=10)], 14)
G.row("Core and IMS")
G.add([logs("Core network functions", '{job="netlabs5g-core", namespace="open5gs", app=~"$app"} |= "$search"', w=12),
       logs("IMS and SMS", '{job="netlabs5g-core", namespace="ims"} |= "$search"', w=12)], 14)
G.save()

# ======================================================================= one phone
P = Dash("netlabs5g-phones", "netLabs!UG-5G — Phones",
         "One line (MSISDN): identity, the cell it last attached to, its round trip and wake-up time from the UPF, its PDU sessions, and "
         "the core's log lines that mention its IMSI.")
P.var("msisdn", "label_values(netlabs5g_subscriber_info, msisdn)", "Phone number", multi=False)
P.d["templating"]["list"].append({"name": "imsi", "label": "IMSI", "type": "query", "datasource": DS, "refresh": 2, "hide": 0,
    "query": {"query": 'label_values(netlabs5g_subscriber_info{msisdn="$msisdn"}, imsi)', "refId": "v"},
    "definition": 'label_values(netlabs5g_subscriber_info{msisdn="$msisdn"}, imsi)', "includeAll": False, "multi": False, "current": {}})
P.row("Now")
P.add([table("Identity and location", [t('max by (imsi, msisdn, name) (netlabs5g_subscriber_info{msisdn="$msisdn"})', table=True),
                                       t('max by (imsi, site, cell_id) (netlabs5g_ue_location_info{imsi="$imsi"})', table=True)],
             {"site": "last cell (24 h)"}, w=8, join="imsi", hide=("Value #A", "Value #B")),
       table("PDU sessions", [t('max by (dnn, ip) (netlabs5g_ue_session_info{imsi="$imsi"})', table=True)], {}, w=6, hide=("Value",)),
       stat("Round trip (median)", [t('max(netlabs5g:path_rtt_ms:p50_5m{vantage="upf",segment="ue",imsi="$imsi"})')], w=3, unit="ms", decimals=0, thresholds=E2E),
       stat("Wake-up (1st echo)", [t('max(netlabs5g_ue_wakeup_ms{imsi="$imsi"})')], w=3, unit="ms", decimals=0,
            thresholds=[{"color": "green", "value": None}, {"color": "#e0a526", "value": 500}, {"color": "red", "value": 2000}]),
       stat("Loss", [t('max(netlabs5g:path_loss:ratio_5m{vantage="upf",segment="ue",imsi="$imsi"})')], w=4, unit="percentunit",
            thresholds=[{"color": "green", "value": None}, {"color": "#e0a526", "value": 0.05}, {"color": "red", "value": 0.2}])], 6)
P.row("Over time")
P.add([ts("Round trip from the UPF", [t('netlabs5g:path_rtt_ms:p50_5m{vantage="upf",segment="ue",imsi="$imsi"}', "median"),
                                      t('netlabs5g:path_rtt_ms:p95_5m{vantage="upf",segment="ue",imsi="$imsi"}', "p95"),
                                      t('netlabs5g_ue_wakeup_ms{imsi="$imsi"}', "wake-up")], w=12, unit="ms"),
       heatmap("Round trip distribution", 'sum by (le) (increase(netlabs5g_path_rtt_ms_bucket{vantage="upf",segment="ue",imsi="$imsi"}[$__rate_interval]))', w=12)], 8)
P.row("Core log lines for this phone")
P.add([logs("AMF / SMF / PCF / IMS lines with this IMSI", '{job="netlabs5g-core", namespace=~"open5gs|ims"} |= "$imsi"', w=24)], 12)
P.save()

# ======================================================================= service levels
V = Dash("netlabs5g-slo", "netLabs!UG-5G — Service levels",
         "Availability and success ratios for reports: cells on air, sites reachable, the tunnel latency objective (p95 < 100 ms), "
         "registration and PDU-session success. Pick the reporting window with the time picker (the stats use the whole range).")
V.d["time"] = {"from": "now-7d", "to": "now"}
V.row("Availability over the selected range")
V.add([table("Per site", [t("max by (site) (avg_over_time(netlabs5g:cell_up[$__range]))", table=True),
                          t("max by (site) (avg_over_time(netlabs5g:backhaul_up[$__range]))", table=True),
                          t('max by (site) (avg_over_time(netlabs5g:latency_slo_met[$__range]))', table=True)],
             {"Value #A": "cell on air", "Value #B": "site reachable", "Value #C": "tunnel p95 < 100 ms"}, w=12,
             units={"cell on air": "percentunit", "site reachable": "percentunit", "tunnel p95 < 100 ms": "percentunit"},
             desc="share of time; the mobile laptop cell is only on air when you run it, so read its row accordingly", join="site"),
       stat("Registration success", [t("sum(increase(fivegs_amffunction_rm_reginitsucc[$__range])) / sum(increase(fivegs_amffunction_rm_reginitreq[$__range]))")],
            w=4, unit="percentunit", decimals=1, thresholds=[{"color": "red", "value": None}, {"color": "#e0a526", "value": 0.9}, {"color": "green", "value": 0.98}]),
       stat("PDU session success", [t("sum(increase(fivegs_smffunction_sm_pdusessioncreationsucc[$__range])) / sum(increase(fivegs_smffunction_sm_pdusessioncreationreq{snssai!=``}[$__range]))")],
            w=4, unit="percentunit", decimals=1, thresholds=[{"color": "red", "value": None}, {"color": "#e0a526", "value": 0.9}, {"color": "green", "value": 0.98}]),
       stat("Core pod restarts", [t('sum(increase(kube_pod_container_status_restarts_total{namespace=~"open5gs|ims"}[$__range]))')], w=4, decimals=0,
            thresholds=[{"color": "green", "value": None}, {"color": "#e0a526", "value": 1}])], 8)
V.row("Daily")
V.add([ts("Cells on air (daily share)", [t("avg_over_time(netlabs5g:cell_up[1d])", "{{site}}")], w=8, unit="percentunit"),
       ts("Sites reachable (daily share)", [t("avg_over_time(netlabs5g:backhaul_up[1d])", "{{site}}")], w=8, unit="percentunit"),
       ts("Latency objective met (daily share)", [t("max by (site) (avg_over_time(netlabs5g:latency_slo_met[1d]))", "{{site}}")], w=8, unit="percentunit", minv=0)], 8)
V.save()

# ======================================================================= public overview
PUBLIC_SITES = (("site-b", "SITE-B"), ("site-c", "Site C lab"), ("site-a", "Mobile station"))
PUBLIC_SELECT = 'site=~"' + "|".join(s[0] for s in PUBLIC_SITES) + '"'
PUBLIC_GNB = f"max by (site) (netlabs5g_gnb_up{{{PUBLIC_SELECT}}})"
PUBLIC_NG = f"max by (site) (netlabs5g_gnb_ng_setup{{{PUBLIC_SELECT}}})"
# Same rule as the optional public status app: an unscraped site exporter counts as off air.
PUBLIC_DOWN = f'(max by (site) (up{{job="sites",{PUBLIC_SELECT}}}) == 0)'
PUBLIC_CELL = f"(({PUBLIC_GNB} * on (site) {PUBLIC_NG}) or ({PUBLIC_GNB} == 0) or {PUBLIC_DOWN})"
PUBLIC_AVAILABILITY = (f"avg_over_time({PUBLIC_CELL}[24h:1m]) and on (site) "
                       f"(count_over_time({PUBLIC_CELL}[24h:1m]) >= 1440)")

def public_names(expr):
    for sid, name in PUBLIC_SITES:
        expr = f'label_replace({expr}, "display", "{name}", "site", "{sid}")'
    return f"max by (display) ({expr})"

U = Dash("netlabs5g-public", "netLabs!UG-5G – public overview", "Live aggregate network status.")
U.d.update(tags=["public"], links=[], annotations={"list": []}, time={"from": "now-24h", "to": "now"})
U.add([stat("Cells on air", [t(f"sum({PUBLIC_CELL}) and (count({PUBLIC_CELL}) == 3)", "Cells on air")], w=8, decimals=0),
       stat("Registered devices", [t("sum(fivegs_amffunction_rm_registeredsubnbr)", "Registered devices")], w=8, decimals=0),
       stat("Registration success (24 h)", [t("sum(increase(fivegs_amffunction_rm_reginitsucc[24h])) / sum(increase(fivegs_amffunction_rm_reginitreq[24h]))", "Registration success")],
            w=4, unit="percentunit"),
       stat("Session success (24 h)", [t('sum(increase(fivegs_smffunction_sm_pdusessioncreationsucc{snssai!=""}[24h])) / sum(increase(fivegs_smffunction_sm_pdusessioncreationreq{snssai!=""}[24h]))', "Session success")],
            w=4, unit="percentunit")], 5)
U.add([ts("Availability per site (24 h)", [t(public_names(PUBLIC_AVAILABILITY), "{{display}}")], w=12, unit="percentunit", minv=0),
       ts("Backhaul round trip per site", [t(public_names(f'max by (site) (netlabs5g_backhaul_rtt_ms{{kind="site",stat="avg",{PUBLIC_SELECT}}})'), "{{display}}")],
          w=12, unit="ms", minv=0)], 8)
PUBLIC_TRAFFIC = " + ".join(f"sum(rate(container_network_{direction}_bytes_total{{{selector}}}[2m]))"
                          for selector in (INET, IMSUP) for direction in ("receive", "transmit"))
U.add([ts("User-plane throughput", [t(f"({PUBLIC_TRAFFIC}) * 8", "User-plane throughput")], w=24, unit="bps", minv=0)], 8)
for panel in U.d["panels"]:
    custom = panel.get("fieldConfig", {}).get("defaults", {}).get("custom", {})
    if "spanNulls" in custom:
        custom["spanNulls"] = False
U.save()
