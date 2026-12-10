#!/usr/bin/env python3
"""Render the Job that builds the cloud near-RT RIC on the control-plane; no Kubernetes client or network access here.

Same protocol as ran/oai/portable/cluster-job.py (and cluster-common.sh drives both): the pod waits for /work/ready,
runs the build script, writes its exit status to /work/result and stays until /work/collected appears. The result is
installed on the node at /var/lib/netlabs5g-ric/<id>/ (hostPath), where the nearrt-ric Deployment mounts it read-only.
"""
import argparse
import json

STORE = "/var/lib/netlabs5g-ric"


def job(name, image, ric_id):
    command = '''set -eu
mkdir -p /repo /work
while [ ! -f /work/ready ]; do sleep 2; done
set +e
flock -n /store/.build.lock bash /repo/ran/ric/cluster/build-in-container.sh > /work/run.log 2>&1
rc=$?
printf '%s\\n' "$rc" > /work/result
while [ ! -f /work/collected ]; do sleep 2; done
exit "$rc"
'''
    container = {"name": "runner", "image": image, "command": ["bash", "-c", command],
                 "env": [{"name": "RIC_ID", "value": ric_id}, {"name": "JOBS", "value": "6"}],
                 "resources": {"requests": {"cpu": "4", "memory": "6Gi"}, "limits": {"cpu": "8", "memory": "10Gi"}},
                 "volumeMounts": [{"name": "work", "mountPath": "/work"}, {"name": "repo", "mountPath": "/repo"},
                                  {"name": "store", "mountPath": "/store"}]}
    volumes = [{"name": "work", "emptyDir": {}}, {"name": "repo", "emptyDir": {}},
               {"name": "store", "hostPath": {"path": STORE, "type": "DirectoryOrCreate"}}]
    return {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": name, "namespace": "default"},
            "spec": {"backoffLimit": 0, "activeDeadlineSeconds": 3600, "ttlSecondsAfterFinished": 86400,
                     "template": {"spec": {"restartPolicy": "Never", "automountServiceAccountToken": False,
                         "nodeSelector": {"kubernetes.io/hostname": "control-plane"},
                         "tolerations": [{"key": "node-role.kubernetes.io/control-plane", "operator": "Exists", "effect": "NoSchedule"}],
                         "containers": [container], "volumes": volumes}}}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name"); p.add_argument("image"); p.add_argument("ric_id")
    a = p.parse_args()
    print(json.dumps(job(a.name, a.image, a.ric_id)))
