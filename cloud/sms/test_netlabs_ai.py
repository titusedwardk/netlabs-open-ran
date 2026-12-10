#!/usr/bin/env python3
"""Offline regression tests: SMS routing, independent chats, durable jobs, reset, errors and SMS limits."""
import copy
import datetime
import json
import os
import tempfile
import time
import unittest
from unittest.mock import MagicMock, patch

import netlabs_ai as A
import smsc as S
from test_smsc import Harness, rp_mo, sip_request, submit_tpdu


class MemoryAIStore:
    def __init__(self):
        self.jobs, self.chats = {}, {}

    def known(self, key): return key in self.jobs
    def pending(self, sender=None):
        return sum(j["status"] in ("queued", "running") and (sender is None or j["sender"] == sender) for j in self.jobs.values())
    def chat(self, sender): return copy.deepcopy(self.chats.get(sender, {"version": 0, "messages": []}))
    def add(self, doc): self.jobs.setdefault(doc["_id"], copy.deepcopy(doc))
    def claim(self):
        for j in sorted(self.jobs.values(), key=lambda j: j["created"]):
            if j["status"] == "queued" or (j["status"] == "running" and j["lease"] < time.time()):
                j.update(status="running", lease=time.time() + A.TIMEOUT + 30)
                return copy.deepcopy(j)
    def finish(self, key, status, **fields):
        self.jobs[key].update(status=status, **fields)
        self.jobs[key].pop("prompt", None)
    def reset(self, sender):
        version = self.chat(sender)["version"] + 1
        self.chats[sender] = {"version": version, "messages": []}
        for j in self.jobs.values():
            if j["sender"] == sender and j["status"] in ("queued", "running"):
                self.finish(j["_id"], "cancelled")
    def save_chat(self, sender, version, messages, more=()):
        if self.chat(sender)["version"] == version:
            self.chats[sender] = {"version": version, "messages": copy.deepcopy(messages), "more": list(more)}
    def pop_more(self, sender):
        more = self.chats.get(sender, {}).get("more", [])
        return more.pop(0) if more else None


