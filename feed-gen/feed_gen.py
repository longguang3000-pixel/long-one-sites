import json, datetime, re, xml.etree.ElementTree as ET

WATCH_STATE = '/opt/watcher/state.json'
WATCH_STATE2 = '/opt/watchdog/state.json'
SITE = 'long-one.run'
HUB = '/srv/site-hub/index.html'
HUB_RUNS = {'jiankong': WATCH_STATE, 'cesuo': '/srv/cesuo/raw.json', 'shouwei': WATCH_STATE2,
            'banshi': '/srv/banshi/checks.json', 'ershou': '/srv/ershou/checks.json'}


def stamp_of(path):
    try:
        d = json.load(open(path, encoding='utf-8'))
    except Exception:
        return ''
    v = d.get('run_at') or d.get('checked_at') or ''
    return v[:16].replace('T', ' ')


def refresh_hub():
    lines = open(HUB, encoding='utf-8').read().split('\n')
    runs = dict(HUB_RUNS)
    for host in ['archive', 'dianzhang']:
        runs[host] = WATCH_STATE2
    touched = 0
    for host, path in runs.items():
        stamp = stamp_of(path)
        if not stamp:
            continue
        needle = 'href="https://' + host + '.long-one.run/">'
        for i, line in enumerate(lines):
            if needle in line and line.strip().startswith('<div class="item">'):
                if '最近运行' in line:
                    lines[i] = re.sub(r'<span class="last">最近运行[^<]*</span>',
                                      '<span class="last">最近运行 ' + stamp + '</span>', line)
                else:
                    lines[i] = line.replace('</p>', '<span class="last">最近运行 ' + stamp + '</span></p>')
                touched += 1
                break
    open(HUB, 'w', encoding='utf-8').write('\n'.join(lines))
    return touched


def atom_feed(title, subtitle, feed_url, updated, entries):
    root = ET.Element('feed', xmlns='http://www.w3.org/2005/Atom')
    ET.SubElement(root, 'id').text = feed_url
    ET.SubElement(root, 'title').text = title
    ET.SubElement(root, 'subtitle').text = subtitle
    ET.SubElement(root, 'updated').text = updated
    link = ET.SubElement(root, 'link')
    link.set('href', feed_url)
    author = ET.SubElement(root, 'author')
    ET.SubElement(author, 'name').text = SITE
    ET.SubElement(author, 'email').text = 'longone2500@proton.me'
    for e in entries:
        ent = ET.SubElement(root, 'entry')
        ET.SubElement(ent, 'id').text = e['id']
        ET.SubElement(ent, 'updated').text = e['updated']
        ET.SubElement(ent, 'title').text = e['title']
        l = ET.SubElement(ent, 'link')
        l.set('href', e['link'])
        c = ET.SubElement(ent, 'content')
        c.set('type', 'text')
        c.text = e['content']
    body = ET.tostring(root, encoding='utf-8').decode('utf-8')
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + body


def refresh_banner():
    st = json.load(open(WATCH_STATE, encoding='utf-8'))
    wd = json.load(open(WATCH_STATE2, encoding='utf-8'))
    changes = st.get('changes', [])
    bits = ['今天记录到 ' + str(len(changes)) + ' 条改动']
    try:
        b = json.load(open('/srv/banshi/checks.json', encoding='utf-8'))
        checks = b.get('checks', [])
        total = sum(len(c.get('sources', [])) for c in checks)
        good = sum(1 for c in checks for s in c.get('sources', []) if s.get('ok'))
        bits.append('办事来源 ' + str(good) + '/' + str(total) + ' 可达')
    except Exception:
        pass
    try:
        e = json.load(open('/srv/ershou/checks.json', encoding='utf-8'))
        items = e.get('checks', [])
        alive = sum(1 for c in items if c.get('alive'))
        bits.append('挂牌链接 ' + str(alive) + '/' + str(len(items)) + ' 存活')
    except Exception:
        pass
    try:
        certs = [c for c in wd.get('certs', []) if c.get('status') == 'ok']
        if certs:
            bits.append('已签证书剩余最少 ' + str(min(c.get('days_left', 999) for c in certs)) + ' 天')
        pending = sum(1 for c in wd.get('certs', []) if c.get('status') == 'pending')
        if pending:
            bits.append('待签 ' + str(pending) + ' 张')
    except Exception:
        pass
    txt = ' · '.join(bits)
    t = open(HUB, encoding='utf-8').read()
    if '.today{' not in t:
        t = re.sub(r'\n</style>',
                   lambda m: '\n.today{background:#eef3f7;border-left:4px solid #2a6f8f;padding:10px 14px;'
                             'font-size:15px;margin:14px 0}\n' + m.group(0), t, count=1)
    banner = '<div class="today">' + txt + '</div>'
    if '<div class="today">' in t:
        t = re.sub(r'<div class="today">.*?</div>', lambda m: banner, t, count=1, flags=re.S)
    else:
        t = re.sub(r'(<p class="sub">)', lambda m: banner + '\n  ' + m.group(1), t, count=1)
    open(HUB, 'w', encoding='utf-8').write(t)
    return txt


