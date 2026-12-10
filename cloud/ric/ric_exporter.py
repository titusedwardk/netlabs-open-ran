#!/usr/bin/env python3
"""netLabs!UG-5G RIC exporter: turns what the cloud near-RT RIC and its monitor xApps see into Prometheus metrics (:9590).

Three sources, all local to the nearrt-ric pod, none of them able to touch a cell:
  * the RIC's own log (/run/ric/ric.log): which E2 nodes did a Setup and which went away  -> netlabs5g_e2_node_connected
  * the SCTP association table (/proc/net/sctp/assocs, same network namespace): how many E2 agents are really
    attached to port 36421, to drop nodes the log still lists after the cell silently vanished
  * the sqlite databases the xApps write (/data/ran: xapp_gtp_mac_rlc_pdcp_moni, /data/kpm: xapp_kpm_moni), opened
    read-only: MAC_UE, RLC_bearer, KPM_MeasRecord. The newest report of each node is the "now"; a node without a
    report for STALE_S seconds contributes nothing, so no gauge freezes after a cell or a phone has gone.
The node list (with the RIC's start stamp) is also written to /run/ric/nodes: the xApps only learn the E2 nodes present
when they start and keep a dead E42 session when the RIC restarts, so xapp-loop.sh restarts them when that file changes.

An idle cell sends no MAC/KPM reports at all (the agent skips empty ones), so "connected" comes from the RIC log and the
SCTP table, never from data. Site names come from ConfigMap ric-sites (rendered from sites/registry.json by deploy.sh).
Standard library only.
"""
import glob
import http.server
import json
import os
import re
import sqlite3
import threading
import time

PORT = int(os.environ.get("PORT", "9590"))
RUN_DIR = os.environ.get("RUN_DIR", "/run/ric")
DATA_DIR = os.environ.get("DATA_DIR", "/data")
SITES_FILE = os.environ.get("SITES", "/sites/sites.json")
SCTP_ASSOCS = os.environ.get("SCTP_ASSOCS", "/proc/net/sctp/assocs")
E2_PORT = 36421
POLL_S = float(os.environ.get("POLL_S", "2"))
STALE_S = float(os.environ.get("STALE_S", "15"))
KINDS = ("ran", "kpm")          # xApp data directories under DATA_DIR

# Lines of the stock FlexRIC nearRT-RIC (flexric-netlabs-ric.patch adds the "disconnected" one). %3d / %*d pad with spaces.
START_RE = re.compile(r"^\[NEAR-RIC\]: nearRT-RIC IP Address = ")
SETUP_RE = re.compile(r"^\[E2AP\]: E2 SETUP-REQUEST rx from PLMN\s+(\d+)\.\s*(\d+) Node ID (\d+) RAN type (\S+)")
GONE_RE = re.compile(r"^\[E2AP\]: E2 node disconnected Node ID (\d+)\s*$")

# Columns read from the xApp database (src/xApp/db/sqlite3/sqlite3_wrapper.c at FlexRIC 6a595d8b). A table that lacks one
# is skipped and counted in netlabs5g_ric_exporter_errors_total instead of crashing the exporter.
TABLES = {
    "MAC_UE": ("tstamp", "nb_id", "rnti", "wb_cqi", "dl_mcs1", "ul_mcs1", "dl_bler", "ul_bler", "pusch_snr", "dl_aggr_tbs", "ul_aggr_tbs"),
    "RLC_bearer": ("tstamp", "nb_id", "rnti", "txbuf_occ_bytes"),
    "KPM_MeasRecord": ("tstamp", "nb_id", "ue_id", "meas_name", "measure_value"),
}
MAX_RATE_GAP_S = 10.0   # no rate from two MAC reports further apart than this


# ---------------------------------------------------------------------------------------------- E2 nodes from the RIC log
class NodeTracker:
    """E2 nodes the RIC currently lists, from its log lines. nb_id -> {since, ran_type, plmn}."""

    def __init__(self):
        self.nodes = {}

    def reset(self):
        self.nodes = {}

    def feed(self, line, now):
        """True when the node list changed."""
        if START_RE.match(line):
            changed = bool(self.nodes)
            self.nodes = {}
            return changed
        m = SETUP_RE.match(line)
        if m:
            self.nodes[int(m.group(3))] = {"since": now, "ran_type": m.group(4), "plmn": f"{int(m.group(1)):03d}/{int(m.group(2)):02d}"}
            return True
        m = GONE_RE.match(line)
        if m:
            return self.nodes.pop(int(m.group(1)), None) is not None
        return False


