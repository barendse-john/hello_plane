// Small service worker so the tablet app can be installed. It always uses the network (live data),
// and only shows a simple "no connection" page when the network is gone.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  if (e.request.mode !== "navigate") return;
  e.respondWith(fetch(e.request).catch(() => new Response(
    `<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
     <body style="font-family:system-ui;background:#0f1e33;color:#fff;display:grid;place-items:center;height:100vh;margin:0">
     <div style="text-align:center"><h2>No connection</h2><p>RDS can't reach the server. Check the Wi-Fi and try again.</p>
     <button onclick="location.reload()" style="font-size:18px;padding:12px 24px;border-radius:10px;border:0">Try again</button></div>`,
    { headers: { "Content-Type": "text/html" } })));
});
