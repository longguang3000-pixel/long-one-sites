import os, re, sqlite3, hashlib, threading, datetime, json, html, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB = '/opt/archive/archive.db'
FILES = '/srv/archive/files'
os.makedirs(FILES, exist_ok=True)
TEXT_EXT = {'.txt', '.md', '.csv', '.json', '.log', '.html', '.htm', '.xml', '.yml', '.yaml', '.tsv'}
LOCAL = threading.local()

MAX = 5 * 1024 * 1024

def db_init():
    c = sqlite3.connect(DB)
    c.execute('CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, date TEXT, ext TEXT, bytes INTEGER, path TEXT)')
    try:
        c.execute('ALTER TABLE docs ADD COLUMN hash TEXT')
    except Exception:
        pass
    c.execute('CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(name, text, content=docs, content_rowid=id)')
    c.commit()
    return c

def extract(raw, name):
    ext = os.path.splitext(name)[1].lower()
    try:
        text = raw.decode('utf-8', 'replace')
    except Exception:
        text = raw.decode('latin-1', 'replace')
    if ext in {'.html', '.htm', '.xml'}:
        text = re.sub(r'(?s)<(script|style)\b.*?</\1>', ' ', text)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text)
    return text

def store(c, name, raw):
    digest = hashlib.sha256(raw).hexdigest()[:16]
    dup = c.execute('SELECT id FROM docs WHERE hash=?', (digest,)).fetchone()
    if dup:
        return dup[0], True
    ext = os.path.splitext(name)[1].lower()
    safe = re.sub(r'[^A-Za-z0-9._\-]', '_', name)[:80]
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    fname = '%s-%s' % (stamp, safe)
    with open(os.path.join(FILES, fname), 'wb') as f:
        f.write(raw)
    text = extract(raw, name)
    cur = c.execute('INSERT INTO docs(name, date, ext, bytes, path, hash) VALUES(?,?,?,?,?,?)',
                    (name, datetime.datetime.now().isoformat(timespec='seconds'), ext, len(raw), fname, digest))
    c.execute('INSERT INTO docs_fts(rowid, name, text) VALUES(?,?,?)', (cur.lastrowid, name, text))
    c.commit()
    return cur.lastrowid, False

LD_OBJ = {"@type": "WebApplication", "name": "归档柜 ArchiveBox", "description": "上传文本类文件，在本机解析并用 SQLite FTS5 trigram 索引做全文搜索，数据不经过第三方。", "applicationCategory": "UtilityApplication", "operatingSystem": "Web", "url": "https://archive.long-one.run/"}

CSS = ('body{font-family:system-ui,sans-serif;margin:0;color:#1a2230;background:#f7f9fb;line-height:1.7}'
       '.nav{background:#0f1720;color:#e8eef5;padding:14px 22px}.nav a{color:#9fb3c8;text-decoration:none;margin-right:14px;font-size:14px}'
       'main{max-width:860px;margin:28px auto;padding:0 22px}h1{font-size:30px;margin:0 0 8px}'
       '.sub{color:#5a6a7d;font-size:17px;margin:0 0 22px}h2{font-size:20px;margin:24px 0 8px}'
       'form{background:#fff;padding:14px 16px;border-left:4px solid #3b82f6;margin:14px 0}'
       'input[type=text]{width:100%;padding:9px;border:1px solid #cfd8e3;font-size:15px}'
       'button{background:#3b82f6;color:#fff;border:0;padding:9px 16px;font-size:15px;margin-top:8px}'
       '.hit{background:#fff;padding:12px 14px;margin:10px 0;border-left:3px solid #1f6b46;font-size:15px}'
       '.note{background:#fff;border-left:4px solid #3b82f6;padding:12px 16px;font-size:15px;color:#39485c;margin:18px 0}'
       '.mono{font-family:ui-monospace,monospace;font-size:13px;color:#39485c}'
       'footer{margin-top:34px;font-size:14px;color:#6b7a8d}')

def host_of(url):
    return url.split("//")[1].split("/")[0]


