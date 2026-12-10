#!/usr/bin/env bash
# Receive-only repeated DL + UL survey. Never calls a transmitter.
set -euo pipefail
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
backend=soapy
band=${NR_BAND:-1}
device=
antenna= rx_channel=0 bandwidth=
rate=${SAMPLE_RATE:-15360000}
gain=${RX_GAIN:-30}
minutes=10
hours=24
bin=100000
channel=10000000
guard=500000
threshold=6
minimum=3
dl_lo= dl_hi= ul_lo= ul_hi=
root= dry=0 analyse=0
usage() {
  cat <<'EOF'
Usage: ch05-survey.sh --out NEW_DIRECTORY [options]
  --backend soapy|hackrf|rtl   Receive backend (default soapy)
  --band 1|3|7|41|78           Band limits/duplex defaults (default NR_BAND or 1)
  --device STRING              Soapy args, HackRF serial, or RTL device index/serial
                               Required for acquisition; serial is not printed
  --sample-rate HZ             Soapy complex sample rate (default SAMPLE_RATE or 15360000)
  --bandwidth-hz HZ            Soapy RX filter width (default sample rate)
  --antenna PORT --channel N   Soapy receive port and channel (default driver port, channel 0)
  --gain DB                    Manual RX gain (default RX_GAIN or 30); backend meanings differ
  --minutes N                  Start-to-start interval in minutes (default 10)
  --hours H                    Duration in hours (default 24); no sweep starts after deadline
  --bin-hz HZ                  Analysis bins / native sweep requested bins (default 100000)
  --channel-hz HZ              Nominal proposed channel width (default 10000000)
  --guard-hz HZ                EXTRA quiet spectrum per side (default 500000)
  --threshold-db DB            Occupancy above local floor (default 6)
  --min-observations N         Candidate minimum sampled epochs (default 3)
  --dl-start-hz HZ --dl-stop-hz HZ --ul-start-hz HZ --ul-stop-hz HZ
                               Override all four edges together for another band
  --out DIR                    New survey directory (raw CSV under DIR/raw)
  --analyse-only               Analyse existing DIR/raw, no receiver opened
  --dry-run                    Show ranges/schedule only, no receiver or directory opened
  --help                       This help
FDD requires both ranges with equal width and a fixed UL-DL offset. TDD uses
identical ranges and captures once per epoch. Set gain after a manual headroom
test; this wrapper does not establish that a native backend avoided clipping.
Native backend flags must be checked against installed --help (Chapter 5).
Power is uncalibrated. Do not combine devices/settings in one survey directory.
EOF
}
while (($#)); do
  case "$1" in
    --help|-h) usage; exit 0;;
    --dry-run) dry=1; shift;;
    --analyse-only) analyse=1; shift;;
    --backend|--band|--device|--sample-rate|--bandwidth-hz|--antenna|--channel|--gain|--minutes|--hours|--bin-hz|--channel-hz|--guard-hz|--threshold-db|--min-observations|--dl-start-hz|--dl-stop-hz|--ul-start-hz|--ul-stop-hz|--out)
      (($# >= 2)) || { echo "missing value for $1" >&2; exit 2; }
      case "$1" in
        --backend) backend=$2;; --band) band=$2;; --device) device=$2;;
        --sample-rate) rate=$2;; --gain) gain=$2;; --minutes) minutes=$2;; --hours) hours=$2;;
        --bandwidth-hz) bandwidth=$2;; --antenna) antenna=$2;; --channel) rx_channel=$2;;
        --bin-hz) bin=$2;; --channel-hz) channel=$2;; --guard-hz) guard=$2;;
        --threshold-db) threshold=$2;; --min-observations) minimum=$2;;
        --dl-start-hz) dl_lo=$2;; --dl-stop-hz) dl_hi=$2;;
        --ul-start-hz) ul_lo=$2;; --ul-stop-hz) ul_hi=$2;; --out) root=$2;;
      esac
      shift 2;;
    *) echo "unknown option: $1" >&2; exit 2;;
  esac
