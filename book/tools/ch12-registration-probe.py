#!/usr/bin/env python3
"""Render the reserved core-only probe, or serve its latest result inside the pod."""
import argparse
from copy import deepcopy
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

TOOLS = Path(__file__).resolve().parent
KIT = TOOLS.parents[1]
NAME = "netlabs5g-registration-probe"
NS = "monitoring"
STATE = Path("/run/probe")
STAGES = ("ng_setup", "registration", "pdu_session", "traffic")
PUBLIC_KEY_FINGERPRINT = "b7eb9bc95e6159466084c3a41bc99dc5c3f025bff8921b1e38b9ce9af1921481"


def sample(path):
    try:
        return path.read_text().strip()
    except FileNotFoundError:
        return None


def metrics(state):
    fields = sample(state / "result")
    success, stage, duration, last_success = fields.split() if fields else ("0", "waiting", "0", "0")
    expected = {"ok"} if success == "1" else {*STAGES, "waiting"}
    if success not in ("0", "1") or stage not in expected or not duration.isdecimal() or not last_success.isdecimal():
        raise ValueError("invalid probe result")
    return (
        "# HELP netlabs5g_probe_registration_success Result of the last completed probe.\n"
        "# TYPE netlabs5g_probe_registration_success gauge\n"
        f'netlabs5g_probe_registration_success{{stage="{stage}"}} {success}\n'
        "# HELP netlabs5g_probe_last_success_timestamp_seconds Unix time of last passing run.\n"
        "# TYPE netlabs5g_probe_last_success_timestamp_seconds gauge\n"
        f"netlabs5g_probe_last_success_timestamp_seconds {last_success}\n"
        "# HELP netlabs5g_probe_duration_seconds Duration of the last completed run and cleanup.\n"
        "# TYPE netlabs5g_probe_duration_seconds gauge\n"
        f"netlabs5g_probe_duration_seconds {duration}\n"
    )


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404)
            return
        try:
            body = metrics(STATE).encode()
        except (OSError, ValueError):
            self.send_error(503, "probe state unreadable")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        pass


def probe_environment():
    env = os.environ.copy()
    accepts_id = int(env["RFSIM_GNB_ID"], 0)
    probe_id = int(env.get("CH12_PROBE_GNB_ID") or str(accepts_id + 0x100), 0)
    if not 0 <= probe_id < 2**28 or probe_id in (accepts_id, int(env["GNB_ID"], 0)):
        raise ValueError("reserve a distinct, 28-bit probe gNB ID")
    base_msin = env["UERANSIM_MSIN"]
    msin = env.get("CH12_PROBE_MSIN") or f"{int(base_msin) + 1:010d}"
    if not re.fullmatch(r"[0-9]{10}", msin) or msin == base_msin:
        raise ValueError("reserve a distinct ten-digit probe MSIN")
    imsi = env["UERANSIM_MCC"] + env["UERANSIM_MNC"] + msin
    if imsi in (env["SIM1_IMSI"], env["SIM2_IMSI"], env["SIM3_IMSI"]):
        raise ValueError("probe subscriber collides with a SIM subscriber")
    credential_pair = (env["SIM_K"] + ":" + env["SIM_OPC"]).upper()
    if sha256(credential_pair.encode()).hexdigest() != PUBLIC_KEY_FINGERPRINT:
        raise ValueError("use the book's public UERANSIM test key pair")
    minutes = runpy.run_path(str(TOOLS / "ch12-longhorn-monitoring.py"))["probe_period"]()
    target = ipaddress.IPv4Address(env.get("CH12_PROBE_TARGET") or env["LAB_GW"])
    if target.is_loopback or target.is_unspecified or target in ipaddress.IPv4Network(env["INTERNET_POOL"]):
        raise ValueError("choose a reply-capable IPv4 target beyond the UPF's N6 interface")
    env["UERANSIM_MSIN"] = msin
    env["UERANSIM_NS"] += "-probe"
    env["RFSIM_GNB_ID"] = str(probe_id)
    env["RFSIM_NR_CELL_ID"] = str(int(env["RFSIM_NR_CELL_ID"], 0) + 1)
    return env, probe_id, "imsi-" + imsi, minutes * 60, str(target)


def resources(image, period, target):
    import yaml  # Needed on the rendering workstation only.

    template = (TOOLS / "ch12-registration-probe-template.yml").read_text()
    deployment, service = yaml.safe_load_all(template.replace(
        "__CHART_IMAGE__", image).replace("__PERIOD_SECONDS__", str(period)).replace("__TARGET__", target))
    job_spec = deepcopy(deployment["spec"]["template"]["spec"])
    job_spec["containers"] = [job_spec["containers"][0]]
    job_spec["containers"][0]["env"].append({"name": "PROBE_ONCE", "value": "1"})
    job_spec["restartPolicy"] = "Never"
    job = {
        "apiVersion": "batch/v1", "kind": "Job",
        "metadata": {"name": NAME + "-once", "namespace": NS},
        "spec": {"backoffLimit": 0, "activeDeadlineSeconds": period + 180,
                 "template": {"spec": job_spec}},
    }
    return deployment, service, job


