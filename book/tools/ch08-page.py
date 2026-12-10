#!/usr/bin/env python3
"""Human-started, uncached HTTP page for a Chapter 8 mobile-data check.

Run on the core host. Does not start a modem, contact a core database, read a
credential file or log client identities. The browser test still needs a human.
"""
import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress


class Page(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/':
            self.send_error(404)
            return
        stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
        body = (f'<!doctype html><html lang="en"><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                '<title>Testbed mobile-data check</title>'
                '<h1>Testbed mobile-data check</h1>'
                f'<p>Fresh response generated at {stamp}.</p>'
                '<p>Reload and confirm a new server request with Wi-Fi disabled.</p>'
                '<p>This page proves access to this core host, not Internet reachability.</p>'
                '</html>').encode()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        print('PASS: GET / served; correlate this request with the phone reload', flush=True)

    def log_message(self, format, *args):
        pass  # Do not retain client IPs or arbitrary request strings.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bind', required=True, type=ipaddress.IPv4Address)
    parser.add_argument('--port', type=int, default=8088)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('use an unprivileged TCP port between 1024 and 65535')
    with ThreadingHTTPServer((str(args.bind), args.port), Page) as server:
        print(f'READY: HTTP test page on {args.bind}:{args.port}; stop with Ctrl+C', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print('Stopped HTTP test page', flush=True)


if __name__ == '__main__':
    main()
