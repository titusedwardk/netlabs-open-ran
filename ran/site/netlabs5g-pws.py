#!/usr/bin/env python3
"""netLabs!UG-5G site agent for cell broadcast: fetch this site's broadcast text from the Ops dashboard and write the
file the gNB reads (MACRLC pws_file, OAI netlabs-cell-broadcast build: SIB8 CMAS).

  netlabs5g-pws.py [--ops http://10.10.0.245] [--site NAME] [--out /var/lib/netlabs5g/pws.conf] [--once]
  netlabs5g-pws.py --selftest

Every minute: GET <ops>/api/pws/<site> -> CB-Data (TS 23.041 9.4.2.2.5: page count, then 82-octet pages each followed by
a length octet) in GSM 7-bit (DCS 0x0F, 93 characters per page) or UCS-2 (DCS 0x48, 41 characters per page), at most
3 pages; serial number = geographical scope 'cell wide, normal' | message code | update number. The file is replaced
atomically and only when its content changes; when the dashboard is unreachable the last file stays as it is.
Standard library only.
"""
import argparse, json, os, sys, time, urllib.request

GSM7 = ("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
        "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
GSM7_EXT = {"\f": 0x0A, "^": 0x14, "{": 0x28, "}": 0x29, "\\": 0x2F, "[": 0x3C, "~": 0x3D, "]": 0x3E, "|": 0x40, "€": 0x65}
IDX = {c: i for i, c in enumerate(GSM7)}
PAGE = 82
MAX_PAGES = 3


def septets(text):
    out = []
    for ch in text:
        if ch in IDX:
            out.append(IDX[ch])
        elif ch in GSM7_EXT:
            out += [0x1B, GSM7_EXT[ch]]
        else:
            return None
    return out


def pack7(sp):
    v = 0
    for i, s in enumerate(sp):
        v |= s << (7 * i)
    return v.to_bytes((len(sp) * 7 + 7) // 8, "little") if sp else b""


def cb_data(text):
    """-> (dcs, CB-Data bytes, characters actually sent)."""
    sp = septets(text)
    pages = []
    if sp is not None:
        dcs, per = 0x0F, 93                                 # GSM 7-bit default alphabet, language unspecified
        sp = sp[:per * MAX_PAGES]
        if len(sp) > 1 and sp[-1] == 0x1B:
            sp = sp[:-1]
        for k in range(0, max(len(sp), 1), per):
            chunk = sp[k:k + per]
            if chunk and chunk[-1] == 0x1B and k + per < len(sp):   # never split an escape sequence
                chunk = chunk[:-1]
            used = pack7(chunk)
            pad = pack7(chunk + [0x0D] * (per - len(chunk)))[:PAGE]  # unused part padded with CR, as the spec suggests
            pages.append(used + pad[len(used):] + bytes([len(used)]))
        sent = len(sp)
    else:
        dcs = 0x48                                          # UCS-2
        u = text.encode("utf-16-be")[:PAGE * MAX_PAGES]
        if len(u) % 2:
            u = u[:-1]
        for k in range(0, max(len(u), 2), PAGE):
            chunk = u[k:k + PAGE]
            if len(chunk) == PAGE and 0xD8 <= chunk[-2] <= 0xDB:  # keep surrogate pairs on one page
                chunk = chunk[:-2]
            pages.append(chunk + b"\x00" * (PAGE - len(chunk)) + bytes([len(chunk)]))
        sent = len(u) // 2
    return dcs, bytes([len(pages)]) + b"".join(pages), sent


def serial16(api_serial):
    """Ops /api/pws serial (message code << 2 | text hash) -> 16-bit serial number (GS = 3, cell wide, normal display)."""
    code, upd = (api_serial >> 2) & 0x3FF, api_serial & 0x3
    return (3 << 14) | (code << 4) | upd


def render(j):
    if not j or not j.get("enabled") or not j.get("text"):
        return "enabled=0\n"
    dcs, cb, _ = cb_data(j["text"])
    return (f"enabled=1\nmessage_identifier={int(j['message_identifier'])}\nserial_number={serial16(int(j['serial']))}\n"
            f"data_coding_scheme={dcs:02X}\ncb_data={cb.hex().upper()}\n# site {j.get('site')}: {j['text'][:80]}\n")


def write_atomic(path, content):
    try:
        if open(path).read() == content:
            return False
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(content)
    os.replace(tmp, path)
    return True


def site_name():
    for f in ("/etc/netlabs5g/site.env", "/etc/netlabs5g/local.env"):
        try:
            for line in open(f):
                if line.startswith("SITE_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
        except OSError:
            pass
    return os.uname().nodename


def selftest():
    import unittest

    class T(unittest.TestCase):
        def unpack(self, b, n):
            v = int.from_bytes(b, "little")
            return "".join(GSM7[(v >> (7 * k)) & 0x7F] for k in range(n))

        def test_gsm7_two_pages(self):
            text = "netLabs!UG 5G testbed: " + "x" * 120
            dcs, cb, sent = cb_data(text)
            self.assertEqual((dcs, cb[0], len(cb)), (0x0F, 2, 1 + 2 * 83))
            p1, p2 = cb[1:84], cb[84:167]
            self.assertEqual(p1[-1], 82)                          # full page: 93 septets in 82 octets
            n2 = len(text) - 93
            self.assertEqual(p2[-1], (n2 * 7 + 7) // 8)
            self.assertEqual(self.unpack(p1[:82], 93) + self.unpack(p2[:p2[-1]], n2), text)

        def test_ucs2_and_cap(self):
            dcs, cb, sent = cb_data("Karibu 👋 " * 30)
            self.assertEqual((dcs, cb[0]), (0x48, 3))
            self.assertLessEqual(sent, 123)
            self.assertEqual(len(cb), 1 + 3 * 83)

        def test_render_and_serial(self):
            s = render({"enabled": True, "message_identifier": 4381, "serial": 739 * 4 + 2, "text": "hello", "site": "x"})
            self.assertIn("message_identifier=4381", s)
            self.assertIn(f"serial_number={(3 << 14) | (739 << 4) | 2}", s)
            self.assertEqual(render({"enabled": False}), "enabled=0\n")

    r = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(T))
    sys.exit(0 if r.wasSuccessful() else 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ops", default=os.environ.get("NETLABS5G_OPS", "http://10.10.0.245"))
    ap.add_argument("--site", default="")
    ap.add_argument("--out", default="/var/lib/netlabs5g/pws.conf")
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    site = a.site or site_name()
    print(f"netlabs5g-pws: site {site}, {a.ops}/api/pws/{site} -> {a.out}", flush=True)
    while True:
        try:
            j = json.load(urllib.request.urlopen(f"{a.ops}/api/pws/{site}", timeout=10))
            content = render(j)
            if write_atomic(a.out, content):
                print(time.strftime("%H:%M:%S"), "updated:", content.splitlines()[0],
                      f"id {j.get('message_identifier')}, {len(j.get('text', ''))} chars" if j.get("enabled") else "", flush=True)
        except Exception as e:
            print(time.strftime("%H:%M:%S"), "dashboard unreachable, keeping the last file:", repr(e), flush=True)
        if a.once:
            return
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
