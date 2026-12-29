#!/usr/bin/env python3
"""简历工坊扩页：新增 templates.html、faq.html 与 guide/ 下 4 篇独立指南。
   复用站点 UI（assets/base.css 的 wrap/nav/hero/sec/card/checklist/footer），
   每页带 canonical + meta + OG + JSON-LD（WebPage + BreadcrumbList，faq 另加 FAQPage）。
   幂等：文件已存在则跳过；index.html / guide.html 的内链补丁也幂等。"""
import json
import os
import shutil

ROOT = '/srv/resume-forge'
SITE = 'https://kingkong.long-one.run'

NAV_ROOT = [
    ('./index.html', '首页'),
    ('./ats.html', 'ATS 体检'),
    ('./builder.html', '编辑器'),
    ('./templates.html', '简历模板'),
    ('./guide.html', '求职指南'),
    ('./faq.html', '常见问题'),
    ('./mp/resume-h5.html', '手机版'),
]
NAV_SUB = [
    ('../index.html', '首页'),
    ('../ats.html', 'ATS 体检'),
    ('../builder.html', '编辑器'),
    ('../templates.html', '简历模板'),
    ('../guide.html', '求职指南'),
    ('../faq.html', '常见问题'),
    ('../mp/resume-h5.html', '手机版'),
]


def crumbs(root_page, name, url):
    return {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': '首页', 'item': SITE + '/index.html'},
        {'@type': 'ListItem', 'position': 2, 'name': name, 'item': url},
    ]}


def head(title, desc, canon, nav, ld, base):
    links = '\n'.join('      <a href="%s"%s>%s</a>' % (href, ' aria-current="page"' if href.split('/')[-1] == canon.split('/')[-1] else '', t) for href, t in nav)
    return '''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<meta property="og:title" content="%s">
<meta property="og:description" content="%s">
<meta property="og:type" content="website">
<meta property="og:image" content="%s/og-image.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="canonical" href="%s">
<link rel="icon" href="%sfavicon.svg">
<link rel="manifest" href="%smanifest.webmanifest">
<link rel="stylesheet" href="%sassets/base.css">
<script type="application/ld+json">
%s
</script>
</head>
<body>

<nav class="nav">
  <div class="wrap nav-in">
    <div class="brand"><span class="brand-mark">RF</span>ResumeForge 简历工坊</div>
    <div class="nav-links">
%s
    </div>
  </div>
</nav>
''' % (title, desc, title, desc, SITE, canon, base, base, base, json.dumps(ld, ensure_ascii=False, indent=2), links)


def footer(nav_base):
    return '''
<footer class="footer">
  <div class="wrap">
    <div class="footer-links"><a href="%sbuilder.html">编辑器</a><a href="%stemplates.html">简历模板</a><a href="%sguide.html">求职指南</a><a href="%sfaq.html">常见问题</a></div>
    <p>ResumeForge · 免费对外提供，不收集个人信息。简历数据仅保存在你本机。</p>
  </div>
</footer>
</body>
</html>
''' % (nav_base, nav_base, nav_base, nav_base)


def hero(kicker, title, sub, ctas):
    cta = '\n'.join('    <a class="btn %s" href="%s">%s</a>' % (kind, href, t) for kind, href, t in ctas)
    return '''<section class="hero">
  <div class="wrap">
    <p class="hero-kicker">%s</p>
    <h1>%s</h1>
    <p class="hero-sub">%s</p>
    <div class="hero-cta">
%s
    </div>
  </div>
</section>''' % (kicker, title, sub, cta)


def sec(title, sub, body):
    return '''<section class="sec">
  <div class="wrap">
    <h2 class="sec-title">%s</h2>
    <p class="sec-sub">%s</p>
%s
  </div>
</section>''' % (title, sub, body)


def cards(items):
    out = ['<div class="grid-cards">']
    for t, d in items:
        out.append('    <div class="card"><h3>%s</h3><p>%s</p></div>' % (t, d))
    out.append('</div>')
    return '\n'.join(out)