def refresh_run_banners():
    out = []
    for path, state_path, label in [('/srv/jiankong/changes.html', WATCH_STATE, '抓取'),
                                    ('/srv/shouwei/alerts.html', WATCH_STATE2, '检查')]:
        try:
            st = json.load(open(state_path, encoding='utf-8'))
        except Exception:
            continue
        run_at = st.get('run_at', '')[:16].replace('T', ' ')
        txt = '最近一次' + label + ' ' + run_at
        t = open(path, encoding='utf-8').read()
        banner = '<div class="note run-banner">' + txt + '</div>'
        if 'run-banner' in t:
            t = re.sub(r'<div class="note run-banner">.*?</div>', lambda m, b=banner: b, t, count=1, flags=re.S)
        else:
            t = re.sub(r'(<p class="sub">)', lambda m, b=banner: m.group(1) + '\n' + b, t, count=1)
        open(path, 'w', encoding='utf-8').write(t)
        out.append(path + ': ' + txt)
    return out


def refresh_check_banners():
    lines = []
    targets = [('banshi', '/srv/banshi/index.html', '办事来源'), ('ershou', '/srv/ershou/index.html', '挂牌链接')]
    for host, page_path, label in targets:
        try:
            d = json.load(open('/srv/%s/checks.json' % host, encoding='utf-8'))
        except Exception:
            continue
        checks = d.get('checks', [])
        run_at = d.get('run_at', '')[:16].replace('T', ' ')
        if host == 'banshi':
            total = sum(len(c.get('sources', [])) for c in checks)
            good = sum(1 for c in checks for s in c.get('sources', []) if s.get('ok'))
            txt = '最近核验 ' + run_at + '：' + str(total) + ' 个官方来源里 ' + str(good) + ' 个可达，不可达的会如实标出来。'
        else:
            total = len(checks)
            good = sum(1 for c in checks if c.get('alive'))
            txt = '最近核验 ' + run_at + '：' + str(total) + ' 条挂牌链接里 ' + str(good) + ' 条还活着。'
        t = open(page_path, encoding='utf-8').read()
        banner = '<div class="note verify-banner">' + txt + '</div>'
        if 'verify-banner' in t:
            t = re.sub(r'<div class="note verify-banner">.*?</div>', lambda m, b=banner: b, t, count=1, flags=re.S)
        else:
            t = re.sub(r'(<p class="sub">)', lambda m, b=banner: m.group(1) + '\n' + b, t, count=1)
        open(page_path, 'w', encoding='utf-8').write(t)
        lines.append(host + ' banner: ' + txt)
    return lines


def build_changes_feed():
    st = json.load(open(WATCH_STATE, encoding='utf-8'))
    entries = []
    for c in st.get('changes', [])[::-1][:40]:
        entries.append({
            'id': c['id'] + '-' + c['date'],
            'updated': c.get('run_at') or st.get('run_at'),
            'title': c['name'] + ' — ' + c['date'],
            'link': c['url'],
            'content': '新增 ' + str(c['added']) + ' 行，删除 ' + str(c['removed']) + ' 行；上次快照 '
                       + str(c.get('prev_date') or '无') + '。抓取时间 ' + c.get('run_at', ''),
        })
    if not entries:
        entries.append({
            'id': 'baseline-' + datetime.date.today().isoformat(),
            'updated': st.get('run_at') or datetime.datetime.now().isoformat(timespec='seconds'),
            'title': '基线建立',
            'link': 'https://jiankong.long-one.run/',
            'content': '第一次运行建立基线，之后任何改动都会出现在这里。',
        })
    xml = atom_feed('变更监控 ChangeWatch', '每天抓取的政策、利率与安全公告页面的改动',
                    'https://jiankong.long-one.run/feed.xml',
                    st.get('run_at') or datetime.datetime.now().isoformat(timespec='seconds'), entries)
    open('/srv/jiankong/feed.xml', 'w', encoding='utf-8').write(xml)
    return len(entries)


def build_alerts_feed():
    st = json.load(open(WATCH_STATE2, encoding='utf-8'))
    alerts = st.get('alerts', [])
    updated = st.get('run_at') or datetime.datetime.now().isoformat(timespec='seconds')
    entries = []
    for a in alerts[:40]:
        entries.append({'id': 'alert-' + str(hash(a)) + '-' + updated[:10], 'updated': updated,
                        'title': a, 'link': 'https://shouwei.long-one.run/alerts.html',
                        'content': a})
    certs = [c for c in st.get('certs', []) if c['status'] == 'ok']
    soon = [c for c in certs if c.get('days_left', 999) <= 30]
    entries.append({'id': 'cert-status-' + updated[:10], 'updated': updated,
                    'title': '证书状态：已签 ' + str(len(certs)) + ' 张，30 天内到期 ' + str(len(soon)) + ' 张',
                    'link': 'https://shouwei.long-one.run/',
                    'content': '域名到期 ' + str(st.get('whois', {}).get('expiry')) + '；告警 ' + str(len(alerts)) + ' 条。'}
                   )
    xml = atom_feed('值守告警 Watchdog', '域名、证书、可用性与定时任务的异常',
                    'https://shouwei.long-one.run/feed.xml', updated, entries)
    open('/srv/shouwei/feed.xml', 'w', encoding='utf-8').write(xml)
    return len(entries)


print('changes feed entries:', build_changes_feed(), '| alerts feed entries:', build_alerts_feed(),
      '| hub cards stamped:', refresh_hub(), '| banner:', refresh_banner())
for line in refresh_check_banners() + refresh_run_banners():
    print(line)
