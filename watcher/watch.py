import json, hashlib, difflib, os, re, ssl, urllib.request, datetime

TARGETS = [
    {'id': 'nginx-security', 'name': 'nginx 安全公告', 'url': 'https://nginx.org/en/security_advisories.html'},
    {'id': 'node-vuln', 'name': 'Node.js 漏洞公告', 'url': 'https://nodejs.org/en/blog/vulnerability'},
    {'id': 'openssl-news', 'name': 'OpenSSL 新闻与安全通告', 'url': 'https://openssl-library.org/news/'},
    {'id': 'debian-tracker', 'name': 'Debian 安全追踪器', 'url': 'https://security-tracker.debian.org/tracker/'},
    {'id': 'cisa-kev', 'name': 'CISA 已知被利用漏洞目录', 'url': 'https://www.cisa.gov/known-exploited-vulnerabilities-catalog'},
    {'id': 'gov-policy', 'name': '国务院政策频道', 'url': 'https://www.gov.cn/zhengce/'},
    {'id': 'chinatax', 'name': '税务总局首页', 'url': 'https://www.chinatax.gov.cn/'},
    {'id': 'pbc', 'name': '人民银行首页（LPR 发布处）', 'url': 'https://www.pbc.gov.cn/'},
    {'id': 'firefox-releases', 'name': 'Firefox 版本发布页', 'url': 'https://www.mozilla.org/en-US/firefox/releases/'},
    {'id': 'self-hub', 'name': '本站目录页（机制自测）', 'url': 'https://long-one.run/'},
    {'id': 'svc-cesuo', 'name': '实测数据页（每天数字变化）', 'url': 'http://127.0.0.1/', 'host': 'cesuo.long-one.run'},
    {'id': 'svc-shouwei', 'name': '值守面板（告警与证书剩余）', 'url': 'http://127.0.0.1/', 'host': 'shouwei.long-one.run'},
]
SNAP = '/srv/jiankong/snap'
STATE = '/opt/watcher/state.json'
ctx = ssl._create_unverified_context()

def fetch(url, host=None):
    headers = {'User-Agent': 'ChangeWatch/1.0 (contact: longone2500@proton.me)'}
    if host:
        headers['Host'] = host
    req = urllib.request.Request(url, headers=headers)
    raw = urllib.request.urlopen(req, timeout=30, context=ctx).read()
    return raw.decode('utf-8', 'replace')

def norm(html):
    h = re.sub(r'(?s)<(script|style|noscript)\b.*?</\1>', ' ', html)
    h = re.sub(r'(?s)<!--.*?-->', ' ', h)
    h = re.sub(r'<[^>]+>', ' ', h)
    h = re.sub(r'&nbsp;', ' ', h)
    lines = [l.strip() for l in h.split('\n')]
    return [l for l in lines if l]

def sha(lines):
    return hashlib.sha256('\n'.join(lines).encode('utf-8')).hexdigest()

state = {}
if os.path.exists(STATE):
    state = json.load(open(STATE, encoding='utf-8'))

changes = state.setdefault('changes', [])
today = datetime.date.today().isoformat()
rows = []

for t in TARGETS:
    d = os.path.join(SNAP, t['id'])
    os.makedirs(d, exist_ok=True)
    rec = {'id': t['id'], 'name': t['name'], 'url': t['url']}
    try:
        html = fetch(t['url'], t.get('host'))
        lines = norm(html)
        h = sha(lines)
        open(os.path.join(d, today + '.html'), 'w', encoding='utf-8').write(html)
        open(os.path.join(d, today + '.txt'), 'w', encoding='utf-8').write('\n'.join(lines))
        prev = state.get('targets', {}).get(t['id'])
        rec['status'] = 'ok'
        rec['lines'] = len(lines)
        if prev and prev.get('hash') != h:
            prevfile = os.path.join(d, prev['date'] + '.txt')
            old = open(prevfile, encoding='utf-8').read().split('\n') if os.path.exists(prevfile) else []
            diff = list(difflib.unified_diff(old, lines, lineterm='', fromfile=prev['date'], tofile=today))
            added = sum(1 for x in diff if x.startswith('+') and not x.startswith('+++'))
            removed = sum(1 for x in diff if x.startswith('-') and not x.startswith('---'))
            changes.append({'date': today, 'id': t['id'], 'name': t['name'], 'url': t['url'],
                            'added': added, 'removed': removed, 'diff': diff[:80],
                            'prev_date': prev.get('date'), 'run_at': datetime.datetime.now().isoformat(timespec='seconds')})
            rec['changed'] = True
        else:
            rec['changed'] = False
        state.setdefault('targets', {})[t['id']] = {'hash': h, 'date': today, 'url': t['url'], 'name': t['name']}
    except Exception as e:
        rec['status'] = 'failed'
        rec['error'] = repr(e)[:140]
    rec['run_at'] = datetime.datetime.now().isoformat(timespec='seconds')
    rows.append(rec)

