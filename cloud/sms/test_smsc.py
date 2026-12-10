#!/usr/bin/env python3
"""Offline tests for the netLabs!UG-5G SMSC: SMS codec against reference PDUs, and complete SIP flows against an
in-memory store and a fake S-CSCF (no network, no MongoDB).   python3 cloud/sms/test_smsc.py"""
import copy, datetime, re, sys, time, unittest, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import smsc as S

S.resolve = lambda host: "127.0.0.1"


class DuplicateKeyError(Exception):
    pass


class FakeStore:
    def __init__(self):
        self.subs = [("001010000000101", "100101"), ("001010000000102", "100102"), ("001010000000103", "100103")]
        self.settings_ = {"global": {}, "site:site-b": {"display_name": "SITE-B", "welcome_enabled": True}}
        self.groups_ = {"2001": {"_id": "2001", "name": "Lab", "members": ["100101"], "open": True}}
        self.contacts = {"100101": "Operator"}
        self.msgs, self.welcome, self.loc, self.regs, self.jobs = {}, {}, {}, {}, {}

    def subscribers(self): return list(self.subs)
    def settings(self, key): return dict(self.settings_.get(key, {}))
    def contact_name(self, m): return self.contacts.get(m)
    def group(self, n): return copy.deepcopy(self.groups_.get(n))
    def group_update(self, n, members): self.groups_[n]["members"] = list(members)
    def groups(self): return list(self.groups_.values())
    def insert_message(self, d):
        if d["_id"] in self.msgs:
            raise DuplicateKeyError()
        self.msgs[d["_id"]] = copy.deepcopy(d)

    def update_message(self, mid, fields, push=None):
        self.msgs[mid].update(copy.deepcopy(fields))
        for k, v in (push or {}).items():
            self.msgs[mid].setdefault(k, []).append(v)

    def update_part(self, mid, part, fields, push=None, status=None):
        d = self.msgs[mid]
        if d.get("part", 0) != part or (status and d["status"] != status):
            return False
        self.update_message(mid, fields, push)
        return True

    def due_messages(self, now, limit=50):
        return [copy.deepcopy(d) for d in sorted(self.msgs.values(), key=lambda d: d["created"])
                if (d["status"] in ("queued", "retry", "waiting") and d["next_try"] <= now)
                or (d["status"] == "sent" and d.get("ack_deadline", float("inf")) <= now)][:limit]

    def waiting_for(self, m): return [copy.deepcopy(d) for d in self.msgs.values() if d["status"] == "waiting" and d["to"] == m]
    def message_by_callid(self, c): return next((copy.deepcopy(d) for d in self.msgs.values() if c in d.get("mt_callids", [])), None)

    def message_by_mr(self, to, mr):
        return next((copy.deepcopy(d) for d in self.msgs.values() if d["to"] == to and mr in d.get("mt_mrs", []) and d["status"] in ("sending", "sent")), None)

    def count(self, st): return sum(1 for d in self.msgs.values() if d["status"] == st)

    def welcome_once(self, key, doc):
        if key in self.welcome:
            return False
        self.welcome[key] = doc; return True

    def set_location(self, imsi, doc): self.loc[imsi] = doc
    def lines_on_site(self, site, since): return [i for i, d in self.loc.items() if d["site"] == site and d["at"] >= since]
    def set_registration(self, m, doc): self.regs[m] = doc
    def pending_jobs(self): return [j for j in self.jobs.values() if j["status"] == "pending"]
    def finish_job(self, jid, fields): self.jobs[jid].update(fields)


def sip_request(method, body=b"", pai="sip:100101@ims.mnc001.mcc001.3gppnetwork.org", extra=()):
    lines = [f"{method} sip:subscriber@example.org SIP/2.0",
             "Via: SIP/2.0/UDP 10.0.0.9:6060;branch=z9hG4bKscscf1", "Max-Forwards: 69",
             f"From: <{pai}>;tag=ue1", "To: <sip:+10000@ims.mnc001.mcc001.3gppnetwork.org>",
             "Call-ID: mo-call-1@ue", f"CSeq: 7 {method}", f"P-Asserted-Identity: <{pai}>",
             "Content-Type: application/vnd.3gpp.sms", *extra, f"Content-Length: {len(body)}", "", ""]
    return "\r\n".join(lines).encode() + body


