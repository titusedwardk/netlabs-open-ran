#!/usr/bin/env bash
# Create the cluster on the control-plane node (as the normal user with sudo). Usage:
#   cloud/k8s-base/cluster-init.sh rendered/<site>
# Versions pinned to the as-built cluster: k8s 1.30.14, Calico 3.28.0, MetalLB 0.14.8, local-path 0.0.28.
set -euo pipefail
OUT=$(cd "${1:?rendered/<site>}" && pwd); . "$OUT/env.sh"
HERE=$(cd "$(dirname "$0")" && pwd)
CFG=$(mktemp); trap 'rm -f "$CFG"' EXIT
RESOLV=/etc/resolv.conf
if systemctl is-active --quiet systemd-resolved; then RESOLV=/run/systemd/resolve/resolv.conf; fi
cat > "$CFG" <<EOF
apiVersion: kubeadm.k8s.io/v1beta3
kind: InitConfiguration
localAPIEndpoint: {advertiseAddress: "$CP_NODE_IP"}
nodeRegistration:
  name: "$CP_NODE_NAME"
  kubeletExtraArgs: {node-ip: "$CP_NODE_IP"}
---
apiVersion: kubeadm.k8s.io/v1beta3
kind: ClusterConfiguration
clusterName: "netlabs5g-$SITE_NAME"
kubernetesVersion: v1.30.14
networking: {podSubnet: "$POD_CIDR"}
---
apiVersion: kubeproxy.config.k8s.io/v1alpha1
kind: KubeProxyConfiguration
mode: iptables
---
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
resolvConf: "$RESOLV"
EOF
if [ ! -f /etc/kubernetes/admin.conf ]; then sudo kubeadm init --config "$CFG"; fi
mkdir -p ~/.kube && sudo cp /etc/kubernetes/admin.conf ~/.kube/config && sudo chown "$(id -u):$(id -g)" ~/.kube/config
kubectl get nodes -o json | python3 "$HERE/cluster-guard.py" --cp-name "$CP_NODE_NAME" --cp-ip "$CP_NODE_IP" --worker-name "$CP_NODE_NAME" --worker-ip "$CP_NODE_IP" --pod-cidr "$POD_CIDR" --allow-extra-nodes
kubectl label node "$CP_NODE_NAME" netlabs5g.io/location="${CLUSTER_LOCATION:-cloud}" --overwrite
kubectl apply --server-side -f https://raw.githubusercontent.com/projectcalico/calico/v3.28.0/manifests/tigera-operator.yaml
kubectl wait --for=condition=Established crd/installations.operator.tigera.io --timeout=120s
kubectl apply -f "$OUT/k8s-base/calico-installation.yaml"
if [ "$WORKER_NODE_NAME" = "$CP_NODE_NAME" ]; then          # single-node cluster: allow workloads here
  kubectl taint nodes --all node-role.kubernetes.io/control-plane- || true
fi
kubectl apply -f https://raw.githubusercontent.com/metallb/metallb/v0.14.8/config/manifests/metallb-native.yaml
kubectl -n metallb-system wait --for=condition=ready pod --all --timeout=180s
if [ "${METALLB_ANNOUNCE:-l2}" = none ]; then
  kubectl -n metallb-system delete l2advertisement default-l2 --ignore-not-found
fi
kubectl apply -f "$OUT/k8s-base/metallb-pool.yaml"
kubectl apply -f https://raw.githubusercontent.com/rancher/local-path-provisioner/v0.0.28/deploy/local-path-storage.yaml
kubectl patch storageclass local-path -p '{"metadata":{"annotations":{"storageclass.kubernetes.io/is-default-class":"true"}}}'
for ns in open5gs ran ric monitoring; do kubectl create namespace $ns --dry-run=client -o yaml | kubectl apply -f -; done
if [ "$WORKER_NODE_NAME" != "$CP_NODE_NAME" ]; then
  echo 'Join the worker with:'; sudo kubeadm token create --print-join-command
  echo "After the worker joins: kubectl label node $WORKER_NODE_NAME netlabs5g.io/location=${CLUSTER_LOCATION:-cloud} --overwrite"
fi
