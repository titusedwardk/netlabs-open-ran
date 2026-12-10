"""netlabsAI over SMS: asynchronous, one question per line at a time; SIP acknowledgement never waits for an answer.

Questions go to the netlabsAI agent (cloud/ai/agent, AGENT_URL) together with the sender's number, so the agent can
apply that line's role (admin / user), live network facts, the O-RAN library and internet search. Without AGENT_URL
the model is called directly (AI_URL, no live data). Answers come FROM the number the phone texted (10001), so the
phone keeps questions and answers in one conversation. Long answers are paged: "[MORE]" at the end, text MORE.
Requests and short per-line conversations survive SMSC restarts in netlabs_messaging.
"""
import collections
import datetime
import hashlib
import json
import os
import re
import threading
import time
import urllib.request
import emergency_broadcast

NUMBER = os.environ.get("AI_NUMBER", "10001")
SENDER = os.environ.get("AI_SENDER", "") or NUMBER     # numeric: replies land in the same SMS thread
NAME = "netlabsAI"
AGENT_URL = os.environ.get("AGENT_URL", "").rstrip("/")
MODEL = os.environ.get("AI_MODEL", "qwen3.5:4b-q4_K_M")
URL = os.environ.get("AI_URL", "").rstrip("/")
TIMEOUT = float(os.environ.get("AI_TIMEOUT", "170"))
PAGE_PARTS = int(os.environ.get("AI_PAGE_PARTS", "8"))      # SMS parts per reply (one long SMS); the rest waits for MORE
MORE_TAG = " [MORE]"
SYSTEM = (
    "You are netlabsAI, the friendly local AI assistant of netLabs!UG's private 5G testbed. "
    "Answer the user's question directly in plain text, usually 1-3 short sentences. "
    "Keep answers under 400 characters. Avoid markdown and emoji. "
    "Always answer in English. If asked your name, say netlabsAI. "
    "You run locally on the testbed's Kubernetes worker. You have no live network telemetry, "
    "web access, machine control or private account access. Be honest when you do not know."
)


def now_date():
    return datetime.datetime.now(datetime.timezone.utc)


def request_key(sender, request_id):
    return hashlib.sha256(f"{sender}|{request_id}".encode()).hexdigest()


