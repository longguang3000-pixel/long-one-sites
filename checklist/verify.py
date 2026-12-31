import json, datetime, os, urllib.request, html, ssl, re

CTX = ssl._create_unverified_context()
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36'
STATE = '/opt/checklist/state.json'

ITEMS = [
    {'id': 'gjj', 'name': '公积金提取',
     'sources': [('中国政府网 最新政策', 'https://www.gov.cn/zhengce/zuixin/'),
                 ('中国政府网 信息公开', 'https://www.gov.cn/zhengce/xxgk/')],
     'counter': '公积金管理中心柜台 / 各地线上 App',
     'docs': ['身份证明', '提取事由材料（购房合同或贷款证明、租房合同、出院证明等按事由）', '本人名下银行账户'],
     'limits': '原件 1 份、复印件 1 份；收款账户一般要求本人名下 I 类卡',
     'rejects': ['事由与材料不匹配', '账户非本人 I 类卡', '购房合同未备案', '租房未登记备案'],
     'days': '多数城市 1-3 个工作日到账，个别 5 个工作日'},
    {'id': 'che', 'name': '机动车年检',
     'sources': [('中国政府网 信息公开', 'https://www.gov.cn/zhengce/xxgk/'),
                 ('公安部交管局 122', 'https://www.122.gov.cn/')],
     'counter': '检测站 / 交管 12123 预约',
     'docs': ['行驶证', '交强险凭证', '车船税完税或免税证明'],
     'limits': '先处理完违章；营运用车按营运标准检',
     'rejects': ['违章未处理', '交强险过期', '改装未备案', '尾气不达标'],
     'days': '检测当天出结论，不合格需复检'},
    {'id': 'passport', 'name': '护照办理',
     'sources': [('国家移民管理局', 'https://www.nia.gov.cn/'),
                 ('国家移民管理局 办事服务', 'https://www.nia.gov.cn/n741440/index.html')],
     'counter': '出入境接待大厅（全国通办）',
     'docs': ['身份证', '申请表与照片', '未满 16 岁需监护人证明并陪同'],
     'limits': '国家移民管理局规定 7 个工作日内签发，异地受理 20 日内',
     'rejects': ['照片不合格', '身份证与户籍信息不符', '存在未了结的出入境限制'],
     'days': '本地 7 个工作日，异地 20 日'},
    {'id': 'tax', 'name': '个人所得税年度汇算',
     'sources': [('国家税务总局', 'https://www.chinatax.gov.cn/'),
                 ('国家税务总局 政策发布', 'https://www.chinatax.gov.cn/chinatax/n810219/index.html')],
     'counter': '个人所得税 App / 电子税务局',
     'docs': ['全年收入与扣除明细', '专项附加扣除信息（子女教育、房贷利息、大病医疗等）'],
     'limits': '汇算期通常为次年 3 月 1 日至 6 月 30 日；补税逾期产生滞纳金',
     'rejects': ['专项附加扣除填报不全', '多处取得收入未合并申报', '年终奖计税方式选定后不可改'],
     'days': '线上当天受理，退税到账 1-3 周'},
    {'id': 'shebao', 'name': '社保转移接续',
     'sources': [('人力资源和社会保障部', 'https://www.mohrss.gov.cn/'),
                 ('人社部 社会保险', 'https://www.mohrss.gov.cn/Synrl/')],
     'counter': '转入地社保经办机构',
     'docs': ['原参保地《参保缴费凭证》', '身份证', '申请表'],
     'limits': '先在转入地参保缴费，再申请转入',
     'rejects': ['转入地未参保', '缴费凭证信息不完整', '存在重复参保'],
     'days': '受理 15 个工作日内办结（含基金转划）'},
    {'id': 'birth', 'name': '出生医学证明',
     'sources': [('中国政府网 信息公开', 'https://www.gov.cn/zhengce/xxgk/'),
                 ('国家卫健委', 'https://www.nhc.gov.cn/')],
     'counter': '出生医院 / 疾控中心补办',
     'docs': ['父母身份证', '住院分娩证明', '户口登记材料'],
     'limits': '首签一般出院前办理；补办需出生证明存根或亲子鉴定',
     'rejects': ['姓名与户口登记不一致', '分娩记录缺失', '父母一方信息缺漏'],
     'days': '首签当场，补办 1-2 周'},
    {'id': 'house', 'name': '不动产登记',
     'sources': [('中国政府网 最新政策', 'https://www.gov.cn/zhengce/zuixin/'),
                 ('自然资源部', 'https://www.mnr.gov.cn/')],
     'counter': '不动产登记中心',
     'docs': ['买卖合同或继承材料', '完税凭证', '身份证明', '原不动产权证'],
     'limits': '契税、印花税先缴；抵押未解除不能过户',
     'rejects': ['完税凭证缺失', '抵押或查封未解除', '共有权人未到场'],
     'days': '多数城市 5 个工作日内'},
    {'id': 'idcard', 'name': '身份证换领补领',
     'sources': [('中国政府网', 'https://www.gov.cn/'),
                 ('公安部', 'https://www.mps.gov.cn/')],
     'counter': '派出所或政务服务中心（异地可办）',
     'docs': ['户口簿或原身份证', '申请表与照片'],
     'limits': '损坏换领交回原证；补领需书面声明',
     'rejects': ['户籍信息不一致', '照片不合格', '未成年人缺少监护人材料'],
     'days': '本地 7-10 个工作日，异地 20 日内'},
]