done
[[ -n "$root" ]] || { echo '--out is required' >&2; exit 2; }
case "$backend" in soapy|hackrf|rtl) ;; *) echo 'invalid backend' >&2; exit 2;; esac
if [[ -z "$dl_lo$dl_hi$ul_lo$ul_hi" ]]; then
  case "$band" in
    1) dl_lo=2110000000; dl_hi=2170000000; ul_lo=1920000000; ul_hi=1980000000;;
    3) dl_lo=1805000000; dl_hi=1880000000; ul_lo=1710000000; ul_hi=1785000000;;
    7) dl_lo=2620000000; dl_hi=2690000000; ul_lo=2500000000; ul_hi=2570000000;;
    41) dl_lo=2496000000; dl_hi=2690000000; ul_lo=$dl_lo; ul_hi=$dl_hi;;
    78) dl_lo=3300000000; dl_hi=3800000000; ul_lo=$dl_lo; ul_hi=$dl_hi;;
    *) echo 'unknown band: supply all four range edges' >&2; exit 2;;
  esac
fi
# Validate before arithmetic, file creation or opening any device. No eval.
bandwidth=${bandwidth:-$rate}
read -r interval duration offset dl_lo dl_hi ul_lo ul_hi bin < <(python3 - "$minutes" "$hours" "$dl_lo" "$dl_hi" "$ul_lo" "$ul_hi" "$rate" "$bin" "$channel" "$guard" "$gain" "$threshold" "$minimum" "$backend" "$bandwidth" "$rx_channel" <<'PY'
import math, sys
try:
    m,h,dl,dh,ul,uh,rate,b,ch,g,gain,threshold,minimum=map(float,sys.argv[1:14])
    assert all(math.isfinite(v) for v in (m,h,dl,dh,ul,uh,rate,b,ch,g,gain,threshold,minimum))
    assert m>0 and h>0 and 0<dl<dh and 0<ul<uh and rate>0 and b>0 and ch>0 and g>=0
    assert minimum>=1 and minimum.is_integer() and abs((dh-dl)-(uh-ul))<1
    assert all(v.is_integer() for v in (dl,dh,ul,uh,b)), 'range edges and bin width must be whole Hz'
    bw, rx_channel = map(float, sys.argv[15:17])
    assert math.isfinite(bw) and bw>0 and math.isfinite(rx_channel) and rx_channel>=0 and rx_channel.is_integer()
    assert abs(round((ul-dl)/b)*b-(ul-dl))<.01, 'offset must align with analysis bins'
    if sys.argv[14]=='rtl':
        assert min(dl,ul)>=24e6 and max(dh,uh)<=1.7e9, 'RTL cannot cover this band; choose a suitable receiver'
    if sys.argv[14]=='hackrf':
        assert all(abs(v/1e6-round(v/1e6))<1e-9 for v in (dl,dh,ul,uh)), 'HackRF wrapper needs whole-MHz edges; override conservatively'
    print(max(1,round(m*60)),max(1,round(h*3600)),round(ul-dl),*(int(v) for v in (dl,dh,ul,uh,b)))
except (ValueError,AssertionError) as e:
    sys.exit('invalid survey settings: '+str(e))
PY
) || { echo 'survey validation failed' >&2; exit 2; }
printf 'RX survey: DL %s-%s Hz; UL %s-%s Hz; offset %s Hz\n' "$dl_lo" "$dl_hi" "$ul_lo" "$ul_hi" "$offset"
printf 'Schedule: every %s seconds for %s seconds; backend %s\n' "$interval" "$duration" "$backend"
if ((dry)); then
  echo 'DRY RUN: no device opened; no files written'
  exit 0
