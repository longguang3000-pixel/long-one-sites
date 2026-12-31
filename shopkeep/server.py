import os, re, sqlite3, threading, datetime, json, html, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB = '/opt/shopkeep/ledger.db'

LOCAL = threading.local()

def db():
    c = getattr(LOCAL, 'conn', None)
    if c is None:
        c = sqlite3.connect(DB)
        c.execute('PRAGMA journal_mode=WAL')
        c.execute('PRAGMA synchronous=NORMAL')
        c.execute('CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY AUTOINCREMENT, '
                  'customer TEXT, phone TEXT, service TEXT, slot TEXT, day TEXT, status TEXT, note TEXT, created TEXT)')
        c.commit()
        LOCAL.conn = c
    return c

STATUS = {'new': '待确认', 'confirmed': '已确认', 'visited': '到店', 'done': '完成', 'cancelled': '取消'}
LD_OBJ = {"@type": "WebApplication", "name": "店长台账 ShopLedger", "description": "小店预约排期台账：写入 sqlite，时段冲突拒绝，状态可更新为已确认、到店、完成。", "applicationCategory": "BusinessApplication", "operatingSystem": "Web", "url": "https://dianzhang.long-one.run/"}

CSS = ('body{font-family:system-ui,sans-serif;margin:0;color:#1a2230;background:#f7f9fb;line-height:1.7}'
       '.nav{background:#0f1720;color:#e8eef5;padding:14px 22px}.nav a{color:#9fb3c8;text-decoration:none;margin-right:14px;font-size:14px}'
       'main{max-width:900px;margin:28px auto;padding:0 22px}h1{font-size:30px;margin:0 0 8px}'
       '.sub{color:#5a6a7d;font-size:17px;margin:0 0 22px}h2{font-size:20px;margin:24px 0 8px}'
       'table{width:100%;border-collapse:collapse;background:#fff;font-size:15px}'
       'th,td{padding:9px 12px;border-bottom:1px solid #dde5ee;text-align:left}'
       'form{background:#fff;padding:14px 16px;border-left:4px solid #3b82f6;margin:14px 0}'
       'input,select{padding:8px;border:1px solid #cfd8e3;font-size:15px;width:100%;margin:6px 0}'
       'button{background:#3b82f6;color:#fff;border:0;padding:9px 16px;font-size:15px;margin-top:8px}'
       '.note{background:#fff;border-left:4px solid #3b82f6;padding:12px 16px;font-size:15px;color:#39485c;margin:18px 0}'
       '.mono{font-family:ui-monospace,monospace;font-size:13px;color:#39485c}footer{margin-top:34px;font-size:14px;color:#6b7a8d}')

def host_of(url):
    return url.split("//")[1].split("/")[0]


def page(title, desc, body, canonical='https://dianzhang.long-one.run/'):
    return ('<!doctype html>\n<html lang="zh-CN">\n<head>\n'
            '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'
            '<title>' + html.escape(title) + '｜dianzhang.long-one.run</title>\n'
            '<meta name="description" content="' + html.escape(desc) + '">\n'
            '<link rel="canonical" href="' + canonical + '">\n'
            '<meta property="og:url" content="' + canonical + '"\n'
            '<meta property="og:title" content="' + html.escape(title) + '">'
            '<meta property="og:description" content="' + html.escape(desc) + '">\n'            '<meta property="og:image" content="https://' + host_of(canonical) + '/og.png">'
            '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            '<meta property="og:image:alt" content="' + html.escape(title) + '">'
            '<meta name="twitter:card" content="summary_large_image">'
            '<meta name="twitter:image" content="https://' + host_of(canonical) + '/og.png">\n'
            '<script type="application/ld+json">' + json.dumps(LD_OBJ, ensure_ascii=False) + '</script>\n'
            '<link rel="icon" href="/favicon.png" type="image/png">\n<style>' + CSS + '</style>\n</head>\n<body>\n'
            '<div class="nav"><a href="https://long-one.run/">站点目录</a><a href="/day">今日排期</a><a href="/week">本周</a><a href="/search?customer=%E5%BC%A0">查客户</a><a href="/ledger.json">台账导出</a><a href="/export.csv">CSV</a><a href="/status/new">新工单</a><a href="/status/visited">已到访</a><a href="/status/done">已完成</a></div>\n'
            '<main><h1>' + html.escape(title) + '</h1><p class="sub">' + html.escape(desc) + '</p>' + body + '</main>\n'
            '<footer>dianzhang.long-one.run · 台账存在本机 sqlite · <a href="https://long-one.run/">站点目录</a></footer>\n'
            '</body>\n</html>\n')