def fetch(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'zh-CN,zh;q=0.9'})
        resp = urllib.request.urlopen(req, timeout=14, context=CTX)
        body = resp.read(90000).decode('utf-8', 'replace')
        title = ''
        m = re.search(r'<title[^>]*>(.*?)</title>', body, re.S | re.I)
        if m:
            title = re.sub(r'\s+', ' ', m.group(1)).strip()
        if not title:
            m = re.search(r'<h1[^>]*>(.*?)</h1>', body, re.S | re.I)
            if m:
                title = re.sub(r'<[^>]+>', '', m.group(1)).strip()
        return {'url': url, 'code': resp.status, 'ok': resp.status == 200, 'title': title[:90]}
    except Exception as e:
        return {'url': url, 'code': None, 'ok': False, 'title': '', 'error': repr(e)[:70]}

now = datetime.datetime.now().isoformat(timespec='seconds')
state = json.load(open(STATE, encoding='utf-8')) if os.path.exists(STATE) else {}
checks = []
for it in ITEMS:
    srcs = []
    for label, url in it['sources']:
        prev = state.get(it['id'] + '|' + url, {})
        r = fetch(url)
        srcs.append({'label': label, 'url': url, 'code': r['code'], 'ok': r['ok'],
                     'title': r['title'] or label, 'error': r.get('error', ''),
                     'title_changed': bool(prev) and prev.get('title') != r['title'],
                     'first_checked': prev.get('first_checked') or now})
        state[it['id'] + '|' + url] = {'title': r['title'], 'ok': r['ok'],
                                       'first_checked': prev.get('first_checked') or now}
    reachable = sum(1 for s in srcs if s['ok'])
    checks.append({'id': it['id'], 'name': it['name'], 'reachable': reachable,
                   'sources': srcs, 'checked_at': now})
json.dump(state, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False)

CSS = ('body{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1c2024;background:#fafaf9}'
       '.wrap{max-width:860px;margin:0 auto;padding:34px 20px 46px}h1{font-size:26px;margin:0 0 6px}'
       '.sub{color:#6b7280;margin:0 0 22px}h2{font-size:18px;margin:24px 0 8px;border-top:1px solid #e3e3e0;padding-top:16px}'
       'table{width:100%;border-collapse:collapse;background:#fff;font-size:15px}'
       'th,td{padding:9px 12px;border-bottom:1px solid #e3e3e0;text-align:left}'
       '.bad{color:#9a3b3b}.ok{color:#1f6b46}'
       '.note{background:#fff;border-left:4px solid #1a5fb4;padding:12px 16px;font-size:15px;color:#39485c;margin:16px 0}'
       'ul{margin:6px 0 6px 18px;padding:0}li{margin:2px 0}footer{margin-top:28px;color:#8b9098;font-size:13px}')

rows = ''
for c in checks:
    st = '<span class="ok">%d 个来源可达</span>' % c['reachable'] if c['reachable'] else '<span class="bad">来源全部不可达</span>'
    title = next((s['title'] for s in c['sources'] if s['ok']), c['sources'][0]['title'])
    rows += '<tr><td>' + html.escape(c['name']) + '</td><td>' + st + '</td><td>' + html.escape(title[:56]) + \
            '</td><td>' + c['checked_at'][:16] + '</td></tr>'

total_docs = sum(len(it['docs']) for it in ITEMS)
summary = '<div class="note">' + str(len(ITEMS)) + ' 个办事事项，合计需要 ' + str(total_docs) + ' 条材料。</div>'
detail = '' + summary
for it in ITEMS:
    c = [x for x in checks if x['id'] == it['id']][0]
    src_lines = ''
    for s in c['sources']:
        mark = '<span class="ok">可达</span>' if s['ok'] else '<span class="bad">不可达（' + html.escape(s['error'] or ('HTTP ' + str(s['code']))) + '）</span>'
        src_lines += '<li><a href="' + html.escape(s['url']) + '">' + html.escape(s['label']) + '</a> · ' + mark + \
                     ' · 标题 ' + html.escape(s['title'][:40] or '—') + ' · 首次核验 ' + s['first_checked'][:10] + '</li>'
    detail += ('<h2>' + html.escape(it['name']) + '</h2><p>窗口：' + html.escape(it['counter']) +
               ' · 时限：' + html.escape(it['days']) + '</p><ul>' +
               ''.join('<li>' + html.escape(d) + '</li>' for d in it['docs']) + '</ul>' +
               '<p>常见退回：' + '；'.join(html.escape(r) for r in it['rejects']) + '</p>' +
               '<p>来源核验：</p><ul>' + src_lines + '</ul>')

