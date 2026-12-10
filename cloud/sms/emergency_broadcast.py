"""Deterministic, durable emergency SMS confirmations; never invokes the model.

The SMSC is a single replica. Its broadcast lock serializes confirmation/quota decisions;
Mongo compare-and-set transitions and stable job/outbox IDs also survive process restarts.
"""
import datetime
import os
import re
import sys
import threading
import time

# deploy.sh ships the agent's policy.py beside this file; use that same source in the worktree.
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ai", "agent"))
import policy as P

FORMAT = "Use BROADCAST <cell> <message> or BROADCAST ALL <message> (1-300 characters)."
REFUSAL = "Sorry, your number is not permitted to broadcast. Ask a network admin."
UNAVAILABLE = "I couldn't verify your broadcast permission. Please try again later."
NO_PENDING = "There is no pending broadcast. " + FORMAT
TIMED_OUT = "Broadcast cancelled: confirmation timed out. Send BROADCAST <cell> <message> to try again."
HELP = " BROADCAST <cell|ALL> <message>; reply YES within 2 min, or NO."


def is_request(text):
    return bool(re.search(r"\bbroadcast(?:s|ing)?\b|\b(?:tell|send|notify|alert|message|text)\b.{0,60}"
                          r"\b(?:everyone|everybody|all (?:phones|people|lines))\b", text, re.I | re.S))


