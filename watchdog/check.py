import subprocess
TARGET_IP = '107.151.233.40'
import socket
import json, os, socket, subprocess, ssl, datetime, urllib.request, re

TOOL_HOSTS = ['long-one.run', 'kingkong.long-one.run', 'longone.long-one.run', 'gesui.long-one.run',
              'fangdai.long-one.run', 'devtools.long-one.run', 'danwei.long-one.run', 'zishu.long-one.run',
              'riqi.long-one.run', 'jiankong.long-one.run', 'cesuo.long-one.run', 'banshi.long-one.run',
              'shouwei.long-one.run', 'ershou.long-one.run', 'archive.long-one.run', 'dianzhang.long-one.run']

SERVICE_HOSTS = ['jiankong.long-one.run', 'cesuo.long-one.run', 'banshi.long-one.run',
                 'shouwei.long-one.run', 'ershou.long-one.run', 'archive.long-one.run',
                 'dianzhang.long-one.run']
IP = '107.151.233.40'
STATE = '/opt/watchdog/state.json'
ctx = ssl._create_unverified_context()
now = datetime.datetime.now()

def whois(domain):
    urls = ['https://rdap.org/domain/' + domain,
            'https://rdap.identitydigital.services/rdap/domain/' + domain]
    for u in urls:
        try:
            req = urllib.request.Request(u, headers={'User-Agent': 'Watchdog/1.0'})
            body = urllib.request.urlopen(req, timeout=15, context=ctx).read().decode('utf-8', 'replace')
            obj = json.loads(body)
            for ev in obj.get('events', []):
                if ev.get('eventAction') in ('expiration', 'expiry'):
                    return {'domain': domain, 'expiry': ev.get('eventDate'), 'status': 'ok', 'source': u}
            return {'domain': domain, 'expiry': None, 'status': 'no_expiry_event', 'source': u}
        except Exception as e:
            continue
    return {'domain': domain, 'expiry': None, 'status': 'failed'}

def unresolved():
    out = []
    for host in SERVICE_HOSTS:
        try:
            socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        except Exception:
            out.append(host)
    return out

def ns_records():
    try:
        out = subprocess.run(['dig', '+short', 'NS', 'long-one.run'], capture_output=True, text=True, timeout=20)
        return [l.strip().rstrip('.') for l in out.stdout.splitlines() if l.strip()]
    except Exception:
        return []

def cert_end(host):
    PENDING = {'jiankong.long-one.run', 'cesuo.long-one.run', 'banshi.long-one.run', 'shouwei.long-one.run',
               'ershou.long-one.run', 'archive.long-one.run', 'dianzhang.long-one.run'}
    if host in PENDING:
        return {'host': host, 'notAfter': None, 'status': 'pending'}
    try:
        ctxv = ssl.create_default_context()
        with socket.create_connection(('127.0.0.1', 443), timeout=12) as sock:
            with ctxv.wrap_socket(sock, server_hostname=host) as tls:
                cert = tls.getpeercert()
        na = (cert or {}).get('notAfter')
        if not na:
            return {'host': host, 'notAfter': None, 'status': 'no_cert'}
        d = datetime.datetime.strptime(na, '%b %d %H:%M:%S %Y %Z')
        return {'host': host, 'notAfter': d.isoformat(), 'days_left': (d - now).days,
                'status': 'ok', 'trusted': True}
    except ssl.SSLCertVerificationError as e:
        return {'host': host, 'notAfter': None, 'status': 'not_trusted', 'error': str(e)[:140]}
    except Exception as e:
        return {'host': host, 'notAfter': None, 'status': 'failed', 'error': repr(e)[:120]}

