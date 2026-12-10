#!/usr/bin/env python3
"""netLabs!UG-5G SMSC: SMS over IMS (3GPP TS 24.341) as an IMS application server, with group chats, broadcasts and a
daily welcome message per cell.

  SIP  udp/tcp 5060  MESSAGE from the S-CSCF (iFC: originating MESSAGE without a Server header -> sip:smsc...:5060)
       udp/tcp 7090  third-party REGISTER from the S-CSCF (iFC priority 11) = IMS registration state per line
  HTTP 9200          /metrics (Prometheus), /healthz

How it works
  MO  phone -> P-CSCF -> S-CSCF -> SMSC: SIP MESSAGE with RP-DATA(SMS-SUBMIT). The SMSC answers 202, sends RP-ACK (or
      RP-ERROR for an unknown number) back to the phone in its own MESSAGE, and queues the message.
  MT  SMSC -> S-CSCF (Route scscf:6060, R-URI sip:<msisdn>@<ims domain>, so the S-CSCF treats it as terminating) ->
      P-CSCF -> phone: MESSAGE with RP-DATA(SMS-DELIVER). The phone answers 200/202 and confirms with its own MESSAGE
      carrying RP-ACK (In-Reply-To = our Call-ID). Undeliverable messages wait for the line's next IMS registration.
  Groups   a group has its own number; text it to reach every member ("Name: text"); JOIN, LEAVE, WHO as keywords.
  Welcome  the AMF log (Kubernetes API, pods/log) gives every attach with its cell: InitialUEMessage, CellID, SUCI/IMSI.
           The first attach of a line on a cell on a calendar day (UTC) sends that cell's welcome text, once.
  Jobs     broadcasts written by the Ops dashboard (collection jobs): to everyone, to the lines last seen on a site,
           or to a group, from the alphanumeric sender name.

State lives in MongoDB (database netlabs_messaging next to open5gs); the Ops dashboard edits the per-site texts.
Standard library + pymongo. Subscriber keys are never read; only IMSI and MSISDN.
"""
import collections, datetime, http.server, json, os, random, re, socket, socketserver, ssl, string, threading, time
import urllib.request
import netlabs_ai
import sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ran", "site")]
try:
    import netprobe                      # shipped next to smsc.py in the ConfigMap (deploy.sh); ran/site in the repo
except ImportError:
    netprobe = None

# ============================================================================================ configuration
IMS_DOMAIN = os.environ.get("IMS_DOMAIN", "ims.mnc001.mcc001.3gppnetwork.org")
SCSCF_HOST = os.environ.get("SCSCF_HOST", "ims-scscf.ims.svc.cluster.local")
SCSCF_PORT = int(os.environ.get("SCSCF_PORT", "6060"))
POD_IP = os.environ.get("POD_IP", "127.0.0.1")
SIP_PORTS = [int(p) for p in os.environ.get("SIP_PORTS", "5060,7090").split(",")]
ACK_TIMEOUT = float(os.environ.get("SMS_ACK_TIMEOUT", "30"))   # resend a part the phone has not RP-ACKed by then
METRICS_PORT = int(os.environ.get("METRICS_PORT", "9200"))
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://open5gs-mongodb.open5gs.svc:27017/open5gs")
TZ = datetime.timezone(datetime.timedelta(hours=float(os.environ.get("TZ_HOURS", "0"))))   # UTC
SMSC_NUMBER = os.environ.get("SMSC_NUMBER", "10000")
REGISTRY = os.environ.get("REGISTRY", "k8s:monitoring/netlabs5g-sites/registry.json")
AMF_NS = os.environ.get("AMF_NAMESPACE", "open5gs")
AMF_SELECTOR = os.environ.get("AMF_SELECTOR", "app.kubernetes.io/name=amf")
FOLLOW_AMF = os.environ.get("FOLLOW_AMF", "1") == "1"
# IMS signalling latency: SIP OPTIONS round trips to the CSCFs every 30 s (netlabs5g_path_rtt_ms{vantage="smsc",segment="ims-sip"})
SIP_PROBES = [x.split("=", 1) for x in os.environ.get("SIP_PROBES", "pcscf=ims-pcscf.ims.svc.cluster.local:5060,"
              "icscf=ims-icscf.ims.svc.cluster.local:4060,scscf=ims-scscf.ims.svc.cluster.local:6060").split(",") if "=" in x]
DEFAULTS = {
    "sender_name": "netLabsUG",
    "welcome_text": "Welcome to the netLabs!UG 5G RAN testbed. You are currently connected to the {cell} base station cell. "
                    "Enjoy our fast internet!",
    "cb_text": "netLabs!UG 5G testbed: this lab has a private 5G network ({cell}). Ask the lab team for a test SIM.",
    "cb_category": 4381,           # CMAS Exercise: shown when the phone's test/exercise alerts are switched on
}


def fill(template, values):
    """'{cell}'-style placeholders; unknown names and stray braces are left as typed."""
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), m.group(0))), template)


def log(*a):
    print(datetime.datetime.now(TZ).strftime("%H:%M:%S.%f")[:-3], *a, flush=True)