class AITests(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.store, self.calls = MemoryAIStore(), []
        def infer(messages):
            self.calls.append(copy.deepcopy(messages))
            return "I'm netlabsAI. A UPF forwards your phone's data packets."
        self.ai = A.NetlabsAI(self.store, self.h.c.queue, S.split_text, infer=infer)
        self.h.c.ai = self.ai

    def send(self, text, sender="100101", callid="request1"):
        for tp in submit_tpdu("10001", text):
            data = sip_request("MESSAGE", rp_mo(tp), pai=f"sip:{sender}@{S.IMS_DOMAIN}")
            data = data.replace(b"mo-call-1@ue", callid.encode())
            self.h.inbound(data)

    def replies(self): return list(self.h.store.msgs.values())

    def test_sip_ack_precedes_inference_and_branded_sms(self):
        self.send("What is a UPF?")
        self.assertEqual(len(self.calls), 0)
        self.assertEqual(len(self.replies()), 0)
        self.assertTrue(self.h.replies[0].startswith(b"SIP/2.0 202"))
        self.assertEqual(S.parse_rp(self.h.sent_msgs()[0].body)["mti"], 3)  # RP-ACK network -> phone
        self.ai.process_one()
        self.assertEqual(self.replies()[0]["from"], "10001")          # same SMS thread as the question
        self.assertEqual(self.replies()[0]["to"], "100101")

    def test_duplicate_sip_does_not_duplicate_request(self):
        self.send("Explain 5G")
        self.send("Explain 5G")
        self.assertEqual(len(self.store.jobs), 1)
        self.ai.process_one()
        self.send("Explain 5G")
        self.assertFalse(self.ai.process_one())
        self.assertEqual(len(self.calls), 1)

    def test_multipart_question_reassembled(self):
        self.send("Explain " + "5G " * 70)
        self.assertEqual(self.store.pending(), 1)
        self.ai.process_one()
        self.assertEqual(self.calls[0][-1]["content"], ("Explain " + "5G " * 70).strip())

    def test_each_phone_has_separate_history(self):
        self.send("My lab is SITE-B")
        self.ai.process_one()
        self.send("What is my lab?", callid="followup")
        self.ai.process_one()
        self.assertEqual(self.calls[1][1]["content"], "My lab is SITE-B")
        self.send("What is my lab?", sender="100102", callid="other")
        self.ai.process_one()
        self.assertEqual(len(self.calls[-1]), 2)

    def test_busy_does_not_enqueue_second_question(self):
        self.send("Question one")
        self.send("Question two", callid="second")
        self.assertEqual(self.store.pending(), 1)
        self.assertIn("previous question", self.replies()[0]["text"])

    def test_reset_cancels_pending_job(self):
        self.send("Question one")
        self.send("RESET", callid="reset")
        self.assertFalse(self.ai.process_one())
        self.assertEqual(self.store.chat("100101")["messages"], [])

    def test_reset_during_inference_discards_old_answer(self):
        def infer(messages):
            self.send("RESET", callid="reset")
            return "Old answer"
        self.ai.infer = infer
        self.send("Question one")
        self.ai.process_one()
        self.assertEqual(len(self.replies()), 1)
        self.assertNotIn("Old answer", self.replies()[0]["text"])

    def test_timeout_produces_short_failure_and_next_request_works(self):
        self.ai.infer = lambda messages: (_ for _ in ()).throw(TimeoutError())
        self.send("Explain 5G")
        self.ai.process_one()
        self.assertIn("temporarily unavailable", self.replies()[0]["text"])
        self.assertEqual(self.store.pending(), 0)
        self.assertEqual(self.store.chat("100101")["messages"], [])

    def test_restarted_worker_reclaims_expired_lease(self):
        self.send("Explain 5G")
        job = self.store.claim()
        self.store.jobs[job["_id"]]["lease"] = time.time() - 1
        fresh = A.NetlabsAI(self.store, self.h.c.queue, S.split_text, self.ai.infer)
        self.assertTrue(fresh.process_one())
        self.assertEqual(self.store.pending(), 0)

    def test_old_queued_question_expires(self):
        self.send("Explain 5G")
        next(iter(self.store.jobs.values()))["created"] -= 301
        self.ai.process_one()
        self.assertEqual(len(self.calls), 0)
        self.assertIn("waited too long", self.replies()[0]["text"])

    def test_reply_limits_for_gsm_extensions_ucs2_and_emoji(self):
        for text in ["a" * 2000, "^" * 800, "你好" * 500, "😀" * 500, "<think>private reasoning</think>Hello"]:
            answer = A.short_reply(text, S.split_text)
            self.assertLessEqual(len(S.split_text(answer)), 3)
            self.assertNotIn("private reasoning", answer)

    def test_ollama_payload_disables_thinking_and_bounds_cpu_context(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, size): return b'{"done":true,"message":{"content":"Hello"}}'
        with patch.object(A, "URL", "http://netlabs-ai:11434"), patch.object(A.urllib.request, "urlopen", return_value=Response()) as request:
            self.assertEqual(self.ai.ollama([{"role": "user", "content": "hi"}]), "Hello")
            import json
            payload = json.loads(request.call_args.args[0].data)
            self.assertFalse(payload["think"])
            self.assertFalse(payload["stream"])
            self.assertEqual(payload["options"]["num_thread"], 4)

    def test_unknown_sender_rejected_and_normal_sms_still_routes(self):
        self.assertEqual(self.h.c.route_mo("", "10001", S.parse_sms_submit(submit_tpdu("10001", "Hi")[0])), (False, 41))
        sub = S.parse_sms_submit(submit_tpdu("100102", "Normal SMS")[0])
        self.assertEqual(self.h.c.route_mo("100101", "100102", sub), (True, 0))
        self.assertEqual(self.replies()[0]["kind"], "p2p")


class AIPagingAndAgentTests(AITests):
    def test_long_answer_is_paged_and_more_sends_the_rest(self):
        long = " ".join(f"word{i}" for i in range(260))
        self.ai.infer = lambda messages: long
        self.send("Explain O-RAN in depth")
        self.ai.process_one()
        first = self.replies()[0]["text"]
        self.assertTrue(first.endswith("[MORE]"))
        self.assertLessEqual(len(S.split_text(first)), A.PAGE_PARTS)
        pages = [first]
        for i in range(10):
            self.send("MORE", callid=f"more{i}")
            pages.append(self.replies()[-1]["text"])
            if not pages[-1].endswith("[MORE]"):
                break
        joined = " ".join(p.replace(" [MORE]", "") for p in pages)
        self.assertEqual(joined.split(), long.split())
        self.send("MORE", callid="after")
        self.assertIn("nothing more", self.replies()[-1]["text"])

    def test_paginate_bounds(self):
        for text in ["short", "x " * 2000, "é" * 900, "😀 " * 400]:
            pages = A.paginate(text, S.split_text)
            self.assertLessEqual(len(pages), 6)
            for p in pages:
                self.assertLessEqual(len(S.split_text(p)), A.PAGE_PARTS)

    def test_agent_receives_sender_text_and_history(self):
        class Response:
            def __init__(self, body): self.body = body
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, size): return self.body
        import json
        self.ai.infer = self.ai.ollama
        with patch.object(A, "AGENT_URL", "http://agent:8090"), patch.object(A.urllib.request, "urlopen",
                return_value=Response(b'{"answer": "SITE-B is on air.", "role": "user"}')) as req:
            self.send("Is site-b on air?")
            self.ai.process_one()
            sent = json.loads(req.call_args.args[0].data)
            self.assertEqual(req.call_args.args[0].full_url, "http://agent:8090/v1/answer")
        self.assertEqual(sent["msisdn"], "100101")
        self.assertEqual(sent["text"], "Is site-b on air?")
        self.assertEqual(self.replies()[0]["text"], "SITE-B is on air.")
        self.assertEqual(self.replies()[0]["from"], "10001")

    def test_help_names_netlabsai_and_commands(self):
        self.send("HELP")
        t = self.replies()[0]["text"]
        self.assertIn("netlabsAI", t)
        self.assertIn("STATUS", t)
        self.assertLessEqual(len(S.split_text(t)), 3)


