#!/usr/bin/env python3
"""Cloud RIC build: the Job manifest, the build id, the patch set and the container script's contract."""
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]          # ran/ric/cluster
REPO = HERE.parents[2]
spec = importlib.util.spec_from_file_location("cluster", HERE / "cluster-job.py")
cluster = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cluster)
COMMIT = "6a595d8b243601b7148f60b5cb2cec47658e58c5"


def ric_id(repo):
    r = subprocess.run(["bash", "-c", f'. "{repo}/ran/ric/cluster/ric-id.sh"; ric_id "{repo}"'], capture_output=True, text=True, check=True)
    return r.stdout.strip()


class JobTests(unittest.TestCase):
    def setUp(self):
        self.job = cluster.job("ric-build-1", "ubuntu:22.04", f"{COMMIT}-abcdef012345")
        self.spec = self.job["spec"]["template"]["spec"]
        self.c, = self.spec["containers"]

    def test_runs_on_the_control_plane_with_modest_resources(self):
        self.assertEqual(self.spec["nodeSelector"], {"kubernetes.io/hostname": "control-plane"})
        self.assertEqual(self.spec["tolerations"], [{"key": "node-role.kubernetes.io/control-plane", "operator": "Exists", "effect": "NoSchedule"}])
        self.assertEqual(self.c["resources"], {"requests": {"cpu": "4", "memory": "6Gi"}, "limits": {"cpu": "8", "memory": "10Gi"}})
        self.assertFalse(self.spec["automountServiceAccountToken"])
        self.assertEqual(self.job["spec"]["backoffLimit"], 0)
        self.assertEqual(self.job["metadata"]["namespace"], "default")        # cluster-common.sh looks in -n default

    def test_install_target_is_the_hostpath_the_deployment_mounts(self):
        store, = [v for v in self.spec["volumes"] if v["name"] == "store"]
        self.assertEqual(store["hostPath"], {"path": "/var/lib/netlabs5g-ric", "type": "DirectoryOrCreate"})
        self.assertIn({"name": "store", "mountPath": "/store"}, self.c["volumeMounts"])
        self.assertIn({"name": "RIC_ID", "value": f"{COMMIT}-abcdef012345"}, self.c["env"])
        self.assertNotIn("privileged", self.c.get("securityContext", {}))

    def test_follows_the_cluster_common_protocol(self):
        cmd = self.c["command"][-1]
        for needle in ("/work/ready", "/work/result", "/work/collected", "flock -n /store/.build.lock",
                       "bash /repo/ran/ric/cluster/build-in-container.sh"):
            self.assertIn(needle, cmd)
        common = (REPO / "ran/oai/portable/cluster-common.sh").read_text()
        for needle in ("/work/result", "/work/run.log", "job-name=$JOB"):
            self.assertIn(needle, common)


class IdTests(unittest.TestCase):
    def test_id_format_and_pin(self):
        self.assertRegex(ric_id(REPO), r"^6a595d8b243601b7148f60b5cb2cec47658e58c5-[0-9a-f]{12}$")
        # the pin is the same one the gNB bundle builds its E2 agent from
        self.assertIn(f"FLEXRIC_COMMIT={COMMIT}", (REPO / "ran/oai/portable/build-in-container.sh").read_text())

    def test_id_changes_with_any_patch_or_the_build_script(self):
        with tempfile.TemporaryDirectory() as d:
            for rel in ("ran/oai/patches/xapp_kpm_moni-snssai-filter.patch", "ran/ric/patches/flexric-netlabs-ric.patch",
                        "ran/ric/patches/flexric-ric-e2-node-replace.patch",
                        "ran/ric/cluster/build-in-container.sh", "ran/ric/cluster/ric-id.sh"):
                (Path(d) / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / rel, Path(d) / rel)
            base = ric_id(d)
            self.assertEqual(base, ric_id(REPO))
            for rel in ("ran/oai/patches/xapp_kpm_moni-snssai-filter.patch", "ran/ric/patches/flexric-netlabs-ric.patch",
                        "ran/ric/patches/flexric-ric-e2-node-replace.patch", "ran/ric/cluster/build-in-container.sh"):
                p = Path(d) / rel
                original = p.read_text()
                p.write_text(original + "\n# changed\n")
                self.assertNotEqual(ric_id(d), base, rel)
                p.write_text(original)
            self.assertEqual(ric_id(d), base)


