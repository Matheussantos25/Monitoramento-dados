"""Loopback-only mock for exercising the exact Pages REST adapter in a browser."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from uuid import uuid4
import json
import os
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from demo_data import sample_records
os.chdir(Path(__file__).resolve().parents[1]/'.local/demo')
db = dict(treinos=sample_records())


class Handler(SimpleHTTPRequestHandler):
    def request_api(self):
        if self.headers.get('Authorization') != 'Bearer local-only':
            return self.send_error(403)
        url = urlsplit(self.path)
        rows = db.setdefault(url.path.rsplit('/',1)[-1], [])
        q = parse_qs(url.query)
        if self.command == 'GET':
            start = int(q.get('offset',['0'])[0])
            data = rows[start:start+int(q.get('limit',['500'])[0])]
        else:
            data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if not isinstance(data,list): data = [data]
            for row in data:
                row.setdefault('id', len(rows)+1 if rows is db['treinos'] else str(uuid4()))
                row.setdefault('revision', 1)
                rows.append(row)
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/work': self.path = '/work.html'
        if self.path == '/api/session':
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.end_headers()
            self.wfile.write(b'{"owner":true,"user":{"id":"demo","email":"demo@example.test","created_at":"2020-01-01"}}')
            return
        if self.path.startswith('/rest/v1/'): return self.request_api()
        super().do_GET()

    do_POST = request_api

ThreadingHTTPServer(('127.0.0.1', 8529), Handler).serve_forever()
