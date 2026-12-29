#!/usr/bin/env python3
"""简历工坊收录补丁：给子页补 JSON-LD（WebApplication/WebPage + BreadcrumbList），
   给 404 补 robots noindex,follow。幂等：已存在的页面不再重复插入。原件备份 .bak_seo。"""
import json
import os
import sys

ROOT = '/srv/resume-forge'
SITE = 'https://kingkong.long-one.run'

CRUMB = lambda names: {
    '@type': 'BreadcrumbList',
    'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': '首页', 'item': SITE + '/index.html'},
        {'@type': 'ListItem', 'position': 2, 'name': names[0], 'item': names[1]},
    ],
}

BLOCKS = {
    'builder.html': {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'WebApplication',
                'name': '简历编辑器 · ResumeForge',
                'url': SITE + '/builder.html',
                'applicationCategory': 'BusinessApplication',
                'operatingSystem': 'Web',
                'description': '免费简历编辑器：多套专业模板、实时预览、ATS 八维评分、JD 关键词匹配、弱句改写，导出 PDF / DOCX / JSON / PNG。无需注册，数据只存本机。',
                'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'CNY'},
                'featureList': ['引导式填写', '八维 ATS 评分', 'JD 关键词匹配', '弱句改强句', 'PDF / DOCX / PNG 导出', '数据只存本机'],
            },
            CRUMB(['简历编辑器', SITE + '/builder.html']),
        ],
    },
    'ats.html': {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'WebApplication',
                'name': 'ATS 体检 · 给现有简历打分',
                'url': SITE + '/ats.html',
                'applicationCategory': 'BusinessApplication',
                'operatingSystem': 'Web',
                'description': '粘贴现有简历文字，立刻给出总分、八维诊断、逐条修法和 ATS 实际读到的文本；可一键进编辑器继续改写。免费，数据只存本机。',
                'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'CNY'},
                'featureList': ['总分与八维诊断', '逐条修法建议', 'ATS 解析预览', '一键转入编辑器'],
            },
            CRUMB(['ATS 体检', SITE + '/ats.html']),
        ],
    },
    'guide.html': {
        '@context': 'https://schema.org',
        '@graph': [
            {
                '@type': 'WebPage',
                'name': '求职指南 · 简历怎么写才不会被刷掉',
                'url': SITE + '/guide.html',
                'description': '简历写法指南：一页纸结构、量化句式、弱句改强句、ATS 解析原理、应届生与转行策略、投递节奏、面试口述、谈薪定价。',
                'inLanguage': 'zh-CN',
                'isPartOf': {'@type': 'WebSite', 'name': 'ResumeForge 简历工坊', 'url': SITE + '/index.html'},
            },
            CRUMB(['求职指南', SITE + '/guide.html']),
        ],
    },
}


def insert_ld(page, block):
    path = os.path.join(ROOT, page)
    if not os.path.isfile(path):
        return '缺文件'
    html = open(path, 'r', encoding='utf-8').read()
    if 'application/ld+json' in html:
        return '已有 JSON-LD，跳过'
    if '</head>' not in html:
        return '没有 </head>'
    tag = '<script type="application/ld+json">\n%s\n</script>\n' % json.dumps(block, ensure_ascii=False, indent=2)
    backup(path)
    open(path, 'w', encoding='utf-8').write(html.replace('</head>', tag + '</head>', 1))
    return '已插入 JSON-LD'


def backup(path):
    bak = path + '.bak_seo'
    if not os.path.exists(bak):
        import shutil
        shutil.copy2(path, bak)


def fix_404():
    path = os.path.join(ROOT, '404.html')
    if not os.path.isfile(path):
        return '缺 404'
    html = open(path, 'r', encoding='utf-8').read()
    if 'name="robots"' in html:
        return '404 已有 robots，跳过'
    backup(path)
    open(path, 'w', encoding='utf-8').write(html.replace('</head>', '<meta name="robots" content="noindex, follow">\n</head>', 1))
    return '404 已加 noindex,follow'


def main():
    for page, block in BLOCKS.items():
        print('%s -> %s' % (page, insert_ld(page, block)))
    print('404.html -> %s' % fix_404())


if __name__ == '__main__':
    main()
