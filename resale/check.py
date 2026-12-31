import json, datetime, os, urllib.request, ssl, html, re

CTX = ssl._create_unverified_context()
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36'
DATA = '/opt/resale/items.json'
CHECKS = '/srv/ershou/checks.json'
HIST = '/opt/resale/history.json'

DEFAULT = [
    {'id': 'iphone12', 'name': 'iPhone 12 128G 国行（电池 84%）', 'platform': '闲鱼',
     'url': 'https://www.goofish.com/', 'listed': '2026-12-20', 'price': 1350, 'status': '在售',
     'note': '示例条目，把 url 换成你自己的挂牌页'},
    {'id': 'kindle', 'name': 'Kindle Paperwhite 4（8G，带保护套）', 'platform': '转转',
     'url': 'https://www.zhuanzhuan.com/', 'listed': '2026-12-22', 'price': 420, 'status': '在售',
     'note': '示例条目，把 url 换成你自己的挂牌页'},
    {'id': 'kb61', 'name': '61 键机械键盘（Gateron 红轴，无灯）', 'platform': '爱回收',
     'url': 'https://aihuishou.com/', 'listed': '2026-12-26', 'price': 180, 'status': '在售',
     'note': '示例条目，把 url 换成你自己的回收下单页'},
]
if not os.path.exists(DATA):
    json.dump(DEFAULT, open(DATA, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
items = json.load(open(DATA, encoding='utf-8'))

hist = json.load(open(HIST, encoding='utf-8')) if os.path.exists(HIST) else {}
now = datetime.datetime.now().isoformat(timespec='seconds')
checks = []
for it in items:
    prev = hist.get(it['id'])
    price_changed = bool(prev) and prev.get('price') != it['price']
    if price_changed:
        hist[it['id']] = {'price': it['price'], 'changed_at': now,
                          'from': prev.get('price'), 'listed': it['listed']}
    elif not prev:
        hist[it['id']] = {'price': it['price'], 'changed_at': now, 'from': None, 'listed': it['listed']}
    try:
        req = urllib.request.Request(it['url'], headers={'User-Agent': UA, 'Accept-Language': 'zh-CN,zh;q=0.9'})
        resp = urllib.request.urlopen(req, timeout=14, context=CTX)
        body = resp.read(90000).decode('utf-8', 'replace')
        title = ''
        m = re.search(r'<title[^>]*>(.*?)</title>', body, re.S | re.I)
        if m:
            title = re.sub(r'\s+', ' ', m.group(1)).strip()
        checks.append({'id': it['id'], 'name': it['name'], 'platform': it['platform'], 'url': it['url'],
                       'listed': it['listed'], 'price': it['price'], 'status': it['status'],
                       'alive': resp.status == 200, 'code': resp.status, 'title': title[:70],
                       'checked_at': now, 'price_changed': price_changed,
                       'first_checked': prev.get('changed_at') or now})
    except Exception as e:
        checks.append({'id': it['id'], 'name': it['name'], 'platform': it['platform'], 'url': it['url'],
                       'listed': it['listed'], 'price': it['price'], 'status': it['status'],
                       'alive': False, 'code': None, 'title': '', 'error': repr(e)[:70],
                       'checked_at': now, 'price_changed': price_changed,
                       'first_checked': prev.get('changed_at') or now})
json.dump(hist, open(HIST, 'w', encoding='utf-8'), ensure_ascii=False)

alive = sum(1 for c in checks if c['alive'])
rows = ''
for c in checks:
    mark = '<span class="ok">链接可达</span>' if c['alive'] else '<span class="bad">链接不可达（' + html.escape(c.get('error', '') or 'HTTP ' + str(c['code'])) + '）</span>'
    listed_days = (datetime.date.today() - datetime.date.fromisoformat(c['listed'])).days
    rows += ('<tr><td>' + html.escape(c['name']) + '</td><td>' + html.escape(c['platform']) +
             '</td><td>' + str(c['price']) + ' 元</td><td>' + str(listed_days) + ' 天</td><td>' + mark +
             '</td><td>' + c['checked_at'][:16] + '</td></tr>')

price_hist = ''
for it in items:
    h = hist.get(it['id'], {})
    drops = sum(1 for k, v in hist.items() if k == it['id'] and v.get('from') is not None)
    price_hist += ('<h2>' + html.escape(it['name']) + '</h2><p>' + html.escape(it['platform']) +
                   ' · 挂牌 ' + it['listed'] + ' · 现价 ' + str(it['price']) + ' 元 · 状态 ' + html.escape(it['status']) +
                   ' · 调价次数 ' + str(drops) + '（最近一次 ' + (h.get('changed_at') or '')[:10] +
                   ('，从 ' + str(h['from']) + ' 元' if h.get('from') is not None else '') + '）</p>' +
                   '<p class="mono">链接 <a href="' + html.escape(it['url']) + '">' + html.escape(it['url']) + '</a> · ' +
                   html.escape(it['note']) + '</p>')

CSS = ('body{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1c2024;background:#fafaf9}'
       '.wrap{max-width:860px;margin:0 auto;padding:34px 20px 46px}h1{font-size:26px;margin:0 0 6px}'
       '.sub{color:#6b7280;margin:0 0 22px}h2{font-size:18px;margin:24px 0 8px;border-top:1px solid #e3e3e0;padding-top:16px}'
       'table{width:100%;border-collapse:collapse;background:#fff;font-size:15px}'
       'th,td{padding:9px 12px;border-bottom:1px solid #e3e3e0;text-align:left}'
       '.bad{color:#9a3b3b}.ok{color:#1f6b46}'
       '.note{background:#fff;border-left:4px solid #1a5fb4;padding:12px 16px;font-size:15px;color:#39485c;margin:16px 0}'
       '.mono{font-family:ui-monospace,monospace;font-size:13px;color:#39485c}footer{margin-top:28px;color:#8b9098;font-size:13px}')

OG_HTML = ('<meta property="og:image" content="https://ershou.long-one.run/og.png">'
           '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
           '<meta property="og:image:alt" content="二手挂牌台账与每日链接存活检查">'
           '<meta name="twitter:card" content="summary_large_image">'
           '<meta name="twitter:image" content="https://ershou.long-one.run/og.png">\n')

total = sum(int(c['price']) for c in checks)
plats = {}
for c in checks:
statuses = {}
for c in checks:
    statuses[c['status']] = statuses.get(c['status'], 0) + 1
    plats[c['platform']] = plats.get(c['platform'], 0) + 1
summary = '<div class="note">合计估值 ' + str(total) + ' 元，按平台：' + ' / '.join(k + ' ' + str(v) + ' 条' for k, v in plats.items()) + '；按状态：' + ' / '.join(k + ' ' + str(v) + ' 条' for k, v in statuses.items()) + '。</div>'
    k + ' ' + str(v) + ' 条' for k, v in plats.items()) + '</div>'

open('/srv/ershou/index.html', 'w', encoding='utf-8').write(
    '<!doctype html>\n<html lang="zh-CN">\n<head>\n'
    '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'
    '<title>二手追踪 ResaleTrack｜ershou.long-one.run</title>\n'
    '<meta name="description" content="挂出去的东西的台账：挂牌天数、现价、调价次数、链接存活每天检查一次。\n">\n'
    '<link rel="canonical" href="https://ershou.long-one.run/">\n'
    '<meta property="og:url" content="https://ershou.long-one.run/">\n'
    '<meta property="og:title" content="二手追踪 ResaleTrack"><meta property="og:description" content="二手挂牌台账与每日链接存活检查。">\n'
    '<link rel="icon" href="/favicon.png" type="image/png">\n<style>' + CSS + '</style>\n<script type="application/ld+json">{"@type": "WebApplication", "name": "二手追踪 ResaleTrack", "description": "二手挂牌台账：挂牌天数、现价、调价次数，每天检查挂牌链接是否存活。", "applicationCategory": "UtilityApplication", "operatingSystem": "Web", "url": "https://ershou.long-one.run/"}</script>\n' + OG_HTML + '</head>\n<body>\n'
    '<div class="wrap">\n'
    '<h1>二手追踪 ResaleTrack</h1><p class="sub">自己挂出去的东西记在这里：挂牌多久、现价多少、调过几次价、链接还在不在。</p>\n'
    '<div class="note">存在理由：挂牌后没人提醒你降价、链接挂了也不知道；这台服务器每天检查一次链接，并把调价记下。'
    '最近检查 ' + now + '，' + str(len(checks)) + ' 条挂牌、' + str(alive) + ' 条链接可达。</div>\n' +
    summary + '<table><tr><th>物品</th><th>平台</th><th>现价</th><th>挂牌天数</th><th>链接状态</th><th>检查时间</th></tr>' + rows + '</table>\n'
    '<h2>条目详情</h2>' + price_hist +
    '<p class="mono">条目与价格在本机 <code>/opt/resale/items.json</code> 维护；改了价格，下一次运行会自动记进调价历史。</p>\n'
    '</div>\n<p class="mono">数据导出：<a href="/items.json">items.json</a> · <a href="/history.json">history.json</a> · 折线：<a href="/history.svg">history.svg</a></p>\n<img src="/history.svg" alt="挂牌现价与挂牌天数" width="680" height="280">\n<footer>ershou.long-one.run · <a href="https://long-one.run/">站点目录</a></footer>\n</body>\n</html>\n')
json.dump({'run_at': now, 'checks': checks}, open(CHECKS, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('resale run:', len(checks), 'items,', alive, 'links alive')
METH_RESALE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>二手追踪方法｜ershou.long-one.run</title>
<meta name="description" content="挂牌台账、链接存活检查与调价历史的记录方式说明。">
<link rel="icon" href="/favicon.png" type="image/png">
<style>body{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1c2024;background:#fafaf9}
.wrap{max-width:760px;margin:0 auto;padding:34px 20px}
h1{font-size:26px;margin:0 0 10px}h2{font-size:18px;margin:24px 0 8px;border-top:1px solid #e3e3e0;padding-top:16px}
p,li{font-size:15px}code{font-family:ui-monospace,monospace;font-size:13px;background:#eef1f4;padding:1px 4px}
footer{margin-top:28px;color:#8b9098;font-size:13px}</style>
</head>
<body><div class="wrap">
<h1>二手追踪方法</h1>
<p class="sub">挂出去的东西记在本机，每天检查一次链接还在不在，价格变化自动进历史。</p>
<h2>数据来源</h2>
<ul>
<li>条目和价格维护在 <code>/opt/resale/items.json</code>；改价格后下一次运行会把旧价记进调价历史。</li>
<li>调价历史写在 <code>/opt/resale/history.json</code>，页面折线图 <code>/history.svg</code> 由同一份数据生成。</li>
</ul>
<h2>链接检查</h2>
<ul>
<li>每条挂牌链接每天请求一次，记录状态码与页面标题；不可达会标红并留在台账里。</li>
<li>核验结果导出 <code>/checks.json</code>，页头带最近核验时间与可达数量。</li>
</ul>
<h2>当前条目</h2>
<ul>
<li>三条是示例（闲鱼、转转、爱回收），把 url 换成你自己的挂牌页就会按真实数据跑。</li>
</ul>
<footer>ershou.long-one.run · <a href="https://long-one.run/">站点目录</a></footer>
</div></body>
</html>
"""
open('/srv/ershou/methodology.html', 'w', encoding='utf-8').write(METH_RESALE)