def checklist(items):
    out = ['<ul class="checklist">']
    for t in items:
        out.append('    <li>%s</li>' % t)
    out.append('</ul>')
    return '\n'.join(out)


PAGES = {}

PAGES['templates.html'] = dict(
    title='简历模板 · 6 套单栏 ATS 友好模板（免费下载）',
    desc='ResumeForge 提供 6 套单栏简历模板：经典单栏、技术型、产品运营、应届生、极简、中英双语。全部 ATS 友好、A4 打印安全，可直接在编辑器里换。',
    nav=NAV_ROOT, base='./',
    ld={'@context': 'https://schema.org', '@graph': [
        {'@type': 'WebPage', 'name': '简历模板 · 6 套单栏 ATS 友好模板', 'url': SITE + '/templates.html',
         'description': '6 套单栏简历模板，ATS 友好、A4 打印安全，可在编辑器里直接切换。', 'inLanguage': 'zh-CN',
         'isPartOf': {'@type': 'WebSite', 'name': 'ResumeForge 简历工坊', 'url': SITE + '/index.html'}},
        crumbs('templates.html', '简历模板', SITE + '/templates.html')]},
    body='\n'.join([
        hero('模板', '6 套单栏模板，ATS 读得懂，打印不跑版',
             '每套都只做一件事：让解析器把你的信息按顺序读出来，让 HR 在三秒内看到重点。编辑器里一键切换，不用重填内容。',
             [('btn-primary btn-lg', './builder.html', '打开编辑器选模板'), ('btn-ghost', './ats.html', '先给现有简历打分')]),
        sec('六套模板适合谁', '选模板看岗位类型，不看好看程度。', cards([
            ('经典单栏', '通用：任何岗位都能用。模块顺序是个人信息 → 概述 → 经历 → 项目 → 教育 → 技能。'),
            ('技术型', '研发/算法岗。技能表和工程栈放在概述后面，项目写成「问题—做法—结果」三段。'),
            ('产品 / 运营', '把业务指标放最显眼处：留存、转化、GMV、实验数。经历按产品线切块。'),
            ('应届生', '教育提到经历前面，课程项目和竞赛补足经验空白，不写「精通 Office」。'),
            ('极简', '投递设计、研究类岗位。去掉所有装饰线和小标题，只靠字号层级区分。'),
            ('中英双语', '外企或海外岗位。英文段放在前面，两套内容独立写，不做逐句翻译。'),
        ])),
        sec('ATS 友好的共同规则', '分栏、表格、图片里的文字，解析器一律读不到。', checklist([
            '只用一栏；两栏布局会让右侧内容被丢弃或错位。',
            '不要用表格排经历；表格在 ATS 里会变成一串无归属的碎片。',
            '姓名、电话、邮箱写在正文里，不要放页眉页脚（部分解析器不读页眉）。',
            '字号正文 10–11pt，标题 13–15pt；小于 9pt 会被当成噪声。',
            '技能写成纯文本一行，不要进度条图形。',
            '导出用 PDF（文字版），不要导出成图片型 PDF。',
        ])),
        sec('A4 打印安全', '线上看和打印出来是两回事。', checklist([
            '页边距 ≥ 12mm，超出边距的内容打印会切掉。',
            '长度一页；超过一页时删掉最弱的一条经历，而不是加页。',
            '颜色只做强调（标题、分隔线），背景色打印会浪费墨且显得拥挤。',
            '导出后打印一次预览，确认行尾没有截断。',
        ])),
    ]),
)

