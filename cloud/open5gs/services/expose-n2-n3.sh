#!/usr/bin/env bash
# Expose the AMF (N2, SCTP) and the internet UPF (N3, GTP-U) on fixed MetalLB addresses.
# externalTrafficPolicy MUST be Cluster: the RAN traffic may land on a node that does not host the pod
# (as-built: WireGuard ends on the control-plane, all 5G pods run on the worker); Local silently drops it.
set -euo pipefail
: "${AMF_N2_IP:?set AMF_N2_IP (as-built 10.10.0.241)}" "${UPF_N3_IP:?set UPF_N3_IP (as-built 10.10.0.242)}"
kubectl -n open5gs patch svc open5gs-amf-ngap --type=merge -p \
  "{\"metadata\":{\"annotations\":{\"metallb.universe.tf/loadBalancerIPs\":\"$AMF_N2_IP\"}},\"spec\":{\"type\":\"LoadBalancer\",\"externalTrafficPolicy\":\"Cluster\"}}"
kubectl -n open5gs patch svc open5gs-upf-gtpu --type=merge -p \
  "{\"metadata\":{\"annotations\":{\"metallb.universe.tf/loadBalancerIPs\":\"$UPF_N3_IP\"}},\"spec\":{\"type\":\"LoadBalancer\",\"externalTrafficPolicy\":\"Cluster\"}}"
kubectl -n open5gs get svc open5gs-amf-ngap open5gs-upf-gtpu
