#!/usr/bin/env python3
"""ric_exporter: RIC log parsing, SCTP table, xApp sqlite reading, stale data, and the exposition text."""
import importlib.util
import json
import os
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ric_exporter", HERE / "ric_exporter.py")
X = importlib.util.module_from_spec(spec)
spec.loader.exec_module(X)

# Real FlexRIC lines: "%3d.%*d" pads the PLMN with spaces ("  1. 1" for 001/01).
SETUP_SITE_B = "[E2AP]: E2 SETUP-REQUEST rx from PLMN   1. 1 Node ID 3585 RAN type ngran_gNB"
SETUP_LAPTOP = "[E2AP]: E2 SETUP-REQUEST rx from PLMN 999.70 Node ID 3584 RAN type ngran_gNB"
GONE_SITE_B = "[E2AP]: E2 node disconnected Node ID 3585"
START = "[NEAR-RIC]: nearRT-RIC IP Address = 0.0.0.0, PORT = 36421"

SCTP_ASSOCS = """ ASSOC     SOCK   STY SST ST HBKT ASSOC-ID TX_QUEUE RX_QUEUE UID INODE LPORT RPORT LADDRS <-> RADDRS HBINT INS OUTS MAXRT T1X T2X RTXC wmema wmemq sndbuf rcvbuf
ffff9a1c4e0e1000 ffff9a1c3a5c5800 2   1   3  0    1        0        0        65534 37312 36421 38412 10.244.0.15 <-> *10.244.0.1 	 30000    10    10    10    0    0        0        1        0   212992  212992
ffff9a1c4e0e2000 ffff9a1c3a5c5800 2   1   3  0    2        0        0        65534 37312 36421 41000 10.244.0.15 <-> *10.244.0.1 	 30000    10    10    10    0    0        0        1        0   212992  212992
ffff9a1c4e0e3000 ffff9a1c3a5c5800 2   1   4  0    3        0        0        65534 37312 36421 41001 10.244.0.15 <-> *10.244.0.1 	 30000    10    10    10    0    0        0        1        0   212992  212992
ffff9a1c4e0e4000 ffff9a1c3a5c6000 2   1   3  0    4        0        0        65534 37313 36422 52000 127.0.0.1 <-> *127.0.0.1 	 30000    10    10    10    0    0        0        1        0   212992  212992
"""

MAC_DDL = ("CREATE TABLE MAC_UE(tstamp INT, ngran_node INT, mcc INT, mnc INT, nb_id INT, frame INT, slot INT, dl_aggr_tbs INT, "
           "ul_aggr_tbs INT, rnti INT, pusch_snr REAL, wb_cqi INT, dl_mcs1 INT, ul_mcs1 INT, phr INT, bsr INT, dl_bler REAL, ul_bler REAL)")
RLC_DDL = "CREATE TABLE RLC_bearer(tstamp INT, ngran_node INT, nb_id INT, txpdu_bytes INT, txbuf_occ_bytes INT, rnti INT, rbid INT)"
KPM_DDL = ("CREATE TABLE KPM_MeasRecord(tstamp INT, ngran_type TEXT, nb_id INT, mcc INT, mnc INT, ue_id TEXT, ue_id_group TEXT, "
           "meas_name TEXT, label_value REAL, measure_value REAL, incompleteFlag TEXT)")


def mac(db, ts, nb, rnti, dl, ul, cqi=13, dl_mcs=20, ul_mcs=15, dl_bler=0.01, ul_bler=0.02, snr=24.5):
    db.execute("INSERT INTO MAC_UE(tstamp, nb_id, rnti, dl_aggr_tbs, ul_aggr_tbs, wb_cqi, dl_mcs1, ul_mcs1, dl_bler, ul_bler, pusch_snr)"
               " VALUES (?,?,?,?,?,?,?,?,?,?,?)", (ts, nb, rnti, dl, ul, cqi, dl_mcs, ul_mcs, dl_bler, ul_bler, snr))


def metric(text, name, **labels):
    """Value of the one sample of `name` carrying these labels, or None."""
    hits = []
    for line in text.splitlines():
        if line.startswith("#") or not line.startswith(name):
            continue
        m = re.match(r"^([a-z0-9_:]+)(?:\{(.*)\})? (\S+)$", line)
        if m and m.group(1) == name:
            have = dict(re.findall(r'(\w+)="([^"]*)"', m.group(2) or ""))
            if all(have.get(k) == v for k, v in labels.items()):
                hits.append(float(m.group(3)))
    assert len(hits) <= 1, (name, labels, hits)
    return hits[0] if hits else None