def dry_run(output):
    import yaml

    env, probe_id, supi, period, target = probe_environment()
    chart = KIT / "cloud/ueransim/chart"
    with tempfile.TemporaryDirectory(prefix="ch12-probe-") as private:
        env["HOME"] = private
        run = Path(private) / "ch03-ueransim"
        subprocess.run([sys.executable, str(TOOLS / "ch03-ueransim-prepare.py")], env=env,
                       capture_output=True, check=True)
        render = subprocess.run(
            ["helm", "template", env["UERANSIM_RELEASE"], str(chart), "--namespace", env["UERANSIM_NS"],
             "--values", str(run / "values.yaml"), "--post-renderer", str(TOOLS / "ch03-ueransim-post-render.py")],
            env=env, capture_output=True, text=True, check=True)
        try:
            objects = [obj for obj in yaml.safe_load_all(render.stdout) if obj]
        except yaml.YAMLError:
            raise ValueError("invalid YAML from Chapter 3 Helm render") from None
        configs = {key: value for obj in objects if obj["kind"] == "ConfigMap"
                   for key, value in obj["data"].items() if key in {"gnb.yaml", "ue.yaml"}}
        gnb = configs["gnb.yaml"].replace("${RADIO_BIND_IP}", "127.0.0.1").replace(
            "${N2_BIND_IP}", "__POD_IP__").replace("${N3_BIND_IP}", "__POD_IP__").replace(
            "${AMF_IP}", env["AMF_N2_IP"])
        ue = configs["ue.yaml"].replace("${GNB_IP}", "127.0.0.1")
        if "${" in gnb or "${" in ue or gnb.count("__POD_IP__") != 2 or yaml.safe_load(ue)["supi"] != supi:
            raise ValueError("unexpected chart config or subscriber identity")
        images = {c["image"] for obj in objects if obj["kind"] == "Deployment"
                  for c in obj["spec"]["template"]["spec"]["containers"]}
        if len(images) != 1:
            raise ValueError("expected one Chapter 3 image")
        deployment, service, job = resources(images.pop(), period, target)
        meta = {"name": NAME, "namespace": NS}
        code = {"apiVersion": "v1", "kind": "ConfigMap", "metadata": meta, "data": {
            "probe.py": Path(__file__).read_text(),
            "worker.sh": (TOOLS / "ch12-registration-probe-worker.sh").read_text(),
        }}
        secret = {"apiVersion": "v1", "kind": "Secret", "metadata": meta, "type": "Opaque",
                  "stringData": {"gnb-template.yaml": gnb, "ue.yaml": ue, "supi": supi}}
        output.mkdir(mode=0o700)
        (output / "deployment.yml").write_text(yaml.safe_dump_all([code, secret, deployment, service], sort_keys=False))
        (output / "once.yml").write_text(yaml.safe_dump(job, sort_keys=False))
        for action in ("add", "check", "remove", "absent"):
            name = f"subscriber-{action}.js"
            shutil.copyfile(run / name, output / name)
    gnb_name = f"UERANSIM-gnb-{int(env['UERANSIM_MCC'])}-{int(env['UERANSIM_MNC'])}-{probe_id}"
    print(f"PASS: rendered stopped Deployment and one-shot Job; gNB {gnb_name}, period {period}s; no cluster contacted")


def selftest():
    with tempfile.TemporaryDirectory() as path:
        state = Path(path)
        assert 'stage="waiting"} 0' in metrics(state)
        for stage in STAGES:
            (state / "result").write_text(f"0 {stage} 12 0\n")
            assert f'stage="{stage}"}} 0' in metrics(state)
        (state / "result").write_text("1 ok 14 1200\n")
        assert 'stage="ok"} 1' in metrics(state)
        (state / "result").write_text("0 traffic 19 1200\n")
        assert "netlabs5g_probe_last_success_timestamp_seconds 1200\n" in metrics(state)
        assert "netlabs5g_probe_duration_seconds 19\n" in metrics(state)
        (state / "result").write_text("1 traffic 19 1200\n")
        try:
            metrics(state)
        except ValueError:
            pass
        else:
            raise AssertionError("malformed state accepted")
    deploy, service, job = resources("example/probe:test", 900, "192.0.2.1")
    assert deploy["spec"]["replicas"] == 0 and deploy["spec"]["strategy"]["type"] == "Recreate"
    assert service["spec"]["ports"][0]["port"] == 9588
    assert len(job["spec"]["template"]["spec"]["containers"]) == 1 and job["spec"]["backoffLimit"] == 0
    assert not job["spec"]["template"]["spec"]["automountServiceAccountToken"]
    print("PASS: probe selftest (stage, freshness, duration and stopped workload)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--selftest", action="store_true")
    mode.add_argument("--dry-run", type=Path, metavar="NEW_DIRECTORY")
    mode.add_argument("--serve", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        selftest()
    elif args.dry_run:
        os.umask(0o077)
        dry_run(args.dry_run)
    else:
        with ThreadingHTTPServer(("", 9588), Handler) as server:
            server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit("STOP: Chapter 3 prepare or Helm render failed; review inputs privately")
    except (ValueError, KeyError, OSError) as error:
        sys.exit(f"STOP: {error}")