class H(BaseHTTPRequestHandler):
    def send(self, code, body, ctype='text/html; charset=utf-8'):
        b = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        self.wfile.write(b)

    def rows(self, day=None):
        c = db()
        if day:
            return c.execute('SELECT id, customer, phone, service, slot, day, status, note FROM bookings WHERE day=? ORDER BY slot',
                             (day,)).fetchall()
        return c.execute('SELECT id, customer, phone, service, slot, day, status, note FROM bookings ORDER BY day DESC, slot LIMIT 120').fetchall()

    def table(self, rows):
        if not rows:
            return '<p>这个日期没有预约。</p>'
        parts = []
        for r in rows:
            opts = ''.join('<option value="' + k + (' selected' if k == r[6] else '') + '>' + v + '</option>'
                           for k, v in STATUS.items())
            parts.append('<tr><td>' + str(r[0]) + '</td><td>' + html.escape(r[1]) + '</td><td>' + html.escape(r[2] or '—') +
                         '</td><td>' + html.escape(r[3]) + '</td><td>' + r[4] + '</td><td>' + r[5] + '</td><td>' +
                         STATUS.get(r[6], r[6]) + '</td><td><form method="post" action="/status/' + str(r[0]) +
                         '"><select name="status">' + opts + '</select><button type="submit">更新</button></form></td></tr>')
        head = '<tr><th>#</th><th>客户</th><th>电话</th><th>项目</th><th>时段</th><th>日期</th><th>状态</th><th>操作</th></tr>'
        return '<table>' + head + ''.join(parts) + '</table>'

    def do_GET(self):
        q = self.path.split('?', 1)
        path = q[0]
        qs = {}
        if len(q) > 1:
            for kv in q[1].split('&'):
                if '=' in kv:
                    k, v = kv.split('=', 1)
                    qs[k] = urllib.parse.unquote_plus(v)
        today = datetime.date.today().isoformat()
        if path == '/export.csv':
            rows = db().execute('SELECT day, slot, customer, phone, service, status, note FROM bookings ORDER BY day, slot').fetchall()
            buf = 'day,slot,customer,phone,service,status,note\n'
            for r in rows:
                buf += ','.join('"' + str(x or '').replace('"', '""') + '"' for x in r) + '\n'
            self.send_response(200)
            self.send_header('Content-Type', 'text/csv; charset=utf-8')
            self.send_header('Content-Disposition', 'attachment; filename=ledger.csv')
            self.end_headers()
            self.wfile.write(buf.encode('utf-8'))
            return

        if path == '/' or path == '':
            all_rows = self.rows()
            c = db()
            counts = c.execute('SELECT status, COUNT(*) FROM bookings GROUP BY status').fetchall()
            summary = ' · '.join(STATUS.get(k, k) + ' ' + str(n) for k, n in counts) or '还没有预约'
            form = ('<form method="post" action="/book">'
                    '<input name="customer" placeholder="客户称呼" required>'
                    '<input name="phone" placeholder="电话（可选）">'
                    '<input name="service" placeholder="项目，如 深度清洁 60 分钟" required>'
                    '<input type="date" name="day" value="' + today + '" required>'
                    '<input name="slot" placeholder="时段，如 10:00-11:00" required>'
                    '<input name="note" placeholder="备注（可选）">'
                    '<button type="submit">写入排期</button></form>')
            body = ('<div class="note">存在理由：小店的排期和到店确认需要个不会丢的地方；这里只记台账，收款通道标为待接入。'
                    '当前台账 ' + str(len(all_rows)) + ' 条：' + summary + '。</div>' + form +
                    '<h2>最近排期</h2>' + self.table(all_rows[:30]))
            monday = datetime.date.today() - datetime.timedelta(days=datetime.date.today().weekday())
            sunday = monday + datetime.timedelta(days=6)
            open_cnt = c.execute("SELECT COUNT(*) FROM bookings WHERE day >= ? AND day <= ? AND status != 'done'",
                (monday.isoformat(), sunday.isoformat())).fetchone()[0]
            follow_line = '<div class="note">本周 ' + monday.isoformat() + ' 至 ' + sunday.isoformat() +
                ' 还有 ' + str(open_cnt) + ' 条没有确认完成。</div>'
            body = follow_line + body
            return self.send(200, page('店长台账 ShopLedger', '小店预约排期与到店确认台账，数据存在本机 sqlite。', body))
        if path == '/day':
            day = qs.get('day', today)
            rows = self.rows(day)
            y = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
            t2 = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
            body = ('<div class="note">' + day + ' 共 ' + str(len(rows)) + ' 条预约。</div>' + self.table(rows) +
                    '<p class="mono">换日期：<a href="/day?day=' + y + '">昨天</a> · <a href="/day?day=' + t2 + '">明天</a></p>')
            return self.send(200, page('排期 ' + day, day + ' 的预约排期与状态。', body, 'https://dianzhang.long-one.run/day'))
        if path == '/week':
            now_d = datetime.date.today()
            monday = now_d - datetime.timedelta(days=now_d.weekday())
            sunday = monday + datetime.timedelta(days=6)
            rows = db().execute('SELECT id, customer, phone, service, slot, day, status, note FROM bookings '
                                'WHERE day >= ? AND day <= ? ORDER BY day, slot',
                                (monday.isoformat(), sunday.isoformat())).fetchall()
            body = ('<div class="note">本周共 %d 条预约，占用 %d 个时段。</div>' % (len(rows), len(set((r[5], r[4]) for r in rows))) if rows else '') + (self.table(rows) if rows else '<div class="note">本周没有预约。</div>') + '<p class="mono">本周区间 '
            body += monday.isoformat() + ' 至 ' + sunday.isoformat()
            body += ' · <a href="/week">本周</a><a href="/search?customer=%E5%BC%A0">查客户</a> · <a href="/day">今日</a></p>'
            return self.send(200, page('本周排期', '本周 ' + monday.isoformat() + ' 到 ' + sunday.isoformat()
                                       + ' 的预约、时段与到店状态。', body, 'https://dianzhang.long-one.run/week'))

        if path == '/search':
            cust = qs.get('customer', '')
            rows = db().execute('SELECT id, customer, phone, service, slot, day, status, note FROM bookings '
                                'WHERE customer LIKE ? ORDER BY day DESC LIMIT 60', ('%' + cust + '%',)).fetchall()
            body = (self.table(rows) if rows else
                    '<div class="note">没有找到客户「' + html.escape(cust) + '」的预约。</div>') + \
                   '<p class="mono">再查：<a href="/search?customer=' + cust + '">同一关键词</a> · <a href="/">全部台账</a></p>'
            return self.send(200, page('客户查询', '按客户称呼查预约记录。', body, 'https://dianzhang.long-one.run/search'))

        if path.startswith('/status/'):
            st = path.split('/status/', 1)[1]
            rows = db().execute('SELECT id, customer, phone, service, slot, day, status, note FROM bookings '
                                'WHERE status=? ORDER BY day DESC LIMIT 120', (st,)).fetchall()
            body = '<div class="note">状态「' + html.escape(st) + '」共 ' + str(len(rows)) + ' 条。</div>' + \
                   (self.table(rows) if rows else '<p>该状态下没有记录。</p>')
            return self.send(200, page('状态筛选', '按状态查看预约记录。', body, 'https://dianzhang.long-one.run/status/' + st))
        if path == '/methodology':
            body = ('<div class="note">口径：预约写在本地 sqlite（<code>/opt/shopkeep/ledger.db</code>），'
                    '没有第三方托管，没有登录；这台服务器就是唯一的数据存放点。</div>'
                    '<h2>规则</h2><ul>'
                    '<li>写入字段：客户称呼、电话、项目、日期、时段、状态、备注。</li>'
                    '<li>同一日期同一时段会拒绝，避免重复占用。</li>'
                    '<li>状态集合：new / visited / done，可在 <code>/status/&lt;状态&gt;</code> 直接筛。</li>'
                    '<li>整表导出：<code>/export.csv</code>；结构化导出：<code>/ledger.json</code>。</li>'
                    '<li>排期视图：<code>/day</code> 看当天，<code>/week</code> 看周一到周日。</li>'
                    '<li>收款通道待接入，目前只记预约。</li>'
                    '</ul>')
            return self.send(200, page('台账方法', '本地 sqlite 台账的口径说明。', body, 'https://dianzhang.long-one.run/methodology'))

        if path == '/ledger.json':
            rows = self.rows()
            payload = {'count': len(rows), 'bookings': [
                {'id': r[0], 'customer': r[1], 'phone': r[2], 'service': r[3], 'slot': r[4], 'day': r[5],
                 'status': r[6], 'note': r[7]} for r in rows]}
            return self.send(200, json.dumps(payload, ensure_ascii=False), 'application/json; charset=utf-8')
        if path == '/robots.txt':
            return self.send(200, 'User-agent: *\nAllow: /\nDisallow: /ledger.json\nSitemap: https://dianzhang.long-one.run/sitemap.xml\n',
                             'text/plain; charset=utf-8')
        if path in ('/favicon.png', '/favicon.ico'):
            try:
                data = open('/srv/dianzhang' + path, 'rb').read()
                self.send_response(200)
                self.send_header('Content-Type', 'image/png' if path.endswith('.png') else 'image/x-icon')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception:
                self.send(404, page('未找到', '没有图标', '<p>没有图标。</p>'))
            return
        return self.send(404, page('未找到', '路径不存在', '<p>该路径没有内容。</p>'))

    def do_POST(self):
        length = int(self.headers.get('Content-Length', '0'))
        body = self.rfile.read(length).decode('utf-8', 'replace')
        form = urllib.parse.parse_qs(body)
        if self.path == '/book':
            customer = (form.get('customer', [''])[0]).strip()
            service = (form.get('service', [''])[0]).strip()
            day = (form.get('day', [''])[0]).strip()
            slot = (form.get('slot', [''])[0]).strip()
            if not customer or not service or not day or not slot:
                return self.send(400, page('写入失败', '缺少必填字段', '<p>客户、项目、日期、时段都要填。</p>'))
            if not re.match(r'^\d{4}-\d{2}-\d{2}$', day):
                return self.send(400, page('写入失败', '日期格式不对', '<p>日期要 YYYY-MM-DD。</p>'))
            if not re.match(r'^\d{1,2}:\d{2}', slot):
                return self.send(400, page('写入失败', '时段格式不对', '<p>时段要像 10:00-11:00。</p>'))
            c = db()
            dup = c.execute('SELECT id FROM bookings WHERE day=? AND slot=?', (day, slot)).fetchone()
            if dup:
                return self.send(200, page('时段冲突', '该时段已有预约',
                                           '<div class="note">' + day + ' ' + slot + ' 已被预约（#' + str(dup[0]) + '），换个时段。</div>'))
            cur = c.execute('INSERT INTO bookings(customer, phone, service, slot, day, status, note, created) VALUES(?,?,?,?,?,?,?,?)',
                            (customer, form.get('phone', [''])[0], service, slot, day, 'new',
                             form.get('note', [''])[0], datetime.datetime.now().isoformat(timespec='seconds')))
            c.commit()
            out = ('<div class="note">已写入 #' + str(cur.lastrowid) + '：' + html.escape(customer) + ' · ' +
                   html.escape(service) + ' · ' + day + ' ' + slot + ' · 待确认。收款通道待接入。</div>')
            return self.send(200, page('写入成功', '预约已写入本机台账。', out))
        if self.path.startswith('/status/'):
            rid = self.path.split('/status/')[1].strip()
            if not rid.isdigit():
                return self.send(404, page('未找到', '无效 id', '<p>无效 id。</p>'))
            st = (form.get('status', [''])[0]).strip()
            if st not in STATUS:
                return self.send(400, page('更新失败', '状态非法', '<p>状态不在允许集合里。</p>'))
            c = db()
            if not c.execute('SELECT id FROM bookings WHERE id=?', (int(rid),)).fetchone():
                return self.send(404, page('未找到', '预约不存在', '<p>该 id 没有预约。</p>'))
            c.execute('UPDATE bookings SET status=? WHERE id=?', (st, int(rid)))
            c.commit()
            return self.send(200, page('状态更新', '预约状态已更新。',
                                       '<div class="note">#' + rid + ' 状态更新为 ' + STATUS[st] + '。</div>'))
        return self.send(404, page('未找到', '只支持两个接口', '<p>只支持 /book 与 /status。</p>'))

    def log_message(self, fmt, *args):
        return

if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', 4501), H).serve_forever()
