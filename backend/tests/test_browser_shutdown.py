import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from urllib.request import Request, urlopen


def free_port():
    with socket.socket() as connection:
        connection.bind(('127.0.0.1',0))
        return connection.getsockname()[1]


def exercise_shutdown(command, cwd, environment, base, config_path, log_path, ports):
    with log_path.open('w',encoding='utf-8') as log:
        process=subprocess.Popen(command,cwd=cwd,env=environment,stdout=log,stderr=log,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0)
        def request(path, payload=None):
            raw=json.dumps(payload).encode() if payload else None
            with urlopen(Request(base+path,data=raw,headers={'Content-Type':'application/json'}),timeout=2) as response:
                return response.status, response.read()
        try:
            until=time.monotonic()+40
            while time.monotonic()<until:
                try:
                    _,raw=request(config_path)
                    config=json.loads(raw)
                    if config['enabled']: break
                except (OSError,ValueError): pass
                assert process.poll() is None, log_path.read_text(encoding='utf-8')
                time.sleep(.2)
            else: raise AssertionError(log_path.read_text(encoding='utf-8'))
            _,html=request('/')
            assert b'browser-lifetime.js' in html
            def send(tab,action):
                return request(config['endpoint'],{'token':config['token'],'tab':tab,'action':action})[0]
            assert send('first','open')==204
            assert send('second','open')==204
            assert send('first','close')==204
            time.sleep(8.5)
            assert process.poll() is None, 'Closing one of two tabs stopped the app'
            assert send('second','close')==204
            # Simulate an immediate page refresh/navigation within the grace period.
            assert send('refreshed','open')==204
            assert process.poll() is None
            assert send('refreshed','close')==204
            assert process.wait(timeout=20)==0, log_path.read_text(encoding='utf-8')
            for port in ports:
                with socket.socket() as connection:
                    assert connection.connect_ex(('127.0.0.1',port)) != 0, f'Port {port} still listening'
        finally:
            if process.poll() is None:
                process.send_signal(signal.CTRL_BREAK_EVENT if os.name=='nt' else signal.SIGTERM)
                try: process.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    if os.name=='nt':subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    else:process.kill()
                    process.wait(timeout=5)


def test_real_finances_launcher_stops_both_processes(tmp_path):
    root=Path(__file__).resolve().parents[2]
    api_port,front_port=free_port(),free_port()
    environment=os.environ.copy();environment['DATABASE_URL']='sqlite:///'+(tmp_path/'household.sqlite').as_posix()
    exercise_shutdown([sys.executable,'-u',str(root/'scripts/dev.py'),'--production','--api-port',str(api_port),'--port',str(front_port)],root,environment,
        f'http://127.0.0.1:{front_port}','/api/__browser/config',tmp_path/'finances-shutdown.log',[api_port,front_port])

    # Reopen the same workspace and ports after shutdown.
    exercise_shutdown([sys.executable,'-u',str(root/'scripts/dev.py'),'--production','--api-port',str(api_port),'--port',str(front_port)],root,environment,
        f'http://127.0.0.1:{front_port}','/api/__browser/config',tmp_path/'finances-reopened.log',[api_port,front_port])