PAGES['faq.html'] = dict(
    title='常见问题 · 免费简历工具的使用、数据和导出',
    desc='ResumeForge 常见问题：是否免费、简历数据存在哪里、ATS 分数含义、导出格式、模板差异、一页还是两页、中英简历、投递节奏、谈薪定价。',
    nav=NAV_ROOT, base='./',
    ld={'@context': 'https://schema.org', '@graph': [
        {'@type': 'WebPage', 'name': '常见问题', 'url': SITE + '/faq.html',
         'description': '关于免费简历工具的使用、数据隐私、ATS 分数和导出格式的常见问题。', 'inLanguage': 'zh-CN',
         'isPartOf': {'@type': 'WebSite', 'name': 'ResumeForge 简历工坊', 'url': SITE + '/index.html'}},
        {'@type': 'FAQPage', 'mainEntity': [
            {'@type': 'Question', 'name': '这个工具免费吗？有注册门槛吗？',
             'acceptedAnswer': {'@type': 'Answer', 'text': '免费，无需注册，也没有账号体系。打开就能用。'}},
            {'@type': 'Question', 'name': '我的简历数据存在哪里？会不会被上传？',
             'acceptedAnswer': {'@type': 'Answer', 'text': '只存在你本机浏览器的本地存储里，不发到服务器。换设备时用 JSON 导出再导入。'}},
            {'@type': 'Question', 'name': 'ATS 分数是什么意思？多少算合格？',
             'acceptedAnswer': {'@type': 'Answer', 'text': '分数是八维诊断的综合结果：解析、字段完整度、量化、关键词匹配等。70 分以上一般能过初筛解析，低于 60 通常是结构问题。'}},
            {'@type': 'Question', 'name': '能导出哪些格式？',
             'acceptedAnswer': {'@type': 'Answer', 'text': 'PDF、DOCX、JSON、PNG。投递用 PDF（文字版），备份和跨设备用 JSON。'}},
            {'@type': 'Question', 'name': '简历应该写一页还是两页？',
             'acceptedAnswer': {'@type': 'Answer', 'text': '绝大多数情况一页。经验超过 8 年且每条都有可量化结果，才考虑两页。'}},
            {'@type': 'Question', 'name': '要不要放照片？',
             'acceptedAnswer': {'@type': 'Answer', 'text': '国内技术/运营岗通常不需要；外企尤其不要放，部分 ATS 会因照片触发合规问题。'}},
            {'@type': 'Question', 'name': '中英简历要分开写吗？',
             'acceptedAnswer': {'@type': 'Answer', 'text': '要。英文不是中文的翻译，句式、动词和量化习惯都不同，按同一事实重写一遍。'}},
            {'@type': 'Question', 'name': '投递节奏怎么排？',
             'acceptedAnswer': {'@type': 'Answer', 'text': '同一周集中投 15–25 家，按岗位匹配度排序；不要每天散投，避免错过回复窗口。'}},
            {'@type': 'Question', 'name': '谈薪时怎么定价？',
             'acceptedAnswer': {'@type': 'Answer', 'text': '先给区间不给单点：把同岗位同年限的市场区间写下，用你最硬的量化结果决定区间内的位置。'}},
            {'@type': 'Question', 'name': '手机上能用吗？',
             'acceptedAnswer': {'@type': 'Answer', 'text': '可以，手机版页面针对手机排版，导出同样走 PDF。'}},
        ]},
        crumbs('faq.html', '常见问题', SITE + '/faq.html')]},
    body='\n'.join([
        hero('常见问题', '使用、数据、导出和投递上的疑问',
             '下面这些都是真实问过的问题。答案不绕：能做到的直接说，做不到的也直接说。',
             [('btn-primary btn-lg', './builder.html', '打开编辑器'), ('btn-ghost', './ats.html', 'ATS 体检')]),
        sec('工具和数据', '免费、无账号、数据只在本机。', checklist([
            '免费，无注册、无付费档位。',
            '简历内容存在浏览器本地存储，不上传服务器；清浏览器数据前先用 JSON 导出。',
            'ATS 体检可以直接粘贴你现有的简历文字，不必先做新简历。',
            '导出 PDF / DOCX / JSON / PNG；投递用文字版 PDF，别导出图片型 PDF。',
        ])),
        sec('ATS 分数怎么读', '分数不是录取率，是解析和结构的健康度。', checklist([
            '70 分以上：结构能过初筛解析，重点转向内容和关键词。',
            '60–70：多半是量化不足或关键词没对齐 JD，先补数字。',
            '低于 60：先修结构——分栏、表格、页眉页脚里的关键信息会被读丢。',
            '分数高但没回复：问题在岗位匹配度，不在简历写法。',
        ])),
        sec('写法与投递', '一页、纯文本、按岗位重写。', checklist([
            '一页优先；删最弱经历，不加页。',
            '不放照片；技术/运营岗不需要，外企反而扣分。',
            '中英简历分开写，不做逐句翻译。',
            '同一周集中投 15–25 家，按匹配度排序；每天散投会错过回复窗口。',
        ])),
    ]),
)

