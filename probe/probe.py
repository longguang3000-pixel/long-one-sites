import socket
import json, socket, ssl, time, urllib.request, datetime, os, concurrent.futures

HOSTS = ['long-one.run', 'kingkong.long-one.run', 'longone.long-one.run', 'gesui.long-one.run',
         'fangdai.long-one.run', 'devtools.long-one.run', 'danwei.long-one.run', 'zishu.long-one.run',
         'riqi.long-one.run']
PATHS = {'static-home': '/', 'sitemap': '/sitemap.xml', 'robots': '/robots.txt'}

SERVICE_HOSTS = ['jiankong.long-one.run', 'cesuo.long-one.run', 'banshi.long-one.run',
             'shouwei.long-one.run', 'ershou.long-one.run', 'archive.long-one.run',
             'dianzhang.long-one.run']
DYNAMIC = 'https://longone.long-one.run/'
STATE = '/opt/probe/history.json'
ctx = ssl._create_unverified_context()
UA = 'ProbeSet/1.0 (local measurement)'

def dns_time(host):
    t0 = time.perf_counter()
    try:
        socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        return {'host': host, 'ms': round((time.perf_counter() - t0) * 1000, 2), 'ok': True}
    except Exception as e:
        return {'host': host, 'ms': None, 'ok': False, 'error': repr(e)[:90]}

def tls_time(host):
    t0 = time.perf_counter()
    try:
        c = ssl.create_default_context()
        c.set_alpn_protocols(['h2', 'http/1.1'])
        with socket.create_connection(('127.0.0.1', 443), timeout=10) as s:
            with c.wrap_socket(s, server_hostname=host) as tls:
                ver = tls.version()
                cipher = tls.cipher()[0]
                alpn = tls.selected_alpn_protocol() or 'none'
        return {'host': host, 'ms': round((time.perf_counter() - t0) * 1000, 2), 'version': ver,
                'cipher': cipher, 'alpn': alpn, 'ok': True}
    except Exception as e:
        return {'host': host, 'ms': None, 'ok': False, 'error': repr(e)[:90]}


def http_time(url, gzip=False):
    t0 = time.perf_counter()
    try:
        headers = {'User-Agent': UA}
        if gzip:
            headers['Accept-Encoding'] = 'gzip'
        req = urllib.request.Request(url, headers=headers)
        resp = urllib.request.urlopen(req, timeout=15, context=ctx)
        body = resp.read()
        elapsed = round((time.perf_counter() - t0) * 1000, 2)
        enc = resp.headers.get('Content-Encoding', 'none')
        return {'url': url, 'ms': elapsed, 'bytes': len(body), 'encoding': enc,
                'code': resp.status, 'ok': resp.status == 200}
    except Exception as e:
        return {'url': url, 'ms': None, 'bytes': None, 'encoding': None, 'code': None,
                'ok': False, 'error': repr(e)[:90]}


def samples(url, n=20, host=None):
    vals = []
    for _ in range(n):
        try:
            headers = {'User-Agent': UA}
            if host:
                headers['Host'] = host
            t0 = time.perf_counter()
            r = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15)
            r.read()
            vals.append((time.perf_counter() - t0) * 1000)
        except Exception:
            pass
    if not vals:
        return None
    vals.sort()
    def pct(p):
        return round(vals[min(len(vals) - 1, int(len(vals) * p))], 2)
    return {'url': url, 'samples': len(vals), 'min': round(vals[0], 2), 'p50': pct(0.5),
            'p95': pct(0.95), 'max': round(vals[-1], 2)}

def http_local(host, gzip=False):
    t0 = time.perf_counter()
    try:
        headers = {'Host': host, 'User-Agent': UA}
        if gzip:
            headers['Accept-Encoding'] = 'gzip'
        resp = urllib.request.urlopen(urllib.request.Request('http://127.0.0.1/', headers=headers), timeout=15)
        body = resp.read()
        return {'url': 'http://' + host + '/', 'ms': round((time.perf_counter() - t0) * 1000, 2),
                'bytes': len(body), 'encoding': resp.headers.get('Content-Encoding', 'none'),
                'code': resp.status, 'ok': resp.status == 200}
    except Exception as e:
        return {'url': 'http://' + host + '/', 'ms': None, 'bytes': None, 'encoding': None,
                'code': None, 'ok': False, 'error': repr(e)[:90]}