class LogTests(unittest.TestCase):
    def test_tracker_follows_setup_and_disconnect(self):
        t = X.NodeTracker()
        self.assertTrue(t.feed(SETUP_SITE_B, 100.0))
        self.assertTrue(t.feed(SETUP_LAPTOP, 101.0))
        self.assertEqual(sorted(t.nodes), [3584, 3585])
        self.assertEqual(t.nodes[3585]["plmn"], "001/01")
        self.assertEqual(t.nodes[3584]["plmn"], "999/70")
        self.assertTrue(t.feed(GONE_SITE_B, 102.0))
        self.assertEqual(sorted(t.nodes), [3584])
        self.assertFalse(t.feed(GONE_SITE_B, 103.0))           # unknown node: nothing changes

    def test_start_line_forgets_everything(self):
        t = X.NodeTracker()
        t.feed(SETUP_SITE_B, 1.0)
        self.assertTrue(t.feed(START, 2.0))
        self.assertEqual(t.nodes, {})
        self.assertFalse(t.feed(START, 3.0))

    def test_other_lines_are_ignored(self):
        t = X.NodeTracker()
        for line in ("[iApp]: E42 SETUP-REQUEST rx", "[E2AP]: E2 SETUP-REQUEST rx from PLMN junk", "Node ID 3585",
                     "[E2AP]: E2 node disconnected Node ID abc", "", "[NEAR-RIC]: Initializing Task Manager with 2 threads"):
            self.assertFalse(t.feed(line, 1.0), line)
        self.assertEqual(t.nodes, {})

    def test_follower_reads_complete_lines_and_notices_a_new_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "ric.log")
            f = X.LogFollower(str(p))
            self.assertEqual(f.poll(), (False, []))                       # no file yet
            p.write_bytes(b"one\ntw")
            self.assertEqual(f.poll(), (False, ["one"]))
            with open(p, "ab") as fh:
                fh.write(b"o\nthree\n")
            self.assertEqual(f.poll(), (False, ["two", "three"]))
            self.assertEqual(f.poll(), (False, []))
            p.unlink()                                                    # ric-run.sh removes and recreates the log
            p.write_bytes(b"new\n")
            self.assertEqual(f.poll(), (True, ["new"]))


class SctpTests(unittest.TestCase):
    def test_counts_established_e2_associations_only(self):
        self.assertEqual(X.parse_sctp_assocs(SCTP_ASSOCS), 2)           # not the SHUTDOWN_PENDING one, not the E42 one
        self.assertEqual(X.parse_sctp_assocs(SCTP_ASSOCS, lport=36422), 1)

    def test_unreadable_is_none(self):
        self.assertIsNone(X.parse_sctp_assocs(""))
        self.assertIsNone(X.parse_sctp_assocs("garbage\n"))
        self.assertIsNone(X.read_assocs("/nonexistent/assocs"))

    def test_surplus_nodes_are_dropped_silent_ones_first(self):
        act = {3584: 100.0, 3585: 500.0, 3586: 990.0}
        self.assertEqual(X.connected_nodes(act, None, act, 1000.0), {3584, 3585, 3586})       # no table: trust the log
        self.assertEqual(X.connected_nodes(act, 3, act, 1000.0), {3584, 3585, 3586})
        self.assertEqual(X.connected_nodes(act, 2, act, 1000.0), {3585, 3586})                # oldest activity goes
        self.assertEqual(X.connected_nodes(act, 1, act, 1000.0), {3586})
        self.assertEqual(X.connected_nodes(act, 0, act, 1000.0), set())
        # a node with a fresh report outranks one that merely registered later
        act2 = {1: 990.0, 2: 995.0 - 100}
        self.assertEqual(X.connected_nodes(act2, 1, act2, 1000.0), {1})


class DbTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        for k in ("ran", "kpm"):
            (self.dir / k).mkdir()
        self.writers = {}

    def db(self, kind, name="x.db", ddl=()):
        con = sqlite3.connect(self.dir / kind / name, isolation_level=None)
        con.execute("PRAGMA journal_mode=wal")          # the xApp's mode; the exporter reads while this connection stays open
        for d in ddl:
            con.execute(d)
        self.writers[kind] = con
        return con

    def state(self, sites=None):
        s = X.State.__new__(X.State)
        s.cells = {}
        s.dbs = {"ran": X.Db("ran", str(self.dir / "ran")), "kpm": X.Db("kpm", str(self.dir / "kpm"))}
        return s

    def poll(self, state, now, kinds=("ran", "kpm")):
        if "ran" in kinds:
            state.dbs["ran"].poll(state.cells, now, ("MAC_UE", "RLC_bearer"))
        if "kpm" in kinds:
            state.dbs["kpm"].poll(state.cells, now, ("KPM_MeasRecord",))

    def render(self, state, now, nodes=(3585,), sites=None, assocs=None):
        t = X.NodeTracker()
        for n in nodes:
            t.nodes[n] = {"since": now - 60, "ran_type": "ngran_gNB", "plmn": "001/01"}
        files = {k: d.file for k, d in state.dbs.items()}
        errors = sum(d.errors for d in state.dbs.values())
        return X.render(now, sites if sites is not None else {"3585": "site-b", "3586": "site-c"},
                        t, state.cells, assocs, errors, files)

    def test_cell_metrics_rates_and_ues_from_a_live_wal_database(self):
        ran = self.db("ran", ddl=(MAC_DDL, RLC_DDL))
        st = self.state()
        self.poll(st, 1000.0)                                            # database exists, empty
        mac(ran, 10_000_000, 3585, 0x4601, 0, 0)
        mac(ran, 10_000_000, 3585, 0x4602, 0, 0)
        ran.execute("INSERT INTO RLC_bearer(tstamp, nb_id, rnti, rbid, txbuf_occ_bytes) VALUES (10000000, 3585, 17921, 1, 1500)")
        self.poll(st, 1001.0)
        mac(ran, 11_000_000, 3585, 0x4601, 125_000, 25_000)             # +1 s: 1 Mbit/s down, 0.2 Mbit/s up
        mac(ran, 11_000_000, 3585, 0x4602, 62_500, 0)
        ran.execute("INSERT INTO RLC_bearer(tstamp, nb_id, rnti, rbid, txbuf_occ_bytes) VALUES (11000000, 3585, 17921, 1, 900)")
        ran.execute("INSERT INTO RLC_bearer(tstamp, nb_id, rnti, rbid, txbuf_occ_bytes) VALUES (11000000, 3585, 17921, 2, 100)")
        self.poll(st, 1002.0)
        text = self.render(st, 1002.5)
        self.assertEqual(metric(text, "netlabs5g_e2_node_connected", site="site-b"), 1)
        self.assertEqual(metric(text, "netlabs5g_e2_node_connected", site="site-c"), 0)
        self.assertEqual(metric(text, "netlabs5g_ran_cell_ues", site="site-b"), 2)
        self.assertAlmostEqual(metric(text, "netlabs5g_ran_cell_throughput_bps", site="site-b", dir="dl"), 1_500_000)
        self.assertAlmostEqual(metric(text, "netlabs5g_ran_cell_throughput_bps", site="site-b", dir="ul"), 200_000)
        self.assertAlmostEqual(metric(text, "netlabs5g_ran_ue_throughput_bps", site="site-b", rnti="4601", dir="dl"), 1_000_000)
        self.assertEqual(metric(text, "netlabs5g_ran_ue_cqi", site="site-b", rnti="4602"), 13)
        self.assertEqual(metric(text, "netlabs5g_ran_ue_dl_mcs", site="site-b", rnti="4601"), 20)
        self.assertAlmostEqual(metric(text, "netlabs5g_ran_ue_dl_bler", site="site-b", rnti="4601"), 0.01)
        self.assertEqual(metric(text, "netlabs5g_ran_ue_rlc_buffer_bytes", site="site-b", rnti="4601"), 1000)   # both bearers
        self.assertIsNone(metric(text, "netlabs5g_ran_ue_rlc_buffer_bytes", site="site-b", rnti="4602"))        # no RLC row
        self.assertEqual(metric(text, "netlabs5g_ran_cell_ues", site="site-c"), None)     # not connected: no cell series
        self.assertIsNotNone(metric(text, "netlabs5g_e2_last_indication_timestamp_seconds", site="site-b"))
        self.assertEqual(metric(text, "netlabs5g_ric_xapp_db_up", xapp="ran"), 1)
        self.assertEqual(metric(text, "netlabs5g_ric_xapp_db_up", xapp="kpm"), 0)

    def test_stale_data_disappears_but_the_cell_stays_connected(self):
        ran = self.db("ran", ddl=(MAC_DDL, RLC_DDL))
        st = self.state()
        self.poll(st, 1000.0)
        mac(ran, 1_000_000, 3585, 0x10, 0, 0)
        self.poll(st, 1001.0)
        mac(ran, 2_000_000, 3585, 0x10, 1000, 0)
        self.poll(st, 1002.0)
        self.assertEqual(metric(self.render(st, 1003.0), "netlabs5g_ran_cell_ues", site="site-b"), 1)
        later = self.render(st, 1002.0 + X.STALE_S + 1)                    # the last UE left: the agent sends nothing more
        self.assertEqual(metric(later, "netlabs5g_ran_cell_ues", site="site-b"), 0)
        self.assertEqual(metric(later, "netlabs5g_ran_cell_throughput_bps", site="site-b", dir="dl"), 0)
        self.assertIsNone(metric(later, "netlabs5g_ran_ue_cqi", site="site-b"))
        self.assertEqual(metric(later, "netlabs5g_e2_node_connected", site="site-b"), 1)
        self.assertEqual(metric(later, "netlabs5g_ran_cell_prb_ratio", site="site-b", dir="dl"), 0)

    def test_a_ue_that_left_vanishes_with_the_next_report(self):
        ran = self.db("ran", ddl=(MAC_DDL, RLC_DDL))
        st = self.state()
        self.poll(st, 1000.0)
        for ts, rows in ((1_000_000, (0x10, 0x11)), (2_000_000, (0x11,))):
            for r in rows:
                mac(ran, ts, 3585, r, 5, 5)
        self.poll(st, 1001.0)
        text = self.render(st, 1001.5)
        self.assertEqual(metric(text, "netlabs5g_ran_cell_ues", site="site-b"), 1)
        self.assertIsNone(metric(text, "netlabs5g_ran_ue_cqi", site="site-b", rnti="10"))
        self.assertEqual(metric(text, "netlabs5g_ran_ue_cqi", site="site-b", rnti="11"), 13)

    def test_history_in_an_existing_database_is_not_a_report(self):
        ran = self.db("ran", ddl=(MAC_DDL, RLC_DDL))
        mac(ran, 1_000_000, 3585, 0x10, 5, 5)
        st = self.state()
        self.poll(st, 5000.0)                                              # exporter starts under an old database
        text = self.render(st, 5001.0)
        self.assertEqual(metric(text, "netlabs5g_ran_cell_ues", site="site-b"), 0)
        self.assertIsNone(metric(text, "netlabs5g_e2_last_indication_timestamp_seconds", site="site-b"))

    def test_gnb_clock_step_does_not_freeze_the_cell(self):
        ran = self.db("ran", ddl=(MAC_DDL, RLC_DDL))
        st = self.state()
        self.poll(st, 1000.0)
        mac(ran, 9_000_000_000, 3585, 0x10, 0, 0)
        self.poll(st, 1001.0)
        mac(ran, 5_000_000, 3585, 0x10, 10, 10)                           # the gNB clock stepped back
        self.poll(st, 1002.0)
        text = self.render(st, 1002.5)
        self.assertEqual(metric(text, "netlabs5g_ran_cell_ues", site="site-b"), 1)
        self.assertIsNone(metric(text, "netlabs5g_ran_ue_throughput_bps", site="site-b", dir="dl"))   # no rate across the step

    def test_counter_reset_gives_no_rate(self):
        ran = self.db("ran", ddl=(MAC_DDL, RLC_DDL))
        st = self.state()
        self.poll(st, 1000.0)
        mac(ran, 1_000_000, 3585, 0x10, 500_000, 0)
        self.poll(st, 1001.0)
        mac(ran, 2_000_000, 3585, 0x10, 10, 0)
        self.poll(st, 1002.0)
        self.assertIsNone(metric(self.render(st, 1002.5), "netlabs5g_ran_ue_throughput_bps", site="site-b", dir="dl"))

    def test_kpm_slice_figures_and_prb_ratio(self):
        ran = self.db("ran", ddl=(MAC_DDL, RLC_DDL))
        kpm = self.db("kpm", ddl=(KPM_DDL,))
        st = self.state()
        self.poll(st, 1000.0)
        mac(ran, 1_000_000, 3585, 0x10, 0, 0)
        for ue, thp_dl, prb in (("101", 2000.0, 20), ("102", 1000.0, 5)):
            for name, val in (("DRB.UEThpDl", thp_dl), ("DRB.UEThpUl", 100.0), ("RRU.PrbTotDl", prb), ("RRU.PrbTotUl", 3)):
                kpm.execute("INSERT INTO KPM_MeasRecord(tstamp, nb_id, ue_id, meas_name, measure_value) VALUES (1700000000, 3585, ?, ?, ?)",
                            (ue, name, val))
        self.poll(st, 1001.0)
        text = self.render(st, 1001.5)
        self.assertEqual(metric(text, "netlabs5g_ran_cell_slice_throughput_bps", site="site-b", dir="dl"), 3_000_000)
        self.assertEqual(metric(text, "netlabs5g_ran_cell_slice_throughput_bps", site="site-b", dir="ul"), 200_000)
        self.assertAlmostEqual(metric(text, "netlabs5g_ran_cell_prb_ratio", site="site-b", dir="dl"), 0.25)
        self.assertAlmostEqual(metric(text, "netlabs5g_ran_cell_prb_ratio", site="site-b", dir="ul"), 0.06)
        late = self.render(st, 1001.0 + X.STALE_S + 5)
        self.assertIsNone(metric(late, "netlabs5g_ran_cell_slice_throughput_bps", site="site-b", dir="dl"))

    def test_prb_is_unknown_not_zero_when_phones_are_on_another_slice(self):
        ran = self.db("ran", ddl=(MAC_DDL, RLC_DDL))
        self.db("kpm", ddl=(KPM_DDL,))
        st = self.state()
        self.poll(st, 1000.0)
        mac(ran, 1_000_000, 3585, 0x10, 0, 0)                              # a phone, but KPM (slice filter) reports nothing
        self.poll(st, 1001.0)
        text = self.render(st, 1001.5)
        self.assertEqual(metric(text, "netlabs5g_ran_cell_ues", site="site-b"), 1)
        self.assertIsNone(metric(text, "netlabs5g_ran_cell_prb_ratio", site="site-b", dir="dl"))

    def test_unexpected_schema_is_counted_not_fatal(self):
        self.db("ran", ddl=("CREATE TABLE MAC_UE(tstamp INT, nb_id INT, rnti INT)", RLC_DDL))
        st = self.state()
        self.poll(st, 1000.0)
        self.poll(st, 1001.0)
        text = self.render(st, 1002.0)
        self.assertEqual(metric(text, "netlabs5g_ric_exporter_errors_total"), 1)

    def test_newest_database_wins_after_an_xapp_restart(self):
        old = self.db("ran", "ran-1.db", ddl=(MAC_DDL, RLC_DDL))
        st = self.state()
        self.poll(st, 1000.0)
        os.utime(self.dir / "ran" / "ran-1.db", (1, 1))
        new = self.db("ran", "ran-2.db", ddl=(MAC_DDL, RLC_DDL))
        self.poll(st, 1001.0)
        self.assertTrue(st.dbs["ran"].file.endswith("ran-2.db"))
        mac(new, 1_000_000, 3585, 0x10, 0, 0)
        self.poll(st, 1002.0)
        self.assertEqual(metric(self.render(st, 1002.5), "netlabs5g_ran_cell_ues", site="site-b"), 1)
        old.close()

    def test_unknown_node_gets_a_generic_site_name(self):
        text = self.render(self.state(), 1000.0, nodes=(3600,))
        self.assertEqual(metric(text, "netlabs5g_e2_node_connected", site="gnb-0xe10"), 1)


