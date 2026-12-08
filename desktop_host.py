"""Native Windows host for a local app. Also shipped with the Finances app."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import html
import json
import logging
import os
from pathlib import Path
import secrets
import socket
import sys
import threading
import time
from urllib.request import Request, ProxyHandler, build_opener


class Instance:
    """Hold an OS lock and forward subsequent shortcut clicks to this window."""

    def __init__(self, data):
        self.data = Path(data)
        self.data.mkdir(parents=True, exist_ok=True)
        self.handle = None
        self.server = None
        self.window = None
        self.token = secrets.token_urlsafe(32)
        self.info = self.data / 'desktop-instance.json'

    def acquire(self):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            handle = (self.data / '.desktop.lock').open('a+b')
            if handle.tell() == 0:
                handle.write(b'0')
                handle.flush()
            handle.seek(0)
            try:
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                handle.close()
            else:
                self.handle = handle
                return True
            try:
                info = json.loads(self.info.read_text(encoding='utf-8'))
                request = Request(f"http://127.0.0.1:{int(info['port'])}/activate",
                                  data=b'', headers={'X-Desktop-Token': info['token']})
                with build_opener(ProxyHandler({})).open(request, timeout=.5) as response:
                    if response.status == 204:
                        return False
            except (OSError, ValueError, KeyError):
                pass
            # The old window may be finishing shutdown; retry the lock as well
            # as its activation endpoint so an immediate reopen starts normally.
            time.sleep(.1)
        raise RuntimeError('The other app window is still starting. Please try again shortly.')

    def attach(self, window):
        self.window = window
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.path != '/activate' or not hmac.compare_digest(
                    self.headers.get('X-Desktop-Token', ''), owner.token
                ):
                    self.send_error(403)
                    return
                owner.window.restore()
                owner.window.show()
                self.send_response(204)
                self.end_headers()

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.info.write_text(json.dumps({'pid': os.getpid(), 'port': self.server.server_port,
                                         'token': self.token}), encoding='utf-8')

    def close(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        if self.handle:
            self.info.unlink(missing_ok=True)
            self.handle.close()
            self.handle = None


def wait_ready(url, thread, timeout=40):
    """Avoid Windows' slow failed-HTTP retries before the listener binds."""
    from urllib.parse import urlsplit
    address = urlsplit(url)
    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not thread.is_alive():
            raise RuntimeError('The local app stopped during startup. See desktop.log.')
        try:
            with socket.create_connection((address.hostname, address.port), timeout=.1):
                pass
            with opener.open(url, timeout=.5) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(.05)
    raise RuntimeError('The local app did not finish starting. See desktop.log.')


@contextmanager
def desktop_log(data):
    """pythonw has no console streams. Keep errors available without a terminal."""
    with (Path(data) / 'desktop.log').open('a', encoding='utf-8', buffering=1) as log:
        previous = sys.stdout, sys.stderr
        sys.stdout = sys.stderr = log
        handler = logging.StreamHandler(log)
        logging.getLogger().addHandler(handler)
        try:
            yield
        finally:
            logging.getLogger().removeHandler(handler)
            sys.stdout, sys.stderr = previous


def run_desktop(title, data, icon, serve, default_port, ready_script):
    """Own the native window and backend in one pythonw process, with no browser."""
    parser = argparse.ArgumentParser(description=f'{title} desktop app')
    parser.add_argument('--port', type=int, default=default_port)
    parser.add_argument('--verify-launch', action='store_true', help='Check the real window and exit')
    parser.add_argument('--verify-timeout', type=float, default=35)
    args = parser.parse_args()
    started = time.perf_counter()
    data = Path(data).resolve()
    instance = Instance(data)
    if not instance.acquire():
        return 0
    try:
        with desktop_log(data):
            import webview
            # Each app has a stable Windows identity and its own persistent profile.
            if os.name == 'nt':
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                    'Ajla.' + title.replace(' ', '') + '.Desktop')
            webview.settings['ALLOW_DOWNLOADS'] = True
            webview.settings['ALLOW_FILE_URLS'] = False
            window = webview.create_window(
                title, html=f'<!doctype html><html><body style="margin:0;background:#f5f6f8;'
                f'color:#293343;font:16px system-ui;display:grid;place-items:center;height:100vh">'
                f'<div>{html.escape(title)}</div></body></html>',
                width=1440, height=960, min_size=(900, 600), maximized=True,
                text_select=True, zoomable=True, background_color='#F5F6F8')
            closed = threading.Event()
            backend = []
            failure = []
            timings = {'pid': os.getpid(), 'renderer': 'edgechromium'}

            def shown():
                timings['window_seconds'] = round(time.perf_counter() - started, 3)

            def loaded():
                if not backend or closed.is_set():
                    return
                # Check the application, not just the first loading document.
                try:
                    if not window.get_current_url().startswith(backend[0].url):
                        return
                    timings['page_seconds'] = round(time.perf_counter() - started, 3)
                except Exception:
                    logging.exception('Could not inspect the loaded app')

            def start_backend():
                try:
                    service = serve(args.port)
                    backend.append(service)
                    if closed.is_set():
                        service.close()
                        return
                    timings['backend_seconds'] = round(time.perf_counter() - started, 3)
                    window.load_url(getattr(service, 'start_url', service.url))
                    if args.verify_launch:
                        deadline = time.monotonic() + args.verify_timeout
                        while not closed.is_set() and time.monotonic() < deadline:
                            try:
                                result = window.evaluate_js(ready_script)
                                if result:
                                    timings['ready_seconds'] = round(time.perf_counter() - started, 3)
                                    timings['verification'] = result
                                    (data / 'desktop-verification.json').write_text(
                                        json.dumps(timings, indent=2), encoding='utf-8')
                                    window.destroy()
                                    return
                            except Exception:
                                pass
                            time.sleep(.1)
                        if not closed.is_set():
                            raise RuntimeError('The desktop page did not finish loading during verification.')
                except Exception as error:
                    logging.exception('%s desktop startup failed', title)
                    failure.append(str(error))
                    if not closed.is_set():
                        window.load_html('<h2>Could not open ' + html.escape(title) + '</h2><p>'
                                         + html.escape(str(error)) + '</p>')
                        if args.verify_launch:
                            window.destroy()

            window.events.shown += shown
            window.events.loaded += loaded
            window.events.closed += closed.set
            worker = threading.Thread(target=start_backend, name='desktop-backend', daemon=True)
            # Start app imports/migrations in parallel with the native window runtime.
            worker.start()
            try:
                webview.start(lambda: instance.attach(window), gui='edgechromium',
                              private_mode=False, storage_path=str(data / 'desktop-profile'),
                              icon=str(icon), debug=False)
            finally:
                closed.set()
                worker.join(timeout=45)
                for service in backend:
                    service.close()
                timings['closed_seconds'] = round(time.perf_counter() - started, 3)
                (data / 'desktop-startup.json').write_text(json.dumps(timings, indent=2), encoding='utf-8')
            return 1 if failure else 0
    finally:
        instance.close()
