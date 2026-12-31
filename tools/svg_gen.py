import json, datetime, html

items = json.load(open('/opt/resale/items.json', encoding='utf-8'))
hist = json.load(open('/opt/resale/history.json', encoding='utf-8'))
today = datetime.date.today()
max_price = max([i['price'] for i in items]) or 1
W, H, pad = 680, 280, 40
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H)]
svg.append('<rect width="%d" height="%d" fill="#fafaf9"/>' % (W, H))
y = 34
for i in items:
    days = (today - datetime.date.fromisoformat(i['listed'])).days
    price = hist.get(i['id'], {}).get('price', i['price'])
    w = int((price / max_price) * (W - pad * 2))
    svg.append('<rect x="%d" y="%d" width="%d" height="22" fill="#2a6f8f"/>' % (pad, y, w))
    svg.append('<text x="%d" y="%d" font-size="14" fill="#1c2024">%s · ¥%d · 挂牌 %d 天</text>'
               % (pad + 8, y + 15, html.escape(i['name'][:24]), price, days))
    y += 62
svg.append('<text x="%d" y="%d" font-size="12" fill="#8a929c">价格取自台账，每天 6:50 核验挂牌链接存活</text>' % (pad, y + 6))
svg.append('</svg>')
open('/srv/ershou/history.svg', 'w', encoding='utf-8').write('\n'.join(svg))
print('svg bars:', len(items), '| max price:', max_price)