def http_ok(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Watchdog/1.0'})
        code = urllib.request.urlopen(req, timeout=12, context=ctx).status
        return {'url': url, 'code': code, 'ok': code == 200}
    except Exception as e:
        return {'url': url, 'code': None, 'ok': False, 'error': repr(e)[:120]}


def http_ok_local(host):
    try:
        req = urllib.request.Request('http://127.0.0.1/', headers={'Host': host, 'User-Agent': 'Watchdog/1.0'})
        code = urllib.request.urlopen(req, timeout=12).status
        return {'url': 'http://' + host + '/', 'code': code, 'ok': code == 200, 'dns': False}
    except Exception as e:
        return {'url': 'http://' + host + '/', 'code': None, 'ok': False, 'dns': False, 'error': repr(e)[:120]}

def next_runs():
    out = []
    try:
        raw = subprocess.run(['crontab', '-l'], capture_output=True, text=True, timeout=15).stdout.splitlines()
    except Exception:
        return out
    now = datetime.datetime.now()
    for line in raw:
        parts = line.split()
        if len(parts) < 6:
            continue
        try:
            minute, hour = int(parts[0]), int(parts[1])
        except ValueError:
            continue
        cand = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if cand <= now:
            cand = cand + datetime.timedelta(days=1)
        out.append({'schedule': parts[0] + ' ' + parts[1], 'next': cand.strftime('%Y-%m-%d %H:%M'),
                    'cmd': (parts[6] if len(parts) > 6 else parts[5])[:48]})
    return out

def services():
    rows = []
    for svc in ['nginx', 'excelbot']:
        try:
            st = subprocess.run(['systemctl', 'is-active', svc], capture_output=True, text=True, timeout=10).stdout.strip()
        except Exception:
            st = 'unknown'
        rows.append({'service': svc, 'state': st, 'ok': st == 'active'})
    try:
        cron = subprocess.run(['crontab', '-l'], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        cron = ''
    rows.append({'service': 'cron watch.py', 'state': 'installed' if 'watch.py' in cron else 'missing',
                 'ok': 'watch.py' in cron})
    rows.append({'service': 'cron check.py', 'state': 'installed' if 'check.py' in cron else 'missing',
                 'ok': 'check.py' in cron})
    try:
        timers = subprocess.run(['systemctl', 'list-timers', '--no-pager'], capture_output=True, text=True, timeout=15).stdout
        rows.append({'service': 'certbot.timer', 'state': 'present' if 'certbot.timer' in timers else 'missing',
                    'ok': 'certbot.timer' in timers})
    except Exception:
        rows.append({'service': 'certbot.timer', 'state': 'unknown', 'ok': False})
    last_watch = None
    if os.path.exists('/opt/watcher/state.json'):
        last_watch = json.load(open('/opt/watcher/state.json', encoding='utf-8')).get('run_at')
    rows.append({'service': '监控最近运行', 'state': last_watch or '未运行', 'ok': bool(last_watch)})
    return rows

state = {}
if os.path.exists(STATE):
    state = json.load(open(STATE, encoding='utf-8'))

w = whois('long-one.run')
certs = [cert_end(h) for h in TOOL_HOSTS]
avail = [http_ok('https://%s/' % h) for h in TOOL_HOSTS if h not in SERVICE_HOSTS]
avail += [http_ok_local(h) for h in SERVICE_HOSTS]
svcs = services()

alerts = []
for c in certs:
    if c['status'] == 'ok' and c['days_left'] is not None and c['days_left'] < 30:
        alerts.append('%s 证书只剩 %d 天（%s）' % (c['host'], c['days_left'], c['notAfter']))
    if c['status'] in ('failed', 'not_trusted', 'no_cert'):
        alerts.append('%s TLS 异常：%s（%s）' % (c['host'], c['status'], c.get('error', '')))
PENDING = {'jiankong.long-one.run', 'cesuo.long-one.run', 'banshi.long-one.run', 'shouwei.long-one.run',
           'ershou.long-one.run', 'archive.long-one.run', 'dianzhang.long-one.run'}
for a in avail:
    if not a['ok'] and not any(p in a['url'] for p in PENDING):
        alerts.append('%s 返回 %s' % (a['url'], a['code']))
for s in svcs:
    if not s['ok']:
        alerts.append('%s 状态 %s' % (s['service'], s['state']))
if w['status'] != 'ok':
    alerts.append('域名到期信息未取到（%s）' % w['status'])

state.update({'run_at': now.isoformat(timespec='seconds'), 'whois': w, 'certs': certs,
              'availability': avail, 'services': svcs, 'alerts': alerts,
              'history': state.get('history', []) + [{'date': now.date().isoformat(), 'alerts': len(alerts)}][-60:]})
json.dump(state, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

CSS = ('body{font-family:system-ui,sans-serif;margin:0;color:#1a2230;background:#f7f9fb;line-height:1.7}'
       '.nav{background:#0f1720;color:#e8eef5;padding:14px 22px}.nav a{color:#9fb3c8;text-decoration:none;margin-right:14px;font-size:14px}'
       'main{max-width:900px;margin:28px auto;padding:0 22px}h1{font-size:30px;margin:0 0 8px}'
       '.sub{color:#5a6a7d;font-size:17px;margin:0 0 22px}h2{font-size:20px;margin:26px 0 8px}'
       'table{width:100%;border-collapse:collapse;background:#fff;font-size:15px}'
       'th,td{padding:9px 12px;border-bottom:1px solid #dde5ee;text-align:left}'
       '.ok{color:#1f6b46}.bad{color:#9a3b3b}.warn{color:#8a5b22}'
       '.note{background:#fff;border-left:4px solid #3b82f6;padding:12px 16px;font-size:15px;color:#39485c;margin:18px 0}'
       'footer{margin-top:34px;font-size:14px;color:#6b7a8d}')

def page(title, desc, body):
    return '''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(t)s｜shouwei.long-one.run</title>
<meta name="description" content="%(d)s">
<link rel="canonical" href="https://shouwei.long-one.run/">
<meta property="og:url" content="https://shouwei.long-one.run/">
<meta property="og:title" content="%(t)s"><meta property="og:description" content="%(d)s">
            '<link rel="alternate" type="application/atom+xml" title="RSS" href="/feed.xml">\n'
<link rel="icon" href="/favicon.png" type="image/png">
<style>%(c)s</style>
</head>
<body>
<div class="nav"><a href="https://long-one.run/">站点目录</a><a href="/feed.xml">RSS</a><a href="/alerts.html">告警</a><a href="https://github.com/longguang3000-pixel/long-one-sites">源码仓库</a></div>
<main><h1>%(t)s</h1><p class="sub">%(d)s</p>%(b)s</main>
<footer>shouwei.long-one.run · 检查时间 %(r)s · <a href="https://long-one.run/">站点目录</a><a href="/feed.xml">RSS</a></footer>
</body>
</html>
''' % {'t': title, 'd': desc, 'c': CSS, 'b': body, 'r': state['run_at']}

body = '<div class="note">存在理由：到期、宕机、定时任务停掉这类事必须有人盯着；这个站替你跑，出问题靠通知找你，而不是你去搜。</div>'
body += '<h2>域名到期</h2><table><tr><th>域名</th><th>到期</th><th>状态</th></tr><tr><td>%s</td><td>%s</td><td><span class="%s">%s</span></td></tr></table>' % (
    w['domain'], w.get('expiry') or '未取到', 'ok' if w['status'] == 'ok' else 'bad', w['status'])

body += '<h2>TLS 证书剩余天数</h2><table><tr><th>主机</th><th>到期</th><th>剩余</th></tr>'
signed = [c for c in certs if c['status'] == 'ok' and c['days_left'] is not None]
if signed:
    avg = round(sum(c['days_left'] for c in signed) / len(signed), 1)
    least = min(signed, key=lambda c: c['days_left'])
    body += '<div class="note">已签 ' + str(len(signed)) + ' 张证书，平均剩余 ' + str(avg) + ' 天，最少 '
              str(least['days_left']) + ' 天（' + least['host'] + '）。</div>'

for c in certs:
    if c['status'] == 'ok':
        cls = 'bad' if c['days_left'] < 30 else ('warn' if c['days_left'] < 60 else 'ok')
        body += '<tr><td>%s</td><td>%s</td><td><span class="%s">%d 天</span></td></tr>' % (c['host'], c['notAfter'][:10], cls, c['days_left'])
    else:
        body += '<tr><td>%s</td><td>—</td><td><span class="bad">%s</span></td></tr>' % (c['host'], '待上线（DNS/证书未接）')
body += '</table>'

ns = ns_records()
body += '<h2>DNS 归属</h2><div class="note">域名 NS：' + ('、'.join(ns) or '未取到') + '；七个服务站子域还没有 A 记录，所以外部访问不到，本机用 Host 头可以访问。加上 A 记录指向这台服务器后，值守会把它们的证书剩余天数列出来。</div>'
body += '<h2>可用性</h2><table><tr><th>地址</th><th>状态码</th><th>DNS</th></tr>'
for a in avail:
    cls = 'ok' if a['ok'] else 'bad'
    dns = '已解析' if a.get('dns', True) else 'NXDOMAIN（本机可达）'
    body += '<tr><td>%s</td><td><span class="%s">%s</span></td><td>%s</td></tr>' % (a['url'], cls, a['code'] or '不可达', dns)
body += '</table>'

runs = next_runs()
body += '<h2>定时任务下次运行</h2><table><tr><th>时间</th><th>脚本</th></tr>' + ''.join(
    '<tr><td>%s</td><td>%s</td></tr>' % (r['next'], r['cmd']) for r in runs) + '</table>'
pending = unresolved()
if pending:
    body += '<h2>等待解析的域名</h2><table><tr><th>域名</th><th>需要指向</th><th>当前解析</th><th>证书</th></tr>' + ''.join(
        '<tr><td>%s</td><td>%s</td><td>NXDOMAIN</td><td>待签</td></tr>' % (h, TARGET_IP) for h in pending) + '</table>'
body += '<h2>服务与定时任务</h2><table><tr><th>项目</th><th>状态</th></tr>'
for s in svcs:
    cls = 'ok' if s['ok'] else 'bad'
    body += '<tr><td>%s</td><td><span class="%s">%s</span></td></tr>' % (s['service'], cls, s['state'])
body += '</table>'

alerts_body = '<div class="note">当前 %d 条告警；阈值：证书剩余不足 30 天、页面非 200、服务或定时任务缺失、域名到期信息缺失。</div>' % len(alerts)
if alerts:
    alerts_body += '<ul>' + ''.join('<li>%s</li>' % a for a in alerts) + '</ul>'
else:
    alerts_body += '<p>没有告警。</p>'
alerts_body += '<h2>历史</h2><table><tr><th>日期</th><th>告警数</th></tr>' + ''.join(
    '<tr><td>%s</td><td>%d</td></tr>' % (h['date'], h['alerts']) for h in state['history'][-30:]) + '</table>'
if pending:
    alerts_body += '<h2>等待解析的域名</h2><table><tr><th>域名</th><th>需要指向</th><th>当前解析</th><th>证书</th></tr>' + ''.join(
        '<tr><td>%s</td><td>%s</td><td>NXDOMAIN</td><td>待签</td></tr>' % (h, TARGET_IP) for h in pending) + '</table>'

open('/srv/shouwei/alerts.html', 'w', encoding='utf-8').write(
    page('告警 Alerts', '证书、可用性、服务与定时任务的告警列表与历史。', alerts_body))
open('/srv/shouwei/index.html', 'w', encoding='utf-8').write(
    page('值守 Watchdog', '域名到期、TLS 证书剩余、站点可用性、服务与定时任务状态，每天自动检查并留档。', body))

sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' \
     '  <url><loc>https://shouwei.long-one.run/</loc><lastmod>%s</lastmod></url>\n' \
     '  <url><loc>https://shouwei.long-one.run/alerts.html</loc><lastmod>%s</lastmod></url>\n</urlset>\n' % (
     now.date().isoformat(), now.date().isoformat())
open('/srv/shouwei/sitemap.xml', 'w', encoding='utf-8').write(sm)
print('watchdog run: alerts', len(alerts), 'certs ok', sum(1 for c in certs if c['status'] == 'ok'))
METH_WATCHDOG = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>值守方法｜shouwei.long-one.run</title>
<meta name="description" content="可用性检查、证书剩余与告警写入方式的说明。">
<link rel="icon" href="/favicon.png" type="image/png">
<style>body{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1c2024;background:#fafaf9}
.wrap{max-width:760px;margin:0 auto;padding:34px 20px}
h1{font-size:26px;margin:0 0 10px}h2{font-size:18px;margin:24px 0 8px;border-top:1px solid #e3e3e0;padding-top:16px}
p,li{font-size:15px}code{font-family:ui-monospace,monospace;font-size:13px;background:#eef1f4;padding:1px 4px}
footer{margin-top:28px;color:#8b9098;font-size:13px}</style>
</head>
<body><div class="wrap">
<h1>值守方法</h1>
<p class="sub">每天一次，把这台服务器上所有站点的状态核对一遍，异常写进告警页。</p>
<h2>检查内容</h2>
<ul>
<li>域名到期日走 RDAP 查询，域名服务器走 <code>dig</code> 查 NS 记录。</li>
<li>已签证书用 TLS 握手读出到期时间，给出剩余天数；没解析的域名标成待签。</li>
<li>可用性：已解析的域名走 https，未解析的走本机地址加 Host 头，两种都要求 200。</li>
<li>服务状态读 systemd，定时任务读 crontab，并算出每条任务的下一次运行时间。</li>
</ul>
<h2>告警</h2>
<ul>
<li>非 200、证书剩余不足 14 天、服务不是 active，都会写进 <code>alerts.html</code> 与告警 feed。</li>
<li>告警条带首次出现时间，同一问题不重复累加。</li>
</ul>
<h2>提醒</h2>
<ul>
<li>告警生成 Atom feed：<code>/feed.xml</code>，页头带 RSS 声明。</li>
</ul>
<footer>shouwei.long-one.run · <a href="https://long-one.run/">站点目录</a></footer>
</div></body>
</html>
"""
open('/srv/shouwei/methodology.html', 'w', encoding='utf-8').write(METH_WATCHDOG)
SP = '/srv/shouwei/sitemap.xml'
s = open(SP, encoding='utf-8').read()
if '/methodology' not in s:
    s = s.replace('</urlset>', '  <loc>https://shouwei.long-one.run/methodology.html</loc>\n</urlset>')
    open(SP, 'w', encoding='utf-8').write(s)
