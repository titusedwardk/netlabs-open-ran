#!/usr/bin/env bash
# Render every site-specific file from one site profile.
#   scripts/render.sh site/local-lan.example.env -> rendered/local-lan/
#   scripts/render.sh site/mylab.env             -> rendered/mylab/
# Output (git-ignored): k8s-base/, open5gs/5gSA-values.yaml, ims/ (full manifest set, ConfigMaps regenerated),
# ran/gnb.conf, wireguard/, env.sh. Nothing here contains secrets.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SITE=${1:?usage: scripts/render.sh site/<name>.env}
set -a; . "$SITE"; set +a
IMS_DOMAIN="ims.mnc0${MNC}.mcc${MCC}.3gppnetwork.org"; [ ${#MNC} -eq 3 ] && IMS_DOMAIN="ims.mnc${MNC}.mcc${MCC}.3gppnetwork.org"
export IMS_DOMAIN
export UE_DNS=${UE_DNS:-8.8.8.8} UE_DNS_SECONDARY=${UE_DNS_SECONDARY:-8.8.4.4}
OUT="$ROOT/rendered/$SITE_NAME"; rm -rf "$OUT"; mkdir -p "$OUT"/{k8s-base,open5gs,ran,wireguard}
VARS='${SITE_NAME}${TRANSPORT}${UNDERLAY_CIDR}${CP_NODE_IP}${WORKER_NODE_IP}${CP_PUBLIC_IP}${POD_CIDR}${METALLB_RANGE}${AMF_N2_IP}${UPF_N3_IP}${IMS_UPF_N3_IP}${WG_SUBNET}${WG_SERVER_IP}${WG_CLIENT_IP}${WG_PORT}${MCC}${MNC}${TAC}${SST}${SD}${INTERNET_POOL}${INTERNET_GW}${IMS_POOL}${IMS_GW}${UE_MTU}${UE_DNS}${UE_DNS_SECONDARY}'
r() { envsubst "$VARS" < "$1" > "$2"; }

# --- cluster base and core ---------------------------------------------------------------------------------
r "$ROOT/cloud/k8s-base/metallb-pool.yaml.tmpl"         "$OUT/k8s-base/metallb-pool.yaml"
case "${METALLB_ANNOUNCE:-l2}" in
  l2) ;;
  none) sed -i -e '/^---/,$d' -e '1c# Routed MetalLB pool: assignment only; no LAN announcement.' "$OUT/k8s-base/metallb-pool.yaml" ;;
  *) echo 'METALLB_ANNOUNCE must be l2 or none' >&2; exit 1 ;;
esac
r "$ROOT/cloud/k8s-base/calico-installation.yaml.tmpl"  "$OUT/k8s-base/calico-installation.yaml"
r "$ROOT/cloud/open5gs/values/5gSA-values.yaml.tmpl"    "$OUT/open5gs/5gSA-values.yaml"
if [ "$TRANSPORT" = wireguard ] && [ "${CLUSTER_LOCATION:-cloud}" != campus ]; then
  r "$ROOT/cloud/wireguard/wg0-server.conf.tmpl" "$OUT/wireguard/wg0-server.conf"
  r "$ROOT/cloud/wireguard/wg0-client.conf.tmpl" "$OUT/wireguard/wg0-client.conf"
fi

# --- IMS: copy the IMS manifests and substitute the site values ----------------------------------------
cp -r "$ROOT/cloud/ims" "$OUT/ims"
IMS_NET=${IMS_POOL%/*}; IMS_PREFIX=${IMS_POOL#*/}
find "$OUT/ims" -type f \( -name '*.yaml' -o -name '*.cfg' -o -name '*.sh' -o -name '*.py' -o -name 'ims_zone' \) -print0 |
  xargs -0 sed -i \
    -e "s#10\.10\.0\.243#${IMS_UPF_N3_IP}#g" \
    -e "s#10\.96\.53\.53#${IMS_DNS_CLUSTER_IP}#g" \
    -e "s#10\.46\.0\.1/16#${IMS_GW}/${IMS_PREFIX}#g" \
    -e "s#10\.46\.0\.0/16#${IMS_NET}/${IMS_PREFIX}#g" \
    -e "s#10\.46\.0\.1\b#${IMS_GW}#g" \
    -e "s#ims\.mnc001\.mcc001\.3gppnetwork\.org#${IMS_DOMAIN}#g" \
    -e "s#kubernetes.io/hostname: worker#kubernetes.io/hostname: ${WORKER_NODE_NAME}#g"
sed -i -e "s#^  MCC: \"001\"#  MCC: \"${MCC}\"#" -e "s#^  MNC: \"01\"#  MNC: \"${MNC}\"#" "$OUT/ims/00-namespace.yaml"
( cd "$OUT/ims" && python3 gen-configmaps.py >/dev/null )

# --- RAN: gNB config (RF parameters are kept; see Chapter 6 to change frequency) ------------------------
if [ "$TRANSPORT" = wireguard ]; then NG_PREFIX=${WG_SUBNET#*/}; else NG_PREFIX=${UNDERLAY_CIDR#*/}; fi
sed -e "s#amf_ip_address = ({ ipv4 = \"[0-9.]*\"#amf_ip_address = ({ ipv4 = \"${AMF_N2_IP}\"#" \
    -e "s#\(GNB_IPV4_ADDRESS_FOR_NG[_A-Z]*[[:space:]]*=[[:space:]]*\)\"[0-9./]*\"#\1\"${RAN_NG_IP}/${NG_PREFIX}\"#g" \
    -e "s#plmn_list = ({ mcc = 1; mnc = 1; mnc_length = 2;#plmn_list = ({ mcc = $((10#$MCC)); mnc = $((10#$MNC)); mnc_length = ${#MNC};#" \
    -e "s#tracking_area_code  =  1;#tracking_area_code  =  ${TAC};#" \
    "$ROOT/ran/config/gnb/laptop-gnb-band1-bladerf-2165-00101.conf" > "$OUT/ran/gnb.conf"

# --- env for the helper scripts ----------------------------------------------------------------------------
{ echo "# generated from $SITE"; grep -E '^[A-Z_][A-Z0-9_]*=' "$SITE" | sed 's/^/export /'; echo "export IMS_DOMAIN=$IMS_DOMAIN"; } > "$OUT/env.sh"

echo "rendered $SITE_NAME -> $OUT"
( cd "$OUT" && find . -maxdepth 2 -type f | sort | sed 's/^/  /' | head -40 )
