/* Closing the last document releases its launcher; navigation has a grace period. */
(() => {
  const script = document.querySelector('script[data-browser-config]');
  if (!script) return;
  let config, stream, retry, tab = crypto.randomUUID(), closed = false, generation = 0;
  async function send(action, unload = false) {
    if (!config?.enabled) return;
    const body = JSON.stringify({token:config.token, tab, action});
    if (unload && navigator.sendBeacon?.(config.endpoint, new Blob([body],{type:'application/json'}))) return;
    try { await fetch(config.endpoint, {method:'POST', body, headers:{'Content-Type':'application/json'}, keepalive:unload, cache:'no-store'}); } catch { /* Reloading the backend must not disturb the page. */ }
  }
  async function connect() {
    const current = ++generation;
    try {
      const response = await fetch(script.dataset.browserConfig,{cache:'no-store'});
      if (!response.ok || current !== generation || closed) return;
      const settings = await response.json();
      if (current !== generation || closed) return;
      config = settings;
      await send('open');
      if (current !== generation || closed || !config.enabled || !config.stream || !window.EventSource) return;
      stream?.close();
      const connection = new EventSource(`${config.stream}?token=${encodeURIComponent(config.token)}&tab=${encodeURIComponent(tab)}`);
      stream = connection;
      connection.onerror = () => {
        connection.close();
        if (stream !== connection || closed) return;
        stream = null;
        send('close');
        tab = crypto.randomUUID();
        config = null;
        clearTimeout(retry);
        retry = setTimeout(connect, 1000);
      };
    } catch { /* Retry after a source reload. */ }
  }
  window.addEventListener('pagehide', () => {
    closed = true; generation++; clearTimeout(retry);
    stream?.close(); stream = null;
    send('close',true);
  });
  window.addEventListener('pageshow', event => {
    if (event.persisted) { tab = crypto.randomUUID(); closed = false; connect(); }
  });
  document.addEventListener('visibilitychange', () => { if (!document.hidden && !closed) send('pulse'); });
  setInterval(() => { if (!closed) { if (config?.enabled) send('pulse'); else connect(); } },15000);
  connect();
})();