class LogFollower:
    """Reads new complete lines of a file that the wrapper recreates at every RIC start (new inode)."""

    def __init__(self, path):
        self.path, self.inode, self.offset, self.partial = path, None, 0, b""

    def poll(self):
        """-> (restarted, [lines])"""
        try:
            st = os.stat(self.path)
        except OSError:
            return False, []
        restarted = False
        if st.st_ino != self.inode or st.st_size < self.offset:
            restarted = self.inode is not None
            self.inode, self.offset, self.partial = st.st_ino, 0, b""
        if st.st_size <= self.offset:
            return restarted, []
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            data = f.read(1 << 20)
        self.offset += len(data)
        data = self.partial + data
        *lines, self.partial = data.split(b"\n")
        return restarted, [x.decode("utf-8", "replace").rstrip("\r") for x in lines]


def parse_sctp_assocs(text, lport=E2_PORT):
    """Established associations with local port lport, from /proc/net/sctp/assocs (state 3 = ESTABLISHED). None if unreadable."""
    lines = [x for x in text.splitlines() if x.strip()]
    if not lines or "LPORT" not in lines[0]:
        return None
    head = lines[0].split()
    try:
        i_state, i_lport = head.index("ST"), head.index("LPORT")
    except ValueError:
        return None
    n = 0
    for line in lines[1:]:
        f = line.split()
        if len(f) <= i_lport:
            continue
        try:
            if int(f[i_lport]) == lport and int(f[i_state]) == 3:
                n += 1
        except ValueError:
            continue
    return n


def read_assocs(path=None):
    try:
        with open(path or SCTP_ASSOCS) as f:
            return parse_sctp_assocs(f.read())
    except OSError:
        return None


def connected_nodes(listed, assocs, activity, now, stale_s=STALE_S):
    """Nodes treated as connected. The RIC log never reports a node whose association died without a shutdown (tunnel
    loss, power cut), so when fewer associations are established than nodes listed, drop the surplus: nodes with no
    recent report first, oldest activity first. activity: nb_id -> time of the last report or setup."""
    ids = sorted(listed)
    if assocs is None or assocs >= len(ids):
        return set(ids)
    order = sorted(ids, key=lambda n: (now - activity.get(n, 0) <= stale_s, activity.get(n, 0)))
    return set(order[len(ids) - assocs:]) if assocs > 0 else set()


# ---------------------------------------------------------------------------------------------------- xApp databases
class Cell:
    """Newest reports of one E2 node (nb_id) as seen by the xApps."""

    def __init__(self):
        self.mac_ts, self.mac_raw, self.ues, self.mac_seen = 0, {}, {}, 0.0
        self.rlc_ts, self.rlc, self.rlc_seen = 0, {}, 0.0
        self.kpm_ts, self.kpm, self.kpm_seen = 0, {}, 0.0

    def ingest_mac(self, row, now):
        ts, rnti = row["tstamp"], row["rnti"]
        if rnti is None:
            return
        if ts != self.mac_ts:        # a new report: the previous one becomes the reference for rates
            self.mac_raw = {r: (self.mac_ts, u["_dl"], u["_ul"]) for r, u in self.ues.items()}
            self.ues, self.mac_ts = {}, ts
        dl, ul = row["dl_aggr_tbs"] or 0, row["ul_aggr_tbs"] or 0
        ue = {"cqi": row["wb_cqi"], "dl_mcs": row["dl_mcs1"], "ul_mcs": row["ul_mcs1"], "dl_bler": row["dl_bler"],
              "ul_bler": row["ul_bler"], "snr": row["pusch_snr"], "dl_bps": None, "ul_bps": None, "_dl": dl, "_ul": ul}
        prev = self.mac_raw.get(rnti)
        dt = (ts - prev[0]) / 1e6 if prev else 0
        if 0.2 <= dt <= MAX_RATE_GAP_S:
            if dl >= prev[1]:
                ue["dl_bps"] = (dl - prev[1]) * 8 / dt
            if ul >= prev[2]:
                ue["ul_bps"] = (ul - prev[2]) * 8 / dt
        self.ues[rnti] = ue
        self.mac_seen = now

    def ingest_rlc(self, row, now):
        ts = row["tstamp"]
        if row["rnti"] is None:
            return
        if ts != self.rlc_ts:
            self.rlc, self.rlc_ts = {}, ts
        self.rlc[row["rnti"]] = self.rlc.get(row["rnti"], 0) + (row["txbuf_occ_bytes"] or 0)
        self.rlc_seen = now

    def ingest_kpm(self, row, now):
        ts = row["tstamp"]
        if ts != self.kpm_ts:
            self.kpm, self.kpm_ts = {}, ts
        if row["measure_value"] is not None:
            self.kpm.setdefault(str(row["ue_id"] or ""), {})[row["meas_name"]] = float(row["measure_value"])
        self.kpm_seen = now

    def last_report(self):
        return max(self.mac_seen, self.rlc_seen, self.kpm_seen)