def normalise(text):
    """Drop hidden reasoning and control characters; prefer GSM-7 punctuation (keeps answers in cheaper SMS parts)."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    if "<think>" in text:
        text = text.split("<think>", 1)[0]
    text = text.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...", "→": "->", "≤": "<=", "≥": ">="}))
    return " ".join(re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text).split()).strip()


def short_reply(text, split):
    """Preserve multilingual text while enforcing at most three actual GSM7/UCS2 SMS parts."""
    text = normalise(text)
    if not text:
        return "I couldn't finish that answer. Please send a shorter question."
    if len(text) <= 450 and len(split(text)) <= 3:
        return text
    # A character limit alone is insufficient: UCS2 and GSM7 extension symbols cost more.
    lo, hi = 0, min(len(text), 447)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if len(split(text[:mid].rstrip() + "...")) <= 3:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "..."


def paginate(text, split, parts=PAGE_PARTS):
    """Whole answer -> pages that each fit in `parts` SMS parts; every page but the last ends with [MORE]."""
    text = normalise(text) or short_reply("", split)
    pages = []
    while text:
        if len(split(text)) <= parts:
            pages.append(text)
            break
        lo, hi = 1, len(text)
        while lo < hi:                                   # longest prefix that fits together with the MORE tag
            mid = (lo + hi + 1) // 2
            if len(split(text[:mid].rstrip() + MORE_TAG)) <= parts:
                lo = mid
            else:
                hi = mid - 1
        cut = text.rfind(" ", 0, lo + 1)
        cut = cut if cut > lo * 0.6 else lo
        pages.append(text[:cut].rstrip() + MORE_TAG)
        text = text[cut:].strip()
        if len(pages) >= 6:                              # at most 6 pages (18 SMS) per answer
            pages[-1] = pages[-1][: -len(MORE_TAG)].rstrip() + "..."
            break
    return pages


class MongoAIStore:
    def __init__(self, db):
        self.jobs, self.chats = db.ai_jobs, db.ai_chats
        self.jobs.create_index("expires", expireAfterSeconds=0)
        self.jobs.create_index([("status", 1), ("created", 1)])
        self.chats.create_index("expires", expireAfterSeconds=0)

    def known(self, key):
        return self.jobs.find_one({"_id": key}) is not None

    def pending(self, sender=None):
        q = {"status": {"$in": ["queued", "running"]}}
        if sender:
            q["sender"] = sender
        return self.jobs.count_documents(q)

    def chat(self, sender):
        d = self.chats.find_one({"_id": sender}) or {}
        if d.get("expires", datetime.datetime.min) < datetime.datetime.utcnow():
            return {"version": d.get("version", 0), "messages": []}
        return d

    def add(self, doc):
        from pymongo.errors import DuplicateKeyError
        try:
            self.jobs.insert_one(doc)
        except DuplicateKeyError:
            pass

    def claim(self):
        from pymongo import ReturnDocument
        # Reclaim an interrupted request after its lease. Single SMSC replica, one inference worker.
        return self.jobs.find_one_and_update(
            {"$or": [{"status": "queued"}, {"status": "running", "lease": {"$lt": time.time()}}]},
            {"$set": {"status": "running", "lease": time.time() + TIMEOUT + 30}},
            sort=[("created", 1)], return_document=ReturnDocument.AFTER)

    def finish(self, key, status, **fields):
        self.jobs.update_one({"_id": key}, {"$set": {"status": status, **fields}, "$unset": {"prompt": ""}})

    def reset(self, sender):
        self.chats.update_one({"_id": sender}, {"$inc": {"version": 1}, "$set": {"messages": [], "expires": now_date() + datetime.timedelta(days=1)}}, upsert=True)
        self.jobs.update_many({"sender": sender, "status": {"$in": ["queued", "running"]}},
                              {"$set": {"status": "cancelled"}, "$unset": {"prompt": ""}})

    def save_chat(self, sender, version, messages, more=()):
        current = self.chats.find_one({"_id": sender})
        if current is None:
            self.chats.update_one({"_id": sender}, {"$setOnInsert": {"version": version, "messages": messages, "more": list(more),
                                  "expires": now_date() + datetime.timedelta(days=1)}}, upsert=True)
        else:
            self.chats.update_one({"_id": sender, "version": version}, {"$set": {"messages": messages, "more": list(more),
                                  "expires": now_date() + datetime.timedelta(days=1)}})

    def pop_more(self, sender):
        d = self.chats.find_one_and_update({"_id": sender, "more.0": {"$exists": True}}, {"$pop": {"more": -1}})
        return (d or {}).get("more", [None])[0]


class NetlabsAI:
    def __init__(self, store, queue, split, infer=None, broadcast=None):
        self.store, self.queue, self.split = store, queue, split
        self.infer = infer or self.ollama
        self.broadcast = broadcast
        self.lock = threading.RLock()
        self.events = collections.Counter()
        self.duration, self.completed = 0.0, 0

    def reply(self, sender, text, key):
        # Deterministic outbox ID: a crash after inserting the SMS cannot send it a second time.
        try:
            self.queue(sender, SENDER, text=text if len(self.split(text)) <= PAGE_PARTS else short_reply(text, self.split),
                       kind="ai", _id="ai-" + key)
        except Exception as e:
            if type(e).__name__ != "DuplicateKeyError":
                raise

    def accept(self, sender, text, request_id):
        key = request_key(sender, request_id)
        with self.lock:
            if self.store.known(key):
                return
            text = text.strip()
            word = text.upper()
            doc = {"_id": key, "sender": sender, "created": time.time(), "expires": now_date() + datetime.timedelta(days=1)}
            if word in ("RESET", "NEW"):
                self.store.reset(sender)
                self.store.add({**doc, "status": "done"})
                self.reply(sender, "Conversation cleared. Ask me anything.", key)
                self.events["reset"] += 1
                return
            if word in ("MORE", "MORE.", "NEXT", "CONTINUE"):
                self.store.add({**doc, "status": "done"})
                page = self.store.pop_more(sender)
                self.reply(sender, page or "There is nothing more of my last answer. Ask a new question any time.", key)
                self.events["more"] += 1
                return
            if word in ("YES", "NO") or emergency_broadcast.is_request(text):
                self.store.add({**doc, "status": "done"})
                if self.broadcast:
                    self.broadcast.handle(sender, text, key, lambda message: self.reply(sender, message, key))
                else:
                    message = (emergency_broadcast.UNAVAILABLE if word in ("YES", "NO") or
                               re.match(r"^BROADCAST(?:\s|$)", text, re.I) else emergency_broadcast.FORMAT)
                    self.reply(sender, message, key)
                self.events["broadcast_command"] += 1
                return
            if word in ("HELP", "HI", "HELLO", "?") or not text:
                self.store.add({**doc, "status": "done"})
                help_text = (f"I'm {NAME}, the netLabs!UG 5G testbed assistant. Ask about O-RAN, 5G or network status. "
                             "Commands: STATUS, ALERTS, ME, WEB <question>, MORE, RESET.")
                if self.broadcast and self.broadcast.allowed(sender):
                    help_text += emergency_broadcast.HELP
                self.reply(sender, help_text, key)
                return
            if len(text) > 600:
                message = "Please keep your question under 600 characters and send it again."
            elif self.store.pending(sender):
                message = "I'm still answering your previous question. Please wait for my reply, or text RESET to start again."
            elif self.store.pending() >= 20:
                message = f"{NAME} is busy. Please try again shortly."
            else:
                chat = self.store.chat(sender)
                self.store.add({**doc, "status": "queued", "prompt": text, "version": chat.get("version", 0)})
                self.events["queued"] += 1
                return
            self.store.add({**doc, "status": "rejected"})
            self.reply(sender, message, key)
            self.events["rejected"] += 1

    def ask(self, sender, history, prompt):
        """The whole answer text: from the agent (role-aware, live data) or, without AGENT_URL, the model directly."""
        if AGENT_URL and self.infer == self.ollama:
            body = json.dumps({"msisdn": sender, "text": prompt, "history": history}).encode()
            req = urllib.request.Request(AGENT_URL + "/v1/answer", data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
                res = json.loads(response.read(262145))
            if not res.get("answer"):
                raise ValueError("empty agent answer")
            return res["answer"]
        return self.infer([{"role": "system", "content": SYSTEM}, *history, {"role": "user", "content": prompt}])

    def ollama(self, messages):
        payload = {"model": MODEL, "messages": messages, "stream": False, "think": False, "keep_alive": "10m",
                   "options": {"num_ctx": 4096, "num_predict": 180, "num_thread": 4, "temperature": 0.5}}
        req = urllib.request.Request(URL + "/api/chat", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
            result = json.loads(response.read(131073))
        if result.get("error") or not result.get("done"):
            raise ValueError("incomplete model response")
        return result["message"]["content"]

    def process_one(self):
        job = self.store.claim()
        if not job:
            return False
        sender, key, version = job["sender"], job["_id"], job["version"]
        if time.time() - job["created"] > 300:
            self.reply(sender, "Your question waited too long. Please send it again.", key)
            self.store.finish(key, "expired")
            return True
        chat = self.store.chat(sender)
        if chat.get("version", 0) != version:
            self.store.finish(key, "cancelled")
            return True
        history = list(chat.get("messages", []))
        started = time.monotonic()
        try:
            full = self.ask(sender, history, job["prompt"])
            pages = paginate(full, self.split)
            answer = pages[0]
            with self.lock:
                if self.store.chat(sender).get("version", 0) != version:
                    self.store.finish(key, "cancelled")
                    return True
                self.reply(sender, answer, key)
                history += [{"role": "user", "content": job["prompt"]},
                            {"role": "assistant", "content": " ".join(p.replace(MORE_TAG, "") for p in pages)[:700]}]
                # Keep at most three whole turns and a bounded prompt, independently for each phone.
                history = history[-6:]
                while sum(len(m["content"]) for m in history) > 1800:
                    history = history[2:]
                self.store.save_chat(sender, version, history, pages[1:])
                self.store.finish(key, "done", seconds=round(time.monotonic() - started, 3))
                self.events["completed"] += 1
        except Exception as e:
            # Do not log private questions or answers, or an HTTP response body.
            print("netlabsAI request failed:", type(e).__name__, flush=True)
            with self.lock:
                if self.store.chat(sender).get("version", 0) == version:
                    self.reply(sender, f"{NAME} is temporarily unavailable. Please try again in a minute.", key)
                self.store.finish(key, "failed", error=type(e).__name__)
                self.events["failed"] += 1
        finally:
            self.duration += time.monotonic() - started
            self.completed += 1
        return True

    def start(self):
        def work():
            while True:
                try:
                    if self.process_one():
                        continue
                except Exception as e:
                    print("netlabsAI worker:", type(e).__name__, flush=True)
                time.sleep(1)
        threading.Thread(target=work, daemon=True, name="netlabsAI").start()

    def metrics(self):
        lines = ["# TYPE netlabs5g_ai_requests_total counter"]
        lines += [f'netlabs5g_ai_requests_total{{result="{k}"}} {v}' for k, v in sorted(self.events.items())]
        lines += ["# TYPE netlabs5g_ai_duration_seconds summary", f"netlabs5g_ai_duration_seconds_sum {self.duration}",
                  f"netlabs5g_ai_duration_seconds_count {self.completed}", "# TYPE netlabs5g_ai_pending gauge",
                  f"netlabs5g_ai_pending {self.store.pending()}"]
        return "\n".join(lines) + "\n"