def submit_tpdu(dest, text, mr=5, concat=None):
    parts = S.split_text(text, ref=concat) if concat is not None else S.split_text(text)
    out = []
    for dcs, udhi, udl, ud in parts:
        fo = 0x01 | 0x10 | (0x40 if udhi else 0)           # SMS-SUBMIT, relative validity period
        out.append(bytes([fo, mr]) + S.tp_address(dest) + bytes([0x00, dcs, 0xAA, udl]) + ud)
    return out


def rp_mo(tpdu, mr=0x21):
    return bytes([0x00, mr, 0x00]) + S.rp_address("+10000") + bytes([len(tpdu)]) + tpdu


class Harness:
    def __init__(self):
        self.store = FakeStore()
        self.sent, self.replies = [], []
        self.c = S.SMSC(self.store, send=lambda data, dest: self.sent.append(data))

    def inbound(self, data):
        self.c.on_sip(data, lambda r: self.replies.append(r))

    def sent_msgs(self):
        return [S.parse_sip(d)[0] for d in self.sent]

    def answer_all(self, code=202):
        for d in list(self.sent):
            m = S.parse_sip(d)[0]
            resp = (f"SIP/2.0 {code} X\r\nVia: {m.get('via')}\r\nFrom: {m.get('from')}\r\nTo: {m.get('to')};tag=t\r\n"
                    f"Call-ID: {m.call_id}\r\nCSeq: 1 MESSAGE\r\nContent-Length: 0\r\n\r\n").encode()
            self.c.on_sip(resp, lambda r: None)


class Codec(unittest.TestCase):
    def test_gsm7_reference(self):
        ud, n = S.pack7(S.gsm7_septets("hellohello"))
        self.assertEqual(ud.hex().upper(), "E8329BFD4697D9EC37")
        self.assertEqual(n, 10)
        self.assertEqual(S.gsm7_text(S.unpack7(ud, n)), "hellohello")

    def test_reference_submit(self):
        # the widely quoted phone-side PDU "00 11000B91..." starts with an SMSC-length octet (00); the TPDU follows it
        sub = S.parse_sms_submit(bytes.fromhex("11000B916407281553F80000AA0AE8329BFD4697D9EC37"))
        self.assertEqual(sub["da"], "+46708251358")
        self.assertEqual(sub["text"], "hellohello")

    def test_extension_and_split(self):
        self.assertEqual(S.gsm7_text(S.gsm7_septets("a{b}€")), "a{b}€")
        self.assertEqual(len(S.split_text("x" * 160)), 1)
        parts = S.split_text("y" * 161, ref=7)
        self.assertEqual(len(parts), 2)
        txt = "".join(S.decode_ud(p[0], p[1], p[2], p[3])[0] for p in parts)
        self.assertEqual(txt, "y" * 161)
        self.assertEqual(S.decode_ud(*parts[1][:4])[1], (7, 2, 2))

    def test_ucs2_and_emoji(self):
        t = "Habari 👋 karibu"
        parts = S.split_text(t)
        self.assertEqual(parts[0][0], 0x08)
        self.assertEqual(S.decode_ud(*parts[0])[0], t)
        long = "😀" * 80
        parts = S.split_text(long)
        self.assertEqual("".join(S.decode_ud(*p)[0] for p in parts), long)

    def test_alphanumeric_sender(self):
        a = S.tp_address("netLabsUG")
        self.assertEqual(a[1], 0xD0)
        self.assertEqual(S.parse_tp_address(a, 0)[0], "netLabsUG")
        self.assertEqual(S.parse_tp_address(S.tp_address("100101"), 0)[0], "100101")

    def test_scts_utc(self):
        t = datetime.datetime(2026, 10, 2, 9, 5, 7, tzinfo=S.TZ)
        self.assertEqual(S.scts(t).hex(), "62012090507000")  # UTC offset is zero quarters

    def test_rp_roundtrip(self):
        tp = submit_tpdu("100102", "hi")[0]
        rp = S.parse_rp(rp_mo(tp))
        self.assertEqual((rp["mti"], rp["mr"], rp["da"]), (0, 0x21, "+10000"))
        self.assertEqual(S.parse_sms_submit(rp["tpdu"])["text"], "hi")
        d = S.parse_rp(S.rp_data_mt(9, "10000", S.sms_deliver("100101", 0, False, 2, S.pack7(S.gsm7_septets("hi"))[0])))
        self.assertEqual((d["mti"], d["oa"]), (1, "10000"))


