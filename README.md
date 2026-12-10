# netLabs!UG Open RAN — build manual, crash course and companion kit

How to build a private **5G Standalone** network with an **Open RAN** layer, from bare machines to phones making
VoNR calls, with a near-real-time RIC reading E2 telemetry from the cell. Everything here was built and run on the
netLabs!UG testbed. The book explains each step, why it is done that way, and what went wrong for us when we did it
another way.

| | |
|---|---|
| **Build manual** | [`book/`](book/README.md): 13 chapters and 5 appendices, written to be followed in order |
| **Crash course** | [`book/crash-course/`](book/crash-course/00-start-here.md): about 60 pages, a simulated 5G SA network in two days |
| **Companion kit** | the rest of this repository: configurations, Helm charts, patches, launchers and test tools the book runs |
| **SIM programming** | [netLabs!UG SIM Studio](https://github.com/titusedwardk/netlabs-sim-studio-oss), a desktop app for test USIM/ISIM cards |

**Software:** OpenAirInterface gNB and UE (tag `2026.w11`), Open5GS on Kubernetes, UERANSIM, a Kamailio/PyHSS IMS
with VoNR, ViNR and SMS, FlexRIC near-RT RIC with KPM xApps, Prometheus, Grafana and Loki.
**Radios:** any supported SDR (the worked examples use a bladeRF 2.0 micro), O-RAN 7.2x radio units, commercial
5G SA phones with programmable test SIMs.

## Start here

```bash
git clone https://github.com/titusedwardk/netlabs-open-ran.git ~/netlabs-ug-5g
cp ~/netlabs-ug-5g/book/lab.env ~/lab.env      # then review the CHANGE_ME values
source ~/lab.env
```

The book refers to this checkout as `$KIT` and expects it at `~/netlabs-ug-5g`. Then either:

- **learn fast:** read the [crash course](book/crash-course/00-start-here.md), or
- **build it properly:** start at [Chapter 0](book/00-before-you-begin.md) and follow the manual in order.

Every procedure exists in three test modes: **simulated** (no radio, licence or phone needed), **cabled** (radios
joined through attenuators or a shield box) and **over the air**. Start with simulation. Transmit only on
frequencies and at power levels you are authorised to use.

All addresses, PLMNs and keys in the book come from [`book/lab.env`](book/lab.env): the 10.10.0.0/24 lab LAN,
test PLMN 001/01 and the public Open5GS test keys. Keep your own SIM keys, ADM codes, kubeconfigs and private keys
out of Git.

**About this edition.** Site-specific values were replaced with the `lab.env` placeholders. Chapter 10 covers
the E2 agent, the RIC, KPM telemetry and RIC-loss survival. A controlled uplink-scheduling experiment from our own
research is left out (§10.8–10.10 and Appendix A.6).

## Licence

The book and crash course are [CC BY 4.0](LICENSES/CC-BY-4.0.txt). Original scripts, configuration and tools
are [Apache-2.0](LICENSE). Vendored and patched third-party material (OpenAirInterface, FlexRIC, Gradiant charts,
docker_open5gs) keeps its upstream licence. See [NOTICE](NOTICE) for details.

## Kit layout

- `book/lab.env` holds the public lab settings. Copy it to `~/lab.env` on
  each host and source it in every terminal used for the lab.
- `site/` and `scripts/render.sh` provide the profile and renderer. Chapter 2
  creates a single-node profile and generates `rendered/`.
- `cloud/` contains Kubernetes bootstrap, Open5GS and UERANSIM charts, IMS,
  SMS, RIC resources, storage, monitoring and backup tools.
- `ran/` contains radio configurations, patches, launchers, site enrolment
  and RIC build material. Chapter 4 builds from the public OAI source.
- `core/` and `sites/` contain the hub tools and an empty site registry.
  Chapter 11 shows how to allocate identities and enrol new sites.
- `sim/` and `tools/` contain SIM and analysis helpers. `images/` contains
  the image lock and transfer scripts. Keep credentials under `secrets/`
  and test captures outside the committed tree.
- See [NOTICE](NOTICE) for upstream provenance and licensing.

## Downloads

The bundle supplies Git history offline. On a connected preparation machine,
download the required build packages and images before moving to an isolated
lab. Use the chapter's checks to record exactly what you transfer.

- **Chapters 2–3** use Ubuntu 24.04 or Debian 12, with their distribution
  package repositories, Git, OpenSSH, gettext-base, Python 3, PyYAML, containerd,
  kubeadm, kubelet, kubectl and [Helm 3](https://helm.sh/docs/intro/install/).
  The installer pins Kubernetes **1.30.14** at
  [pkgs.k8s.io v1.30](https://pkgs.k8s.io/core:/stable:/v1.30/deb/) or
  [dl.k8s.io](https://dl.k8s.io/release/v1.30.14/). It applies
  [Calico 3.28.0](https://raw.githubusercontent.com/projectcalico/calico/v3.28.0/manifests/tigera-operator.yaml),
  [MetalLB 0.14.8](https://raw.githubusercontent.com/metallb/metallb/v0.14.8/config/manifests/metallb-native.yaml)
  and [local-path 0.0.28](https://raw.githubusercontent.com/rancher/local-path-provisioner/v0.0.28/deploy/local-path-storage.yaml).
  The Open5GS **2.3.4** and UERANSIM **0.2.6** Helm charts and their
  dependencies are local. Their main images are `gradiant/open5gs:2.7.5`,
  `gradiant/open5gs-webui:2.7.5`, `bitnamilegacy/mongodb:4.4.1` and
  `gradiant/ueransim:3.2.6`. See the concrete image references in the values
  and `images/images.lock`. Optional cross-node probes use
  `nicolaka/netshoot` and the throughput exercise uses `networkstatic/iperf3`.
- **Chapters 4–7 and 10** use [OpenAirInterface](https://gitlab.eurecom.fr/oai/openairinterface5g)
  tag `2026.w11`, commit `c1462838`, and its
  [FlexRIC submodule](https://gitlab.eurecom.fr/mosaic5g/flexric)
  at `6a595d8b243601b7148f60b5cb2cec47658e58c5`. The build dependencies,
  optional bundle generation and radio-specific driver and firmware selection
  are in the applicable chapters.
- **Chapter 8** uses [Osmocom pySim](https://gitea.osmocom.org/sim-card/pysim)
  at `2761d16`, its `requirements.txt`, and the OS packages `pcscd`,
  `libpcsclite-dev`, `libccid`, `python3-venv` and `python3-pip`.
  The optional SIM Studio interface is published separately at
  https://github.com/titusedwardk/netlabs-sim-studio-oss. The kit's pySim commands cover the SIM work in the manual.
- **Chapter 9** uses the public [docker_open5gs images](https://github.com/herlesupreeth/docker_open5gs)
  `ghcr.io/herlesupreeth/docker_dns:master`, `docker_kamailio:master`,
  `docker_mysql:master`, `docker_pyhss:master` and
  `docker_rtpengine:master` in the same registry namespace. Review the
  digests in `cloud/ims/IMAGE_DIGESTS.txt`. Ops and SMSC install
  [PyMongo 4.10.1](https://pypi.org/project/pymongo/4.10.1/) from PyPI on
  first start if their dependency volumes are empty. Stage those volumes
  before moving the workloads to a disconnected cluster.
- **Chapter 11** uses WireGuard, iproute2 and SSH from the distribution.
  For replicated storage, stage [Longhorn 1.7.2](https://charts.longhorn.io/)
  and use its chart checksum gate, image list and node prerequisites.
  Build a site binary locally in Chapter 4 or transfer the resulting bundle
  and checksums from your builder.
- **Chapter 12** uses the public images named in
  `cloud/monitoring/manifests/`, `cloud/monitoring/distributed/` and
  `cloud/backup/backup.yaml`. These include Prometheus `3.15.0`,
  Alertmanager `0.34.1`, node exporter `1.12.1`, kube-state-metrics
  `2.13.0`, Grafana `13.2.3`, Loki `3.7.8`, Alloy `1.20.1` and
  Python `3.12-slim`. Promtool comes with the matching Prometheus release.
  The backup jobs use MongoDB `8.0.4`, MySQL `8.0.41`, Alpine `3.21.3`
  and Python `3.12.10-slim-bookworm`. Get capture and traffic tools such
  as tshark, tcpdump, iperf3 and jq from the distribution.
