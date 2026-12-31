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
<meta property="og:title" content="%(t)s">
<meta property="og:description" content="%(d)s">
<link rel="icon" href="/favicon.png" type="image/png">
<style>%(c)s</style>
</head>
<body>
<div class="nav"><a href="https://long-one.run/">站点目录</a><a href="/changes.html">变更时间线</a><a href="https://github.com/longguang3000-pixel/long-one-sites">源码仓库</a></div>
<main>
<h1>%(t)s</h1>
<p class="sub">%(d)s</p>
%(b)s
</main>
<footer>jiankong.long-one.run · 抓取时间 %(r)s · <a href="https://long-one.run/">站点目录</a></footer>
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
open('/srv/jiankong/index.html', 'w', encoding='utf-8').write(
    page('变更监控 ChangeWatch', '每天抓取政策、利率与安全公告页面，保留原始快照与逐行改动，每条改动带出处和抓取时间。', body))

cb = []
for c in changes[::-1]:
    cb.append('<h2 id="%s">%s — %s</h2><p>抓取时间 %s · 原文 <a href="%s">%s</a> · 上次快照 %s · 新增 %d 行 / 删除 %d 行</p><pre>%s</pre>'
              % (c['id'], c['date'], c['name'], c['run_at'], c['url'], c['url'], c.get('prev_date', '无'), c['added'], c['removed'],
                 '\n'.join(c['diff'][:60])))
if not cb:
    cb.append('<div class="note">第一次运行建立基线，没有历史可比。从第二次运行起，任何改动都会出现在这里。</div>')

feed_entries = []
for c in changes[::-1][:40]:
    feed_entries.append(
        '<entry><id>' + c['id'] + '-' + c['date'] + '</id>'
        '<updated>' + c['run_at'] + '</updated>'
        '<title>' + c['name'] + ' — ' + c['date'] + '</title>'
        '<link href="' + c['url'] + '"/>'
        '<content type="text">新增 ' + str(c['added']) + ' 行，删除 ' + str(c['removed']) + ' 行；上次快照 '
        + str(c.get('prev_date') or '无') + '</content></entry>')
atom = ('<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
'
        '<id>https://jiankong.long-one.run/feed.xml</id><title>变更监控 ChangeWatch</title>'
        '<updated>' + state['run_at'] + '</updated>'
        '<link href="https://jiankong.long-one.run/feed.xml"/>'
        '<author><name>long-one.run</name><email>longone2500@proton.me</email></author>
'
        + '
'.join(feed_entries) + '
</feed>
')
open('/srv/jiankong/feed.xml', 'w', encoding='utf-8').write(atom)
open('/srv/jiankong/changes.html', 'w', encoding='utf-8').write(
    page('变更时间线', '每次改动的原文 URL、抓取时间、新增与删除行，逐行可核对。', '\n'.join(cb)))

sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' \
     '  <url><loc>https://jiankong.long-one.run/</loc><lastmod>%s</lastmod></url>\n' \
     '  <url><loc>https://jiankong.long-one.run/changes.html</loc><lastmod>%s</lastmod></url>\n</urlset>\n' % (today, today)
open('/srv/jiankong/sitemap.xml', 'w', encoding='utf-8').write(sm)
print('watch run:', len(rows), 'targets, changes:', len(changes))