class Flows(unittest.TestCase):
    def test_p2p_ack_delivery(self):
        h = Harness()
        h.inbound(sip_request("MESSAGE", rp_mo(submit_tpdu("100102", "habari")[0])))
        self.assertTrue(h.replies[0].startswith(b"SIP/2.0 202"))
        ack = h.sent_msgs()[0]
        self.assertTrue(ack.first.startswith("MESSAGE sip:100101@"))
        self.assertEqual(ack.get("in-reply-to"), "mo-call-1@ue")
        self.assertEqual(S.parse_rp(ack.body)["mti"], 0x03)
        self.assertEqual(len(h.store.msgs), 1)
        h.sent.clear(); h.c.dispatch()
        mt = h.sent_msgs()[0]
        self.assertTrue(mt.first.startswith("MESSAGE sip:100102@"))
        self.assertIn("scscf.ims.mnc001.mcc001.3gppnetwork.org:6060;lr", mt.get("route"))
        rp = S.parse_rp(mt.body)
        self.assertEqual(rp["mti"], 0x01)
        tp = rp["tpdu"]
        oa, i = S.parse_tp_address(tp, 1)
        self.assertEqual(oa, "100101")
        self.assertEqual(S.gsm7_text(S.unpack7(tp[i + 10:], tp[i + 9])), "habari")
        h.answer_all(202)
        d = list(h.store.msgs.values())[0]
        self.assertEqual(d["status"], "sent")
        # the phone confirms with RP-ACK, referring to our Call-ID
        h.inbound(sip_request("MESSAGE", bytes([0x02, rp["mr"]]), pai="sip:100102@ims.mnc001.mcc001.3gppnetwork.org",
                              extra=[f"In-Reply-To: {mt.call_id}"]))
        self.assertEqual(list(h.store.msgs.values())[0]["status"], "delivered")

    def test_parts_go_one_at_a_time_and_lost_parts_are_resent(self):
        # The Pixel on 100101 dropped whichever part arrived while it was still handling the previous one.
        h = Harness()
        h.c.queue("100101", "10001", text="E2 " * 150, kind="ai")
        d = list(h.store.msgs.values())[0]
        self.assertEqual(d["nparts"], 3)
        pai = "sip:100101@ims.mnc001.mcc001.3gppnetwork.org"

        def send_next():
            mts = [m for m in h.sent_msgs() if m.first.startswith("MESSAGE sip:100101@")]
            self.assertEqual(len(mts), 1, "exactly one part may be in flight")
            h.answer_all(202); h.sent.clear()
            return mts[0], S.parse_rp(mts[0].body)["mr"]

        h.c.dispatch()
        mt, mr = send_next()
        self.assertEqual(h.store.msgs[d["_id"]]["status"], "sent")
        ack = lambda m, r: h.inbound(sip_request("MESSAGE", bytes([0x02, r]), pai=pai, extra=[f"In-Reply-To: {m.call_id}"]))
        ack(mt, mr)                                          # part 1 confirmed -> part 2 goes out
        mt2, mr2 = send_next()
        ack(mt, mr); h.sent.clear()                         # a repeated RP-ACK for part 1 must not skip part 2
        self.assertEqual(h.store.msgs[d["_id"]]["part"], 1)
        h.store.msgs[d["_id"]]["ack_deadline"] = 0          # part 2 is never confirmed: resent once its deadline passes
        h.c.dispatch()
        mt2b, mr2b = send_next()
        self.assertEqual(S.parse_rp(mt2b.body)["tpdu"][-20:], S.parse_rp(mt2.body)["tpdu"][-20:])
        ack(mt2b, mr2b)
        mt3, mr3 = send_next()
        ack(mt3, mr3)
        self.assertEqual(h.store.msgs[d["_id"]]["status"], "delivered")
        self.assertEqual(h.store.msgs[d["_id"]]["acked"], 3)

    def test_unknown_destination_rp_error(self):
        h = Harness()
        h.inbound(sip_request("MESSAGE", rp_mo(submit_tpdu("999999", "x")[0])))
        rp = S.parse_rp(h.sent_msgs()[0].body)
        self.assertEqual((rp["mti"], rp["cause"]), (0x05, 1))
        self.assertEqual(h.store.msgs, {})

    def test_not_registered_waits_then_flushes(self):
        h = Harness()
        h.c.queue("100102", "100101", text="later")
        h.c.dispatch(); h.answer_all(480)
        d = list(h.store.msgs.values())[0]
        self.assertEqual(d["status"], "waiting")
        reg = ("REGISTER sip:smsc@ims SIP/2.0\r\nVia: SIP/2.0/UDP 10.0.0.9:6060;branch=z9hG4bKr1\r\n"
               "From: <sip:scscf@ims>;tag=a\r\nTo: <sip:001010000000102@ims.mnc001.mcc001.3gppnetwork.org>\r\n"
               "Call-ID: r1\r\nCSeq: 1 REGISTER\r\nExpires: 600000\r\nContent-Length: 0\r\n\r\n").encode()
        h.inbound(reg)
        self.assertEqual(h.store.regs["100102"]["registered"], True)
        self.assertEqual(list(h.store.msgs.values())[0]["status"], "retry")

    def test_group_join_fanout_who(self):
        h = Harness()
        h.inbound(sip_request("MESSAGE", rp_mo(submit_tpdu("2001", "JOIN")[0]), pai="sip:100102@ims.mnc001.mcc001.3gppnetwork.org"))
        self.assertEqual(h.store.groups_["2001"]["members"], ["100101", "100102"])
        h.store.msgs.clear()
        h.inbound(sip_request("MESSAGE", rp_mo(submit_tpdu("2001", "meeting at 3")[0])))
        out = list(h.store.msgs.values())
        self.assertEqual([(d["to"], d["from"], d["text"]) for d in out], [("100102", "2001", "Operator: meeting at 3")])
        h.store.msgs.clear()
        h.inbound(sip_request("MESSAGE", rp_mo(submit_tpdu("2001", "who")[0])))
        self.assertEqual(list(h.store.msgs.values())[0]["text"], "Lab: Operator, 100102")

    def test_group_long_message_reassembled(self):
        h = Harness()
        h.store.groups_["2001"]["members"] = ["100101", "100102"]
        text = "z" * 200
        for tp in submit_tpdu("2001", text, concat=42):
            h.inbound(sip_request("MESSAGE", rp_mo(tp)))
        out = list(h.store.msgs.values())
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["text"], "Operator: " + text)
        self.assertEqual(out[0]["nparts"], 2)

    def test_welcome_once_per_cell_per_day(self):
        h = Harness()
        h.c.sites = [(0xe01, "site-b"), (0xe00, "site-a")]; h.c.sites_at = time.time()
        day1 = datetime.datetime(2026, 10, 2, 9, 0, tzinfo=S.TZ)
        self.assertTrue(h.c.on_attach("001010000000101", 0xe0101, day1))
        self.assertFalse(h.c.on_attach("001010000000101", 0xe0101, day1 + datetime.timedelta(hours=5)))
        self.assertTrue(h.c.on_attach("001010000000101", 0xe0001, day1 + datetime.timedelta(hours=6)))
        self.assertTrue(h.c.on_attach("001010000000101", 0xe0101, day1 + datetime.timedelta(days=1)))
        self.assertFalse(h.c.on_attach("001010000000101", 0xe1001, day1))        # RF-simulator gNB: not a site
        w = [d for d in h.store.msgs.values() if d["kind"] == "welcome"]
        self.assertEqual(len(w), 3)
        self.assertIn("connected to the SITE-B base station cell", w[0]["text"])
        self.assertEqual(w[0]["from"], "netLabsUG")
        self.assertIn("site-a", w[1]["text"])

    def test_attach_parser_on_amf_log(self):
        seen = []
        p = S.AttachParser(lambda imsi, cell: seen.append((imsi, cell)))
        for line in """10/01 17:03:34.834: [amf] INFO: InitialUEMessage (../src/amf/ngap-handler.c:437)
10/01 17:03:34.834: [amf] INFO: [Added] Number of gNB-UEs is now 1 (../src/amf/context.c:2856)
10/01 17:03:34.834: [amf] INFO:     RAN_UE_NGAP_ID[1] AMF_UE_NGAP_ID[132] TAC[1] CellID[0xe0101] (../src/amf/ngap-handler.c:598)
10/01 17:03:34.834: [amf] INFO: [suci-0-001-01-0-0-0-0000000101] known UE by SUCI (../src/amf/context.c:1904)
10/01 17:03:35.118: [amf] INFO: InitialUEMessage (../src/amf/ngap-handler.c:437)
10/01 17:03:35.118: [amf] INFO:     RAN_UE_NGAP_ID[2] AMF_UE_NGAP_ID[133] TAC[1] CellID[0xe0101] (../src/amf/ngap-handler.c:598)
10/01 17:03:35.118: [amf] INFO: [suci-0-001-01-0-0-0-0000000102] Known UE by 5G-S_TMSI[AMF_ID:0x20040,M_TMSI:0xc00005fd]
10/01 17:26:46.414: [amf] INFO:     RAN_UE_NGAP_ID[1] AMF_UE_NGAP_ID[134] TAC[1] CellID[0xe0101] (../src/amf/ngap-handler.c:598)
10/01 17:26:46.420: [amf] INFO: [imsi-001010000000102] Service request
""".splitlines():
            p.feed(line)
        self.assertEqual(seen, [("001010000000101", 0xe0101), ("001010000000102", 0xe0101)])

    def test_broadcast_job_to_site(self):
        h = Harness()
        h.c.sites = [(0xe01, "site-b")]; h.c.sites_at = time.time()
        h.c.on_attach("001010000000102", 0xe0101)
        h.store.msgs.clear()
        h.store.jobs["j1"] = {"_id": "j1", "status": "pending", "target": "site:site-b", "text": "Lab closes at 6 pm today."}
        h.c.run_jobs()
        out = list(h.store.msgs.values())
        self.assertEqual([(d["to"], d["from"]) for d in out], [("100102", "netLabsUG")])
        self.assertEqual(h.store.jobs["j1"]["recipients"], 1)

    def test_alert_job_to_listed_lines(self):
        h = Harness()
        h.store.jobs["a1"] = {"_id": "a1", "status": "pending", "target": "lines:100101, 100102;bad", "sender": "netLabsOps",
                              "text": "[netLabs!UG] FIRING: cell off air: site-b"}
        h.c.run_jobs()
        out = sorted((d["to"], d["from"]) for d in h.store.msgs.values())
        self.assertEqual(out, [("100101", "netLabsOps"), ("100102", "netLabsOps")])
        self.assertEqual(h.store.jobs["a1"]["recipients"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