class RenderTests(unittest.TestCase):
    def test_disconnected_cell_has_only_the_connection_series(self):
        t = X.NodeTracker()
        text = X.render(1000.0, {"3585": "site-b"}, t, {}, 0, 0, {})
        self.assertEqual(metric(text, "netlabs5g_e2_node_connected", site="site-b"), 0)
        self.assertNotIn("netlabs5g_ran_cell", text)
        self.assertEqual(metric(text, "netlabs5g_ric_e2_associations"), 0)

    def test_surplus_listed_node_is_not_reported_connected(self):
        t = X.NodeTracker()
        for n, since in ((3584, 100.0), (3585, 900.0)):
            t.nodes[n] = {"since": since, "ran_type": "x", "plmn": "001/01"}
        text = X.render(1000.0, {"3584": "site-a", "3585": "site-b"}, t, {}, 1, 0, {})
        self.assertEqual(metric(text, "netlabs5g_e2_node_connected", site="site-a"), 0)
        self.assertEqual(metric(text, "netlabs5g_e2_node_connected", site="site-b"), 1)

    def test_exposition_format(self):
        t = X.NodeTracker()
        t.nodes[3585] = {"since": 1.0, "ran_type": "x", "plmn": "001/01"}
        c = X.Cell()
        c.ingest_mac({"tstamp": 1, "rnti": 16, "dl_aggr_tbs": 0, "ul_aggr_tbs": 0, "wb_cqi": 9, "dl_mcs1": 1, "ul_mcs1": 2, "dl_bler": 0.0,
                      "ul_bler": 0.0, "pusch_snr": None}, 999.0)
        text = X.render(1000.0, {"3585": "site-b"}, t, {3585: c}, 1, 0, {"ran": "x"})
        seen_help = set()
        for line in text.splitlines():
            if line.startswith("# HELP "):
                name = line.split()[2]
                self.assertNotIn(name, seen_help)
                seen_help.add(name)
            elif not line.startswith("#"):
                self.assertRegex(line, r'^[a-z0-9_:]+(\{[^{}]*\})? [-0-9.e+]+$')
        self.assertIsNone(metric(text, "netlabs5g_ran_ue_pusch_snr_db", site="site-b"))     # NULL in the DB: left out
        self.assertEqual(metric(text, "netlabs5g_e2_last_indication_timestamp_seconds", site="site-b"), 999.0)
        self.assertTrue(text.endswith("\n"))
        quoted = X.render(1000.0, {"3585": 'uni"pod\\x'}, t, {}, None, 0, {})
        self.assertIn('site="uni\\"pod\\\\x"', quoted)


