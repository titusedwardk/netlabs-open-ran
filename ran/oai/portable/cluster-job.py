#!/usr/bin/env python3
"""Render an isolated build/test Job; no Kubernetes client or network access here."""
import argparse
import json
import re


def job(name, image, mode, release="", index=0, ric_id=""):
    if ric_id and not re.fullmatch(r"[0-9a-f]{40}-[0-9a-f]{12}", ric_id):
        raise ValueError("invalid RIC build id")
    build = mode == "build"
    command = '''set -eu
mkdir -p /repo /out /work
while [ ! -f /work/ready ]; do sleep 2; done
set +e
'''
    command += ('''flock -n /build/src/build.lock bash /repo/ran/oai/portable/build-in-container.sh > /work/run.log 2>&1
''' if build else '''bash /repo/ran/oai/portable/test-in-container.sh > /work/run.log 2>&1
''')
    command += '''rc=$?
printf '%s\\n' "$rc" > /work/result
while [ ! -f /work/collected ]; do sleep 2; done
exit "$rc"
'''
    container = {"name": "runner", "image": image, "command": ["bash", "-c", command],
                 "env": [{"name": k, "value": v} for k, v in {
                     "RELEASE": release, "E2": "ON", "JOBS": "12", "TEST_INDEX": str(index)}.items()],
                 "resources": {"requests": {"cpu": "10" if build else "2", "memory": "14Gi" if build else "2Gi"},
                               "limits": {"cpu": "14" if build else "4", "memory": "18Gi" if build else "4Gi"}},
                 "volumeMounts": [{"name": "work", "mountPath": "/work"},
                                  {"name": "repo", "mountPath": "/repo"},
                                  {"name": "out", "mountPath": "/out"}]}
    volumes = [{"name": n, "emptyDir": {}} for n in ("work", "repo", "out")]
    if build:
        container["volumeMounts"].append({"name": "cache", "mountPath": "/build/src"})
        volumes.append({"name": "cache", "hostPath": {"path": "/var/lib/netlabs5g-build/cache", "type": "DirectoryOrCreate"}})
    else:
        container["securityContext"] = {"capabilities": {"add": ["SYS_NICE", "IPC_LOCK", "NET_ADMIN"]}}
        if ric_id:
            container["volumeMounts"].append({"name": "ric", "mountPath": "/opt/ric", "readOnly": True})
            volumes.append({"name": "ric", "hostPath": {"path": f"/var/lib/netlabs5g-ric/{ric_id}", "type": "Directory"}})
    return {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": name, "namespace": "default"},
            "spec": {"backoffLimit": 0, "activeDeadlineSeconds": 7200 if build else 1500, "ttlSecondsAfterFinished": 86400,
                     "template": {"spec": {"restartPolicy": "Never", "automountServiceAccountToken": False,
                         "nodeSelector": {"kubernetes.io/hostname": "control-plane"},
                         "tolerations": [{"key": "node-role.kubernetes.io/control-plane", "operator": "Exists", "effect": "NoSchedule"}],
                         "containers": [container], "volumes": volumes}}}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("build", "test")); p.add_argument("name"); p.add_argument("image")
    p.add_argument("--release", default=""); p.add_argument("--index", type=int, default=0)
    p.add_argument("--ric-id", default="")
    a = p.parse_args()
    print(json.dumps(job(a.name, a.image, a.mode, a.release, a.index, a.ric_id)))