fi
if ((!analyse)); then
  [[ -n "$device" ]] || { echo '--device is required for acquisition' >&2; exit 2; }
  mkdir -- "$root"  # Refuse reuse of a results directory.
  mkdir -- "$root/raw" "$root/logs"
  printf 'backend=%s\nband=%s\nrate_hz=%s\ngain=%s\ninterval_s=%s\nduration_s=%s\ndl_hz=%s:%s\nul_hz=%s:%s\n' \
    "$backend" "$band" "$rate" "$gain" "$interval" "$duration" "$dl_lo" "$dl_hi" "$ul_lo" "$ul_hi" > "$root/settings.txt"
  printf 'bandwidth_hz=%s\nantenna=%s\nrx_channel=%s\nbin_hz=%s\nchannel_hz=%s\nguard_hz=%s\nthreshold_db=%s\nmin_observations=%s\n' \
    "$bandwidth" "$antenna" "$rx_channel" "$bin" "$channel" "$guard" "$threshold" "$minimum" >> "$root/settings.txt"
  # Device strings can contain serials: keep private, outside the printable metadata.
  (umask 077; printf '%s\n' "$device" > "$root/device-private.txt")
  sweep() {
    local lo=$1 hi=$2 target=$3 file=$3.part
    case "$backend" in
      soapy)
        python3 "$HERE/ch05-sweep.py" --soapy --device "$device" --gain "$gain" \
          --antenna "$antenna" --channel "$rx_channel" --bandwidth-hz "$bandwidth" \
          --sample-rate "$rate" --start-hz "$lo" --stop-hz "$hi" --dc-mask-hz 20000 \
          --capture-csv "$file" --capture-only;;
      hackrf)
        # -N 1: one complete sweep; -w: requested FFT bin width. Check installed help.
        hackrf_sweep -d "$device" -f "$((lo / 1000000)):$((hi / 1000000))" \
          -w "$bin" -l "$gain" -g 0 -N 1 > "$file";;
      rtl)
        # -1: single-shot; -i: integration seconds; -g disables tuner AGC.
        rtl_power -d "$device" -f "$lo:$hi:$bin" -g "$gain" -i 1 -1 "$file";;
    esac
    [[ -s "$file" ]] || { echo 'empty sweep: reject this observation' >&2; return 1; }
    mv -- "$file" "$target"  # A failed/interrupted acquisition remains .part, never an accepted CSV.
  }
  started=$(date -u +%s)
  deadline=$((started + duration))
  next=$started
  while (($(date -u +%s) < deadline)); do
    stamp=$(date -u +%Y%m%dT%H%M%SZ)
    printf 'Receiving epoch %s\n' "$stamp"
    sweep "$dl_lo" "$dl_hi" "$root/raw/${stamp}_dl.csv" > "$root/logs/${stamp}_dl.log" 2>&1
    if [[ "$dl_lo:$dl_hi" != "$ul_lo:$ul_hi" ]]; then
      sweep "$ul_lo" "$ul_hi" "$root/raw/${stamp}_ul.csv" > "$root/logs/${stamp}_ul.log" 2>&1
    fi
    next=$((next + interval))
    now=$(date -u +%s)
    if ((now >= next)); then
      echo 'WARNING: sweep exceeded interval; next epoch starts after this one' >&2
      next=$((now + interval))
    fi
    until_time=$next
    ((until_time > deadline)) && until_time=$deadline
    ((until_time > now)) && sleep "$((until_time - now))"
  done
fi
[[ -d "$root/raw" ]] || { echo 'missing raw directory' >&2; exit 2; }
# Each native CSV is a whole stepped sweep. Occupancy counts observed sweeps,
# not seconds of RF presence. Paired bands are measured sequentially.
prefix="$root/ranked-$(date -u +%Y%m%dT%H%M%SZ)"
python3 "$HERE/ch05-sweep.py" --input "$root/raw" --file-as-snapshot \
  --bin-hz "$bin" --channel-hz "$channel" --guard-hz "$guard" --threshold-db "$threshold" \
  --min-observations "$minimum" --ul-offset-hz "$offset" --dl-start-hz "$dl_lo" --dl-stop-hz "$dl_hi" \
  --output "$prefix"
printf 'Saved analysis: %s.csv, %s.svg, %s-candidates.csv\n' "$prefix" "$prefix" "$prefix"