def throughput_local(host, workers=8, total=40):
    def one():
        try:
            r = urllib.request.urlopen(urllib.request.Request('http://127.0.0.1/', headers={'Host': host, 'User-Agent': UA}),
                                       timeout=15)
            r.read()
            return r.status == 200
        except Exception:
            return False
    t0 = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(lambda _: one(), range(total)))
    dur = time.perf_counter() - t0
    ok = sum(res)
    return {'url': 'http://' + host + '/', 'workers': workers, 'requests': total, 'success': ok,
            'seconds': round(dur, 2), 'rps': round(ok / dur, 1)}

def throughput(url, workers=16, total=80):
    def one():
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            r = urllib.request.urlopen(req, timeout=15, context=ctx)
            r.read()
            return r.status == 200
        except Exception:
            return False
    t0 = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(lambda _: one(), range(total)))
    dur = time.perf_counter() - t0
    ok = sum(res)
    return {'url': url, 'workers': workers, 'requests': total, 'success': ok,
            'seconds': round(dur, 2), 'rps': round(ok / dur, 1)}

run_at = datetime.datetime.now().isoformat(timespec='seconds')
data = {'run_at': run_at, 'dns': [dns_time(h) for h in HOSTS],
        'tls': [tls_time(h) for h in HOSTS],
        'http': [], 'gzip': [], 'throughput': []}
for h in HOSTS:
    plain = http_time('https://%s/' % h, gzip=False)
    gz = http_time('https://%s/' % h, gzip=True)
    data['http'].append(plain)
    ratio = None
    if plain.get('bytes') and gz.get('bytes'):
        ratio = round(gz['bytes'] / plain['bytes'], 3)
    data['gzip'].append({'host': h, 'uncompressed': plain.get('bytes'), 'compressed': gz.get('bytes'),
                         'encoding': gz.get('encoding'), 'ratio': ratio})
data['throughput'] = [throughput('https://long-one.run/'), throughput(DYNAMIC)]
svc_http = []
svc_gzip = []
for h in SERVICE_HOSTS:
    plain = http_local(h)
    gz = http_local(h, gzip=True)
    svc_http.append(plain)
    ratio = round(gz['bytes'] / plain['bytes'], 3) if plain.get('bytes') and gz.get('bytes') else None
    svc_gzip.append({'host': h, 'uncompressed': plain.get('bytes'), 'compressed': gz.get('bytes'),
                     'encoding': gz.get('encoding'), 'ratio': ratio, 'dns_pending': True})
data['http'] += svc_http
data['gzip'] += svc_gzip
data['throughput'] += [throughput_local(h) for h in SERVICE_HOSTS]
data['latency'] = [samples('https://long-one.run/'), samples(DYNAMIC)]
for h in SERVICE_HOSTS:
    s = samples('http://127.0.0.1/', host=h)
    if s:
        data['latency'].append(s)

hist = []
if os.path.exists(STATE):
    hist = json.load(open(STATE, encoding='utf-8'))
for h in SERVICE_HOSTS:
    try:
        t0 = time.perf_counter()
        socket.getaddrinfo(h, 443, type=socket.SOCK_STREAM)
        data['dns'].append({'host': h, 'ms': round((time.perf_counter() - t0) * 1000, 2), 'ok': True})
    except Exception:
        data['dns'].append({'host': h, 'ms': None, 'ok': False, 'error': 'NXDOMAIN'})
hist.append({'run_at': run_at, 'dns_ms': [d['ms'] for d in data['dns']],
             'tls_ms': [t['ms'] for t in data['tls']],
             'http_ms': [x['ms'] for x in data['http']],
             'rps': [x['rps'] for x in data['throughput']]})