GUIDE_BASE = '../'
GUIDES = [
    ('guide/ats-principles.html', 'ATS 解析原理 · 简历为什么会被系统刷掉',
     'ATS 怎么把你的简历读成纯文本、字段映射到哪里、哪些排版会让解析失败（分栏、表格、图片文字、页眉页脚、字号），以及一份自检清单。',
     'ATS 解析原理',
     [
         hero('原理', 'ATS 先把简历读成纯文本，再按字段归类',
              '绝大多数系统不是「看懂」你的简历，而是抽取文本、按位置猜字段。所以排版错误会直接变成内容丢失。',
              [('btn-primary btn-lg', '../ats.html', '用 ATS 体检看实际读到了什么'), ('btn-ghost', '../builder.html', '在编辑器里修')]),
         sec('解析的三步', '抽取 → 归类 → 打分。', cards([
             ('文本抽取', 'PDF/DOCX 被转成一行行的纯文本。图片里的文字、图形进度条、色块全部读不到。'),
             ('字段归类', '按位置和关键词猜：出现「电话/邮箱」的行被当成联系方式，日期区间被当成经历段落。分栏会让右列内容归错位置或整列丢失。'),
             ('规则打分', '和 JD 要求的关键词做匹配，检查量化、长度、字段完整度。缺字段直接扣分。'),
         ])),
         sec('常见丢内容的原因', '每一条都能验证。', checklist([
             '两栏布局：右栏经历被当成技能或完全丢弃。',
             '表格排版：表格内容变成一串没有归属的碎片。',
             '页眉页脚放联系方式：部分解析器不读，联系方式直接为空。',
             '图片型 PDF：整份简历被读成空文本。',
             '正文小于 9pt：被当成噪声行忽略。',
             '特殊符号（✔、★、箭头）：在纯文本里变成乱码，污染字段。',
             '邮箱带中文标点、电话带全角空格：解析不出联系方式。',
         ])),
         sec('自检清单', '投递前 3 分钟能做完。', checklist([
             '把简历全选复制成纯文本，看看顺序是否还能读通。',
             '姓名、电话、邮箱在正文前两行内出现。',
             '每段经历都有公司、职位、时间三件套。',
             '技能是纯文本一行，没有图形进度条。',
             '导出后确认是文字版 PDF，不是图片版。',
         ])),
         sec('相关页面', '', cards([
             ('ATS 体检', '粘贴现有简历，看系统实际读到的文本和八维分数。'),
             ('求职指南', '一页纸结构、量化句式、投递节奏。'),
             ('量化句式', '没有数字时怎么写出可量化的结果。'),
         ])),
     ]),
    ('guide/quantify.html', '简历量化句式 · 没有数字也能写出可量化的结果',
     '量化句式模板：动作 + 对象 + 方法 + 结果 + 时间；弱句改强句对照；没有确切数字时用规模、频率、范围、对比来量化。',
     '量化句式',
     [
         hero('句式', '量化不是编数字，是把影响写清楚',
              'ATS 和 HR 都在找「你做了什么、影响到多大」。没有确切数字时，用规模、频率、范围、对比同样算量化。',
              [('btn-primary btn-lg', '../builder.html', '在编辑器里逐条改写'), ('btn-ghost', '../ats.html', '看量化维度得分')]),
         sec('基本句式', '五个槽位，缺哪个补哪个。', checklist([
             '动作：主导 / 搭建 / 重构 / 推动 / 落地。',
             '对象：模块、流程、系统、活动、团队。',
             '方法：用什么手段解决（工具、机制、策略）。',
             '结果：数字、比例、耗时、错误率、收入、留存。',
             '时间：季度、半年、上线前后对比。',
         ])),
         sec('弱句改强句', '同一件事，写法决定读到什么。', cards([
             ('弱：负责订单模块开发', '强：重构订单模块的库存扣减逻辑，上线后超卖投诉从每月 30+ 降到个位数'),
             ('弱：参与数据看板建设', '强：搭建运营日报看板，把周报制作时间从 6 小时压缩到 30 分钟'),
             ('弱：优化了页面性能', '强：拆分首屏资源并加缓存，首屏加载从 3.2s 降到 0.9s'),
             ('弱：协助招聘工作', '强：把面试流程改成两轮集中排期，候选人平均等待周期缩短 5 天'),
             ('弱：写过技术文档', '强：补齐接入文档和示例，新同事上手时间从 3 天缩短到 1 天'),
             ('弱：负责活动运营', '强：主导两场线上活动，累计参与人数和上一届对比提升约四成'),
         ])),
         sec('没有确切数字怎么办', '四种替代口径都算量化。', checklist([
             '规模：覆盖多少用户 / 多少接口 / 多少张表。',
             '频率：每天 / 每周处理多少条，日常 vs 峰值。',
             '范围：影响几个团队、几个产品线、几个环节。',
             '对比：上线前后、上一届、同类项目的相对变化（不必给绝对值）。',
             '别写假数字；写「约」「大致」比编精确值安全。',
         ])),
         sec('相关页面', '', cards([
             ('ATS 体检', '看关键词与量化维度当前得分。'),
             ('ATS 解析原理', '为什么结构错误会先于内容被扣分。'),
             ('求职指南', '一页纸结构和投递节奏。'),
         ])),
     ]),
    ('guide/fresh-grad.html', '应届生简历 · 没有实习经验时怎么写满一页',
     '应届生简历写法：模块顺序、课程项目和竞赛如何补足经验空白、常见扣分项（精通 Office、自我评价长段）、一页纸排版。',
     '应届生简历',
     [
         hero('应届生', '经验空白用项目和课程作业填，不用自我评价填',
              'HR 看应届生只看三件事：会不会动手、做过什么、写得清不清楚。自我评价是最弱的一块，删掉。',
              [('btn-primary btn-lg', '../templates.html', '用应届生模板'), ('btn-ghost', '../ats.html', '先打分')]),
         sec('模块顺序', '教育放前面，项目紧跟其后。', checklist([
             '联系方式 → 教育（学校、专业、毕业时间）→ 项目 / 竞赛 → 实习（如有）→ 技能 → 其他。',
             '每个项目一行标题 + 两行做法 + 一行结果。',
             '技能只写你真的用过能回答追问的，不写「精通」。',
         ])),
         sec('课程项目和竞赛怎么写', '要有做法和结果，不要只写名字。', cards([
             ('课程项目', '课程里做了一个系统：写清问题、你负责的模块、用了什么技术、跑出了什么结果。'),
             ('竞赛', '写队伍规模、你的角色、最终名次或完成的里程碑。'),
             ('开源 / 个人项目', '写仓库做什么、有多少人用过、你修了哪些关键问题。'),
             ('社团 / 比赛组织', '写人数和时间：组织 200 人参与的校级比赛，报名流程改成线上后报错减半。'),
         ])),
         sec('常见扣分项', '这些只会让简历变短且更弱。', checklist([
             '「精通 Office / Word / Excel」：无信息量。',
             '长段自我评价：占版面，读不到任何事实。',
             '把课程列表全部写上：成绩单该放在附件里。',
             '两页纸：应届生的内容撑不起两页。',
             '照片：不需要。',
         ])),
         sec('相关页面', '', cards([
             ('简历模板', '应届生模板的模块顺序和字号。'),
             ('量化句式', '课程项目没有数字时的替代口径。'),
             ('ATS 解析原理', '为什么分栏会丢项目内容。'),
         ])),
     ]),
    ('guide/career-change.html', '转行简历 · 把旧行业的经验写成新岗位能读的能力',
     '转行简历写法：能力迁移表、开头三行的定位、用项目证明新方向、避免旧行业术语、面试口述如何衔接。',
     '转行简历',
     [
         hero('转行', '新岗位读的是可迁移能力，不是你的旧职称',
              'ATS 按新岗位关键词匹配，所以旧行业的说法要翻译成目标岗位的语言，并用项目证明你真的做过方向切换。',
              [('btn-primary btn-lg', '../builder.html', '重写开头三行'), ('btn-ghost', '../ats.html', '看关键词匹配度')]),
         sec('开头三行决定被读到什么', '标题 + 一句定位 + 一句最强证据。', checklist([
             '标题写目标岗位，不写旧职称（如「数据分析」而不是「传统报表专员」）。',
             '第二句写你能为新岗位做什么，用目标岗位词汇。',
             '第三句给最硬的证据：一个跨方向的项目或结果。',
         ])),
         sec('能力迁移表', '把旧工作拆成新岗位能对应的动作。', cards([
             ('客户沟通 → 需求梳理', '把客户诉求整理成需求文档、排优先级，这是产品岗的核心动作。'),
             ('排产 / 调度 → 流程与指标管理', '约束条件下的排期和吞吐优化，运营岗同样在用。'),
             ('施工 / 现场协调 → 项目推进', '多方协调、进度控制、验收，对应项目管理能力。'),
             ('财务对账 → 数据核对与口径', '口径统一、异常定位，对应数据分析基础能力。'),
         ])),
         sec('用项目证明方向切换', '没有转行经历就自己造一次可验证的尝试。', checklist([
             '做一个和目标岗位相关的小项目，写清问题、做法、结果。',
             '项目要有可复现的产出：链接、数据、截图、文档。',
             '旧经历保留但压缩到 2–3 行，只留可迁移的部分。',
             '删掉旧行业术语（内部系统名、行业黑话），换成通用说法。',
         ])),
         sec('面试口述衔接', '一句话把过去和未来连上。', checklist([
             '「过去做的是 X，核心能力是 Y；现在做的是 Z，用同样的 Y 解决 W。」',
             '准备好被问「为什么转行」，答案落在具体项目而不是兴趣。',
             '准备好被问「短板」，给出补短板的具体动作和已完成的部分。',
         ])),
         sec('相关页面', '', cards([
             ('量化句式', '把迁移能力写成可量化的结果。'),
             ('ATS 关键词', '体检页会列出 JD 缺失的关键词。'),
             ('求职指南', '投递节奏和谈薪定价。'),
         ])),
     ]),
]