def page(title, desc, body, canonical='https://archive.long-one.run/'):
    return ('<!doctype html>\n<html lang="zh-CN">\n<head>\n'
            '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'
            '<title>' + html.escape(title) + '｜archive.long-one.run</title>\n'
            '<meta name="description" content="' + html.escape(desc) + '">\n'
            '<link rel="canonical" href="' + canonical + '">\n'
            '<meta property="og:url" content="' + canonical + '"\n'
            '<meta property="og:title" content="' + html.escape(title) + '">'
            '<meta property="og:description" content="' + html.escape(desc) + '">'
            '<meta property="og:image" content="https://' + host_of(canonical) + '/og.png">'
            '<meta property="og:image:width" content="1200">'
            '<meta property="og:image:height" content="630">'
            '<meta name="twitter:card" content="summary_large_image">'
            '<meta name="twitter:image" content="https://' + host_of(canonical) + '/og.png">\n'
            '<script type="application/ld+json">' + json.dumps(LD_OBJ, ensure_ascii=False) + '</script>\n'
            '<link rel="icon" href="/favicon.png" type="image/png">\n<style>' + CSS + '</style>\n</head>\n<body>\n'
            '<div class="nav"><a href="https://long-one.run/">站点目录</a><a href="/search?q=&amp;">搜索</a><a href="/search?q=%E4%BF%9D%E9%99%89&ext=md">只看 md</a><a href="/stats.json">统计</a><a href="/files.json">清单</a><a href="/browse">浏览</a></div>\n'
            '<main><h1>' + html.escape(title) + '</h1><p class="sub">' + html.escape(desc) + '</p>' + body + '</main>\n'
            '<footer>archive.long-one.run · 本机解析，数据不经过第三方 · <a href="https://long-one.run/">站点目录</a></footer>\n'
            '</body>\n</html>\n')

