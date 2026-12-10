#!/usr/bin/env python3
"""Authenticated, read-only backup endpoint. No listing, redirects or arbitrary paths."""
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import shutil

ROOT = Path('/backup')


def allowed_path(root, request_path):
    # Reject escapes, percent encoding, query strings and symlinks at every level.
    if request_path != '/index.json' and not re.fullmatch(
            r'/\d{4}-\d{2}-\d{2}/(?:[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*\.age|manifest\.json)', request_path):
        return None
    path = root
    for part in request_path.lstrip('/').split('/'):
        path = path / part
        if path.is_symlink():
            return None
    return path if path.is_file() else None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.serve(False)

    def do_HEAD(self):
        self.serve(True)

    def serve(self, head):
        self.connection.settimeout(30)
        token = os.environ['MIRROR_TOKEN']
        if not token or not hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + token):
            self.send_error(401)
            return
        path = allowed_path(ROOT, self.path)
        if path is None:
            self.send_error(404)
            return
        try:
            with path.open('rb') as f:
                self.send_response(200)
                self.send_header('Content-Length', str(os.fstat(f.fileno()).st_size))
                self.send_header('Content-Type', 'application/json' if path.suffix == '.json' else 'application/octet-stream')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                if not head:
                    shutil.copyfileobj(f, self.wfile, 64 * 1024)
        except (FileNotFoundError, BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *args):
        pass  # No request headers, URLs or tokens in logs.


if __name__ == '__main__':
    if not os.environ.get('MIRROR_TOKEN'):
        raise SystemExit('MIRROR_TOKEN required')
    ThreadingHTTPServer(('0.0.0.0', 8088), Handler).serve_forever()
