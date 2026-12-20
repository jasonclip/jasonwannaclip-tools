from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .ledger import connect, report
from .subtitles import STYLES

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Jasonwannaclip Tools</title>
<style>
body{font-family:system-ui,sans-serif;background:#0f1115;color:#e8eaf0;margin:0;padding:24px}
h1{font-size:28px;margin:0 0 4px}.sub{color:#9aa3b2;margin-bottom:24px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}
.card{background:#171b22;border:1px solid #262c38;border-radius:14px;padding:18px}
.card h2{font-size:16px;margin:0 0 10px}.big{font-size:30px;font-weight:700}
code{background:#0b0d11;padding:2px 6px;border-radius:6px;color:#ffd60a}
li{margin:6px 0;color:#c6ccd8}
</style></head><body>
<h1>🎬 Jasonwannaclip Tools</h1>
<div class="sub">Clipper toolkit dashboard — production, captions, ledger, warm-up.</div>
<div class="grid">
<div class="card"><h2>Estimated earnings</h2><div class="big" id="earnings">…</div>
<div id="clips"></div></div>
<div class="card"><h2>Warm-up</h2><div id="warmup">Loading…</div></div>
<div class="card"><h2>Caption styles</h2><ul id="styles"></ul></div>
<div class="card"><h2>Quick commands</h2><ul>
<li><code>clipper make footage.mp4 --limit 3</code></li>
<li><code>clipper render in.mp4 --out clip.mp4 --mode blur</code></li>
<li><code>clipper highlights transcript.json</code></li>
<li><code>clipper report</code></li></ul></div>
</div>
<script>
fetch('/api/report').then(r=>r.json()).then(d=>{
 document.getElementById('earnings').textContent='$'+d.total_estimated_earnings.toFixed(2);
 document.getElementById('clips').textContent=d.clips.length+' clips tracked';
 document.getElementById('warmup').innerHTML=d.warmup.length?
  d.warmup.map(w=>`${w.account} (${w.platform}): ${w.sessions} sessions, ${w.minutes} min, best feed ${w.best_feed_in_niche??'-'}/${w.feed_total??'-'}`).join('<br>')
  :'No warm-up sessions logged yet.';
});
fetch('/api/styles').then(r=>r.json()).then(d=>{
 document.getElementById('styles').innerHTML=d.map(s=>`<li><code>${s}</code></li>`).join('');
});
</script></body></html>"""


def serve(host: str = "127.0.0.1", port: int = 8765, db: str = "clipper.db") -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - http.server API
            path = urlparse(self.path).path
            if path == "/api/report":
                body = json.dumps(report(connect(db))).encode()
                content_type = "application/json"
            elif path == "/api/styles":
                body = json.dumps(sorted(STYLES)).encode()
                content_type = "application/json"
            elif path == "/api/health":
                body = b'{"ok": true, "service": "jasonwannaclip-tools"}'
                content_type = "application/json"
            else:
                body = PAGE.encode()
                content_type = "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args) -> None:
            pass

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Jasonwannaclip Tools dashboard: http://{host}:{port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