class MemoryBroadcastStore:
    def __init__(self, messaging):
        self.messaging, self.docs = messaging, {}
        self.policy = {}

    def access(self, sender):
        p = A.emergency_broadcast.P.merged(self.policy)
        role = A.emergency_broadcast.P.role_of(p, sender)
        return role, p["roles"][role]["perms"], p["broadcast_daily_limit"]

    def used(self, sender, day):
        return sum(d["requester"] == sender and d.get("day") == day and d["status"] == "confirmed" for d in self.docs.values())

    def propose(self, doc):
        if doc["_id"] in self.docs:
            return copy.deepcopy(self.docs[doc["_id"]])
        for d in self.docs.values():
            if d["requester"] == doc["requester"] and d["status"] == "awaiting":
                d["status"] = "cancelled"
        self.docs[doc["_id"]] = copy.deepcopy(doc)
        return doc

    def latest(self, sender):
        docs = [d for d in self.docs.values() if d["requester"] == sender]
        return copy.deepcopy(next((d for d in docs if d["status"] == "awaiting"), docs[-1] if docs else None))

    def resolve(self, key, status, now, **fields):
        d = self.docs[key]
        if d["status"] != "awaiting" or now >= d["confirm_until"]:
            return False
        d.update(status=status, **fields)
        return True

    def expire(self, now):
        for d in self.docs.values():
            if d["status"] == "awaiting" and now >= d["confirm_until"]:
                d["status"] = "expired"

    def unpublished(self):
        return [copy.deepcopy(d) for d in self.docs.values() if d["status"] == "confirmed" and not d.get("published")]

    def publish(self, doc):
        self.messaging.jobs.setdefault(doc["_id"], {**copy.deepcopy(doc), "status": "pending", "kind": "broadcast",
            "source": "netlabsAI", "sender": doc["requester"], "created": doc["confirmed_at"], "recipients": len(doc["recipient_lines"])})
        self.docs[doc["_id"]]["published"] = True


