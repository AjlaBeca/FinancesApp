"""Exercise the desktop's single-process API/static host with disposable data."""
import os
from pathlib import Path
import subprocess
import sys


def test_desktop_serves_ui_api_and_releases_its_port(tmp_path):
    root = Path(__file__).resolve().parents[2]
    env = dict(os.environ, DATABASE_URL='sqlite:///' + (tmp_path/'desktop.db').as_posix(),
               PYTHONDONTWRITEBYTECODE='1')
    code = r"""
import json, re, socket
from urllib.request import urlopen
from desktop import FinancesService
for _ in range(2):
    service = FinancesService(0)
    port = int(service.url.rsplit(':',1)[1])
    try:
        assert service.start_url.startswith(service.url + '/?build=')
        with urlopen(service.start_url, timeout=5) as response:
            assert response.headers['Cache-Control'] == 'no-store'
            document = response.read()
        modules = re.findall(rb'<link href="(/_app/immutable/[^"]+)" rel="modulepreload">', document)
        assert modules
        for module in modules:
            with urlopen(service.url + module.decode(), timeout=5) as response:
                assert response.status == 200
        with urlopen(service.url+'/api/bootstrap', timeout=5) as response:
            assert 'household' in json.load(response)
        with urlopen(service.url+'/api/__browser/config', timeout=5) as response:
            assert json.load(response)['enabled'] is False
        with urlopen(service.url+'/icon.svg', timeout=5) as response:
            assert b'<svg' in response.read()
    finally:
        service.close()
    assert not service.thread.is_alive()
    with socket.socket() as connection:
        connection.settimeout(.1)
        assert connection.connect_ex(('127.0.0.1',port)) != 0
"""
    subprocess.run([sys.executable,'-c',code], cwd=root, env=env, check=True, timeout=45)