json.dump(hist[-40:], open(STATE, 'w', encoding='utf-8'), ensure_ascii=False)
json.dump(data, open('/srv/cesuo/raw.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

CSS = ('body{font-family:system-ui,sans-serif;margin:0;color:#1a2230;background:#f7f9fb;line-height:1.7}'
       '.nav{background:#0f1720;color:#e8eef5;padding:14px 22px}.nav a{color:#9fb3c8;text-decoration:none;margin-right:14px;font-size:14px}'
       'main{max-width:900px;margin:28px auto;padding:0 22px}h1{font-size:30px;margin:0 0 8px}'
       '.sub{color:#5a6a7d;font-size:17px;margin:0 0 22px}h2{font-size:20px;margin:26px 0 8px}'
       'table{width:100%;border-collapse:collapse;background:#fff;font-size:15px}'
       'th,td{padding:9px 12px;border-bottom:1px solid #dde5ee;text-align:left}'
       '.bad{color:#9a3b3b}'
       '.note{background:#fff;border-left:4px solid #3b82f6;padding:12px 16px;font-size:15px;color:#39485c;margin:18px 0}'
       'footer{margin-top:34px;font-size:14px;color:#6b7a8d}')

def td(v, unit=''):
    if v is None:
        return '<span class="bad">未通过</span>'
    return '%s%s' % (v, unit)

body = '<div class="note">存在理由：这些数字是这台机器上跑出来的，带运行时间、方法和原始 JSON；不引用别人的结论，别人也没法替你跑。</div>'
body += '<h2>DNS 解析耗时</h2><table><tr><th>主机</th><th>毫秒</th></tr>' + ''.join(
    '<tr><td>%s</td><td>%s</td></tr>' % (d['host'], td(d['ms'])) for d in data['dns']) + '</table>'
tls_ms = [r['ms'] for r in data['tls'] if r.get('ms')]
fastest = min(data['tls'], key=lambda r: r['ms'] if r.get('ms') else 10 ** 9)
if tls_ms:
    body += '<div class="note">TLS 握手平均 ' + str(round(sum(tls_ms) / len(tls_ms), 2)) + ' ms，最快 ' + str(fastest['ms']) + ' ms（' + fastest['host'] + '，ALPN ' + fastest.get('alpn', 'none') + '）。</div>'
body += '<h2>TLS 握手耗时（含版本、套件与 ALPN）</h2><table><tr><th>主机</th><th>毫秒</th><th>版本</th><th>套件</th><th>ALPN</th></tr>' + ''.join(
    '<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (t['host'], td(t['ms']), t.get('version') or '—',
        t.get('cipher') or '—', t.get('alpn') or '—')
    for t in data['tls']) + '</table>'
body += '<h2>延迟分布（每站 20 次采样）</h2><table><tr><th>地址</th><th>最小</th><th>P50</th><th>P95</th><th>最大</th></tr>'
for x in data['latency']:
    body += '<tr><td>%s</td><td>%s ms</td><td>%s ms</td><td>%s ms</td><td>%s ms</td></tr>' % (
        x['url'], td(x['min']), td(x['p50']), td(x['p95']), td(x['max']))
body += '</table>'
body += '<h2>首页响应耗时</h2><table><tr><th>地址</th><th>毫秒</th><th>字节</th><th>压缩</th><th>状态</th></tr>' + ''.join(
    '<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (x['url'], td(x['ms']), x.get('bytes') or '—', x.get('encoding') or '—', x.get('code') or '—')
    for x in data['http']) + '</table>'
body += '<h2>gzip 压缩比</h2><table><tr><th>主机</th><th>未压缩</th><th>压缩后</th><th>比值</th></tr>' + ''.join(
    '<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (g['host'], g['uncompressed'] or '—', g['compressed'] or '—',
                                                               td(g['ratio'])) for g in data['gzip']) + '</table>'
body += '<h2>并发吞吐（16 线程）</h2><table><tr><th>地址</th><th>请求数</th><th>成功</th><th>秒</th><th>每秒请求</th></tr>' + ''.join(
    '<tr><td>%s</td><td>%d</td><td>%d</td><td>%s</td><td>%s</td></tr>' % (x['url'], x['requests'], x['success'], x['seconds'], x['rps'])
    for x in data['throughput']) + '</table>'
if hist:
    last = hist[-1]
    ms = [v for v in last.get('dns_ms', []) if v]
    rps = [x for x in last.get('rps', []) if x]
    body += '<div class="note">最近一次运行 ' + last['run_at'][:16].replace('T', ' ') + '：DNS 平均 ' + \
            (str(round(sum(ms) / len(ms), 2)) if ms else '无数据') + ' ms，并发吞吐平均 ' + \
            (str(round(sum(rps) / len(rps), 1)) if rps else '无数据') + ' rps。</div>'