def cell_key(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


class MongoBroadcastStore:
    def __init__(self, db):
        self.db, self.confirmations = db, db.ai_broadcasts
        self.confirmations.create_index("expires", expireAfterSeconds=0)
        self.confirmations.create_index([("requester", 1), ("created", -1)])
        self.confirmations.create_index([("requester", 1), ("day", 1), ("status", 1)])

    def access(self, sender):
        # No cached/default fallback on a failed read: an absent document is a successful read of defaults.
        policy = P.merged((self.db.settings.find_one({"_id": "ai"}) or {}).get("policy"))
        role = P.role_of(policy, sender)
        return role, policy["roles"][role]["perms"], policy["broadcast_daily_limit"]

    def used(self, sender, day):
        return self.confirmations.count_documents({"requester": sender, "day": day, "status": "confirmed"})

    def propose(self, doc):
        existing = self.confirmations.find_one({"_id": doc["_id"]})
        if existing:
            return existing
        self.confirmations.update_many({"requester": doc["requester"], "status": "awaiting"},
                                       {"$set": {"status": "cancelled"}})
        self.confirmations.update_one({"_id": doc["_id"]}, {"$setOnInsert": doc}, upsert=True)
        return doc

    def latest(self, sender):
        return (self.confirmations.find_one({"requester": sender, "status": "awaiting"}) or
                self.confirmations.find_one({"requester": sender}, sort=[("created", -1)]))

    def resolve(self, key, status, now, **fields):
        return self.confirmations.update_one(
            {"_id": key, "status": "awaiting", "confirm_until": {"$gt": now}},
            {"$set": {"status": status, **fields}}).modified_count > 0

    def expire(self, now):
        self.confirmations.update_many({"status": "awaiting", "confirm_until": {"$lte": now}},
                                       {"$set": {"status": "expired"}})

    def unpublished(self):
        return self.confirmations.find({"status": "confirmed", "published": {"$ne": True}})

    def publish(self, doc):
        # Upsert before marking published: a crash between these writes safely repeats the same insertion.
        job = {"_id": doc["_id"], "kind": "broadcast", "source": "netlabsAI", "status": "pending",
               "created": doc["confirmed_at"], "requester": doc["requester"], "sender": doc["requester"],
               "cell": doc["cell"], "site": doc["site"], "target": doc["target"],
               "message": doc["message"], "text": doc["text"], "recipient_lines": doc["recipient_lines"],
               "recipients": len(doc["recipient_lines"])}
        self.db.jobs.update_one({"_id": job["_id"]}, {"$setOnInsert": job}, upsert=True)
        self.confirmations.update_one({"_id": doc["_id"]}, {"$set": {"published": True}})


class Broadcasts:
    def __init__(self, store, cells, recipients, clock=time.time, tz_hours=0, log=lambda *args: None):
        self.store, self.cells, self.recipients = store, cells, recipients
        self.clock, self.log = clock, log
        self.tz = datetime.timezone(datetime.timedelta(hours=tz_hours))
        self.lock = threading.RLock()

    def allowed(self, sender):
        try:
            return "broadcast" in self.store.access(sender)[1]
        except Exception:
            return False

    def tick(self):
        with self.lock:
            self.store.expire(self.clock())
            for doc in self.store.unpublished():
                self.store.publish(doc)

    def _parse(self, body):
        cells = self.cells()
        aliases = {}
        for site, name, extra in cells:
            stem = re.sub(r"-(?:base|lab|laptop)$", "", site)
            for alias in (site, name, stem, *extra):
                aliases.setdefault(cell_key(alias), set()).add((site, name))
        words = list(re.finditer(r"\S+", body))
        if words and words[0].group().upper() == "ALL":
            return "", "ALL", body[words[0].end():].strip(), cells
        # Longest prefix supports display names with spaces (including Site C / netLabs!UG-5G).
        for word in reversed(words):
            if not cell_key(word.group()):
                continue                         # a punctuation/Unicode-only message is not part of the cell name
            matches = aliases.get(cell_key(body[:word.end()]), set())
            if len(matches) == 1:
                site, name = next(iter(matches))
                return site, name, body[word.end():].strip(), cells
        return None, None, None, cells

    def handle(self, sender, text, key, reply):
        with self.lock:
            word = text.upper()
            if word not in ("YES", "NO") and not re.match(r"^BROADCAST(?:\s|$)", text, re.I):
                reply(FORMAT)
                return
            try:
                self.tick()
                if word == "NO":
                    doc = self.store.latest(sender)
                    if doc and self.store.resolve(doc["_id"], "cancelled", self.clock()):
                        reply("Broadcast cancelled.")
                        self.log("emergency broadcast cancelled", doc["_id"])
                    else:
                        reply(TIMED_OUT if doc and doc["status"] == "expired" else NO_PENDING)
                    return
                role, perms, limit = self.store.access(sender)
            except Exception:
                self.log("emergency broadcast refused: policy/state unavailable")
                reply(UNAVAILABLE)
                return
            if "broadcast" not in perms:
                self.log("emergency broadcast refused: permission", role)
                reply(REFUSAL)
                return
            now = self.clock()
            day = datetime.datetime.fromtimestamp(now, self.tz).date().isoformat()
            try:
                if word == "YES":
                    doc = self.store.latest(sender)
                    if not doc or doc["status"] != "awaiting":
                        reply(TIMED_OUT if doc and doc["status"] == "expired" else NO_PENDING)
                        return
                if self.store.used(sender, day) >= limit:
                    if word == "YES":
                        self.store.resolve(doc["_id"], "cancelled", now)
                    self.log("emergency broadcast refused: daily limit", sender, day, limit)
                    reply(f"You have reached today's limit of {limit} broadcasts. It resets at midnight (UTC).")
                    return
                if word == "YES":
                    if self.store.resolve(doc["_id"], "confirmed", now, confirmed_at=now, day=day):
                        doc.update(status="confirmed", confirmed_at=now, day=day)
                        self.store.publish(doc)
                        self.log("emergency broadcast confirmed", doc["_id"], sender, doc["cell"], len(doc["recipient_lines"]))
                        # run_jobs sends the final acknowledgement after inserting all recipient SMS.
                    else:
                        reply(TIMED_OUT)
                    return
                site, cell, message, cells = self._parse(text[len("BROADCAST"):].strip())
                if site is None:
                    reply("Unknown cell. Valid cells: " + ", ".join(name for _, name, _ in cells) + ", ALL. " + FORMAT)
                    return
                if not 1 <= len(message) <= 300:
                    reply("Broadcast message must be 1-300 characters. " + FORMAT)
                    return
                target = "site:" + site if site else "all"
                lines = sorted({m for m in self.recipients(target) if m and m != sender})
                if not lines:
                    reply(f"No phones were seen on {cell} in the last 6 h." if site else "No phones are available for ALL.")
                    return
                doc = self.store.propose({"_id": "broadcast-" + key, "requester": sender,
                    "site": site, "cell": cell, "target": target, "message": message,
                    "text": f"BROADCAST ({cell}) from {sender}: {message}", "recipient_lines": lines,
                    "status": "awaiting", "created": now, "confirm_until": now + 120,
                    "expires": datetime.datetime.fromtimestamp(now, datetime.timezone.utc) + datetime.timedelta(days=8)})
                if doc["status"] != "awaiting":
                    reply(NO_PENDING)
                    return
                preview = doc["message"][:80] + ("..." if len(doc["message"]) > 80 else "")
                reply(f'Broadcast to {len(doc["recipient_lines"])} phones on {doc["cell"]} from {sender}: "{preview}". '
                      'Reply YES within 2 minutes to send, or NO to cancel.')
            except Exception:
                # No message text, exception details or connection credentials in logs.
                self.log("emergency broadcast state unavailable")
                reply("Broadcast service is temporarily unavailable. Please try again later.")