def build(path, title, desc, crumb_name, url, nav, base, sections, ld_full=None):
    full = os.path.join(ROOT, path)
    if os.path.isfile(full):
        return '已存在，跳过'
    os.makedirs(os.path.dirname(full) or ROOT, exist_ok=True)
    ld = ld_full or {'@context': 'https://schema.org', '@graph': [
        {'@type': 'WebPage', 'name': title, 'url': url, 'description': desc, 'inLanguage': 'zh-CN',
         'isPartOf': {'@type': 'WebSite', 'name': 'ResumeForge 简历工坊', 'url': SITE + '/index.html'}},
        crumbs(path, crumb_name, url)]}
    html = head(title, desc, url, nav, ld, base) + '\n' + '\n'.join(sections) + '\n' + footer(base)
    open(full, 'w', encoding='utf-8').write(html)
    return '新建 %s (%d bytes)' % (path, len(html.encode('utf-8')))


def patch_index():
    p = os.path.join(ROOT, 'index.html')
    html = open(p, encoding='utf-8').read()
    changed = []
    if './templates.html' not in html:
        html = html.replace('<a href="./guide.html">求职指南</a>',
                            '<a href="./templates.html">简历模板</a>\n      <a href="./guide.html">求职指南</a>\n      <a href="./faq.html">常见问题</a>', 1)
        changed.append('nav 加了模板与常见问题')
    if './faq.html' not in html and './templates.html' in html:
        html = html.replace('<div class="footer-links"><a href="./builder.html">编辑器</a><a href="./guide.html">求职指南</a>',
                            '<div class="footer-links"><a href="./builder.html">编辑器</a><a href="./templates.html">简历模板</a><a href="./guide.html">求职指南</a><a href="./faq.html">常见问题</a>', 1)
        changed.append('footer 加了内链')
    if changed:
        shutil.copy2(p, p + '.bak_pages')
        open(p, 'w', encoding='utf-8').write(html)
    return '; '.join(changed) or '首页内链已齐，跳过'


