"""A real browser must release its connection even with all close POSTs lost."""
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.browser_lifetime import BrowserLifetime, browser_config


def test_chrome_disconnect_without_beacon(tmp_path):
    chrome = Path(os.environ.get('PROGRAMFILES', 'C:/Program Files')) / 'Google/Chrome/Application/chrome.exe'
    if not chrome.exists():
        pytest.skip('Chrome is not installed')
    source = (Path(__file__).resolve().parents[2] / 'frontend/static/browser-lifetime.js').read_bytes()
    with BrowserLifetime(grace=1) as lifetime:
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == '/config':
                    body = json.dumps(browser_config('/lease')).encode()
                    content_type = 'application/json'
                elif self.path == '/lifetime.js':
                    body, content_type = source, 'application/javascript'
                else:
                    body = b'''<!doctype html><script>
                      const nativeFetch = window.fetch.bind(window);
                      window.fetch = (url, options) => options?.method
                        ? Promise.resolve({ok:true}) : nativeFetch(url, options);
                      navigator.sendBeacon = () => false;
                      </script><script defer src="/lifetime.js" data-browser-config="/config"></script>'''
                    content_type = 'text/html'
                self.send_response(200)
                self.send_header('Content-Type', content_type)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with (tmp_path / 'chrome.log').open('w') as log:
                browser = subprocess.Popen([str(chrome), '--headless', '--disable-gpu', '--no-first-run',
                    '--no-default-browser-check', f'--user-data-dir={tmp_path / "profile"}',
                    '--dump-dom', '--timeout=5000', f'http://127.0.0.1:{server.server_port}/'],
                    stdout=log, stderr=log)
                try:
                    deadline = time.monotonic() + 20
                    while not lifetime.leases.armed and time.monotonic() < deadline:
                        time.sleep(.05)
                    assert lifetime.leases.armed, (tmp_path / 'chrome.log').read_text(errors='replace')
                    browser.wait(timeout=20)
                    deadline = time.monotonic() + 8
                    while not lifetime.should_stop() and time.monotonic() < deadline:
                        time.sleep(.05)
                    assert lifetime.should_stop(), 'Chrome exited but its tab still owns the server'
                finally:
                    if browser.poll() is None:
                        browser.terminate()
                        browser.wait(timeout=10)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
