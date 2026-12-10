#!/bin/bash
# Creates ogstun2 for the ims UPF. Deliberately NO MASQUERADE and no ip_forward:
# ims UEs reach only services in this pod (P-CSCF, RTPEngine) and keep their real 10.46.x.x source.
set -e
ip tuntap add name ogstun2 mode tun
ip link set ogstun2 up
ip link set dev ogstun2 txqueuelen 4096
ip addr add 10.46.0.1/16 dev ogstun2
ip -br addr show ogstun2
