import json
from urllib.request import Request, urlopen
import time
from urllib.parse import urlencode
from app.browser_lifetime import BrowserLeases, BrowserLifetime, browser_config, relay_browser


def test_last_tab_grace_refresh_and_multiple_tabs():
    now = [0.0]
    leases = BrowserLeases(clock=lambda:now[0])
    assert not leases.should_stop()  # Starting without a browser is allowed.
    leases.update('one','open'); leases.update('two','open')
    leases.update('one','close'); now[0] = 20
    assert not leases.should_stop()
    leases.update('two','close'); now[0] = 27
    assert not leases.should_stop()
    leases.update('refresh','open'); now[0] = 40
    assert not leases.should_stop()
    leases.update('refresh','close'); now[0] = 48
    assert leases.should_stop()


def test_late_heartbeats_do_not_resurrect_closed_tabs_and_crash_timeout():
    now = [0.0]
    leases = BrowserLeases(clock=lambda:now[0], stale=600)
    leases.update('one','open'); leases.update('one','close'); leases.update('one','pulse')
    now[0] = 8
    assert leases.should_stop()
    leases = BrowserLeases(clock=lambda:now[0], stale=600)
    leases.update('crashed','open'); now[0] = 607
    assert not leases.should_stop()
    now[0] = 608; assert not leases.should_stop()
    now[0] = 616; assert leases.should_stop()


def test_monitor_authenticated_relay_and_keep_running(monkeypatch):
    monkeypatch.delenv('LOCAL_BROWSER_MONITOR',raising=False)
    monkeypatch.delenv('LOCAL_BROWSER_TOKEN',raising=False)
    assert not browser_config('/lease')['enabled']
    with BrowserLifetime(grace=0) as lifetime:
        config = browser_config('/lease')
        assert config['enabled']
        assert relay_browser({'token':'invalid','tab':'one','action':'close'}) == 403
        assert not lifetime.should_stop()
        assert relay_browser({'token':config['token'],'tab':'one','action':'open'}) == 204
        assert not lifetime.should_stop()
        assert relay_browser({'token':config['token'],'tab':'one','action':'close'}) == 204
        assert lifetime.should_stop()
    assert not browser_config('/lease')['enabled']
    with BrowserLifetime(enabled=False) as lifetime:
        assert not lifetime.should_stop()
        assert not browser_config('/lease')['enabled']



def test_fastapi_routes_are_token_protected_and_bounded(client):
    assert not client.get('/api/__browser/config').json()['enabled']
    with BrowserLifetime(grace=0) as lifetime:
        config=client.get('/api/__browser/config').json()
        assert config['enabled']
        assert client.post('/api/__browser/lease',json={'token':'wrong'}).status_code==403
        assert client.post('/api/__browser/lease',json={'token':config['token'],'tab':'one','action':'open'}).status_code==204
        assert client.post('/api/__browser/lease',json={'token':config['token'],'tab':'one','action':'close'}).status_code==204
        assert lifetime.should_stop()
        assert client.post('/api/__browser/lease',content=b'x'*1025).status_code==400


def test_never_opened_browser_does_not_leave_launcher_running():
    now = [0.0]
    leases = BrowserLeases(clock=lambda:now[0], startup_timeout=120)
    now[0] = 119
    assert not leases.should_stop()
    now[0] = 120
    assert leases.should_stop()


def test_shortcut_reopen_extends_grace_without_creating_ghost_tab():
    now = [0.0]
    leases = BrowserLeases(clock=lambda:now[0])
    leases.update('tab', 'open')
    leases.update('tab', 'close')
    now[0] = 7
    leases.update('launcher', 'launch')
    now[0] = 8
    assert not leases.should_stop()
    now[0] = 15
    assert leases.should_stop()
    assert not leases.tabs


def test_connection_loss_releases_tab_without_close_beacon():
    with BrowserLifetime(grace=0) as lifetime:
        config = browser_config('/lease')
        address = config['stream'] + '?' + urlencode({'token':config['token'], 'tab':'lost-browser'})
        response = urlopen(address, timeout=4)
        assert response.headers['Content-Type'] == 'text/event-stream'
        assert response.readline() == b'data: alive\n'
        assert not lifetime.should_stop()
        response.close()
        deadline = time.monotonic() + 6
        while not lifetime.should_stop() and time.monotonic() < deadline:
            time.sleep(.05)
        assert lifetime.should_stop()