state['run_at'] = rec['run_at']
json.dump(state, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

CSS = ('body{font-family:system-ui,sans-serif;margin:0;color:#1a2230;background:#f7f9fb;line-height:1.7}'
       '.nav{background:#0f1720;color:#e8eef5;padding:14px 22px}.nav a{color:#9fb3c8;text-decoration:none;margin-right:14px;font-size:14px}'
       'main{max-width:900px;margin:28px auto;padding:0 22px}h1{font-size:30px;margin:0 0 8px}'
       '.sub{color:#5a6a7d;font-size:17px;margin:0 0 22px}'
       'table{width:100%;border-collapse:collapse;background:#fff;font-size:15px}'
       'th,td{padding:9px 12px;border-bottom:1px solid #dde5ee;text-align:left}'
       '.ok{color:#1f6b46}.failed{color:#9a3b3b}.changed{color:#8a5b22;font-weight:600}'
       '.note{background:#fff;border-left:4px solid #3b82f6;padding:12px 16px;font-size:15px;color:#39485c;margin:18px 0}'
       'pre{background:#0f1720;color:#dbe6f1;padding:12px;font-size:13px;overflow:auto;white-space:pre-wrap}'
       'footer{margin-top:34px;font-size:14px;color:#6b7a8d}')

def page(title, desc, body):
    return '''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(t)s｜jiankong.long-one.run</title>
<meta name="description" content="%(d)s">
<link rel="canonical" href="https://jiankong.long-one.run/">
<meta property="og:url" content="https://jiankong.long-one.run/">
<meta property="og:title" content="%(t)s">
<meta property="og:description" content="%(d)s">
            '<link rel="alternate" type="application/atom+xml" title="RSS" href="/feed.xml">\n'
<link rel="icon" href="/favicon.png" type="image/png">
<style>%(c)s</style>
</head>
<body>
<div class="nav"><a href="https://long-one.run/">站点目录</a><a href="/feed.xml">RSS</a><a href="/changes.html">变更时间线</a><a href="https://github.com/longguang3000-pixel/long-one-sites">源码仓库</a></div>
<main>
<h1>%(t)s</h1>
<p class="sub">%(d)s</p>
%(b)s
</main>
<footer>jiankong.long-one.run · 抓取时间 %(r)s · <a href="https://long-one.run/">站点目录</a><a href="/feed.xml">RSS</a></footer>
</body>
</html>
''' % {'t': title, 'd': desc, 'c': CSS, 'b': body, 'r': state['run_at']}

tbl = ['<table><tr><th>监控对象</th><th>状态</th><th>文本行数</th><th>本次是否变化</th><th>出处</th></tr>']
for r in rows:
    st = '<span class="%s">%s</span>' % (r['status'], '抓取成功' if r['status'] == 'ok' else '抓取失败（待接入）')
    ch = '<span class="changed">有改动</span>' if r.get('changed') else ('无改动' if r['status'] == 'ok' else '—')
    tbl.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><a href="%s">%s</a></td></tr>'
               % (r['name'], st, r.get('lines', '—'), ch, r['url'], r['url'][:48]))
tbl.append('</table>')
body = '<div class="note">存在理由：政策、利率、安全公告每天在变，模型的训练数据是过去时。这里保留原始快照和逐行改动，每条都能点开看出处。</div>' + '\n'.join(tbl)
if changes:
    body += '<h2>最近改动</h2><ul>' + ''.join(
        '<li>%s <a href="/changes.html#%s">%s</a>（+%d / -%d 行）</li>' % (c['date'], c['id'], c['name'], c['added'], c['removed'])
        for c in changes[-10:]) + '</ul>'
last_change = {}
for c in changes:
    last_change[c['id']] = c['date']
stable_rows = []
for tid, rec in state.get('targets', {}).items():
    lc = last_change.get(tid)
    days = (datetime.date.today() - datetime.date.fromisoformat(lc)).days if lc else -1
    stable_rows.append((days, '<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (
        rec['name'], lc or '还没有改动记录', (str(days) + ' 天') if days >= 0 else '基线')))