def check_hunk_headers(test, patch, min_hunks):
    lines = patch.splitlines()
    i, hunks = 0, 0
    while i < len(lines):
        m = re.match(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@", lines[i])
        if not m:
            i += 1
            continue
        old, new = int(m.group(1) or 1), int(m.group(2) or 1)
        i += 1
        while old > 0 or new > 0:
            tag = lines[i][:1]
            if tag == " ":
                old, new = old - 1, new - 1
            elif tag == "-":
                old -= 1
            elif tag == "+":
                new -= 1
            elif tag != "\\":
                test.fail(f"hunk body ended early at line {i}")
            i += 1
        test.assertGreaterEqual((old, new), (0, 0))
        hunks += 1
    test.assertGreaterEqual(hunks, min_hunks)


class PatchTests(unittest.TestCase):
    patch = (REPO / "ran/ric/patches/flexric-netlabs-ric.patch").read_text()

    def test_touches_only_the_expected_flexric_files(self):
        files = re.findall(r"^\+\+\+ b/(\S+)$", self.patch, re.M)
        self.assertEqual(sorted(files), ["examples/xApp/c/monitor/xapp_gtp_mac_rlc_pdcp_moni.c", "examples/xApp/c/monitor/xapp_kpm_moni.c",
                                         "src/ric/not_handler_ric.c", "src/xApp/db/db.c"])

    def test_hunk_headers_match_their_bodies(self):
        check_hunk_headers(self, self.patch, 6)

    def test_the_behaviour_the_exporter_depends_on(self):
        for needle in ("XAPP_DB_PERIOD_MS", "XAPP_SM_INTERVAL", 'getenv("KPM_MEAS_LIST")', "E2 node disconnected Node ID",
                       'sm_enabled("mac")', '"10_ms"'):
            self.assertIn(needle, self.patch)

    def test_no_control_path_is_added(self):
        added = "\n".join(l for l in self.patch.splitlines() if l.startswith("+"))
        for word in ("control_sm_xapp_api", "ctrl_req", "RIC_CONTROL", "slice_ctrl"):
            self.assertNotIn(word, added)

    def test_ric_log_line_matches_the_exporter_regex(self):
        spec = importlib.util.spec_from_file_location("x", REPO / "cloud/ric/ric_exporter.py")
        x = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(x)
        line = re.search(r'printf\("(\[E2AP\]: E2 node disconnected Node ID %d)\\n"', self.patch).group(1) % 3585
        self.assertTrue(x.GONE_RE.match(line))


class NodeReplacePatchTests(unittest.TestCase):
    """ran/ric/patches/flexric-ric-e2-node-replace.patch: one registration per E2 node (ran/ric/robustness, case D)."""
    patch = (REPO / "ran/ric/patches/flexric-ric-e2-node-replace.patch").read_text()

    def test_touches_only_the_ric_side(self):
        files = re.findall(r"^\+\+\+ b/(\S+)$", self.patch, re.M)
        self.assertTrue(files)
        for f in files:
            self.assertTrue(f.startswith(("src/ric/", "src/lib/msg_hand/")), f)
        self.assertFalse([f for f in files if f.startswith("src/agent/")])

    def test_hunk_headers_match_their_bodies(self):
        check_hunk_headers(self, self.patch, 10)

    def test_replaces_instead_of_asserting_or_duplicating(self):
        added = "\n".join(l for l in self.patch.splitlines() if l.startswith("+"))
        removed = "\n".join(l for l in self.patch.splitlines() if l.startswith("-"))
        self.assertIn("Trying to add an already existing E2 Node", removed)
        self.assertIn("assoc_rb_tree_free_it(&i->node_to_rf, it_node)", added)
        self.assertIn("set up again: old registration replaced", added)
        self.assertIn("rm_e2_node_subs_iapp_api", added)
        self.assertIn("subscription already dropped", added)
        for word in ("control_sm_xapp_api", "slice_ctrl"):
            self.assertNotIn(word, added)

    def test_the_disconnect_line_the_exporter_follows_is_kept(self):
        spec = importlib.util.spec_from_file_location("x", REPO / "cloud/ric/ric_exporter.py")
        x = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(x)
        self.assertTrue(x.GONE_RE.match("[E2AP]: E2 node disconnected Node ID 3585"))
        self.assertNotIn("E2 SETUP-REQUEST rx from", "\n".join(l for l in self.patch.splitlines() if l.startswith(("+", "-"))))


class GnbAgentPatchTests(unittest.TestCase):
    """ran/oai/patches/gnb-e2-agent-robust.patch, applied by the gNB bundle build right after gnb-e2-no-ric.patch."""
    patch = (REPO / "ran/oai/patches/gnb-e2-agent-robust.patch").read_text()
    build = (REPO / "ran/oai/portable/build-in-container.sh").read_text()

    def test_applied_right_after_the_no_ric_patch_and_recorded_in_build_info(self):
        lines = [l.strip() for l in self.build.splitlines()]
        i = lines.index('git -C "$FR" apply "$REPO/ran/oai/patches/gnb-e2-no-ric.patch"')
        self.assertEqual(lines[i + 1], "echo gnb-e2-no-ric >> /build/oai/.netlabs-patches")
        rest = [l for l in lines[i + 2:] if l and not l.startswith("#")]
        self.assertEqual(rest[0], 'git -C "$FR" apply "$REPO/ran/oai/patches/gnb-e2-agent-robust.patch"')
        self.assertEqual(rest[1], "echo gnb-e2-agent-robust >> /build/oai/.netlabs-patches")
        # BUILD_INFO lists .netlabs-patches, so the bundle says it carries the fix
        self.assertIn("+ patches: $(tr '\\n' ' ' < /build/oai/.netlabs-patches", self.build)

    def test_touches_only_the_agent(self):
        files = re.findall(r"^\+\+\+ b/(\S+)$", self.patch, re.M)
        self.assertTrue(files)
        for f in files:
            self.assertTrue(f.startswith("src/agent/"), f)

    def test_hunk_headers_match_their_bodies(self):
        check_hunk_headers(self, self.patch, 10)

    def test_the_incident_path_no_longer_asserts(self):
        added = "\n".join(l for l in self.patch.splitlines() if l.startswith("+"))
        removed = "\n".join(l for l in self.patch.splitlines() if l.startswith("-"))
        # the second E2 SETUP RESPONSE used to reach assoc_rb_tree_extract() with a key that was already gone
        self.assertIn("without a pending E2 SETUP-REQUEST: duplicate or late answer, ignored", added)
        self.assertIn('assert(0!=0 && "Not implemented");', removed)
        self.assertNotIn('assert(0!=0 && "Not implemented");', added)
        self.assertIn('assert(it != l && "Not found RIC Request ID");', removed)
        self.assertIn("stop_all_ind_event_agent", added)
        self.assertIn("setup_queued", added)


class ContainerScriptTests(unittest.TestCase):
    text = (HERE / "build-in-container.sh").read_text()

    def test_recipe(self):
        for needle in ("ppa:ubuntu-toolchain-r/test", "gcc-13", "-DE2AP_VERSION=E2AP_V2", "-DKPM_VERSION=KPM_V2_03", "-DXAPP_DB=SQLITE3_XAPP",
                       "-DXAPP_MULTILANGUAGE=OFF", "xapp_kpm_moni-snssai-filter.patch", "flexric-netlabs-ric.patch",
                       "flexric-ric-e2-node-replace.patch", "patchelf --set-rpath", "$ORIGIN/../lib", "BUILD_INFO", "= 8 ]"):
            self.assertIn(needle, self.text)
        for target in ("nearRT-RIC", "xapp_kpm_moni", "xapp_gtp_mac_rlc_pdcp_moni", "mac_sm", "rlc_sm", "pdcp_sm", "slice_sm",
                       "tc_sm", "gtp_sm", "kpm_sm", "rc_sm"):
            self.assertIn(target, self.text)

    def test_gnb_agent_patch_is_not_applied_to_the_ric(self):
        self.assertNotIn("git apply", self.text.replace("patch -p1", ""))
        self.assertNotRegex(self.text, r"(?m)^\s*(git apply|patch .*)gnb-e2-")

    def test_patches_applied_in_order_and_listed_in_build_info(self):
        order = [self.text.index(f"< \"$REPO/{p}\"") for p in ("ran/oai/patches/xapp_kpm_moni-snssai-filter.patch",
                 "ran/ric/patches/flexric-netlabs-ric.patch", "ran/ric/patches/flexric-ric-e2-node-replace.patch")]
        self.assertEqual(order, sorted(order))
        info = [l for l in self.text.splitlines() if 'echo "patches=' in l][0]
        for p in ("xapp_kpm_moni-snssai-filter.patch", "flexric-netlabs-ric.patch", "flexric-ric-e2-node-replace.patch"):
            self.assertIn(p, info)

    def test_idempotent_and_written_last(self):
        self.assertLess(self.text.index("if valid; then"), self.text.index("apt-get update"))
        self.assertLess(self.text.index("mv \"$STORE/.tmp-$RIC_ID\" \"$OUT\""), self.text.index('mv "$OUT/BUILD_INFO.tmp"'))

    def test_no_secrets(self):
        for word in ("password", "token", "BEGIN PRIVATE"):
            self.assertNotIn(word, self.text.lower() if word != "BEGIN PRIVATE" else self.text)

    def test_the_laptop_driver_builds_nothing_locally(self):
        text = (HERE / "build-in-cluster.sh").read_text()
        for word in ("cmake", "make ", "gcc", "docker", "podman"):
            self.assertNotIn(word, text)
        self.assertIn("cluster-common.sh", text)
        self.assertIn("grep -qx \"ric_id=$RIC_ID\"", text)


if __name__ == "__main__":
    unittest.main()