# ============================================================================================ SMS codec (TS 23.040, TS 24.011)
GSM7 = ("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
        "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
GSM7_EXT = {"\f": 0x0A, "^": 0x14, "{": 0x28, "}": 0x29, "\\": 0x2F, "[": 0x3C, "~": 0x3D, "]": 0x3E, "|": 0x40, "€": 0x65}
GSM7_IDX = {c: i for i, c in enumerate(GSM7)}
GSM7_EXT_REV = {v: k for k, v in GSM7_EXT.items()}
assert len(GSM7) == 128


def gsm7_septets(text):
    """Text -> list of GSM 7-bit septets, or None if a character is outside the default alphabet and its extension."""
    out = []
    for ch in text:
        if ch in GSM7_IDX:
            out.append(GSM7_IDX[ch])
        elif ch in GSM7_EXT:
            out += [0x1B, GSM7_EXT[ch]]
        else:
            return None
    return out


def gsm7_text(septets):
    out, esc = [], False
    for s in septets:
        if esc:
            out.append(GSM7_EXT_REV.get(s, " ")); esc = False
        elif s == 0x1B:
            esc = True
        else:
            out.append(GSM7[s])
    return "".join(out)


def pack7(septets, udh=b""):
    """Pack septets after an optional user data header (fill bits up to the next septet boundary)."""
    hs = (len(udh) * 8 + 6) // 7                       # septets taken by the header and its fill bits
    v = int.from_bytes(udh, "little") if udh else 0
    for i, s in enumerate(septets):
        v |= (s & 0x7F) << (7 * (hs + i))
    total = hs + len(septets)
    return v.to_bytes((total * 7 + 7) // 8, "little"), total


def unpack7(ud, udl, udh_len=0):
    """User data -> septets of the text part (after the header octets and fill bits)."""
    hs = (udh_len * 8 + 6) // 7
    v = int.from_bytes(ud, "little")
    return [(v >> (7 * k)) & 0x7F for k in range(hs, udl)]


def bcd(digits):
    d = digits + ("F" if len(digits) % 2 else "")
    return bytes(int(d[i + 1] + d[i], 16) for i in range(0, len(d), 2))


def unbcd(b, ndigits=None):
    s = "".join(f"{x & 0x0F:X}{x >> 4:X}" for x in b).rstrip("F")
    return s[:ndigits] if ndigits else s


def addr_digits(number):
    n = number.strip()
    return (0x91, n[1:]) if n.startswith("+") else (0x81, n)


def tp_address(addr):
    """TP-OA/TP-DA: numeric (unknown or international) or alphanumeric (TON 5, GSM 7-bit packed)."""
    if not re.fullmatch(r"\+?\d{1,20}", addr):
        sept = gsm7_septets(addr[:11]) or gsm7_septets("netLabsUG")
        packed, _ = pack7(sept)
        return bytes([(len(sept) * 7 + 3) // 4, 0xD0]) + packed
    toa, d = addr_digits(addr)
    return bytes([len(d), toa]) + bcd(d)


def parse_tp_address(b, i):
    n, toa = b[i], b[i + 1]
    nb = (n + 1) // 2
    raw = b[i + 2:i + 2 + nb]
    if (toa >> 4) & 0x07 == 5:
        val = gsm7_text(unpack7(raw, n * 4 // 7))
    else:
        val = ("+" if (toa >> 4) & 0x07 == 1 else "") + unbcd(raw, n)
    return val, i + 2 + nb


def rp_address(number):
    if not number:
        return b"\x00"
    toa, d = addr_digits(number)
    body = bytes([toa]) + bcd(d)
    return bytes([len(body)]) + body


def parse_rp_address(b, i):
    n = b[i]
    if n == 0:
        return "", i + 1
    toa = b[i + 1]
    return ("+" if (toa >> 4) & 0x07 == 1 else "") + unbcd(b[i + 2:i + 1 + n]), i + 1 + n


def scts(t=None):
    t = (t or datetime.datetime.now(TZ)).astimezone(TZ)
    q = int(TZ.utcoffset(None).total_seconds() // 900)
    f = lambda v: ((v % 10) << 4) | (v // 10)
    tz = f(abs(q)) | (0x08 if q < 0 else 0)
    return bytes([f(t.year % 100), f(t.month), f(t.day), f(t.hour), f(t.minute), f(t.second), tz])


def alphabet(dcs):
    """0 = GSM 7-bit, 1 = 8-bit data, 2 = UCS-2."""
    if dcs & 0xC0 == 0x00 or dcs & 0xC0 == 0x40:
        return (dcs >> 2) & 0x03 if (dcs >> 2) & 0x03 != 3 else 0
    if dcs & 0xF0 == 0xF0:
        return 1 if dcs & 0x04 else 0
    if dcs & 0xF0 == 0xE0:
        return 2
    return 0


def parse_udh(ud):
    """User data header -> (header length incl. UDHL, concat (ref, total, seq) or None)."""
    udhl = ud[0]
    concat, i = None, 1
    while i < 1 + udhl:
        iei, l = ud[i], ud[i + 1]
        v = ud[i + 2:i + 2 + l]
        if iei == 0x00 and l == 3:
            concat = (v[0], v[1], v[2])
        elif iei == 0x08 and l == 4:
            concat = ((v[0] << 8) | v[1], v[2], v[3])
        i += 2 + l
    return udhl + 1, concat


def decode_ud(dcs, udhi, udl, ud):
    """-> (text, concat or None)."""
    hlen, concat = parse_udh(ud) if udhi else (0, None)
    a = alphabet(dcs)
    if a == 0:
        return gsm7_text(unpack7(ud, udl, hlen)), concat
    body = ud[hlen:udl]
    if a == 2:
        return body.decode("utf-16-be", errors="replace"), concat
    return body.hex(), concat


def split_text(text, ref=None):
    """Text -> list of (dcs, udhi, udl, ud) parts; concatenated (8-bit reference UDH) when longer than one SMS."""
    sept = gsm7_septets(text)
    if sept is not None:
        if len(sept) <= 160:
            ud, n = pack7(sept)
            return [(0x00, False, n, ud)]
        chunks, cur = [], []
        for s in sept:               # never split an escape sequence across parts
            if len(cur) >= 153 or (len(cur) == 152 and s == 0x1B):
                chunks.append(cur); cur = []
            cur.append(s)
        chunks.append(cur)
        ref = random.randrange(256) if ref is None else ref
        out = []
        for k, ch in enumerate(chunks):
            udh = bytes([5, 0x00, 3, ref, len(chunks), k + 1])
            ud, n = pack7(ch, udh)
            out.append((0x00, True, n, ud))
        return out
    u = text.encode("utf-16-be")
    if len(u) <= 140:
        return [(0x08, False, len(u), u)]
    units = [u[i:i + 2] for i in range(0, len(u), 2)]
    chunks, cur = [], b""
    for k, w in enumerate(units):     # keep surrogate pairs together
        hi_surrogate = 0xD8 <= w[0] <= 0xDB
        if len(cur) + 2 > 134 or (hi_surrogate and len(cur) + 4 > 134):
            chunks.append(cur); cur = b""
        cur += w
    chunks.append(cur)
    ref = random.randrange(256) if ref is None else ref
    return [(0x08, True, 6 + len(c), bytes([5, 0x00, 3, ref, len(chunks), k + 1]) + c) for k, c in enumerate(chunks)]


def sms_deliver(oa, dcs, udhi, udl, ud, t=None, sri=False):
    fo = 0x00 | 0x04 | (0x20 if sri else 0) | (0x40 if udhi else 0)   # MTI deliver, no more messages
    return bytes([fo]) + tp_address(oa) + bytes([0x00, dcs]) + scts(t) + bytes([udl]) + ud


def parse_sms_submit(tp):
    fo = tp[0]
    if fo & 0x03 != 0x01:
        raise ValueError(f"not an SMS-SUBMIT (first octet {fo:#04x})")
    vpf, srr, udhi = (fo >> 3) & 0x03, bool(fo & 0x20), bool(fo & 0x40)
    mr = tp[1]
    da, i = parse_tp_address(tp, 2)
    pid, dcs = tp[i], tp[i + 1]; i += 2
    i += {0: 0, 2: 1, 1: 7, 3: 7}[vpf]
    udl = tp[i]; ud = tp[i + 1:]
    text, concat = decode_ud(dcs, udhi, udl, ud)
    return {"mr": mr, "da": da, "pid": pid, "dcs": dcs, "udhi": udhi, "udl": udl, "ud": ud, "srr": srr, "text": text, "concat": concat}


def rp_data_mt(mr, smsc, tpdu):
    return bytes([0x01, mr]) + rp_address(smsc) + b"\x00" + bytes([len(tpdu)]) + tpdu


def rp_ack_n2ms(mr):
    report = bytes([0x01, 0x00]) + scts()            # SMS-SUBMIT-REPORT, no parameters
    return bytes([0x03, mr, 0x41, len(report)]) + report


def rp_error_n2ms(mr, cause):
    return bytes([0x05, mr, 0x01, cause])


def parse_rp(b):
    """-> dict(mti, mr, ...) for any RP message."""
    mti, mr = b[0] & 0x07, b[1]
    r = {"mti": mti, "mr": mr}
    if mti in (0x00, 0x01):
        oa, i = parse_rp_address(b, 2)
        da, i = parse_rp_address(b, i)
        n = b[i]
        r.update(oa=oa, da=da, tpdu=b[i + 1:i + 1 + n])
    elif mti in (0x04, 0x05):
        r["cause"] = b[3] if len(b) > 3 else None
    return r


# ============================================================================================ SIP
COMPACT = {"v": "via", "f": "from", "t": "to", "i": "call-id", "l": "content-length", "c": "content-type", "m": "contact",
           "k": "supported", "e": "content-encoding"}


class SipMsg:
    def __init__(self, first, headers, body):
        self.first, self.headers, self.body = first, headers, body       # headers: list of (name, value)

    @property
    def is_request(self):
        return not self.first.startswith("SIP/2.0")

    @property
    def method(self):
        return self.first.split()[0] if self.is_request else self.cseq_method

    @property
    def status(self):
        return int(self.first.split()[1]) if not self.is_request else None

    def get(self, name, default=None):
        n = name.lower()
        for k, v in self.headers:
            if k == n:
                return v
        return default

    def all(self, name):
        n = name.lower()
        return [v for k, v in self.headers if k == n]

    @property
    def cseq_method(self):
        c = self.get("cseq", "0 X").split()
        return c[1] if len(c) > 1 else ""

    @property
    def call_id(self):
        return self.get("call-id", "")

    @property
    def branch(self):
        m = re.search(r";branch=([^;,\s]+)", self.get("via", ""))
        return m.group(1) if m else ""


def parse_sip(data):
    """bytes -> (SipMsg, bytes consumed) or (None, 0) if incomplete."""
    head_end = data.find(b"\r\n\r\n")
    if head_end < 0:
        return None, 0
    head = data[:head_end].decode("utf-8", errors="replace").split("\r\n")
    first, headers = head[0], []
    for line in head[1:]:
        if line[:1] in (" ", "\t") and headers:
            headers[-1] = (headers[-1][0], headers[-1][1] + " " + line.strip())
            continue
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip().lower()
        headers.append((COMPACT.get(k, k), v.strip()))
    msg = SipMsg(first, headers, b"")
    clen = int(msg.get("content-length", "0") or 0)
    start = head_end + 4
    if len(data) < start + clen:
        return None, 0
    msg.body = data[start:start + clen]
    return msg, start + clen


def uri_user(value):
    """'<sip:100101@ims...>;tag=x' or '<tel:+100101>' -> '100101' (digits of the user part)."""
    m = re.search(r"(?:sips?|tel):\+?([^@;>\s]+)", value or "")
    return re.sub(r"[^\d]", "", m.group(1)) if m else ""


def tag():
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=10))


def build_response(req, code, reason, extra=()):
    lines = [f"SIP/2.0 {code} {reason}"]
    for v in req.all("via"):
        lines.append(f"Via: {v}")
    lines.append(f"From: {req.get('from', '')}")
    to = req.get("to", "")
    if code > 100 and ";tag=" not in to:
        to += f";tag={tag()}"
    lines += [f"To: {to}", f"Call-ID: {req.call_id}", f"CSeq: {req.get('cseq', '')}", "Server: netlabs-smsc"]
    lines += list(extra)
    lines += ["Content-Length: 0", "", ""]
    return "\r\n".join(lines).encode()


# ============================================================================================ store
class MongoStore:
    """MongoDB: open5gs.subscribers for IMSI <-> MSISDN (read only), netlabs_messaging for everything else."""

    def __init__(self, uri):
        from pymongo import MongoClient, ASCENDING
        self.cli = MongoClient(uri, serverSelectionTimeoutMS=5000)
        self.o5 = self.cli["open5gs"]
        self.db = self.cli["netlabs_messaging"]
        self.db.messages.create_index([("status", ASCENDING), ("next_try", ASCENDING)])
        self.db.messages.create_index([("mt_callids", ASCENDING)])
        self.db.messages.create_index([("created", ASCENDING)])

    # subscribers
    def subscribers(self):
        out = []
        for d in self.o5.subscribers.find({}, {"imsi": 1, "msisdn": 1, "_id": 0}):
            ms = [m for m in d.get("msisdn", []) if m]
            if ms:
                out.append((d["imsi"], ms[0]))
        return out

    # settings
    def settings(self, key):
        return self.db.settings.find_one({"_id": key}) or {}

    def contact_name(self, msisdn):
        d = self.db.contacts.find_one({"_id": msisdn})
        return d.get("name") if d else None

    # groups
    def group(self, number):
        return self.db.groups.find_one({"_id": number})

    def group_update(self, number, members):
        self.db.groups.update_one({"_id": number}, {"$set": {"members": members}})

    def groups(self):
        return list(self.db.groups.find({}))

    # messages
    def insert_message(self, doc):
        self.db.messages.insert_one(doc)

    def update_message(self, mid, fields, push=None):
        u = {"$set": fields}
        if push:
            u["$push"] = push
        self.db.messages.update_one({"_id": mid}, u)

    def update_part(self, mid, part, fields, push=None, status=None):
        """Update only while the message is still on `part` (and in `status`): late callbacks cannot rewind it."""
        q = {"_id": mid, "part": part, **({"status": status} if status else {})}
        u = {"$set": fields, **({"$push": push} if push else {})}
        return self.db.messages.update_one(q, u).modified_count > 0

    def due_messages(self, now, limit=50):
        return list(self.db.messages.find({"$or": [
            {"status": {"$in": ["queued", "retry", "waiting"]}, "next_try": {"$lte": now}},
            {"status": "sent", "ack_deadline": {"$lte": now}}]}).sort("created", 1).limit(limit))

    def waiting_for(self, msisdn):
        return list(self.db.messages.find({"status": "waiting", "to": msisdn}))

    def message_by_callid(self, callid):
        return self.db.messages.find_one({"mt_callids": callid})

    def message_by_mr(self, to, mr):
        return self.db.messages.find_one({"to": to, "mt_mrs": mr, "status": {"$in": ["sending", "sent"]}}, sort=[("created", -1)])

    def count(self, status):
        return self.db.messages.count_documents({"status": status})

    # welcome / location / registration
    def welcome_once(self, key, doc):
        from pymongo.errors import DuplicateKeyError
        try:
            self.db.welcome_log.insert_one({"_id": key, **doc}); return True
        except DuplicateKeyError:
            return False

    def set_location(self, imsi, doc):
        self.db.ue_location.replace_one({"_id": imsi}, {"_id": imsi, **doc}, upsert=True)

    def lines_on_site(self, site, since):
        return [d["_id"] for d in self.db.ue_location.find({"site": site, "at": {"$gte": since}})]

    def set_registration(self, msisdn, doc):
        self.db.registrations.replace_one({"_id": msisdn}, {"_id": msisdn, **doc}, upsert=True)

    # jobs from the Ops dashboard
    def pending_jobs(self):
        return list(self.db.jobs.find({"status": "pending"}).sort("created", 1))

    def finish_job(self, jid, fields):
        self.db.jobs.update_one({"_id": jid}, {"$set": fields})


# ============================================================================================ the service
class SMSC:
    def __init__(self, store, send=None):
        self.store = store
        self.send_udp = send            # callable(bytes, (host, port)); set by serve()
        self.lock = threading.RLock()
        self.trans = {}                 # branch -> dict(data, dest, next, interval, deadline, cb)
        self.mr = collections.defaultdict(lambda: random.randrange(256))
        self.concat = {}                # (from, ref) -> {seq: text, total, t}
        self.metrics = collections.Counter()
        self.sub_cache, self.sub_at = ({}, {}), 0
        self.sites, self.sites_at = [], 0
        self.mobile_sites = set()
        self.ai = None                  # enabled in serve() when AI_URL is configured

    # ---------------------------------------------------------------- lookups
    def subs(self):
        if time.time() - self.sub_at > 60:
            try:
                pairs = self.store.subscribers()
                self.sub_cache = ({i: m for i, m in pairs}, {m: i for i, m in pairs})
                self.sub_at = time.time()
            except Exception as e:
                log("subscriber lookup failed:", e)
        return self.sub_cache

    def msisdn_of(self, ident):
        """IMSI or MSISDN digits -> MSISDN (or '' if unknown)."""
        imsi2ms, ms2imsi = self.subs()
        if ident in ms2imsi:
            return ident
        return imsi2ms.get(ident, "")

    def load_sites(self):
        if time.time() - self.sites_at > 60:
            try:
                if REGISTRY.startswith("k8s:"):        # k8s:<namespace>/<configmap>/<key> (the registry lives in namespace monitoring)
                    ns, cm, key = REGISTRY[4:].split("/", 2)
                    reg = json.loads(json.load(k8s_get(f"/api/v1/namespaces/{ns}/configmaps/{cm}"))["data"][key])
                else:
                    with open(REGISTRY) as registry_file:
                        reg = json.load(registry_file)
                self.sites = [(int(s["gnb_id"], 16), s["name"]) for s in reg.get("sites", [])]
                self.mobile_sites = {s["name"] for s in reg.get("sites", []) if s.get("mobile")}
                self.sites_at = time.time()
            except Exception as e:
                log("site registry unreadable:", e)
        return self.sites

    def site_of(self, cell_id):
        self.load_sites()
        gnb = cell_id >> 8                                  # 28-bit gNB ID + 8-bit cell (site-admin.py layout)
        return next((n for g, n in self.sites if g == gnb), None)

    def broadcast_cells(self):
        sites = self.load_sites()
        if not sites:
            raise ValueError("no cell registry")
        return [(site, self.store.settings(f"site:{site}").get("display_name") or site,
                 ("mobile",) if site in self.mobile_sites or site == "site-a" else ()) for _, site in sites]

    def g(self, key):
        return {**DEFAULTS, **{k: v for k, v in self.store.settings("global").items() if v not in (None, "")}}.get(key)

    # ---------------------------------------------------------------- SIP transport
    def uac_message(self, ruri_user, body, in_reply_to=None, cb=None):
        branch = "z9hG4bK" + tag() + tag()
        callid = f"{tag()}{tag()}@{POD_IP}"
        hdrs = [f"MESSAGE sip:{ruri_user}@{IMS_DOMAIN} SIP/2.0",
                f"Via: SIP/2.0/UDP {POD_IP}:{SIP_PORTS[0]};branch={branch};rport",
                "Max-Forwards: 70",
                f"Route: <sip:scscf.{IMS_DOMAIN}:{SCSCF_PORT};lr>",
                f"From: <sip:smsc@{IMS_DOMAIN}>;tag={tag()}",
                f"To: <sip:{ruri_user}@{IMS_DOMAIN}>",
                f"Call-ID: {callid}",
                "CSeq: 1 MESSAGE",
                f"P-Asserted-Identity: <sip:smsc@{IMS_DOMAIN}>",
                "Content-Type: application/vnd.3gpp.sms",
                "Request-Disposition: no-fork",
                "Accept-Contact: *;+g.3gpp.smsip",
                "Allow: MESSAGE, OPTIONS, REGISTER",
                "Server: netlabs-smsc"]
        if in_reply_to:
            hdrs.append(f"In-Reply-To: {in_reply_to}")
        hdrs += [f"Content-Length: {len(body)}", "", ""]
        data = "\r\n".join(hdrs).encode() + body
        dest = (resolve(SCSCF_HOST), SCSCF_PORT)
        with self.lock:
            self.trans[branch] = {"data": data, "dest": dest, "next": time.time() + 0.5, "interval": 0.5,
                                  "deadline": time.time() + 32, "cb": cb, "callid": callid}
        self.send_udp(data, dest)
        self.metrics["sip_out_message"] += 1
        return callid

    def uac_options(self, name, host, port, cb):
        """SIP OPTIONS to a CSCF (no retransmission, 2 s): cb(status, rtt_ms) on the final answer, (408, None) on timeout."""
        branch = "z9hG4bK" + tag() + tag()
        callid = f"{tag()}{tag()}@{POD_IP}"
        uri = f"sip:{name}.{IMS_DOMAIN}:{port}"
        data = "\r\n".join([f"OPTIONS {uri} SIP/2.0",
                             f"Via: SIP/2.0/UDP {POD_IP}:{SIP_PORTS[0]};branch={branch};rport",
                             "Max-Forwards: 70", f"From: <sip:smsc@{IMS_DOMAIN}>;tag={tag()}", f"To: <{uri}>",
                             f"Call-ID: {callid}", "CSeq: 1 OPTIONS", "Accept: application/sdp", "Server: netlabs-smsc",
                             "Content-Length: 0", "", ""]).encode()
        t0 = time.perf_counter()
        done = lambda status, _cid: cb(status, (time.perf_counter() - t0) * 1000 if status != 408 else None)
        with self.lock:
            self.trans[branch] = {"data": data, "dest": (resolve(host), port), "next": 0, "interval": 0,
                                  "deadline": time.time() + 2, "cb": done, "callid": callid}
        self.send_udp(data, (resolve(host), port))

    def tick_transactions(self):
        now = time.time()
        with self.lock:
            for b, t in list(self.trans.items()):
                if now > t["deadline"]:
                    del self.trans[b]
                    if t["cb"]:
                        threading.Thread(target=t["cb"], args=(408, t["callid"]), daemon=True).start()
                elif t["interval"] and now >= t["next"]:
                    self.send_udp(t["data"], t["dest"])
                    t["interval"] = min(t["interval"] * 2, 4.0); t["next"] = now + t["interval"]

    # ---------------------------------------------------------------- inbound
    def on_sip(self, data, reply):
        msg, _ = parse_sip(data)
        if msg is None:
            return
        if not msg.is_request:
            with self.lock:
                t = self.trans.get(msg.branch)
                if not t:
                    return
                if msg.status < 200:
                    t["interval"] = 0          # provisional: stop retransmitting, keep waiting for the final answer
                    return
                del self.trans[msg.branch]
            if t["cb"]:
                t["cb"](msg.status, t["callid"])
            return
        m = msg.method
        self.metrics[f"sip_in_{m.lower()}"] += 1
        if m == "OPTIONS":
            reply(build_response(msg, 200, "OK", ["Allow: MESSAGE, OPTIONS, REGISTER", "Accept: application/vnd.3gpp.sms"]))
        elif m == "REGISTER":
            reply(build_response(msg, 200, "OK"))
            self.on_register(msg)
        elif m == "MESSAGE":
            ctype = (msg.get("content-type", "") or "").lower()
            if "application/vnd.3gpp.sms" not in ctype:
                reply(build_response(msg, 415, "Unsupported Media Type", ["Accept: application/vnd.3gpp.sms"]))
                return
            reply(build_response(msg, 202, "Accepted"))
            try:
                self.on_rp(msg)
            except Exception as e:
                log("MESSAGE handling failed:", repr(e), msg.body.hex())
        else:
            reply(build_response(msg, 405, "Method Not Allowed", ["Allow: MESSAGE, OPTIONS, REGISTER"]))

    def sender_of(self, msg):
        for h in msg.all("p-asserted-identity") + [msg.get("from", "")]:
            ms = self.msisdn_of(uri_user(h))
            if ms:
                return ms
        return ""

    def on_register(self, msg):
        ident = uri_user(msg.get("to", ""))
        ms = self.msisdn_of(ident)
        exp = msg.get("expires")
        if exp is None:
            m = re.search(r"expires=(\d+)", msg.get("contact", "") or "")
            exp = m.group(1) if m else "600000"
        exp = int(exp)
        if not ms:
            return
        self.store.set_registration(ms, {"registered": exp > 0, "expires_at": time.time() + exp, "at": time.time()})
        log(f"IMS {'registration' if exp > 0 else 'deregistration'} {ms} ({exp} s)")
        if exp > 0:
            for d in self.store.waiting_for(ms):
                self.store.update_message(d["_id"], {"status": "retry", "next_try": time.time()})

    def on_rp(self, msg):
        rp = parse_rp(msg.body)
        sender = self.sender_of(msg)
        if rp["mti"] == 0x00:                              # RP-DATA MS->N: a new SMS from a phone
            self.metrics["sms_mo"] += 1
            sub = parse_sms_submit(rp["tpdu"])
            dest = sub["da"].lstrip("+")
            preview = '[private AI question]' if dest == netlabs_ai.NUMBER else repr(sub['text'][:60])
            log(f"MO {sender} -> {dest}: {preview}{' part ' + str(sub['concat'][2]) + '/' + str(sub['concat'][1]) if sub['concat'] else ''}")
            ok, cause = self.route_mo(sender, dest, sub, request_id=msg.call_id)
            body = rp_ack_n2ms(rp["mr"]) if ok else rp_error_n2ms(rp["mr"], cause)
            self.uac_message(sender or uri_user(msg.get("from", "")), body, in_reply_to=msg.call_id)
        elif rp["mti"] in (0x02, 0x04):                    # RP-ACK / RP-ERROR for one of our MT messages
            ref = msg.get("in-reply-to")
            d = self.store.message_by_callid(ref) if ref else None
            if d is None and sender:
                d = self.store.message_by_mr(sender, rp["mr"])      # phones that leave out In-Reply-To
            if d is None:
                return
            if rp["mti"] == 0x02:
                part = d.get("part", 0)
                if ref != d.get("part_callid") and rp["mr"] != d.get("part_mr"):
                    return                                 # a late or repeated RP-ACK for an earlier part
                nxt = part + 1
                if nxt >= len(d["parts"]):
                    if self.store.update_part(d["_id"], part, {"status": "delivered", "delivered_at": time.time(), "acked": nxt}):
                        self.metrics["sms_delivered"] += 1
                        log(f"delivered {d['_id']} to {d['to']}")
                elif self.store.update_part(d["_id"], part, {"part": nxt, "acked": nxt}):
                    self.deliver({**d, "part": nxt, "acked": nxt, "status": "sending"})
            else:
                self.store.update_message(d["_id"], {"status": "failed", "error": f"RP-ERROR cause {rp.get('cause')}"})
                self.metrics["sms_failed"] += 1
        elif rp["mti"] == 0x06:                            # RP-SMMA: memory available again
            self.uac_message(sender, bytes([0x03, rp["mr"]]), in_reply_to=msg.call_id)
            for d in self.store.waiting_for(sender):
                self.store.update_message(d["_id"], {"status": "retry", "next_try": time.time()})

    # ---------------------------------------------------------------- routing
    def route_mo(self, sender, dest, sub, request_id=None):
        """-> (accepted, RP cause if not). Person-to-person keeps the original TP-UD; groups re-encode the text."""
        if not sender:
            return False, 41                               # temporary failure: unknown originator
        if self.ai and dest == netlabs_ai.NUMBER:
            text = self.reassemble(sender, sub, dest)
            if text is not None:
                self.ai.accept(sender, text, request_id or tag())
            return True, 0
        grp = self.store.group(dest)
        if grp:
            text = self.reassemble(sender, sub, dest)
            if text is not None:
                self.group_message(grp, sender, text)
            return True, 0
        if not self.msisdn_of(dest):
            return False, 1                                # unassigned (unallocated) number
        self.queue(dest, sender, parts=[(sub["dcs"], sub["udhi"], sub["udl"], sub["ud"])], text=sub["text"], kind="p2p")
        return True, 0

    def reassemble(self, sender, sub, dest=""):
        if not sub["concat"]:
            return sub["text"]
        ref, total, seq = sub["concat"]
        k = (sender, dest, ref)
        with self.lock:
            e = self.concat.setdefault(k, {"parts": {}, "total": total, "t": time.time()})
            e["parts"][seq] = sub["text"]
            for kk in [kk for kk, v in self.concat.items() if time.time() - v["t"] > 600]:
                del self.concat[kk]
            if len(e["parts"]) < total:
                return None
            self.concat.pop(k, None)
        return "".join(e["parts"][i] for i in sorted(e["parts"]))

    def group_message(self, grp, sender, text):
        number, name, members = grp["_id"], grp.get("name", grp["_id"]), list(grp.get("members", []))
        word = text.strip().upper()
        if word in ("JOIN", "#JOIN"):
            if sender in members:
                self.queue(sender, number, text=f"You are already in {name}.", kind="group")
            elif grp.get("open", True):
                members.append(sender); self.store.group_update(number, members)
                self.queue(sender, number, text=f"You joined {name}. Text this number to reach the group, LEAVE to leave, WHO for members.", kind="group")
                for m in members:
                    if m != sender:
                        self.queue(m, number, text=f"{self.display(sender)} joined {name}.", kind="group")
            else:
                self.queue(sender, number, text=f"{name} is a closed group; ask the lab team to add you.", kind="group")
            return
        if word in ("LEAVE", "#LEAVE"):
            if sender in members:
                members.remove(sender); self.store.group_update(number, members)
            self.queue(sender, number, text=f"You left {name}.", kind="group")
            return
        if word in ("WHO", "#WHO"):
            self.queue(sender, number, text=f"{name}: " + ", ".join(self.display(m) for m in members), kind="group")
            return
        if sender not in members:
            self.queue(sender, number, text=f"You are not in {name}. Text JOIN to {number} to join.", kind="group")
            return
        for m in members:
            if m != sender:
                self.queue(m, number, text=f"{self.display(sender)}: {text}", kind="group", group=number)

    def display(self, msisdn):
        try:
            return self.store.contact_name(msisdn) or msisdn
        except Exception:
            return msisdn

    def queue(self, to, frm, parts=None, text="", kind="p2p", **extra):
        parts = parts or split_text(text)
        doc = {"_id": f"{int(time.time() * 1000)}-{tag()}", "created": time.time(), "kind": kind, "to": to, "from": frm,
               "text": text, "parts": [{"dcs": p[0], "udhi": p[1], "udl": p[2], "ud": p[3].hex()} for p in parts],
               "nparts": len(parts), "status": "queued", "next_try": 0, "attempts": 0, "mt_callids": [], "acked": 0, **extra}
        self.store.insert_message(doc)
        self.metrics[f"sms_queued_{kind}"] += 1
        return doc["_id"]

    # ---------------------------------------------------------------- delivery
    def dispatch(self):
        for d in self.store.due_messages(time.time()):
            self.deliver(d)

    def deliver(self, d):
        """Send the message's next part; on_rp sends the following part when the phone RP-ACKs this one.

        Parts go one at a time, as TS 24.011 expects: some phones (the Pixel on 100101) silently drop an MT SMS that
        arrives while they are still handling the previous one, and a concatenated SMS missing a part is never shown.
        A part that is accepted (SIP 2xx) but not RP-ACKed within ACK_TIMEOUT is sent again.
        """
        part = d.get("part", 0)
        attempts = d.get("attempts", 0) + 1
        if d.get("status") == "sent" and attempts > 30:
            self.store.update_message(d["_id"], {"status": "failed", "error": f"no RP-ACK for part {part + 1}"})
            self.metrics["sms_failed"] += 1
            return
        with self.lock:
            self.mr[d["to"]] = (self.mr[d["to"]] + 1) % 256
            mr = self.mr[d["to"]]
        self.store.update_message(d["_id"], {"status": "sending", "attempts": attempts, "last_try": time.time(),
                                             "part": part, "part_mr": mr, "acked": part}, push={"mt_mrs": mr})

        def cb(code, callid):
            if 200 <= code < 300:
                if self.store.update_part(d["_id"], part, {"status": "sent", "ack_deadline": time.time() + ACK_TIMEOUT},
                                          status="sending") and part == 0:
                    self.metrics["sms_mt_sent"] += 1
            elif code in (404, 480, 408, 403) and attempts < 30:
                # not registered (or no answer): wait for the next IMS registration, and retry every 10 minutes anyway
                self.store.update_part(d["_id"], part, {"status": "waiting", "next_try": time.time() + 600,
                                                        "error": f"SIP {code}"}, status="sending")
            elif self.store.update_part(d["_id"], part, {"status": "failed", "error": f"SIP {code}"}, status="sending"):
                self.metrics["sms_failed"] += 1

        p = d["parts"][part]
        tpdu = sms_deliver(d["from"], p["dcs"], p["udhi"], p["udl"], bytes.fromhex(p["ud"]))
        callid = self.uac_message(d["to"], rp_data_mt(mr, SMSC_NUMBER, tpdu), cb=cb)
        self.store.update_part(d["_id"], part, {"part_callid": callid}, push={"mt_callids": callid})

    # ---------------------------------------------------------------- welcome on attach
    def on_attach(self, imsi, cell_id, when=None):
        site = self.site_of(cell_id)
        now = when or datetime.datetime.now(TZ)
        ms = self.msisdn_of(imsi)
        if site:
            self.store.set_location(imsi, {"site": site, "cell_id": cell_id, "at": time.time(), "msisdn": ms})
        if not site or not ms:
            return False
        s = self.store.settings(f"site:{site}")
        if not s.get("welcome_enabled", True):
            return False
        date = now.astimezone(TZ).date().isoformat()
        key = f"{imsi}|{site}|{date}"
        if not self.store.welcome_once(key, {"imsi": imsi, "msisdn": ms, "site": site, "cell_id": cell_id, "date": date, "at": time.time()}):
            return False
        text = fill(s.get("welcome_text") or self.g("welcome_text"), {
            "cell": s.get("display_name") or site, "site": site, "msisdn": ms, "date": date,
            "time": now.astimezone(TZ).strftime("%H:%M"), "name": self.display(ms)})
        self.queue(ms, self.g("sender_name"), text=text, kind="welcome", site=site)
        self.metrics["welcome"] += 1
        log(f"welcome queued for {ms} on {site} ({date})")
        return True

    # ---------------------------------------------------------------- jobs from the dashboard
    def job_lines(self, target):
        if target == "all":
            lines = [m for _, m in self.store.subscribers()]
        elif target.startswith("site:"):
            lines = [self.msisdn_of(i) for i in self.store.lines_on_site(target[5:], time.time() - 6 * 3600)]
        elif target.startswith("group:"):
            lines = list((self.store.group(target[6:]) or {}).get("members", []))
        elif target.startswith("lines:"):
            lines = [x for x in re.split(r"[\s,;]+", target[6:]) if re.fullmatch(r"\d{3,15}", x)]
        else:
            lines = []
        return sorted({l for l in lines if l})

    def queue_once(self, to, sender, text, kind, key, **extra):
        try:
            self.queue(to, sender, text=text, kind=kind, _id=key, **extra)
        except Exception as e:
            if type(e).__name__ != "DuplicateKeyError":
                raise

    def run_jobs(self):
        if self.ai and self.ai.broadcast:
            try:
                self.ai.broadcast.tick()            # expires confirmations; recovers confirmed job insertion
            except Exception:
                log("emergency broadcast confirmation recovery unavailable")
        for j in self.store.pending_jobs():
            try:
                tgt, text = j.get("target", "all"), j.get("text", "")
                if "recipient_lines" in j:
                    lines = sorted({l for l in j["recipient_lines"] if l and l != j.get("requester")})
                else:
                    lines = self.job_lines(tgt)
                sender = j.get("sender") or self.g("sender_name")
                for l in lines:
                    self.queue_once(l, sender, text, "broadcast", "job-" + netlabs_ai.request_key(l, j["_id"]), job=j["_id"])
                if j.get("source") == "netlabsAI":
                    self.queue_once(j["requester"], netlabs_ai.SENDER, f"Sent to {len(lines)} phones on {j['cell']}.",
                                    "ai", "job-ack-" + j["_id"], job=j["_id"])
                self.store.finish_job(j["_id"], {"status": "done", "done_at": time.time(), "recipients": len(lines)})
                self.metrics["broadcast"] += 1
                log(f"broadcast {j['_id']} to {tgt}: {len(lines)} lines")
            except Exception as e:
                if j.get("source") == "netlabsAI":
                    log("emergency broadcast queue retry", j["_id"], type(e).__name__)
                else:
                    self.store.finish_job(j["_id"], {"status": "failed", "error": repr(e)})


# ============================================================================================ AMF attach follower
ATTACH_RE = re.compile(r"CellID\[0x([0-9a-fA-F]+)\]")
IDENT_RE = re.compile(r"\[(?:suci-0-(\d{3})-(\d{2,3})-[^-\]]+-0-[^-\]]+-(\d+)|imsi-(\d{14,15}))")


class AttachParser:
    """InitialUEMessage -> 'CellID[...]' -> the next line naming the UE (SUCI with the null scheme, or IMSI)."""

    def __init__(self, on_attach):
        self.on_attach, self.cell, self.left = on_attach, None, 0

    def feed(self, line):
        if "InitialUEMessage" in line:
            self.cell, self.left = None, 6
            return
        if self.left <= 0:
            return
        self.left -= 1
        m = ATTACH_RE.search(line)
        if m:
            self.cell = int(m.group(1), 16)
            return
        if self.cell is None:
            return
        m = IDENT_RE.search(line)
        if m:
            imsi = (m.group(1) + m.group(2) + m.group(3)) if m.group(3) else m.group(4)
            cell, self.cell, self.left = self.cell, None, 0
            try:
                self.on_attach(imsi, cell)
            except Exception as e:
                log("attach handling failed:", repr(e))


def k8s_get(path, stream=False, timeout=30):
    tok = open("/var/run/secrets/kubernetes.io/serviceaccount/token").read().strip()
    ctx = ssl.create_default_context(cafile="/var/run/secrets/kubernetes.io/serviceaccount/ca.crt")
    host = os.environ.get("KUBERNETES_SERVICE_HOST", "kubernetes.default.svc")
    req = urllib.request.Request(f"https://{host}{path}", headers={"Authorization": f"Bearer {tok}"})
    return urllib.request.urlopen(req, context=ctx, timeout=None if stream else timeout)


def follow_amf(smsc):
    parser = AttachParser(smsc.on_attach)
    since = 5
    while True:
        try:
            pods = json.load(k8s_get(f"/api/v1/namespaces/{AMF_NS}/pods?labelSelector={urllib.request.quote(AMF_SELECTOR)}"))
            pod = next(p["metadata"]["name"] for p in pods["items"] if p["status"].get("phase") == "Running")
            log(f"following AMF log of {pod}")
            r = k8s_get(f"/api/v1/namespaces/{AMF_NS}/pods/{pod}/log?follow=true&sinceSeconds={since}", stream=True)
            for raw in r:
                parser.feed(re.sub(r"\x1b\[[0-9;]*m", "", raw.decode("utf-8", errors="replace")))
        except Exception as e:
            log("AMF log follow interrupted:", repr(e))
        since = 60          # after a gap, look back a minute (the daily key makes repeats harmless)
        time.sleep(5)


# ============================================================================================ serving
_resolved = {}


def resolve(host):
    t = _resolved.get(host)
    if t and time.time() - t[1] < 30:
        return t[0]
    ip = socket.gethostbyname(host)
    _resolved[host] = (ip, time.time())
    return ip


def serve(smsc):
    if netlabs_ai.URL or netlabs_ai.AGENT_URL:
        broadcasts = netlabs_ai.emergency_broadcast.Broadcasts(
            netlabs_ai.emergency_broadcast.MongoBroadcastStore(smsc.store.db), smsc.broadcast_cells,
            smsc.job_lines, tz_hours=TZ.utcoffset(None).total_seconds() / 3600, log=log)
        smsc.ai = netlabs_ai.NetlabsAI(netlabs_ai.MongoAIStore(smsc.store.db), smsc.queue, split_text, broadcast=broadcasts)
        smsc.ai.start()
    socks = []
    for port in SIP_PORTS:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", port))
        socks.append(s)
    smsc.send_udp = lambda data, dest: socks[0].sendto(data, dest)

    def udp_loop(s):
        while True:
            data, addr = s.recvfrom(65535)
            via_reply = lambda resp, a=addr, so=s: so.sendto(resp, a)
            threading.Thread(target=smsc.on_sip, args=(data, via_reply), daemon=True).start()

    class TCPHandler(socketserver.BaseRequestHandler):
        def handle(self):
            buf = b""
            while True:
                chunk = self.request.recv(65535)
                if not chunk:
                    return
                buf += chunk
                while True:
                    msg, used = parse_sip(buf)
                    if not msg:
                        break
                    data, buf = buf[:used], buf[used:]
                    smsc.on_sip(data, lambda resp: self.request.sendall(resp))

    class TCPServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    for s in socks:
        threading.Thread(target=udp_loop, args=(s,), daemon=True).start()
    for port in SIP_PORTS:
        threading.Thread(target=TCPServer(("0.0.0.0", port), TCPHandler).serve_forever, daemon=True).start()

    def background():
        n = 0
        while True:
            try:
                smsc.tick_transactions()
                smsc.dispatch()
                if n % 2 == 0:
                    smsc.run_jobs()
            except Exception as e:
                log("background loop:", repr(e))
            n += 1
            time.sleep(0.5)

    threading.Thread(target=background, daemon=True).start()
    paths = netprobe.Registry({"vantage": "smsc"}) if netprobe else None

    def sip_prober():
        while True:
            t0 = time.time()
            for name, hp in SIP_PROBES:
                host, _, port = hp.rpartition(":")
                got, ev = [], threading.Event()
                def cb(status, rtt, got=got, ev=ev):
                    got.append(rtt)
                    if len(got) >= 3: ev.set()
                for _ in range(3):
                    try:
                        smsc.uac_options(name, host, int(port), cb)
                    except Exception:
                        got.append(None)
                    time.sleep(0.3)
                ev.wait(3)
                rtts = (got + [None] * 3)[:3]
                if paths:
                    paths.record({"segment": "ims-sip", "target": name, "addr": hp}, rtts)
            time.sleep(max(1.0, 30 - (time.time() - t0)))

    threading.Thread(target=sip_prober, daemon=True).start()
    if FOLLOW_AMF:
        threading.Thread(target=follow_amf, args=(smsc,), daemon=True).start()

    class Metrics(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path == "/healthz":
                body = b"ok\n"
            elif self.path == "/metrics":
                lines = ["# TYPE netlabs5g_sms_events_total counter"]
                for k, v in sorted(smsc.metrics.items()):
                    lines.append(f'netlabs5g_sms_events_total{{event="{k}"}} {v}')
                lines.append("# TYPE netlabs5g_sms_queue gauge")
                for st_ in ("queued", "retry", "waiting", "sending", "sent", "delivered", "failed"):
                    try:
                        lines.append(f'netlabs5g_sms_queue{{status="{st_}"}} {smsc.store.count(st_)}')
                    except Exception:
                        pass
                lines.append("# HELP netlabs5g_ue_location_info last cell each line attached to (24 h), from the AMF follower")
                lines.append("# TYPE netlabs5g_ue_location_info gauge")
                try:
                    for d in smsc.store.db.ue_location.find({"at": {"$gte": time.time() - 86400}}):
                        lines.append(f'netlabs5g_ue_location_info{{imsi="{d["_id"]}",msisdn="{d.get("msisdn", "")}",'
                                     f'site="{d.get("site", "")}",cell_id="{d.get("cell_id", "")}"}} 1')
                except Exception:
                    pass
                body = ("\n".join(lines) + "\n" + (paths.render() if paths else "") + (smsc.ai.metrics() if smsc.ai else "")).encode()
            else:
                self.send_response(404); self.end_headers(); return
            self.send_response(200); self.send_header("Content-Type", "text/plain"); self.end_headers(); self.wfile.write(body)

    log(f"netlabs-smsc on {POD_IP}: SIP {SIP_PORTS} (udp+tcp), S-CSCF {SCSCF_HOST}:{SCSCF_PORT}, metrics :{METRICS_PORT}")
    http.server.ThreadingHTTPServer(("0.0.0.0", METRICS_PORT), Metrics).serve_forever()


if __name__ == "__main__":
    serve(SMSC(MongoStore(MONGO_URI)))
