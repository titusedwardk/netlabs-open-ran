"""netlabsAI roles: who may ask what, and how often.

The policy lives in MongoDB (database netlabs_messaging, collection settings, _id "ai") and is edited on the Ops
Messages page. Permissions are enforced here, in code, before any data is fetched: the model never sees data the
asker may not have, so no prompt (or web page) can talk it into revealing more.

Permissions
  knowledge    O-RAN / 5G / general questions, answered from the model and the spec library
  web          internet search for current information
  network      network status: cells on air, last seen on air, alert count, core health, latency per site
  own_phone    the asker's own line: its cell, round trip, data sessions
  phones       other lines: where they are, who is attached
  subscribers  subscriber list, names, counts
  alerts       alert details
  diagnostics  latency budget, backhaul capacity, SMS and core counters
  broadcast    emergency SMS to a cell or all lines (confirmed in the SMSC)
"""
import datetime
import re

PERMISSIONS = ("knowledge", "web", "network", "own_phone", "phones", "subscribers", "alerts", "diagnostics", "broadcast")
PERMISSION_LABELS = {
    "knowledge": "O-RAN / 5G knowledge", "web": "internet search", "network": "network status",
    "own_phone": "own phone", "phones": "other phones", "subscribers": "subscribers",
    "alerts": "alert details", "diagnostics": "diagnostics (latency, capacity, counters)",
    "broadcast": "emergency SMS broadcast",
}
DEFAULT_POLICY = {
    "admins": ["100102", "100101"],
    "users": [],
    "unknown_role": "user",                     # a testbed line in neither list
    "broadcast_daily_limit": 10,                # separate from questions; per permitted line, EAT day
    "roles": {
        "admin": {"perms": list(PERMISSIONS), "daily_limit": 300},
        "user": {"perms": ["knowledge", "web", "network", "own_phone"], "daily_limit": 40},
        "blocked": {"perms": [], "daily_limit": 0},
    },
}


def normalise_numbers(value):
    items = value if isinstance(value, list) else re.split(r"[\s,;]+", str(value or ""))
    return [x for x in (str(i).strip().lstrip("+") for i in items) if re.fullmatch(r"\d{3,15}", x)]


def merged(stored):
    """Stored policy over the defaults (missing keys keep their default; unknown permissions are dropped)."""
    p = {**DEFAULT_POLICY, **{k: v for k, v in (stored or {}).items() if k in DEFAULT_POLICY}}
    p["admins"], p["users"] = normalise_numbers(p["admins"]), normalise_numbers(p["users"])
    try:
        p["broadcast_daily_limit"] = max(0, int(p["broadcast_daily_limit"]))
    except (TypeError, ValueError):
        p["broadcast_daily_limit"] = DEFAULT_POLICY["broadcast_daily_limit"]
    roles = {}
    for name, default in DEFAULT_POLICY["roles"].items():
        r = {**default, **((stored or {}).get("roles", {}).get(name) or {})}
        r["perms"] = [x for x in r.get("perms", []) if x in PERMISSIONS]
        try:
            r["daily_limit"] = max(0, int(r.get("daily_limit", 0)))
        except (TypeError, ValueError):
            r["daily_limit"] = default["daily_limit"]
        roles[name] = r
    p["roles"] = roles
    if p.get("unknown_role") not in roles:
        p["unknown_role"] = DEFAULT_POLICY["unknown_role"]
    return p


def role_of(policy, msisdn):
    msisdn = str(msisdn).lstrip("+")
    if msisdn in policy["admins"]:
        return "admin"
    if msisdn in policy["users"]:
        return "user"
    return policy["unknown_role"]


class Policy:
    """Reads the policy (cached 30 s) and counts questions per line per day (UTC)."""

    def __init__(self, db=None, tz_hours=3):
        self.db, self.tz = db, datetime.timezone(datetime.timedelta(hours=tz_hours))
        self._cache, self._at = merged(None), 0.0
        self._mem_usage = {}

    def load(self, now):
        if self.db is not None and now - self._at > 30:
            try:
                self._cache = merged((self.db.settings.find_one({"_id": "ai"}) or {}).get("policy"))
                self._at = now
            except Exception:
                pass                              # keep the last good policy
        return self._cache

    def day(self, now):
        return datetime.datetime.fromtimestamp(now, self.tz).date().isoformat()

    def used(self, msisdn, now):
        key = f"{msisdn}|{self.day(now)}"
        if self.db is None:
            return self._mem_usage.get(key, 0)
        d = self.db.ai_usage.find_one({"_id": key})
        return int((d or {}).get("n", 0))

    def count(self, msisdn, now):
        key = f"{msisdn}|{self.day(now)}"
        if self.db is None:
            self._mem_usage[key] = self._mem_usage.get(key, 0) + 1
            return
        self.db.ai_usage.update_one({"_id": key}, {"$inc": {"n": 1},
                                    "$setOnInsert": {"expires": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=8)}},
                                    upsert=True)

    def check(self, msisdn, now):
        """-> (role, perms, refusal text or None)."""
        p = self.load(now)
        role = role_of(p, msisdn)
        r = p["roles"][role]
        if not r["perms"] or r["daily_limit"] == 0:
            return role, [], "Sorry, this number is not enabled for netlabsAI. Ask a network admin."
        if self.used(msisdn, now) >= r["daily_limit"]:
            return role, r["perms"], f"You have reached today's limit of {r['daily_limit']} questions. It resets at midnight (UTC)."
        return role, list(r["perms"]), None