trend = hist[-10:][::-1]
trend_rows = []
for h in trend:
    ms = [v for v in h.get('dns_ms', []) if v]
    rps = [x for x in h.get('rps', []) if x]
    trend_rows.append('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (
        h['run_at'][:16].replace('T', ' '),
        td(round(sum(ms) / len(ms), 2) if ms else None),
        td(round(sum(rps) / len(rps), 1) if rps else None)))
body += '<h2>最近 %d 次运行对比</h2><table><tr><th>运行时间</th><th>DNS 平均毫秒</th><th>并发吞吐平均 rps</th></tr>' % len(trend_rows) + ''.join(trend_rows) + '</table>'
open('/srv/cesuo/index.html', 'w', encoding='utf-8').write(
    '''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>实测数据 ProbeSet｜cesuo.long-one.run</title>
<meta name="description" content="DNS、TLS 握手、响应耗时、gzip 压缩比与并发吞吐的真实测量数据，每次运行留档。">
<link rel="canonical" href="https://cesuo.long-one.run/">
<meta property="og:url" content="https://cesuo.long-one.run/">
<meta property="og:title" content="实测数据 ProbeSet"><meta property="og:description" content="本机跑出来的性能实测数据，带方法与原始输出。">
<link rel="icon" href="/favicon.png" type="image/png">
<style>%(c)s</style>
</head>
<body>
<div class="nav"><a href="https://long-one.run/">站点目录</a><a href="/raw.json">原始数据</a><a href="/methodology.html">测量方法</a><a href="https://github.com/longguang3000-pixel/long-one-sites">源码仓库</a></div>
<main><h1>实测数据 ProbeSet</h1><p class="sub">每个数字都在本机跑出来：DNS 解析、TLS 握手、响应耗时、gzip 压缩比、并发吞吐。</p>%(b)s</main>
<footer>运行时间 %(r)s · <a href="/raw.json">raw.json</a> · <a href="https://long-one.run/">站点目录</a></footer>
</body>
</html>
''' % {'c': CSS, 'b': body, 'r': run_at})

meth = ('<div class="note">方法：DNS 用 socket.getaddrinfo；TLS 用 ssl.create_default_context 握手到本机 443（经 nginx stream SNI 分流）；'
        'HTTP 用 urllib，分别在不带与带 Accept-Encoding: gzip 两种情况下取字节数与耗时；吞吐用 16 线程发 80 个请求统计成功数与每秒请求数。</div>'
        '<p>运行环境：这台服务器（nginx + gunicorn），每天定时重跑，历史保留最近 40 次。</p>'
        '<p>已知限制：新上线的七个站还没有 DNS 与证书，相关项标记为未通过，上线后会自然纳入。</p>')
open('/srv/cesuo/methodology.html', 'w', encoding='utf-8').write(
    '''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>测量方法｜cesuo.long-one.run</title>
<meta name="description" content="每项指标使用的测量方法与已知限制。">
<link rel="canonical" href="https://cesuo.long-one.run/methodology.html">
<meta property="og:url" content="https://cesuo.long-one.run/methodology.html">
<link rel="icon" href="/favicon.png" type="image/png">
<style>%(c)s</style>
</head>
<body>
<div class="nav"><a href="https://long-one.run/">站点目录</a><a href="/">最新数据</a><a href="/raw.json">原始数据</a></div>
<main><h1>测量方法</h1><p class="sub">数据可复现：方法写清楚，任何人可以在同类环境重跑。</p>%(m)s</main>
<footer>cesuo.long-one.run · <a href="https://long-one.run/">站点目录</a></footer>
</body>
</html>
''' % {'c': CSS, 'm': meth})

sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' \
     '  <url><loc>https://cesuo.long-one.run/</loc><lastmod>%s</lastmod></url>\n' \
     '  <url><loc>https://cesuo.long-one.run/methodology.html</loc><lastmod>%s</lastmod></url>\n</urlset>\n' % (
     datetime.date.today().isoformat(), datetime.date.today().isoformat())
open('/srv/cesuo/sitemap.xml', 'w', encoding='utf-8').write(sm)
print('probe run:', len(data['dns']), 'dns,', len(data['tls']), 'tls,', len(data['throughput']), 'throughput sets')
