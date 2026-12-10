#!/usr/bin/env python3
"""Read-only MongoDB gate for the three book subscribers. Never print keys.

Requires kubectl access, exported lab.env and mongosh in open5gs-mongodb.
Public identifiers travel over stdin, as in cloud/subscribers/provision.py.
The query returns only fixed PASS/STOP messages, never subscriber documents.
"""
import json
import os
import re
import subprocess
import sys


def main():
    env = os.environ
    try:
        expected = [{"label": f"SIM{i}", "imsi": env[f"SIM{i}_IMSI"],
                     "msisdn": env[f"SIM{i}_MSISDN"]} for i in (1, 2, 3)]
        if any(not re.fullmatch(r"\d{15}", s["imsi"]) or
               not re.fullmatch(r"\d+", s["msisdn"]) for s in expected):
            raise ValueError("invalid book subscriber identity")
        if any(len({s[field] for s in expected}) != len(expected)
               for field in ("imsi", "msisdn")):
            raise ValueError("the three test identities and numbers must be distinct")
        sst = int(env["SST"])
        sd = env["SD"]
        if not re.fullmatch(r"[0-9a-fA-F]{6}", sd):
            raise ValueError("SD must have six hexadecimal digits")
        amf = env["SIM_AMF"]
        if not re.fullmatch(r"[0-9a-fA-F]{4}", amf):
            raise ValueError("SIM_AMF must have four hexadecimal digits")
    except (KeyError, ValueError) as error:
        sys.exit(f"STOP: {error}")
    program = """(() => {
const expected = __EXPECTED__;
function require(ok, label) { if (!ok) { print('STOP: ' + label); quit(2); } }
function rate(r, value, unit) {
  // The WebUI may store 1 Gbps as value 1 / unit 3; provision.py uses
  // value 1000000000 / unit 0. Compare the represented rate, not its spelling.
  const expected = value * 1000 ** unit;
  return r && ['downlink', 'uplink'].every(direction => {
    const d = r[direction];
    return d && Number.isFinite(d.value) && d.value >= 0 &&
      Number.isInteger(d.unit) && d.unit >= 0 && d.unit <= 4 &&
      d.value * 1000 ** d.unit === expected;
  });
}
function arp(a, priority, capability, vulnerability) {
  return a && a.priority_level === priority &&
    a.pre_emption_capability === capability && a.pre_emption_vulnerability === vulnerability;
}
for (const e of expected) {
  require(db.subscribers.countDocuments({imsi: e.imsi}) === 1, e.label + ' unique record');
  const d = db.subscribers.findOne({imsi: e.imsi});
  require(d.schema_version === 1 && d.subscriber_status === 0 &&
    d.operator_determined_barring === 0 && Array.isArray(d.msisdn) &&
    d.msisdn.includes(e.msisdn), e.label + ' identity/status');
  require(d.security && /^[0-9a-f]{32}$/i.test(d.security.k || '') &&
    /^[0-9a-f]{32}$/i.test(d.security.opc || '') && d.security.op == null &&
    d.security.amf === __AMF__ && d.security.sqn != null, e.label + ' security structure');
  require(rate(d.ambr, 1000000000, 0), e.label + ' UE AMBR');
  require(Array.isArray(d.slice) && d.slice.length === 1 && d.slice[0].sst === __SST__ &&
    d.slice[0].sd === __SD__ && d.slice[0].default_indicator === true, e.label + ' slice');
  const sessions = d.slice[0].session;
  require(Array.isArray(sessions) && sessions.length === 2, e.label + ' two DNNs');
  for (const [name, qi, priority] of [['internet', 9, 8], ['ims', 5, 1]]) {
    const session = sessions.find(s => s.name === name);
    require(session && session.type === 3 && session.qos && session.qos.index === qi &&
      arp(session.qos.arp, priority, 1, 2) && rate(session.ambr, 1000000000, 0),
      e.label + ' ' + name + ' default QoS');
  }
  const internetPcc = sessions.find(s => s.name === 'internet').pcc_rule;
  require(Array.isArray(internetPcc) && internetPcc.length === 0,
    e.label + ' internet PCC');
  const pcc = sessions.find(s => s.name === 'ims').pcc_rule;
  require(Array.isArray(pcc) && pcc.length === 2, e.label + ' two IMS PCC rules');
  for (const [qi, priority, cap, vul, gbr, mbr] of
       [[1, 2, 2, 1, 128, 128], [2, 4, 2, 2, 1024, 2048]]) {
    const rule = pcc.find(r => r.qos && r.qos.index === qi);
    require(rule && arp(rule.qos.arp, priority, cap, vul) &&
      rate(rule.qos.gbr, gbr, 1) && rate(rule.qos.mbr, mbr, 1) &&
      Array.isArray(rule.flow) && rule.flow.length === 0, e.label + ' IMS PCC 5QI ' + qi);
  }
  print('PASS: ' + e.label + ' identity, security structure, slice, two DNNs and N5 PCC');
}
print('NOT TESTED: SIM key equality, radio attach, user traffic or IMS registration');
})();
"""
    # Replace explicit tokens only; no environment values are executed as code.
    program = program.replace("__EXPECTED__", json.dumps(expected)).replace("__SST__", str(sst))
    program = program.replace("__SD__", json.dumps(sd)).replace("__AMF__", json.dumps(amf))
    try:
        result = subprocess.run([
            "kubectl", "-n", "open5gs", "exec", "-i", "deploy/open5gs-mongodb",
            "-c", "mongodb", "--", "mongosh", "--quiet", "open5gs"
        ], input=program, text=True, timeout=90)
    except (OSError, subprocess.TimeoutExpired):
        sys.exit("STOP: subscriber query unavailable or timed out; inspect cluster access")
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
