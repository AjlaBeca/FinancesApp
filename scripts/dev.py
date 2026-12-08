"""Run both servers without requiring PowerShell script permissions."""
import argparse
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / 'frontend'


def stop(process):
    if process.poll() is not None:
        return
    if os.name == 'nt':
        subprocess.run(['taskkill', '/PID', str(process.pid), '/T', '/F'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--keep-running', action='store_true', help='Keep servers running after closing the browser')
    parser.add_argument('--production', action='store_true', help='Serve the built frontend without source reload')
    parser.add_argument('--port', type=int, help='Frontend port (default: 5173 dev, 3000 production)')
    parser.add_argument('--api-port', type=int, default=8000, help='Backend port')
    args = parser.parse_args()
    os.chdir(ROOT)
    frontend_port = args.port or (3000 if args.production else 5173)
    for port in (args.api_port, frontend_port):
        with socket.socket() as connection:
            connection.settimeout(0.1)
            if connection.connect_ex(('127.0.0.1', port)) == 0:
                print(f'Port {port} is already in use. Stop the existing server with Ctrl+C first.', flush=True)
                return 1
    if args.production and not (FRONTEND / 'build/index.js').is_file():
        raise RuntimeError('Run npm.cmd --prefix frontend run build first.')
    if not args.production and not (FRONTEND / 'node_modules/vite/bin/vite.js').is_file():
        raise RuntimeError('Frontend dependencies are missing. Run npm.cmd --prefix frontend ci first.')
    node = shutil.which('node')
    if not node:
        raise RuntimeError('Node.js is missing from PATH.')
    # Normal startup migrates once in the API lifespan before accepting requests.
    if args.demo:
        subprocess.run([sys.executable, '-m', 'alembic', '-c', 'backend/alembic.ini', 'upgrade', 'head'], check=True)
        subprocess.run([sys.executable, '-m', 'app.seed'], cwd=ROOT / 'backend', check=True)
    processes = []
    sys.path.insert(0, str(ROOT / 'backend'))
    from app.browser_lifetime import BrowserLifetime
    lifetime = BrowserLifetime(enabled=not args.keep_running)
    options = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {}
    try:
        lifetime.__enter__()
        backend = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--app-dir', 'backend',
                                    '--host', '127.0.0.1', '--port', str(args.api_port),
                                    *([] if args.production else ['--reload', '--reload-dir', 'backend/app',
                                    '--reload-dir', 'backend/migrations'])], **options)
        processes.append(backend)
        environment = os.environ.copy()
        environment['BACKEND_URL'] = f'http://127.0.0.1:{args.api_port}'
        if args.production:
            environment.update(HOST='127.0.0.1', PORT=str(frontend_port), ORIGIN=f'http://127.0.0.1:{frontend_port}')
            frontend = subprocess.Popen([node, str(FRONTEND / 'build/index.js')], cwd=FRONTEND, env=environment, **options)
        else:
            frontend = subprocess.Popen([node, str(FRONTEND / 'node_modules/vite/bin/vite.js'),
                                         '--host', '127.0.0.1', '--port', str(frontend_port), '--strictPort'], cwd=FRONTEND, env=environment, **options)
        processes.append(frontend)
        # Start both independent servers together; only report ready after the API
        # has completed migrations and the frontend is still running.
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if any(process.poll() is not None for process in processes):
                raise RuntimeError('A server stopped during startup. See the error above.')
            try:
                # Failed localhost HTTP connections can stall on Windows. Probe
                # the socket first so readiness checks stay quick before bind.
                with socket.create_connection(('127.0.0.1', args.api_port), timeout=0.1):
                    pass
                with urllib.request.urlopen(f'http://127.0.0.1:{args.api_port}/api/health', timeout=0.5) as response:
                    if response.status == 200:
                        break
            except OSError:
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError('The backend did not become ready in time.')
        print(f'\nFinances: http://127.0.0.1:{frontend_port} — Ctrl+C stops both servers.\n', flush=True)
        while all(p.poll() is None for p in processes):
            if lifetime.should_stop():
                print('Last browser tab closed. Stopping Finances...', flush=True)
                return 0
            time.sleep(0.3)
        return next((p.returncode for p in processes if p.poll() is not None), 1) or 0
    except KeyboardInterrupt:
        print('\nStopping Finances…', flush=True)
        return 0
    finally:
        for process in reversed(processes):
            stop(process)
        if hasattr(lifetime, 'previous'): lifetime.__exit__(None, None, None)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
