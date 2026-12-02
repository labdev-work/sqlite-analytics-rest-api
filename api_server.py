"""Zero-dependency Python + SQLite Analytics REST API & Live Dashboard."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


class AnalyticsStore:
    def __init__(self, db_path: str = ':memory:'):
        self.db = sqlite3.connect(db_path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self._init()

    def _init(self):
        self.db.execute('''
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client TEXT NOT NULL,
                channel TEXT NOT NULL,
                amount INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'paid',
                created_at TEXT NOT NULL
            )
        ''')
        if not self.db.execute('SELECT 1 FROM orders LIMIT 1').fetchone():
            now = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')
            self.db.executemany(
                'INSERT INTO orders (client, channel, amount, status, created_at) VALUES (?,?,?,?,?)',
                [
                    ('ООО Вектор', 'Website', 42000, 'paid', now),
                    ('ИП Смирнов', 'Avito', 18500, 'paid', now),
                    ('ТД Прогресс', 'Telegram', 31000, 'paid', now),
                    ('СтройМаркет', 'Avito', 14000, 'pending', now),
                ],
            )
        self.db.commit()

    def add_order(self, client: str, channel: str, amount: int, status: str = 'paid') -> dict:
        if not client.strip() or amount <= 0:
            raise ValueError('Valid client name and positive amount required')
        now = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')
        cur = self.db.execute(
            'INSERT INTO orders (client, channel, amount, status, created_at) VALUES (?,?,?,?,?)',
            (client.strip()[:80], (channel or 'Website').strip()[:40], int(amount), status, now),
        )
        self.db.commit()
        row = self.db.execute('SELECT * FROM orders WHERE id=?', (cur.lastrowid,)).fetchone()
        return dict(row)

    def list_orders(self, limit: int = 30) -> list[dict]:
        rows = self.db.execute('SELECT * FROM orders ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
        return [dict(r) for r in rows]

    def metrics(self) -> dict:
        row = self.db.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(CASE WHEN status='paid' THEN amount ELSE 0 END),0) AS rev, "
            "COALESCE(AVG(CASE WHEN status='paid' THEN amount END),0) AS avg_check FROM orders"
        ).fetchone()
        by_ch = self.db.execute(
            "SELECT channel, COUNT(*) AS orders, SUM(amount) AS total FROM orders WHERE status='paid' GROUP BY channel ORDER BY total DESC"
        ).fetchall()
        return {
            'total_orders': row['cnt'],
            'paid_revenue': int(row['rev']),
            'avg_check': round(float(row['avg_check'] or 0), 1),
            'by_channel': [dict(r) for r in by_ch],
        }


DASH_HTML = '''<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><title>Analytics API — LabDev</title>
<style>body{font-family:Segoe UI,sans-serif;background:#070b14;color:#f8fafc;margin:0;padding:24px}
.w{max-width:920px;margin:auto}.kpi{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:16px 0}
.c{background:#111c34;border:1px solid #1e3a5f;border-radius:14px;padding:16px}
.c b{font-size:24px;color:#38bdf8;display:block}table{width:100%;border-collapse:collapse;margin-top:14px}
td,th{text-align:left;padding:10px;border-bottom:1px solid #1e293b}
form{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0}input,select,button{padding:9px 12px;border-radius:8px;border:1px solid #334155;background:#1e293b;color:#fff}
button{background:#38bdf8;color:#020617;font-weight:700;border:none;cursor:pointer}</style></head>
<body><div class="w"><h1>SQLite Analytics REST API & Dashboard</h1>
<div class="kpi" id="kpi"></div>
<form id="f"><input id="cl" placeholder="Клиент" required><select id="ch"><option>Website</option><option>Avito</option><option>Telegram</option></select>
<input id="am" type="number" placeholder="Сумма ₽" required><button type="submit">+ Добавить заказ</button></form>
<div class="c"><table><thead><tr><th>#</th><th>Клиент</th><th>Канал</th><th>Сумма</th><th>Статус</th></tr></thead><tbody id="tb"></tbody></table></div></div>
<script>async function load(){const [m,o]=await Promise.all([fetch('/api/metrics').then(r=>r.json()),fetch('/api/orders').then(r=>r.json())]);
kpi.innerHTML=`<div class="c"><b>${m.paid_revenue.toLocaleString('ru-RU')} ₽</b>Выручка</div><div class="c"><b>${m.total_orders}</b>Всего заказов</div><div class="c"><b>${m.avg_check.toLocaleString('ru-RU')} ₽</b>Средний чек</div>`;
tb.innerHTML=o.orders.map(x=>`<tr><td>${x.id}</td><td>${x.client}</td><td>${x.channel}</td><td>${x.amount.toLocaleString('ru-RU')} ₽</td><td>${x.status}</td></tr>`).join('');}
f.onsubmit=async e=>{e.preventDefault();await fetch('/api/orders',{method:'POST',body:JSON.stringify({client:cl.value,channel:ch.value,amount:Number(am.value)})});f.reset();load();};load();</script></body></html>'''


def make_server(store: AnalyticsStore, host: str = '127.0.0.1', port: int = 8091) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_): pass
        def _send(self, code: int, body: bytes, ctype: str):
            self.send_response(code); self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            p = urlparse(self.path).path
            if p == '/':
                return self._send(200, DASH_HTML.encode('utf-8'), 'text/html; charset=utf-8')
            if p == '/api/orders':
                return self._send(200, json.dumps({'ok': True, 'orders': store.list_orders()}, ensure_ascii=False).encode('utf-8'), 'application/json')
            if p == '/api/metrics':
                return self._send(200, json.dumps({'ok': True, **store.metrics()}, ensure_ascii=False).encode('utf-8'), 'application/json')
            self._send(404, b'{"ok":false}', 'application/json')
        def do_POST(self):
            if urlparse(self.path).path != '/api/orders':
                return self._send(404, b'{"ok":false}', 'application/json')
            n = int(self.headers.get('Content-Length') or '0')
            body = json.loads(self.rfile.read(n).decode('utf-8') or '{}')
            try:
                order = store.add_order(str(body.get('client', '')), str(body.get('channel', 'Website')), int(body.get('amount', 0)), str(body.get('status', 'paid')))
            except (ValueError, TypeError) as ex:
                return self._send(400, json.dumps({'ok': False, 'error': str(ex)}).encode('utf-8'), 'application/json')
            self._send(201, json.dumps({'ok': True, 'order': order}, ensure_ascii=False).encode('utf-8'), 'application/json')
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == '__main__':
    srv = make_server(AnalyticsStore('analytics.sqlite3'))
    print('Analytics API running at http://127.0.0.1:8091')
    srv.serve_forever()
