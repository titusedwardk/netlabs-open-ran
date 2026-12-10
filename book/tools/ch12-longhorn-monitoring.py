#!/usr/bin/env python3
"""Render Chapter 12 monitoring additions from reviewed ConfigMap data; no cluster calls."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

TOOLS = Path(__file__).resolve().parent
RULE_NAME = "ch12-longhorn-rules.yml"
PROBE = "netlabs5g-registration-probe"
NAMESPACE = "monitoring"


def probe_period():
    minutes = int(os.environ.get("CH12_PROBE_PERIOD_MINUTES") or "15")
    if not 2 <= minutes <= 55:
        raise ValueError("CH12_PROBE_PERIOD_MINUTES must be 2–55")
    return minutes


def clean_gnb(selector, minutes):
    # Apply the fence to the raw sample's timestamp, even between scrapes.
    return (f"max(last_over_time(({selector} unless "
            f"(timestamp({selector}) % {minutes * 60} < 75))[2m:5s]))")


def protect_gnb(text, *, light=False, minutes=None):
    selector = 'gnb{job="open5gs-amf"}' if light else 'gnb'
    absent = f" or absent({selector})" if light else ""
    old = f"max({selector}) == 0{absent}"
    new = f"{clean_gnb(selector, minutes or probe_period())} == 0{absent}"
    existing = f"{clean_gnb(selector, 0)} == 0{absent}"
    schedule_pattern = re.escape(existing).replace(re.escape("% 0 <"), r"% [1-9][0-9]* <")
    pattern = f"(?m)(?<=expr: )(?:{re.escape(old)}|{schedule_pattern})$"
    rendered, count = re.subn(pattern, lambda _: new, text)
    if count != 1:
        raise ValueError("expected exactly one known AMF count expression; review rule and cadence")
    return rendered


def protect_light_targets(text):
    # The light catch-all would otherwise page on a deliberately stopped probe.
    old = "expr: up == 0\n"
    new = 'expr: up{job!~"longhorn|registration-probe"} == 0\n'
    if text.count(new) == 1:
        return text
    if text.count(old) != 1:
        raise ValueError("expected exactly one light catch-all target expression")
    return text.replace(old, new)


def rule_pack(longhorn, probe):
    # Preserve annotations verbatim, including Prometheus' template quoting.
    storage, registration = (TOOLS / RULE_NAME).read_text().split("- name: netlabs-registration-probe\n", 1)
    result = storage if longhorn else "groups:\n"
    if probe:
        age = 2 * probe_period() + 5
        registration = registration.replace("35m", f"{age}m").replace("2100", str(age * 60))
        result += "- name: netlabs-registration-probe\n" + registration
    return result


def scrape_jobs(longhorn, probe):
    jobs = ""
    if longhorn:
        jobs += (
            "- job_name: longhorn\n"
            "  metrics_path: /metrics\n"
            "  dns_sd_configs:\n"
            "  - names: ['_metrics._tcp.ch12-longhorn-metrics.longhorn-system.svc.cluster.local.']\n"
            "    type: SRV\n"
            "    refresh_interval: 15s\n"
        )
    if probe:
        jobs += (
            "- job_name: registration-probe\n"
            "  metrics_path: /metrics\n"
            f"  static_configs: [{{targets: ['{PROBE}.{NAMESPACE}.svc:9588']}}]\n"
        )
    return jobs


def add_scrapes(text, longhorn, probe, indentation=""):
    anchor = f"{indentation}scrape_configs:\n"
    jobs = "".join(indentation + line + "\n" for line in scrape_jobs(longhorn, probe).splitlines())
    if jobs in text:
        return text
    if text.count(anchor) != 1 or any(f"job_name: {job}\n" in text for job in ("longhorn", "registration-probe") if f"job_name: {job}\n" in jobs):
        raise ValueError("review the existing scrape jobs before adding the Chapter 12 jobs")
    if longhorn:
        namespace_anchor = "(|open5gs|ims|monitoring"
        if text.count(namespace_anchor) != 1:
            raise ValueError("expected the kit kube-state-metrics namespace filter")
        if namespace_anchor + "|longhorn-system" not in text:
            text = text.replace(namespace_anchor, namespace_anchor + "|longhorn-system")
    return text.replace(anchor, anchor + jobs)


def headless(backend):
    spec = backend["spec"]
    ports = [p for p in spec["ports"] if p["port"] == 9500 and p.get("protocol", "TCP") == "TCP"]
    if ((backend["metadata"]["namespace"], backend["metadata"]["name"]) != ("longhorn-system", "longhorn-backend")
            or len(ports) != 1 or not spec.get("selector")):
        raise ValueError("expected Longhorn backend with a selector and TCP port 9500")
    return {
        "apiVersion": "v1", "kind": "Service",
        "metadata": {"name": "ch12-longhorn-metrics", "namespace": "longhorn-system"},
        "spec": {
            "clusterIP": "None", "selector": spec["selector"],
            "ports": [{"name": "metrics", "port": 9500, "protocol": "TCP",
                       "targetPort": ports[0].get("targetPort", 9500)}],
        },
    }


def patches(objects, longhorn, probe, light):
    suffix = "-light" if light else ""
    config_name, rules_name = f"prometheus{suffix}-config", f"prometheus{suffix}-rules"
    found = {obj["metadata"]["name"]: obj for obj in objects["items"]}
    if set(found) != {config_name, rules_name} or any(
            obj["kind"] != "ConfigMap" or obj["metadata"]["namespace"] != NAMESPACE
            for obj in found.values()):
        raise ValueError("expected the two selected evaluator ConfigMaps in monitoring")
    config, rules = found[config_name]["data"], found[rules_name]["data"]
    # An incremental run may enable the second group after the first was applied.
    old_pack = rules.get(RULE_NAME, "")
    longhorn = longhorn or "- name: netlabs-longhorn\n" in old_pack
    probe = probe or "- name: netlabs-registration-probe\n" in old_pack
    rule_data = {RULE_NAME: rule_pack(longhorn, probe)}
    if light:
        rule_data["critical.yml"] = protect_light_targets(rules["critical.yml"])
        if probe:
            rule_data["critical.yml"] = protect_gnb(rule_data["critical.yml"], light=True)
    elif probe:
        rule_data["alerts.yml"] = protect_gnb(rules["alerts.yml"])
    config_text = config["prometheus.yml"]
    # Preserve jobs already applied when adding the second group.
    config_text = add_scrapes(
        config_text,
        longhorn and "job_name: longhorn\n" not in config_text,
        probe and "job_name: registration-probe\n" not in config_text,
    )
    return {
        config_name: {"metadata": {"resourceVersion": found[config_name]["metadata"]["resourceVersion"]},
                      "data": {"prometheus.yml": config_text}},
        rules_name: {"metadata": {"resourceVersion": found[rules_name]["metadata"]["resourceVersion"]},
                     "data": rule_data},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", action="store_true", help="read the backend Service JSON on stdin")
    parser.add_argument("--patch-dir", type=Path, help="read evaluator ConfigMap List JSON on stdin")
    parser.add_argument("--light", action="store_true", help="select the distributed critical evaluator")
    parser.add_argument("--longhorn", action="store_true")
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    if args.service and not args.patch_dir:
        print(json.dumps(headless(json.load(sys.stdin)), indent=2))
    elif args.patch_dir and not args.service and (args.longhorn or args.probe):
        outputs = patches(json.load(sys.stdin), args.longhorn, args.probe, args.light)
        args.patch_dir.mkdir(mode=0o700)
        for name, patch in outputs.items():
            (args.patch_dir / (name + ".json")).write_text(json.dumps(patch, indent=2) + "\n")
        print("PASS: two reviewable Prometheus merge patches")
    else:
        parser.error("select --service or --patch-dir with --longhorn and/or --probe")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as error:
        sys.exit(f"STOP: {error}")