def patch_guide():
    p = os.path.join(ROOT, 'guide.html')
    html = open(p, encoding='utf-8').read()
    if 'ats-principles.html' in html:
        return '指南内链已齐，跳过'
    block = '''<section class="sec">
  <div class="wrap">
    <h2 class="sec-title">深入阅读</h2>
    <p class="sec-sub">四个单独展开的主题，各自解决一个具体问题。</p>
    <div class="grid-cards">
      <div class="card"><h3>ATS 解析原理</h3><p>系统怎么把简历读成纯文本，哪些排版会直接导致内容丢失。<a href="./guide/ats-principles.html">读这篇</a></p></div>
      <div class="card"><h3>量化句式</h3><p>动作 + 对象 + 方法 + 结果 + 时间；没有数字时的四种替代口径。<a href="./guide/quantify.html">读这篇</a></p></div>
      <div class="card"><h3>应届生简历</h3><p>没有实习经验时怎么用课程项目和竞赛写满一页。<a href="./guide/fresh-grad.html">读这篇</a></p></div>
      <div class="card"><h3>转行简历</h3><p>把旧行业经验翻译成目标岗位能读到的可迁移能力。<a href="./guide/career-change.html">读这篇</a></p></div>
    </div>
  </div>
</section>'''
    shutil.copy2(p, p + '.bak_pages')
    html = html.replace('<footer class="footer">', block + '\n<footer class="footer">', 1)
    open(p, 'w', encoding='utf-8').write(html)
    return '指南页加了 4 条深入阅读内链'


