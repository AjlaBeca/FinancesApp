"""Finances desktop: native window, static Svelte UI and one Python backend."""
import os
from pathlib import Path
import socket
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / 'frontend'
ASSETS = FRONTEND / 'desktop-build'
FROZEN = getattr(sys, 'frozen', False)


def desktop_data_dir():
    override = os.environ.get('TOGETHER_DESKTOP_DATA')
    if override:
        return Path(override).resolve()
    if FROZEN:
        return Path(os.environ['LOCALAPPDATA']) / 'Finances'
    return ROOT / 'backend/data'


def create_desktop_app():
    from fastapi.staticfiles import StaticFiles
    from app.main import app

    class DesktopStaticFiles(StaticFiles):
        async def get_response(self, path, scope):
            response = await super().get_response(path, scope)
            if path in ('.', 'index.html') or response.headers.get('content-type', '').startswith('text/html'):
                response.headers['Cache-Control'] = 'no-store'
            return response

    if not (ASSETS / 'index.html').is_file():
        raise RuntimeError('The desktop interface is missing. Run npm.cmd --prefix frontend run build once.')
    if not any(getattr(route, 'name', '') == 'desktop-interface' for route in app.routes):
        app.mount('/', DesktopStaticFiles(directory=ASSETS, html=True), name='desktop-interface')
    return app


class FinancesService:
    def __init__(self, port):
        for name in ('LOCAL_BROWSER_MONITOR', 'LOCAL_BROWSER_TOKEN'):
            os.environ.pop(name, None)
        sys.path.insert(0, str(ROOT / 'backend'))
        import uvicorn
        from .host import wait_ready
        app = create_desktop_app()
        self.socket = socket.socket()
        self.socket.bind(('127.0.0.1', port))
        self.url = f'http://127.0.0.1:{self.socket.getsockname()[1]}'
        # A new build must bypass HTML cached by earlier versions of the desktop host.
        self.start_url = f"{self.url}/?build={(ASSETS / 'index.html').stat().st_mtime_ns}"
        self.server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port,
                                                  log_config=None, access_log=False))
        self.thread = threading.Thread(target=self.server.run,
                                       kwargs={'sockets':[self.socket]}, daemon=True)
        self.closed = False
        self.thread.start()
        try:
            wait_ready(self.url + '/api/health', self.thread)
        except Exception:
            self.close()
            raise

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.server.should_exit = True
        self.thread.join(timeout=10)
        if self.thread.is_alive():
            self.server.force_exit = True
            self.thread.join(timeout=3)
        self.socket.close()
        from app.database import engine
        engine.dispose()


def main():
    from .host import run_desktop
    data = desktop_data_dir()
    if FROZEN:
        data.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault('DATABASE_URL', f'sqlite:///{(data / "household.db").as_posix()}')
    os.chdir(ROOT)
    return run_desktop('Finances', data, FRONTEND / 'static/together.ico', FinancesService,
                       8051 if FROZEN else 8050,
                       "document.querySelector('.sync-status')?.textContent.includes('All up to date') && "
                       "({title:document.title,heading:document.querySelector('main h1')?.textContent})")


if __name__ == '__main__':
    raise SystemExit(main())