class ServiceTests(unittest.TestCase):
    def test_poll_cycle_writes_the_node_file_and_follows_restarts(self):
        with tempfile.TemporaryDirectory() as d:
            run, data = Path(d, "run"), Path(d, "data")
            run.mkdir(); (data / "ran").mkdir(parents=True); (data / "kpm").mkdir()
            sites = Path(d, "sites.json")
            sites.write_text(json.dumps({"3585": "site-b"}))
            old = (X.RUN_DIR, X.DATA_DIR, X.SITES_FILE, X.SCTP_ASSOCS)
            X.RUN_DIR, X.DATA_DIR, X.SITES_FILE, X.SCTP_ASSOCS = str(run), str(data), str(sites), str(Path(d, "assocs"))
            self.addCleanup(lambda: setattr(X, "RUN_DIR", old[0]) or setattr(X, "DATA_DIR", old[1]) or
                            setattr(X, "SITES_FILE", old[2]) or setattr(X, "SCTP_ASSOCS", old[3]))
            Path(d, "assocs").write_text(SCTP_ASSOCS)
            s = X.State()
            (run / "ric.start").write_text("111\n")
            (run / "ric.log").write_text(START + "\n" + SETUP_SITE_B + "\n")
            s.poll(1000.0)
            self.assertEqual((run / "nodes").read_text(), "gen 111\n3585\n")
            self.assertIn('netlabs5g_e2_node_connected{site="site-b"} 1', s.metrics(1001.0))
            # the RIC restarts: new log, new start stamp, node not yet back
            (run / "ric.log").unlink()
            (run / "ric.start").write_text("222\n")
            (run / "ric.log").write_text(START + "\n")
            s.poll(1010.0)
            self.assertEqual((run / "nodes").read_text(), "gen 222\n")
            self.assertIn('netlabs5g_e2_node_connected{site="site-b"} 0', s.metrics(1011.0))
            with open(run / "ric.log", "a") as f:
                f.write(SETUP_SITE_B + "\n")
            s.poll(1012.0)
            self.assertEqual((run / "nodes").read_text(), "gen 222\n3585\n")
            # a site added to the registry later
            sites.write_text(json.dumps({"3585": "site-b", "3586": "site-c"}))
            os.utime(sites, (os.stat(sites).st_mtime + 5,) * 2)
            s.poll(1013.0)
            self.assertIn('netlabs5g_e2_node_connected{site="site-c"} 0', s.metrics(1014.0))


class SitesTests(unittest.TestCase):
    def test_load_sites_tolerates_a_missing_or_broken_file(self):
        self.assertEqual(X.load_sites("/nonexistent"), {})
        with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
            f.write("not json"); f.flush()
            self.assertEqual(X.load_sites(f.name), {})
        self.assertEqual(X.site_name({}, 3585), "gnb-0xe01")


if __name__ == "__main__":
    unittest.main()
