#!/usr/bin/env python3
"""Move a programmable USIM to a test PLMN exactly as done for both testbed SIMs on 2026-09-28.

  python3 sim/program-test-plmn.py secrets/sim-<name>.env [--dry-run]
secrets/sim-<name>.env (never committed):
  IMSI=001010000000102        MCC=001  MNC=01  SPN="netLabs!UG-5G"
  ADM_MODE=ascii-upper        # ascii-upper: raw VERIFY with the upper-cased ASCII (Eastcompeace; pySim's
                              #   verify_adm lower-cases it and FAILS, costing one of 10 attempts)
                              # hex / ascii: pySim verify_adm (sysmoISIM / Amarisoft)
  ADM=<vendor ADM1>
Writes: EF.IMSI; first entry of HPLMNwAcT/OPLMNwAcT/PLMNwAcT = PLMN with UTRAN+E-UTRAN+NG-RAN+GSM (c8c0);
EF.SPN; LOCI/PSLOCI/EPSLOCI reset to the new PLMN "not updated" (clears reject states from other networks).
ALWAYS read the card first (pySim-shell --script sim/read-all.pysh) and keep that output as your rollback.
Run from the pySim checkout (needs pyscard): cd ~/pysim && .venv/bin/python <repo>/sim/program-test-plmn.py ...
"""
import os, shlex, subprocess, sys, tempfile
env = {}
for l in open(sys.argv[1]):
    l = l.strip()
    if l and not l.startswith("#") and "=" in l:
        k, v = l.split("=", 1); env[k] = shlex.split(v)[0] if v else ""
imsi, mcc, mnc = env["IMSI"], env["MCC"], env["MNC"]
def imsi_ef(i):                     # TS 31.102 EF.IMSI: length, parity nibble, BCD digits swapped
    d = [int(x) for x in i]; b = [len(d) // 2 + 1, (d[0] << 4) | (9 if len(d) % 2 else 1)]
    rest = d[1:] + ([0xF] if len(d[1:]) % 2 else [])
    b += [(rest[k + 1] << 4) | rest[k] for k in range(0, len(rest), 2)]
    return bytes(b).hex()
def plmn(mcc, mnc):                  # TS 24.008 PLMN encoding
    m = mnc if len(mnc) == 3 else mnc + "F"
    return f"{mcc[1]}{mcc[0]}{m[2]}{mcc[2]}{m[1]}{m[0]}".lower()
P = plmn(mcc, mnc)
lines = []
if env.get("ADM_MODE", "hex") == "ascii-upper":
    lines.append("apdu --expect-sw 9000 0020000A08" + env["ADM"].upper().encode().hex().upper())
elif env.get("ADM_MODE") == "ascii":
    lines.append(f"verify_adm {env['ADM']}")
else:
    lines.append(f"verify_adm --pin-is-hex {env['ADM']}")
lines += ["select MF/ADF.USIM/EF.IMSI", f"update_binary {imsi_ef(imsi)}"]
for ef, n in (("HPLMNwAcT", 5), ("OPLMNwAcT", 5), ("PLMNwAcT", 5)):
    lines += [f"select MF/ADF.USIM/EF.{ef}", f"update_binary {P}c8c0"]   # first record only; rest unchanged
lines += ["select MF/ADF.USIM/EF.LOCI", f"update_binary ffffffff{P}fffeff01",
          "select MF/ADF.USIM/EF.PSLOCI", f"update_binary ffffffffffffff{P}fffeff01",
          "select MF/ADF.USIM/EF.EPSLOCI", f"update_binary 0bf6ffffffffffffffffffff{P}fffe01",
          "select MF/ADF.USIM/EF.SPN",
          'update_binary_decoded \'{"rfu": 0, "hide_in_oplmn": false, "show_in_hplmn": false, "spn": "%s"}\'' % env.get("SPN", "TEST")]
if "--dry-run" in sys.argv:
    print("\n".join(l if not l.startswith(("apdu", "verify_adm")) else "<ADM verify>" for l in lines)); sys.exit()
fd, path = tempfile.mkstemp(suffix=".pysh"); os.write(fd, ("\n".join(lines) + "\n").encode()); os.close(fd)
try:
    r = subprocess.run([sys.executable, "pySim-shell.py", "-p", "0", "--noprompt", "--script", path], capture_output=True, text=True)
    print("\n".join(l for l in r.stdout.splitlines() if "0020000A08" not in l and not l.startswith("INFO")))
finally:
    subprocess.run(["shred", "-u", path])