class Db:
    """Newest sqlite file under DATA_DIR/<kind>/, read incrementally and read-only (the xApp holds it open in WAL mode)."""

    def __init__(self, kind, path=None):
        self.kind, self.dir = kind, path or os.path.join(DATA_DIR, kind)
        self.file, self.conn, self.last = None, None, {}
        self.errors = 0
        self.bad_tables = set()

    def newest(self):
        files = [f for f in glob.glob(os.path.join(self.dir, "*.db")) if os.path.isfile(f)]
        return max(files, key=os.path.getmtime) if files else None

    def _open(self, path):
        if self.conn:
            self.conn.close()
        self.conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=1.0)
        self.conn.row_factory = sqlite3.Row
        self.file, self.last, self.bad_tables = path, {}, set()

    def poll(self, cells, now, wanted):
        """Read new rows of the tables in wanted into cells (nb_id -> Cell). -> number of rows read."""
        path = self.newest()
        if path is None:
            return 0
        n = 0
        try:
            if path != self.file:
                self._open(path)
            for table in wanted:
                if table in self.bad_tables:
                    continue
                cols = TABLES[table]
                have = {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")}
                if not have:
                    continue        # not created yet
                if not set(cols) <= have:
                    self.bad_tables.add(table)
                    self.errors += 1
                    continue
                if table not in self.last:      # history is not "now": only rows that appear after this point count as reports
                    self.last[table] = self.conn.execute(f"SELECT COALESCE(MAX(rowid), 0) FROM {table}").fetchone()[0]
                rows = self.conn.execute(
                    f"SELECT rowid AS _r, {', '.join(cols)} FROM {table} WHERE rowid > ? ORDER BY rowid LIMIT 20000",
                    (self.last[table],)).fetchall()
                for row in rows:
                    self.last[table] = row["_r"]
                    if row["nb_id"] is None:
                        continue
                    cell = cells.setdefault(int(row["nb_id"]), Cell())
                    {"MAC_UE": cell.ingest_mac, "RLC_bearer": cell.ingest_rlc, "KPM_MeasRecord": cell.ingest_kpm}[table](row, now)
                n += len(rows)
        except sqlite3.Error:
            self.errors += 1
            if self.conn:
                self.conn.close()
            self.conn, self.file = None, None       # reopen (and re-seek) next poll
        return n


# ------------------------------------------------------------------------------------------------------- site names
def load_sites(path=None):
    """{"3584": "site-a", ...} (decimal gNB ID -> site name) from ConfigMap ric-sites; {} when unreadable."""
    try:
        with open(path or SITES_FILE) as f:
            d = json.load(f)
        return {str(k): str(v) for k, v in d.items()}
    except (OSError, ValueError, AttributeError):
        return {}


def site_name(sites, nb_id):
    return sites.get(str(nb_id)) or f"gnb-0x{nb_id:x}"


# ------------------------------------------------------------------------------------------------------- exposition
def _esc(v):
    return str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


class Out:
    def __init__(self):
        self.meta, self.lines = {}, []

    def add(self, name, value, help_, typ="gauge", **labels):
        if name not in self.meta:
            self.meta[name] = len(self.lines)
            self.lines.append((name, f"# HELP {name} {help_}\n# TYPE {name} {typ}"))
        lab = ",".join(f'{k}="{_esc(v)}"' for k, v in sorted(labels.items()))
        self.lines.append((name, f"{name}{{{lab}}} {value:.12g}" if lab else f"{name} {value:.12g}"))

    def text(self):
        order = sorted(range(len(self.lines)), key=lambda i: (self.meta[self.lines[i][0]], i))
        return "\n".join(self.lines[i][1] for i in order) + "\n"


def render(now, sites, tracker, cells, assocs, errors, db_files):
    """Prometheus text for the current state. Pure: all inputs are arguments."""
    out = Out()
    activity = {n: max(cells[n].last_report() if n in cells else 0, v["since"]) for n, v in tracker.nodes.items()}
    live = connected_nodes(tracker.nodes, assocs, activity, now)
    live |= {n for n, c in cells.items() if c.last_report() and now - c.last_report() <= STALE_S}   # a fresh report proves it
    known = {int(k) for k in sites if k.isdigit()} | set(tracker.nodes) | set(cells)
    for nb in sorted(known):
        nm = site_name(sites, nb)
        out.add("netlabs5g_e2_node_connected", 1 if nb in live else 0,
                "1 when the near-RT RIC has an E2 association with the site's gNB", site=nm)
        c = cells.get(nb)
        if c is not None and c.last_report() > 0:
            out.add("netlabs5g_e2_last_indication_timestamp_seconds", c.last_report(),
                    "Unix time the RIC last received an indication from the site (idle cells send none)", site=nm)
    for nb in sorted(live):
        nm, c = site_name(sites, nb), cells.get(nb) or Cell()
        mac_ok = c.mac_seen and now - c.mac_seen <= STALE_S
        ues = c.ues if mac_ok else {}
        out.add("netlabs5g_ran_cell_ues", len(ues), "Phones in the cell's MAC scheduler (MAC service model)", site=nm)
        for d in ("dl", "ul"):
            tot = sum(u[f"{d}_bps"] or 0 for u in ues.values())
            out.add("netlabs5g_ran_cell_throughput_bps", tot, "MAC transport-block throughput of all phones in the cell, from "
                    "cumulative bytes between two reports", site=nm, dir=d)
        kpm_ok = c.kpm_seen and now - c.kpm_seen <= STALE_S
        if kpm_ok:
            for d, thp, prb in (("dl", "DRB.UEThpDl", "RRU.PrbTotDl"), ("ul", "DRB.UEThpUl", "RRU.PrbTotUl")):
                vals = list(c.kpm.values())
                out.add("netlabs5g_ran_cell_slice_throughput_bps", sum(m.get(thp, 0.0) for m in vals) * 1000,
                        "KPM DRB.UEThpDl/Ul (RLC, kbps) summed over the phones of the monitored slice (SST 1, SD 1)", site=nm, dir=d)
                out.add("netlabs5g_ran_cell_prb_ratio", min(1.0, sum(m.get(prb, 0.0) for m in vals) / 100),
                        "KPM RRU.PrbTotDl/Ul summed over the monitored slice's phones (whole percent per phone), as a ratio",
                        site=nm, dir=d)
        elif not ues:
            for d in ("dl", "ul"):
                out.add("netlabs5g_ran_cell_prb_ratio", 0, "KPM RRU.PrbTotDl/Ul summed over the monitored slice's phones "
                        "(whole percent per phone), as a ratio", site=nm, dir=d)
        rlc_ok = c.rlc_seen and now - c.rlc_seen <= STALE_S
        for rnti, ue in sorted(ues.items()):
            lab = {"site": nm, "rnti": f"{rnti:x}"}
            for key, name, help_ in (("cqi", "cqi", "Wideband CQI reported by the phone"), ("dl_mcs", "dl_mcs", "Downlink MCS"),
                                     ("ul_mcs", "ul_mcs", "Uplink MCS"), ("dl_bler", "dl_bler", "Downlink block error rate (0..1)"),
                                     ("ul_bler", "ul_bler", "Uplink block error rate (0..1)"), ("snr", "pusch_snr_db", "PUSCH SNR in dB")):
                if ue[key] is not None:
                    out.add(f"netlabs5g_ran_ue_{name}", ue[key], help_ + " (MAC service model)", **lab)
            for d in ("dl", "ul"):
                if ue[f"{d}_bps"] is not None:
                    out.add("netlabs5g_ran_ue_throughput_bps", ue[f"{d}_bps"], "MAC transport-block throughput of one phone",
                            dir=d, **lab)
            if rlc_ok and rnti in c.rlc:
                out.add("netlabs5g_ran_ue_rlc_buffer_bytes", c.rlc[rnti], "Bytes waiting in the phone's RLC transmit buffers "
                        "(RLC service model)", **lab)
    if assocs is not None:
        out.add("netlabs5g_ric_e2_associations", assocs, "Established SCTP associations on the RIC's E2 port 36421")
    for kind in KINDS:
        out.add("netlabs5g_ric_xapp_db_up", 1 if db_files.get(kind) else 0, "1 when the xApp has written a database file", xapp=kind)
    out.add("netlabs5g_ric_exporter_errors_total", errors, "Database read errors and tables with an unexpected schema", "counter")
    return out.text()


# ---------------------------------------------------------------------------------------------------------- service
class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.tracker, self.cells, self.sites = NodeTracker(), {}, {}
        self.follower = LogFollower(os.path.join(RUN_DIR, "ric.log"))
        self.dbs = {"ran": Db("ran"), "kpm": Db("kpm")}
        self.assocs, self.nodes_written, self._sites_mtime = None, None, None

    def write_nodes(self):
        """RUN_DIR/nodes: "gen <RIC start stamp>" then the listed node IDs. The generation makes a RIC restart visible even
        when the same cells re-register before the next poll, so the xApps (which keep a dead E42 session) restart."""
        try:
            with open(os.path.join(RUN_DIR, "ric.start")) as f:
                gen = f.read().strip() or "0"
        except OSError:
            gen = "0"
        text = f"gen {gen}\n" + "".join(f"{n}\n" for n in sorted(self.tracker.nodes))
        if text == self.nodes_written:
            return
        os.makedirs(RUN_DIR, exist_ok=True)
        tmp = os.path.join(RUN_DIR, ".nodes.tmp")
        with open(tmp, "w") as f:
            f.write(text)
        os.replace(tmp, os.path.join(RUN_DIR, "nodes"))
        self.nodes_written = text

    def poll(self, now=None):
        now = time.time() if now is None else now
        with self.lock:
            restarted, lines = self.follower.poll()
            if restarted:
                self.tracker.reset()
            for line in lines:
                self.tracker.feed(line, now)
            try:
                mt = os.stat(SITES_FILE).st_mtime
                if mt != self._sites_mtime:
                    self.sites, self._sites_mtime = load_sites(), mt
            except OSError:
                self.sites = self.sites or {}
            self.dbs["ran"].poll(self.cells, now, ("MAC_UE", "RLC_bearer"))
            self.dbs["kpm"].poll(self.cells, now, ("KPM_MeasRecord",))
            self.assocs = read_assocs() if os.environ.get("ASSOC_CHECK", "1") != "0" else None
            self.write_nodes()

    def metrics(self, now=None):
        now = time.time() if now is None else now
        with self.lock:
            errors = sum(d.errors for d in self.dbs.values())
            return render(now, self.sites, self.tracker, self.cells, self.assocs, errors, {k: d.file for k, d in self.dbs.items()})


def serve(state):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?")[0] == "/metrics":
                body, code = state.metrics().encode(), 200
            elif self.path == "/healthz":
                body, code = b"ok\n", 200
            else:
                body, code = b"not found\n", 404
            self.send_response(code)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    http.server.ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()


def main():
    state = State()
    threading.Thread(target=serve, args=(state,), daemon=True).start()
    while True:
        try:
            state.poll()
        except Exception as e:      # keep serving the last good state; the error is visible in the pod log
            print(f"poll failed: {type(e).__name__}: {e}", flush=True)
        time.sleep(POLL_S)


if __name__ == "__main__":
    main()
