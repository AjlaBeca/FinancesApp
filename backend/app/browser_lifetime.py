"""Local browser leases owned by the launcher, surviving application reloads."""
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import secrets
import threading
import time
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen


class BrowserLeases:
    def __init__(self, grace=8, stale=600, clock=time.monotonic, startup_timeout=120):
        self.grace, self.stale, self.clock = grace, stale, clock
        self.tabs, self.closed = {}, set()
        self.armed = False
        self.empty_since = None
        self.lock = threading.Lock()
        self.started = clock()
        self.startup_timeout = startup_timeout

    def update(self, tab, action):
        with self.lock:
            now = self.clock()
            if action == 'launch':
                # Give a shortcut click time to open its new tab during shutdown grace.
                if self.empty_since is not None:
                    self.empty_since = now
                return
            self.armed = True
            if action == 'close':
                self.tabs.pop(tab, None)
                self.closed.add(tab)
            elif tab not in self.closed:
                self.tabs[tab] = now
            self._expire(now)

    def _expire(self, now):
        self.tabs = {tab:seen for tab,seen in self.tabs.items() if now-seen < self.stale}
        if self.tabs:
            self.empty_since = None
        elif self.armed and self.empty_since is None:
            self.empty_since = now

    def should_stop(self):
        with self.lock:
            now = self.clock()
            self._expire(now)
            return ((not self.armed and now-self.started >= self.startup_timeout) or
                    (self.empty_since is not None and now-self.empty_since >= self.grace))


class BrowserLifetime:
    def __init__(self, enabled=True, grace=8):
        self.enabled = enabled
        self.leases = BrowserLeases(grace=grace)
        self.token = secrets.token_urlsafe(32)
        self.server = None

    def __enter__(self):
        self.previous = {key:os.environ.get(key) for key in ('LOCAL_BROWSER_MONITOR','LOCAL_BROWSER_TOKEN')}
        if not self.enabled:
            for key in self.previous: os.environ.pop(key, None)
            return self
        owner = self
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                query = parse_qs(urlsplit(self.path).query)
                token = query.get('token',[''])[0]
                tab = query.get('tab',[''])[0]
                if not hmac.compare_digest(token, owner.token) or not 1 <= len(tab) <= 128:
                    self.send_error(403); return
                # Separate from Waitress: open tabs must not consume app workers.
                owner.leases.update(tab, 'open')
                try:
                    self.send_response(200)
                    self.send_header('Content-Type', 'text/event-stream')
                    self.send_header('Cache-Control', 'no-store')
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    while not owner.stopping.wait(1):
                        self.wfile.write(b'data: alive\n\n')
                        self.wfile.flush()
                        owner.leases.update(tab, 'pulse')
                except OSError:
                    pass
                finally:
                    owner.leases.update(tab, 'close')

            def do_POST(self):
                try:
                    length = int(self.headers.get('Content-Length','0'))
                    if not 0 < length <= 1024: raise ValueError()
                    data = json.loads(self.rfile.read(length))
                    valid = hmac.compare_digest(str(data.get('token','')), owner.token)
                    tab, action = data.get('tab'), data.get('action')
                    if not valid or not isinstance(tab,str) or not 1 <= len(tab) <= 128 or action not in ('open','pulse','close','launch'):
                        self.send_error(403); return
                    owner.leases.update(tab, action)
                    self.send_response(204); self.end_headers()
                except (ValueError, TypeError, AttributeError): self.send_error(400)
            def log_message(self, *_): pass
        self.server = ThreadingHTTPServer(('127.0.0.1',0), Handler)
        self.stopping = threading.Event()
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        os.environ['LOCAL_BROWSER_MONITOR'] = f'http://127.0.0.1:{self.server.server_port}/'
        os.environ['LOCAL_BROWSER_TOKEN'] = self.token
        return self

    def should_stop(self):
        return self.enabled and self.leases.should_stop()

    def __exit__(self, *_):
        if self.server:
            self.stopping.set()
            self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=2)
        for key,value in self.previous.items():
            if value is None: os.environ.pop(key,None)
            else: os.environ[key] = value


def browser_config(endpoint):
    token = os.environ.get('LOCAL_BROWSER_TOKEN','')
    return {'enabled':bool(token and os.environ.get('LOCAL_BROWSER_MONITOR')), 'token':token, 'endpoint':endpoint,
            'stream':os.environ.get('LOCAL_BROWSER_MONITOR','')}


def relay_browser(data):
    token, target = os.environ.get('LOCAL_BROWSER_TOKEN',''), os.environ.get('LOCAL_BROWSER_MONITOR','')
    if not token or not target: return 404
    if not isinstance(data,dict) or not hmac.compare_digest(str(data.get('token','')),token): return 403
    raw = json.dumps(data).encode()
    if len(raw)>1024: return 400
    try:
        with urlopen(Request(target, data=raw, headers={'Content-Type':'application/json'}), timeout=2) as response:
            return response.status
    except OSError: return 503