def patch_sitemap():
    p = os.path.join(ROOT, 'sitemap.xml')
    xml = open(p, encoding='utf-8').read()
    add = []
    for loc, prio, freq in [
        ('/templates.html', '0.9', 'monthly'),
        ('/faq.html', '0.8', 'monthly'),
        ('/guide/ats-principles.html', '0.8', 'monthly'),
        ('/guide/quantify.html', '0.8', 'monthly'),
        ('/guide/fresh-grad.html', '0.8', 'monthly'),
        ('/guide/career-change.html', '0.8', 'monthly'),
    ]:
        if SITE + loc not in xml:
            add.append('<url><loc>%s%s</loc><changefreq>%s</changefreq><priority>%s</priority></url>' % (SITE, loc, freq, prio))
    if not add:
        return 'sitemap 已含新页，跳过'
    shutil.copy2(p, p + '.bak_pages')
    xml = xml.replace('</urlset>', '\n'.join(add) + '\n</urlset>')
    open(p, 'w', encoding='utf-8').write(xml)
    return 'sitemap 新增 %d 条' % len(add)


def main():
    for path, kw in PAGES.items():
        print(path, '->', build(path, kw['title'], kw['desc'], kw['ld']['@graph'][1]['itemListElement'][1]['name'] if kw['ld']['@graph'][1]['@type'] == 'BreadcrumbList' else kw['ld']['@graph'][-1]['itemListElement'][1]['name'],
                                SITE + '/' + path, kw['nav'], kw['base'], kw['body'], kw['ld']))
    for path, title, desc, crumb, sections in GUIDES:
        print(path, '->', build(path, title, desc, crumb, SITE + '/' + path, NAV_SUB, GUIDE_BASE, sections))
    print('index.html ->', patch_index())
    print('guide.html ->', patch_guide())
    print('sitemap.xml ->', patch_sitemap())


if __name__ == '__main__':
    main()