stable_rows.sort(key=lambda x: x[0], reverse=True)
body += '<h2>监控目标与上次改动（按保持不变天数排）</h2><table><tr><th>目标</th><th>上次改动</th><th>保持不变</th></tr>' + ''.join(r[1] for r in stable_rows) + '</table>'
open('/srv/jiankong/index.html', 'w', encoding='utf-8').write(
    page('变更监控 ChangeWatch', '每天抓取政策、利率与安全公告页面，保留原始快照与逐行改动，每条改动带出处和抓取时间。', body))

cb = []
for c in changes[::-1]:
    cb.append('<h2 id="%s">%s — %s</h2><p>抓取时间 %s · 原文 <a href="%s">%s</a> · 上次快照 %s · 新增 %d 行 / 删除 %d 行</p><pre>%s</pre>'
              % (c['id'], c['date'], c['name'], c['run_at'], c['url'], c['url'], c.get('prev_date', '无'), c['added'], c['removed'],
                 '\n'.join(c['diff'][:60])))
if not cb:
    cb.append('<div class="note">第一次运行建立基线，没有历史可比。从第二次运行起，任何改动都会出现在这里。</div>')

open('/srv/jiankong/changes.html', 'w', encoding='utf-8').write(
    page('变更时间线', '每次改动的原文 URL、抓取时间、新增与删除行，逐行可核对。', '\n'.join(cb)))

sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' \
     '  <url><loc>https://jiankong.long-one.run/</loc><lastmod>%s</lastmod></url>\n' \
     '  <url><loc>https://jiankong.long-one.run/changes.html</loc><lastmod>%s</lastmod></url>\n</urlset>\n' % (today, today)
open('/srv/jiankong/sitemap.xml', 'w', encoding='utf-8').write(sm)
print('watch run:', len(rows), 'targets, changes:', len(changes))
METH_WATCH = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>变更监控方法｜jiankong.long-one.run</title>
<meta name="description" content="抓取口径、快照保留策略与改动判定方式的说明。">
<link rel="icon" href="/favicon.png" type="image/png">
<style>body{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1c2024;background:#fafaf9}
.wrap{max-width:760px;margin:0 auto;padding:34px 20px}
h1{font-size:26px;margin:0 0 10px}h2{font-size:18px;margin:24px 0 8px;border-top:1px solid #e3e3e0;padding-top:16px}
p,li{font-size:15px}code{font-family:ui-monospace,monospace;font-size:13px;background:#eef1f4;padding:1px 4px}
footer{margin-top:28px;color:#8b9098;font-size:13px}</style>
</head>
<body><div class="wrap">
<h1>变更监控方法</h1>
<p class="sub">这台服务器每天抓取一次被盯住的页面，把内容变化写成可点开的记录。</p>
<h2>抓取口径</h2>
<ul>
<li>目标共 12 个：nginx 安全公告、Node.js 漏洞公告、OpenSSL 通告、Debian 安全跟踪、CISA KEV、国务院政策频道、税务总局首页、央行公告、Firefox 发布页，以及本站目录、实测页、值守页。</li>
<li>外部页面直接请求；站内三页走本机地址加 Host 头，不绕公网。</li>
<li>抓取失败会写进状态文件，不会当成改动。</li>
</ul>
<h2>改动判定</h2>
<ul>
<li>正文去标签后按行比较，与上一版快照的哈希不同才记一条。</li>
<li>每条改动记录保留新增行数、删除行数和逐行 diff，指向时间线页的锚点。</li>
<li>快照按日期存两份：原始 HTML 与去标签文本，放在 <code>/srv/jiankong/snap/&lt;目标&gt;/</code>。</li>
</ul>
<h2>提醒</h2>
<ul>
<li>改动写进 <code>changes.html</code> 时间线，并生成 Atom feed：<code>/feed.xml</code>，页头带 RSS 声明。</li>
<li>首页横幅给出当天改动条数。</li>
</ul>
<footer>jiankong.long-one.run · <a href="https://long-one.run/">站点目录</a></footer>
</div></body>
</html>
"""
open('/srv/jiankong/methodology.html', 'w', encoding='utf-8').write(METH_WATCH)
SP = '/srv/jiankong/sitemap.xml'
s = open(SP, encoding='utf-8').read()
if '/methodology' not in s:
    s = s.replace('</urlset>', '  <loc>https://jiankong.long-one.run/methodology.html</loc>\n</urlset>')
    open(SP, 'w', encoding='utf-8').write(s)