class H(BaseHTTPRequestHandler):
    def db(self):
        conn = getattr(LOCAL, 'conn', None)
        if conn is None:
            conn = sqlite3.connect(DB)
            conn.execute('PRAGMA journal_mode=WAL')
            conn.execute('PRAGMA synchronous=NORMAL')
            LOCAL.conn = conn
        return conn

    def send(self, code, body, ctype='text/html; charset=utf-8'):
        b = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        q = self.path.split('?', 1)
        path = q[0]
        qs = {}
        if len(q) > 1:
            for kv in q[1].split('&'):
                if '=' in kv:
                    k, v = kv.split('=', 1)
                    qs[k] = urllib.parse.unquote_plus(v)
        if path == '/' or path == '':
            n = self.db().execute('SELECT COUNT(*) FROM docs').fetchone()[0]
            ext_counts = {}
            for row in self.db().execute('SELECT ext FROM docs').fetchall():
                ext_counts[row[0] or 'none'] = ext_counts.get(row[0] or 'none', 0) + 1
            latest = self.db().execute('SELECT date FROM docs ORDER BY date DESC LIMIT 1').fetchone()
            ext_line = ' · '.join(k + ' ' + str(v) for k, v in sorted(ext_counts.items()))
            latest_line = latest[0][:16].replace('T', ' ') if latest else '还没有档案'
            summary = '<div class="note">当前 ' + str(n) + ' 条：' + ext_line + ' · 最新 ' + latest_line + '</div>'
            body = summary + ('<div class="note">存在理由：聊天记录、导出文件、文档放进来在本机解析成可全文搜索的档案；'
                    '不上传任何第三方，搜索在自己的服务器上执行。当前 %d 条。</div>' % n +
                    '<form method="post" action="/upload" enctype="multipart/form-data">'
                    '<input type="file" name="file"><button type="submit">上传归档</button></form>'
                    '<form method="get" action="/search"><input type="text" name="q" placeholder="关键词，支持 FTS5 语法"><button type="submit">搜索</button></form>'
                    '<textarea id="paste" rows="5" style="width:100%;font-family:ui-monospace,monospace" placeholder="粘贴一段文本，直接归档成可搜索的条目"></textarea>'
                    '<button type="button" id="pasteBtn">归档粘贴内容</button><div id="out"></div>'
                    '<script>document.getElementById("pasteBtn").onclick=function(){'
                    'var v=document.getElementById("paste").value;'
                    'fetch("/upload",{method:"POST",headers:{"Content-Type":"application/json"},'
                    'body:JSON.stringify({filename:"paste.txt",content:v})})'
                    '.then(function(r){return r.text()}).then(function(t){document.getElementById("out").innerHTML=t});};</script>'
                    '<p class="mono">浏览：<a href="/browse">全部</a> · <a href="/browse?ext=.md">只看 md</a> · <a href="/browse?ext=.txt">只看 txt</a></p>' + '<p class="mono">支持文本类文件：txt / md / csv / json / log / html / xml / yaml；单文件上限 5MB。</p>')
            return self.send(200, page('归档柜 ArchiveBox', '本机解析、全文搜索的私人档案，数据不经过第三方。', body))
        if path == '/search':
            term = qs.get('q', '').strip()
            ext = qs.get('ext', '').strip()
            limit = int(qs.get('limit', 25) or 25)
            if not term:
                return self.send(200, page('搜索', '输入关键词检索本机档案。',
                                           '<div class="note">没有输入关键词。首页的搜索框可用。</div>'))
            try:
                rows = self.db().execute(
                    'SELECT d.id, d.name, d.date, d.ext, d.bytes, snippet(docs_fts, 1, "<b>", "</b>", "…", 12) '
                    'FROM docs_fts JOIN docs d ON d.rowid=docs_fts.rowid WHERE docs_fts MATCH ?'
                    + (' AND d.ext = ?' if ext else '') + ' ORDER BY rank LIMIT ?',
                    (term,) + ((ext,) if ext else ()) + (limit,)).fetchall()
            except Exception as e:
                return self.send(200, page('搜索：%s' % term, '检索失败',
                                           '<div class="note">查询语法不被接受：%s</div>' % html.escape(repr(e)[:120])))
            hits = ''.join('<div class="hit"><a href="/file/%d">%s</a> · %s · %s · %d 字节<br><span class="mono">%s</span></div>'
                           % (r[0], html.escape(r[1]), r[2], r[3], r[4], html.escape(r[5] or '').replace('&lt;b&gt;', '<b>').replace('&lt;/b&gt;', '</b>')) for r in rows)
            body = '<div class="note">关键词「%s」命中 %d 条。结果按相关度排。</div>' % (html.escape(term), len(rows)) + (hits or '<p>没有命中。</p>')
            return self.send(200, page('搜索：%s' % term, '本机全文检索结果。', body, 'https://archive.long-one.run/search?q=' + term))
        if path == '/browse':
            ext = qs.get('ext', '').strip()
            rows = self.db().execute('SELECT id, name, ext, bytes, date FROM docs'
                                + (' WHERE ext=?' if ext else '') + ' ORDER BY date DESC', (ext,) if ext else ()).fetchall()
            groups = {}
            for r in rows:
                groups.setdefault(str(r[4])[:10], []).append(r)
            body = '' if rows else '<div class="note">这个扩展名下没有文件。</div>'
            for day, items in groups.items():
                body += ('<div class="note">过滤：' + html.escape(ext) + '</div>' if ext else '') + '<h2>' + day + '</h2>' + ''.join(
                    '<div class="hit"><a href="/file/%d">%s</a> · %s · %d 字节</div>' % (r[0], html.escape(r[1]), r[2], r[3])
                    for r in items)
            return self.send(200, page('归档浏览', '按归档日期浏览所有已解析文件。', body, 'https://archive.long-one.run/browse'))
        if path == '/methodology':
            body = ('<div class="note">口径：文件与粘贴文本都落在本机 <code>/srv/archive/files</code>，'
                    '解析后的正文进 sqlite 的 FTS5 索引（trigram 分词），搜索在这台服务器上执行，不上传给任何第三方。</div>'
                    '<h2>索引与检索</h2><ul>'
                    '<li>trigram 分词：中文关键词需要三个字符以上，「公积金提取」能命中，两字词命不中。</li>'
                    '<li>命中带片段（snippet），可按扩展名过滤：<code>/search?q=关键词&amp;ext=md</code>，结果数用 <code>limit</code> 控制。</li>'
                    '<li>按日期浏览：<code>/browse</code>；元数据导出：<code>/files.json</code>、<code>/stats.json</code>。</li>'
                    '</ul><h2>写入规则</h2><ul>'
                    '<li>文本类文件：txt / md / csv / json / log / html / xml / yaml，单文件上限 5MB。</li>'
                    '<li>内容按 sha256 比对，同样的内容不会重复入库。</li>'
                    '<li>文件名会被清理成安全字符并加上时间戳，原始名保留在索引里。</li>'
                    '</ul>')
            return self.send(200, page('归档柜方法', '本机解析、索引与检索口径的说明。', body, 'https://archive.long-one.run/methodology'))

        if path == '/files.json':
            rows = self.db().execute('SELECT id, name, ext, bytes, date, path FROM docs ORDER BY date DESC').fetchall()
            out = json.dumps({'count': len(rows),
                              'files': [{'id': r[0], 'name': r[1], 'ext': r[2], 'bytes': r[3], 'date': r[4],
                                        'url': '/file/' + str(r[0])} for r in rows]}, ensure_ascii=False)
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.end_headers()
            self.wfile.write(out.encode('utf-8'))
            return

        if path.startswith('/file/'):
            rid = path.split('/file/')[1].strip()
            if not rid.isdigit():
                return self.send(404, page('未找到', '无效 id', '<p>无效 id。</p>'))
            r = self.db().execute('SELECT name, date, ext, bytes, path FROM docs WHERE id=?', (int(rid),)).fetchone()
            if not r:
                return self.send(404, page('未找到', '档案不存在', '<p>该 id 没有档案。</p>'))
            raw = open(os.path.join(FILES, r[4]), 'rb').read()[:200000]
            text = extract(raw, r[1])
            body = '<div class="note">%s · %s · %s · %d 字节</div><pre class="mono">%s</pre>' % (
                html.escape(r[0]), r[1], r[2], r[3], html.escape(text[:8000]))
            body += '<p class="mono"><a href="/">首页</a> · <a href="/browse">按日期浏览</a> · '
            body += '<a href="/file/%d">原始文件</a> · <a href="/methodology">方法说明</a></p>' % int(rid)
            return self.send(200, page('档案：%s' % r[0], '归档原文内容。', body))
        if path == '/stats.json':
            rows = self.db().execute('SELECT id, name, date, ext, bytes FROM docs ORDER BY id DESC LIMIT 200').fetchall()
            by_ext = {}
            for r in rows:
                by_ext[r[3] or 'none'] = by_ext.get(r[3] or 'none', 0) + 1
            dates = sorted(str(r[2]) for r in rows)
            return self.send(200, json.dumps({'count': len(rows), 'by_ext': by_ext,
                'latest': dates[-1] if dates else None, 'oldest': dates[0] if dates else None, 'items': [
                {'id': r[0], 'name': r[1], 'date': r[2], 'ext': r[3], 'bytes': r[4]} for r in rows]}, ensure_ascii=False))
        if path == '/robots.txt':
            return self.send(200, 'User-agent: *\nAllow: /\nDisallow: /file/\nSitemap: https://archive.long-one.run/sitemap.xml\n', 'text/plain; charset=utf-8')
        if path == '/favicon.png':
            try:
                data = open('/srv/jiankong/favicon.png', 'rb').read()
                self.send_response(200)
                self.send_header('Content-Type', 'image/png')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception:
                self.send(404, page('未找到', '无图标', '<p>无图标。</p>'))
            return
        return self.send(404, page('未找到', '路径不存在', '<p>该路径没有内容。</p>'))

    def do_POST(self):
        if self.path != '/upload':
            return self.send(404, page('未找到', '只支持 /upload', '<p>只支持 /upload。</p>'))
        ctype = self.headers.get('Content-Type', '')
        length = int(self.headers.get('Content-Length', '0'))
        if length > MAX:
            return self.send(413, page('过大', '超过 5MB', '<p>文件超过 5MB 上限。</p>'))
        body = self.rfile.read(length)
        name = None
        raw = None
        if 'multipart/form-data' in ctype and 'boundary=' in ctype:
            boundary = ctype.split('boundary=')[1].strip()
            for part in body.split(('--' + boundary).encode()):
                if b'Content-Disposition' in part:
                    head, _, content = part.partition(b'\r\n\r\n')
                    m = re.search(rb'filename="([^"]*)"', head)
                    if m:
                        name = m.group(1).decode('utf-8', 'replace')
                        raw = content.rstrip(b'\r\n')
        elif 'application/x-www-form-urlencoded' in ctype:
            kv = body.decode('utf-8', 'replace')
            m = re.search(r'filename=([^&]*)', kv)
            m2 = re.search(r'content=([^&]*)', kv)
            if m and m2:
                import urllib.parse as up
                name = up.unquote(m.group(1))
                raw = up.unquote(m2.group(1)).encode('utf-8')
        elif 'application/json' in ctype:
            try:
                obj = json.loads(body.decode('utf-8', 'replace'))
                name = obj.get('filename')
                raw = obj.get('content', '').encode('utf-8')
            except Exception:
                pass
        if not name or not raw:
            return self.send(400, page('未收到文件', '没有文件或内容为空', '<p>没有收到文件，或内容为空。</p>'))
        ext = os.path.splitext(name)[1].lower()
        if ext not in TEXT_EXT:
            return self.send(200, page('归档失败', '不支持的文件类型',
                                       '<div class="note">%s 不是文本类文件，暂不支持解析。支持 txt / md / csv / json / log / html / xml / yaml。</div>' % html.escape(name)))
        rid, dup = store(self.db(), name, raw)
        if dup:
            body = '<div class="note">同一内容已经归档过：id %d，这次没有重复写入。</div>' % rid
        else:
            body = '<div class="note">已归档：%s · %d 字节 · id %d。可在 <a href="/file/%d">原文页</a> 查看，或到首页搜索关键词。</div>' % (name, len(raw), rid, rid)
        return self.send(200, page('归档完成', '文件已在本机解析并索引。', body))

    def log_message(self, fmt, *args):
        return

if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', 4500), H).serve_forever()