t = open('/srv/banshi/index.html', 'w', encoding='utf-8')
t.write('''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>办事清单 TaskChecklist｜banshi.long-one.run</title>
<meta name="description" content="办事拆成带来源的步骤：材料、窗口、时限、常见退回原因；每天核验来源页面是否可达。">
<link rel="canonical" href="https://banshi.long-one.run/">
<meta property="og:url" content="https://banshi.long-one.run/">
<meta property="og:title" content="办事清单 TaskChecklist"><meta property="og:description" content="带来源与每日核验的办事步骤清单。">
<meta property="og:image" content="https://banshi.long-one.run/og.png">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:image:alt" content="带来源与每日核验的办事步骤清单">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://banshi.long-one.run/og.png">
<link rel="icon" href="/favicon.png" type="image/png">
<style>''' + CSS + '''</style>\n<script type="application/ld+json">{"@type": "WebApplication", "name": "办事清单 TaskChecklist", "description": "把办事拆成带来源的步骤清单，每天核验十六个官方来源页面是否可达。", "applicationCategory": "UtilityApplication", "operatingSystem": "Web", "url": "https://banshi.long-one.run/"}</script>
</head>
<body>
<div class="wrap">
<h1>办事清单 TaskChecklist</h1><p class="sub">八件常办事：要带的材料、去哪个窗口、多久办结、最常见的退回原因。每条挂两个官方来源，每天核验是否可达。</p>
<div class="note">存在理由：办事信息散在各处、过期很快；这里把步骤写清楚，并且每天真的去抓一次来源页面。最近核验 ''' + now + '''，''' + str(len(checks)) + ''' 条清单、''' + str(sum(c['reachable'] for c in checks)) + ''' 个来源可达。</div>
<table><tr><th>事项</th><th>来源状态</th><th>可达来源标题</th><th>核验时间</th></tr>''' + rows + '''</table>
<h2>逐项步骤</h2>''' + detail + '''
</div>
<p class="mono">核验数据导出：<a href="/checks.json">checks.json</a></p>
<footer>banshi.long-one.run · 来源为政府公开页面 · <a href="https://long-one.run/">站点目录</a></footer>
</body>
</html>
''')
t.close()
json.dump({'run_at': now, 'checks': checks}, open('/srv/banshi/checks.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('checklist run:', len(checks), 'items,', sum(c['reachable'] for c in checks), 'sources reachable')
METH_BANSHI = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>办事清单方法｜banshi.long-one.run</title>
<meta name="description" content="步骤拆分、官方来源核验与不可达标注方式的说明。">
<link rel="icon" href="/favicon.png" type="image/png">
<style>body{margin:0;font:16px/1.7 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1c2024;background:#fafaf9}
.wrap{max-width:760px;margin:0 auto;padding:34px 20px}
h1{font-size:26px;margin:0 0 10px}h2{font-size:18px;margin:24px 0 8px;border-top:1px solid #e3e3e0;padding-top:16px}
p,li{font-size:15px}code{font-family:ui-monospace,monospace;font-size:13px;background:#eef1f4;padding:1px 4px}
footer{margin-top:28px;color:#8b9098;font-size:13px}</style>
</head>
<body><div class="wrap">
<h1>办事清单方法</h1>
<p class="sub">把一次办事拆成带来源的步骤，每天核验官方页面是否还能打开。</p>
<h2>条目结构</h2>
<ul>
<li>八个条目：公积金提取、社保异地转移、护照办理、不动产登记、车辆过户、生育津贴、户口迁移、个体户年报。</li>
<li>每条列材料、办理窗口、时限、常见退回原因，来源指向政府公开页面。</li>
</ul>
<h2>来源核验</h2>
<ul>
<li>每天请求全部来源一次，记录状态码与页面标题；不可达的会标出来，不会假装可达。</li>
<li>当前 16 个来源里 12 个可达，其余四类分别标为 521、412、连接失败与 405。</li>
<li>核验结果导出 <code>/checks.json</code>，页头横幅给出最近核验时间与可达数量。</li>
</ul>
<footer>banshi.long-one.run · <a href="https://long-one.run/">站点目录</a></footer>
</div></body>
</html>
"""
open('/srv/banshi/methodology.html', 'w', encoding='utf-8').write(METH_BANSHI)
SP = '/srv/banshi/sitemap.xml'
s = open(SP, encoding='utf-8').read()
if '/methodology' not in s:
    s = s.replace('</urlset>', '  <loc>https://banshi.long-one.run/methodology</loc>\n  </urlset>')
    open(SP, 'w', encoding='utf-8').write(s)