class EmergencyBroadcastTests(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.now = time.time()
        self.receipts = MemoryAIStore()
        self.store = MemoryBroadcastStore(self.h.store)
        self.h.c.sites = [(0xe01, "site-b"), (0xe02, "site-c"), (0xe00, "site-a")]
        self.h.c.sites_at = self.now
        self.h.store.settings_.update({"site:site-c": {"display_name": "Site C"},
                                       "site:site-a": {"display_name": "netLabs!UG-5G"}})
        self.h.store.loc = {i: {"site": "site-b", "at": self.now, "msisdn": m} for i, m in self.h.store.subs}
        self.broadcast = self.controller()
        self.ai = A.NetlabsAI(self.receipts, self.h.c.queue, S.split_text,
                             infer=lambda messages: "Normal AI answer", broadcast=self.broadcast)
        self.h.c.ai = self.ai
        self.seq = 0

    def controller(self):
        return A.emergency_broadcast.Broadcasts(self.store, self.h.c.broadcast_cells,
                                               self.h.c.job_lines, clock=lambda: self.now)

    def send(self, text, sender="100101", request_id=None):
        self.seq += 1
        self.ai.accept(sender, text, request_id or f"sms-{self.seq}")

    def last_reply(self):
        return [d["text"] for d in self.h.store.msgs.values() if d["kind"] == "ai"][-1]

    def broadcasts(self):
        return [d for d in self.h.store.msgs.values() if d["kind"] == "broadcast"]

    def test_admin_yes_creates_one_pending_job_and_sends_from_requester(self):
        message = "Fire drill: leave the building now"
        self.send("bRoAdCaSt SiTe-B " + message)
        self.assertEqual(self.last_reply(), f'Broadcast to 2 phones on SITE-B from 100101: "{message}". Reply YES within 2 minutes to send, or NO to cancel.')
        self.assertEqual(self.h.store.jobs, {})
        self.send("yEs")
        job = next(iter(self.h.store.jobs.values()))
        self.assertEqual(job["status"], "pending")
        self.assertEqual((job["requester"], job["cell"], job["recipients"], job["created"]), ("100101", "SITE-B", 2, self.now))
        self.assertEqual(job["recipient_lines"], ["100102", "100103"])
        self.h.c.run_jobs()
        self.assertEqual(len(self.broadcasts()), 2)
        for sms in self.broadcasts():
            self.assertEqual(sms["from"], "100101")
            self.assertNotEqual(sms["to"], "100101")
            self.assertEqual(sms["text"], "BROADCAST (SITE-B) from 100101: " + message)
            self.assertEqual("".join(S.decode_ud(p["dcs"], p["udhi"], p["udl"], bytes.fromhex(p["ud"]))[0] for p in sms["parts"]), sms["text"])
        self.assertEqual(self.last_reply(), "Sent to 2 phones on SITE-B.")
        self.assertEqual(list(self.h.store.msgs.values())[-1]["from"], "10001")

    def test_no_cancels_and_does_not_charge_quota(self):
        self.send("BROADCAST SITE-B Evacuate")
        self.send("no")
        self.assertEqual(self.last_reply(), "Broadcast cancelled.")
        self.send("YES")
        self.h.c.run_jobs()
        self.assertEqual(self.h.store.jobs, {})
        self.assertFalse(self.broadcasts())
        self.assertEqual(next(iter(self.store.docs.values()))["status"], "cancelled")

    def test_timeout_cancels_at_exact_two_minute_boundary(self):
        self.send("BROADCAST SITE-B Evacuate")
        self.now += 120
        self.h.c.run_jobs()
        self.send("YES")
        self.assertEqual(self.last_reply(), A.emergency_broadcast.TIMED_OUT)
        self.assertFalse(self.h.store.jobs)

    def test_confirmation_before_deadline_and_after_restart(self):
        self.send("BROADCAST SITE-B Evacuate")
        self.now += 119
        self.ai.broadcast = self.controller()
        self.send("YES")
        self.assertEqual(len(self.h.store.jobs), 1)

    def test_non_admin_refused_and_permission_edits_apply(self):
        self.send("BROADCAST ALL Evacuate", sender="100103")
        self.assertEqual(self.last_reply(), A.emergency_broadcast.REFUSAL)
        self.assertFalse(self.store.docs)
        self.store.policy = {"admins": ["100103"], "roles": {"admin": {"perms": ["knowledge"]}}}
        self.send("BROADCAST ALL Evacuate", sender="100103")
        self.assertEqual(self.last_reply(), A.emergency_broadcast.REFUSAL)
        self.store.policy["roles"]["admin"]["perms"].append("broadcast")
        self.send("BROADCAST ALL Evacuate", sender="100103")
        self.assertIn("from 100103", self.last_reply())

    def test_unknown_policy_fails_closed(self):
        with patch.object(self.store, "access", side_effect=RuntimeError("private connection details")):
            self.send("BROADCAST ALL Evacuate")
        self.assertEqual(self.last_reply(), A.emergency_broadcast.UNAVAILABLE)
        self.assertFalse(self.store.docs)
        self.assertEqual(self.receipts.pending(), 0)

    def test_permission_is_rechecked_at_yes(self):
        self.send("BROADCAST ALL Evacuate")
        self.store.policy = {"roles": {"admin": {"perms": []}}}
        self.send("YES")
        self.assertEqual(self.last_reply(), A.emergency_broadcast.REFUSAL)
        self.assertFalse(self.h.store.jobs)

    def test_unknown_cell_lists_valid_names(self):
        self.send("BROADCAST Mars Evacuate")
        self.assertIn("Unknown cell. Valid cells: SITE-B, Site C, netLabs!UG-5G, ALL.", self.last_reply())
        self.assertFalse(self.store.docs)

    def test_cell_ids_display_names_and_tolerant_aliases(self):
        for alias, expected in [("site-b", "SITE-B"), ("SITE-B", "SITE-B"), ("site-b", "SITE-B"),
                ("site-c", "Site C"), ("site c", "Site C"), ("site-c", "Site C"),
                ("mobile", "netLabs!UG-5G"), ("SITE-A", "netLabs!UG-5G"),
                ("netLabs!UG-5G", "netLabs!UG-5G"), ("site-a", "netLabs!UG-5G")]:
            with self.subTest(alias=alias):
                site, cell, message, _ = self.broadcast._parse(alias + " Leave now")
                self.assertEqual(cell, expected)
                self.assertEqual(message, "Leave now")

    def test_zero_recipients_and_requester_only_do_not_ask_confirmation(self):
        self.send("BROADCAST SITE-C Evacuate")
        self.assertEqual(self.last_reply(), "No phones were seen on Site C in the last 6 h.")
        self.h.store.loc = {"001010000000101": {"site": "site-b", "at": self.now}}
        self.send("BROADCAST SITE-B Evacuate")
        self.assertEqual(self.last_reply(), "No phones were seen on SITE-B in the last 6 h.")
        self.assertFalse(self.store.docs)

    def test_site_uses_only_lines_last_seen_within_six_hours(self):
        self.h.store.loc["001010000000102"]["at"] -= 6 * 3600 + 1
        self.send("BROADCAST SITE-B Evacuate")
        self.assertIn("Broadcast to 1 phones", self.last_reply())
        doc = next(iter(self.store.docs.values()))
        self.assertEqual(doc["recipient_lines"], ["100103"])

    def test_all_and_snapshot_are_used_when_locations_change(self):
        self.send("BROADCAST ALL Evacuate")
        self.send("YES")
        self.h.store.subs = []
        self.h.store.loc = {}
        self.h.c.run_jobs()
        self.assertEqual({s["to"] for s in self.broadcasts()}, {"100102", "100103"})
        self.assertTrue(all(s["text"] == "BROADCAST (ALL) from 100101: Evacuate" for s in self.broadcasts()))

    def test_duplicate_commands_and_yes_cannot_send_twice(self):
        self.send("BROADCAST SITE-B Evacuate", request_id="command")
        self.send("BROADCAST SITE-B Evacuate", request_id="command")
        self.assertEqual(len(self.store.docs), 1)
        self.send("YES", request_id="confirm")
        self.send("YES", request_id="confirm")
        self.send("YES", request_id="different-confirm")
        self.h.c.run_jobs()
        self.h.c.run_jobs()
        self.assertEqual(len(self.h.store.jobs), 1)
        self.assertEqual(len(self.broadcasts()), 2)

    def test_ten_per_day_default_and_reset_at_eat_midnight(self):
        for _ in range(10):
            self.send("BROADCAST SITE-B Evacuate")
            self.send("YES")
        self.assertEqual(len(self.h.store.jobs), 10)
        self.send("BROADCAST SITE-B Evacuate")
        self.assertEqual(self.last_reply(), "You have reached today's limit of 10 broadcasts. It resets at midnight (UTC).")
        self.send("BROADCAST SITE-B Evacuate", sender="100102")
        self.assertIn("Broadcast to 2 phones", self.last_reply())
        self.now = datetime.datetime.fromtimestamp(self.now, self.broadcast.tz).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() + 86400
        self.send("BROADCAST ALL Next day")
        self.send("YES")
        self.assertEqual(len(self.h.store.jobs), 11)

    def test_configurable_limit_and_quota_recheck_on_confirmation(self):
        self.store.policy = {"broadcast_daily_limit": 1}
        self.send("BROADCAST SITE-B Evacuate")
        self.send("YES")
        self.store.policy["broadcast_daily_limit"] = 2
        self.send("BROADCAST SITE-B Again")
        self.store.policy["broadcast_daily_limit"] = 1
        self.send("YES")
        self.assertEqual(len(self.h.store.jobs), 1)
        self.assertIn("limit of 1 broadcasts", self.last_reply())

    def test_message_length_and_unicode_are_preserved(self):
        for message in ("", "a" * 301):
            self.send("BROADCAST SITE-B " + message)
            self.assertIn("must be 1-300 characters", self.last_reply())
            self.assertFalse(self.store.docs)
        message = "😀" * 300
        self.send("BROADCAST SITE-B " + message)
        self.assertIn("Reply YES within 2 minutes", self.last_reply())
        self.send("YES")
        self.h.c.run_jobs()
        self.assertEqual(self.broadcasts()[0]["text"], "BROADCAST (SITE-B) from 100101: " + message)

    def test_pending_broadcast_does_not_block_normal_questions_or_more(self):
        self.send("BROADCAST SITE-B Evacuate")
        self.send("What is a UPF?")
        self.assertEqual(self.receipts.pending(), 1)
        self.ai.process_one()
        self.assertEqual(self.last_reply(), "Normal AI answer")
        self.send("MORE")
        self.assertIn("nothing more", self.last_reply())
        self.send("YES")
        self.assertEqual(len(self.h.store.jobs), 1)

    def test_plain_language_broadcast_intent_never_reaches_model(self):
        for message in ("tell everyone at site-b to leave", "please send a message to everyone", "I want to broadcast an alert"):
            self.send(message)
            self.assertEqual(self.last_reply(), A.emergency_broadcast.FORMAT)
        self.send("tell everyone at site-b to leave", sender="100103")
        self.assertEqual(self.last_reply(), A.emergency_broadcast.FORMAT)
        self.assertEqual(self.receipts.pending(), 0)

    def test_help_shows_command_only_with_permission_and_fits_two_parts(self):
        self.send("HELP")
        text = self.last_reply()
        self.assertIn("BROADCAST <cell|ALL> <message>", text)
        self.assertLessEqual(len(S.split_text(text)), 2)
        self.send("HELP", sender="100103")
        self.assertNotIn("BROADCAST", self.last_reply())
        self.assertLessEqual(len(S.split_text(self.last_reply())), 2)

    def test_new_valid_command_replaces_old_confirmation(self):
        self.send("BROADCAST SITE-B Old text")
        self.send("BROADCAST ALL New text")
        self.send("YES")
        self.assertEqual(next(iter(self.h.store.jobs.values()))["message"], "New text")
        self.assertEqual(next(iter(self.store.docs.values()))["status"], "cancelled")

    def test_confirmed_job_is_recovered_after_interrupted_publish(self):
        self.send("BROADCAST ALL Evacuate")
        with patch.object(self.store, "publish", side_effect=RuntimeError()):
            self.send("YES")
        self.assertFalse(self.h.store.jobs)
        self.ai.broadcast = self.controller()
        self.h.c.run_jobs()
        self.assertEqual(len(self.broadcasts()), 2)

    def test_job_retry_after_partial_queue_and_completion_write_is_idempotent(self):
        self.send("BROADCAST ALL Evacuate")
        self.send("YES")
        original = self.h.store.insert_message
        def insert(doc):
            if doc["kind"] == "broadcast" and doc["to"] == "100103":
                raise RuntimeError()
            original(doc)
        with patch.object(self.h.store, "insert_message", side_effect=insert):
            self.h.c.run_jobs()
        self.assertEqual(len(self.broadcasts()), 1)
        self.assertEqual(next(iter(self.h.store.jobs.values()))["status"], "pending")
        with patch.object(self.h.store, "finish_job", side_effect=RuntimeError()):
            self.h.c.run_jobs()
        self.h.c.run_jobs()
        self.assertEqual(len(self.broadcasts()), 2)
        self.assertEqual(sum(d["text"] == "Sent to 2 phones on ALL." for d in self.h.store.msgs.values()), 1)

    def test_registry_file_and_settings_supply_actual_cell_names(self):
        sites = [{"name": name, "gnb_id": hex(gnb_id)} for gnb_id, name in self.h.c.sites]
        self.h.c.sites_at = 0
        with tempfile.TemporaryDirectory() as home:
            registry = os.path.join(home, "registry.json")
            with open(registry, "w") as file:
                json.dump({"sites": sites}, file)
            with patch.object(S, "REGISTRY", registry):
                cells = self.h.c.broadcast_cells()
        self.assertEqual({site for site, _, _ in cells}, {"site-b", "site-c", "site-a"})
        self.assertIn(("site-a", "netLabs!UG-5G", ("mobile",)), cells)

    def test_mongo_access_reads_shared_policy_and_never_falls_back_on_failure(self):
        db = MagicMock()
        mongo = A.emergency_broadcast.MongoBroadcastStore(db)
        db.settings.find_one.return_value = None
        role, perms, limit = mongo.access("100101")
        self.assertEqual((role, limit), ("admin", 10))
        self.assertIn("broadcast", perms)
        db.settings.find_one.return_value = {"policy": {"admins": ["100103"], "broadcast_daily_limit": 4}}
        self.assertEqual(mongo.access("100103")[0], "admin")
        self.assertEqual(mongo.access("100101")[0], "user")
        self.assertEqual(mongo.access("100103")[2], 4)
        db.settings.find_one.side_effect = RuntimeError("private connection details")
        with self.assertRaises(RuntimeError):
            mongo.access("100101")

    def test_mongo_publish_preserves_job_metadata_and_never_reopens_done_job(self):
        self.send("BROADCAST SITE-B Evacuate")
        self.send("YES")
        doc = next(iter(self.store.docs.values()))
        db = MagicMock()
        jobs = {}
        def upsert(query, update, upsert=False):
            jobs.setdefault(query["_id"], copy.deepcopy(update["$setOnInsert"]))
        db.jobs.update_one.side_effect = upsert
        mongo = A.emergency_broadcast.MongoBroadcastStore(db)
        mongo.publish(doc)
        job = jobs[doc["_id"]]
        self.assertEqual((job["kind"], job["source"], job["status"]), ("broadcast", "netlabsAI", "pending"))
        self.assertEqual(job["sender"], job["requester"])
        self.assertEqual((job["cell"], job["message"], job["recipients"]), ("SITE-B", "Evacuate", 2))
        self.assertEqual(job["created"], doc["confirmed_at"])
        job["status"] = "done"
        mongo.publish(doc)
        self.assertEqual(jobs[doc["_id"]]["status"], "done")

    def test_confirmed_job_runs_even_when_confirmation_store_is_unavailable(self):
        self.send("BROADCAST ALL Evacuate")
        self.send("YES")
        with patch.object(self.broadcast, "tick", side_effect=RuntimeError("private connection details")):
            self.h.c.run_jobs()
        self.assertEqual(len(self.broadcasts()), 2)

    def test_one_character_message_and_empty_all_recipients(self):
        self.send("BROADCAST SITE-B !")
        self.assertIn('"!"', self.last_reply())
        self.send("NO")
        self.h.store.subs = []
        self.send("BROADCAST ALL Evacuate")
        self.assertEqual(self.last_reply(), "No phones are available for ALL.")

    def test_multipart_broadcast_sms_is_reassembled_and_deduplicated(self):
        message = "Evacuate " + "now " * 60
        command = "BROADCAST SITE-B " + message
        for _ in range(2):
            for tp in submit_tpdu("10001", command, concat=7):
                data = sip_request("MESSAGE", rp_mo(tp)).replace(b"mo-call-1@ue", b"broadcast-command")
                self.h.inbound(data)
        self.assertEqual(len(self.store.docs), 1)
        self.assertEqual(next(iter(self.store.docs.values()))["message"], message.strip())
        self.assertEqual(self.receipts.pending(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
