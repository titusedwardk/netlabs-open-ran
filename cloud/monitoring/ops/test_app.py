"""Offline Ops broadcast regressions; Mongo imports are faked before loading the app."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


class Cursor(list):
    def sort(self, key, direction):
        return Cursor(sorted(self, key=lambda d: d.get(key, 0), reverse=direction < 0))

    def limit(self, count):
        return Cursor(self[:count])


def load_app():
    pymongo = types.ModuleType("pymongo")
    pymongo.MongoClient = MagicMock()
    bson = types.ModuleType("bson")
    int64 = types.ModuleType("bson.int64")
    int64.Int64 = int
    spec = importlib.util.spec_from_file_location("netlabs_ops_test_app", Path(__file__).with_name("app.py"))
    app = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"pymongo": pymongo, "bson": bson, "bson.int64": int64}):
        spec.loader.exec_module(app)
    return app


class BroadcastOpsTests(unittest.TestCase):
    def setUp(self):
        self.app = load_app()
        self.settings = {}
        self.app.mdb = MagicMock()
        self.app.mdb.settings.find_one.side_effect = lambda query: self.settings.get(query["_id"])
        for name in ("ai_usage", "groups", "contacts", "messages", "welcome_log", "jobs", "alerts"):
            getattr(self.app.mdb, name).find.return_value = Cursor()
        self.app.db = MagicMock()
        self.app.db.subscribers.find.return_value = []
        self.app.registry = lambda: {"sites": []}

    def test_broadcast_default_permission_and_limit_render_on_ai_card(self):
        card = self.app.ai_card()
        self.assertIn("name='admin_perm' value='broadcast' checked", card)
        self.assertIn("name='user_perm' value='broadcast' >", card)
        self.assertIn('name="broadcast_daily_limit" value="10"', card)

    def test_custom_policy_renders_permission_and_limit(self):
        self.settings["ai"] = {"policy": {"broadcast_daily_limit": 4, "roles": {"admin": {"perms": ["knowledge"]}}}}
        card = self.app.ai_card()
        self.assertIn("name='admin_perm' value='broadcast' >", card)
        self.assertIn('name="broadcast_daily_limit" value="4"', card)

    def test_save_preserves_permission_and_configures_limit(self):
        self.app.messages_page = lambda message: message
        self.app.messages_post("/messages/ai", {"admins": ["100101"], "users": ["100103"],
            "admin_perm": ["knowledge", "broadcast"], "user_perm": ["knowledge"],
            "admin_limit": ["300"], "user_limit": ["40"], "broadcast_daily_limit": ["3"]})
        query, update = self.app.mdb.settings.update_one.call_args.args
        self.assertEqual(query, {"_id": "ai"})
        policy = update["$set"]["policy"]
        self.assertEqual(policy["broadcast_daily_limit"], 3)
        self.assertEqual(policy["roles"]["admin"]["perms"], ["knowledge", "broadcast"])
        self.assertNotIn("broadcast", policy["roles"]["user"]["perms"])

    def test_saving_without_new_field_preserves_existing_limit(self):
        self.settings["ai"] = {"policy": {"broadcast_daily_limit": 4}}
        self.app.messages_page = lambda message: message
        self.app.messages_post("/messages/ai", {"admins": ["100101"], "admin_perm": ["broadcast"]})
        policy = self.app.mdb.settings.update_one.call_args.args[1]["$set"]["policy"]
        self.assertEqual(policy["broadcast_daily_limit"], 4)

    def test_sms_broadcast_job_renders_cell_requester_text_and_count_safely(self):
        self.app.mdb.jobs.find.return_value = Cursor([{"created": 1791206400, "kind": "broadcast",
            "source": "netlabsAI", "target": "site:site-b", "cell": "SITE-B", "requester": "100101",
            "message": "Leave <now>", "text": "BROADCAST (SITE-B) from 100101: Leave <now>",
            "status": "pending", "recipients": 2}])
        page = self.app.messages_page()
        self.assertIn("<th>From</th>", page)
        self.assertIn("<td>SITE-B</td><td>100101</td><td>Leave &lt;now&gt;</td><td>pending 2</td>", page)
        self.assertNotIn("Leave <now>", page)

    def test_dashboard_job_still_renders_without_new_fields(self):
        self.app.mdb.jobs.find.return_value = Cursor([{"created": 1791206400, "target": "all",
                                                     "text": "Meeting", "status": "done", "recipients": 3}])
        page = self.app.messages_page()
        self.assertIn("<td>all</td><td>netLabsUG</td><td>Meeting</td><td>done 3</td>", page)


if __name__ == "__main__":
    unittest.main()
