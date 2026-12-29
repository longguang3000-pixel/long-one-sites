/* ============================================================
 * ResumeForge 素材库（离线，无外部 API）
 * 行业关键词 / STAR 句式 / 自我评价 / 完整示例简历 / 措辞改写器
 * ============================================================ */

export const INDUSTRIES = [
  {
    key: 'frontend', label: '前端工程师',
    keywords: ['JavaScript', 'TypeScript', 'React', 'Vue', 'CSS', 'HTML', 'Webpack', 'Vite', '响应式', '性能优化', '组件化', '首屏时间', 'SSR', '无障碍', '单元测试', '埋点'],
    summary: '专注 Web 前端 3 年，擅长把设计稿落成可维护的组件体系；主导过 2 个日活 10 万级页面的性能治理，首屏从 2.4s 压到 0.9s。喜欢用数据说话，改前先测，改后有回归。',
    bullets: [
      '重构 {模块} 组件体系，将 {N} 个重复页面收敛为 {M} 个通用组件，需求交付周期缩短 {X}%',
      '主导 {页面} 性能治理：拆分打包 + 懒加载 + 图片优化，首屏时间从 {A}s 降至 {B}s，跳出率下降 {Y}%',
      '搭建 {监控方案} 前端错误监控，上线首月定位 {N} 个线上问题，崩溃率从 {A}% 降到 {B}%',
    ],
  },
  {
    key: 'backend', label: '后端工程师',
    keywords: ['Java', 'Spring Boot', 'Go', 'Python', 'MySQL', 'Redis', 'Kafka', '高并发', '分布式', '微服务', '接口设计', '幂等', '限流', '压测', '容器化', 'CI/CD'],
    summary: '后端 4 年，做过订单与结算链路，习惯把复杂业务拆成可验证的小服务。负责的核心接口日均 {N} 万次调用，可用性 99.95%。写代码前先想清楚数据模型与失败路径。',
    bullets: [
      '设计并实现 {业务} 服务，日均调用 {N} 万次，P99 延迟从 {A}ms 降至 {B}ms',
      '把 {老系统} 拆分为 {M} 个微服务，部署时间从 {A} 小时缩短到 {B} 分钟',
      '引入 {方案} 幂等与重试机制，重复扣款事故从 {N} 起降为 0',
    ],
  },
  {
    key: 'data', label: '数据分析师',
    keywords: ['SQL', 'Python', '数据仓库', '指标体系', '埋点', 'AB 实验', '漏斗', '归因', '留存', '看板', 'Excel', 'BI', '口径统一', '数据治理'],
    summary: '数据分析 3 年，从埋点口径到决策看板都能自己搭。曾把一条增长漏斗拆到 7 个环节，找出流失主因，让注册转化率提升 {X}%。擅长把结论写成一句能执行的话。',
    bullets: [
      '统一 {业务} 指标口径，消除 {N} 处冲突报表，跨部门数据争议减少 {X}%',
      '搭建 {场景} 漏斗看板，定位 {环节} 流失主因，转化率从 {A}% 提升到 {B}%',
      '设计 {N} 组 AB 实验，验证 {策略}，带来 {M} 万元增量收入',
    ],
  },
  {
    key: 'product', label: '产品经理',
    keywords: ['需求分析', 'PRD', '原型', '用户调研', '迭代', '优先级', '数据驱动', '跨部门协作', '上线', 'ROI', 'Roadmap', '竞品分析', '灰度'],
    summary: '产品经理 3 年，做过 {产品} 从 0 到 {N} 万用户。主张先量后做：每个需求写清成功指标，上线后回看数据。跨研发、运营、设计三线推进，交付不延期。',
    bullets: [
      '从 0 搭建 {产品}，{M} 个月做到 {N} 万注册用户，次日留存 {X}%',
      '重排 {产品线} 需求优先级，砍掉 {N} 个低价值需求，研发有效工时提升 {X}%',
      '推动 {功能} 灰度上线，A/B 对比下付费转化提升 {Y}%',
    ],
  },
  {
    key: 'ops', label: '内容/新媒体运营',
    keywords: ['选题', '公众号', '涨粉', '转化', '私域', '社群', '活动策划', '留存', '投放', '短视频', '文案', '数据复盘', '矩阵'],
    summary: '内容运营 2 年，独立操盘公众号与短视频矩阵。{账号} 从 0 做到 {N} 万粉，单篇最高转化 {M} 单。相信选题决定 80% 的结果，剩下的靠数据复盘。',
    bullets: [
      '主导 {账号} 内容体系，{M} 个月产出 {N} 篇原创，粉丝从 0 增至 {K}',
      '策划 {活动}，带来 {N} 个新客，单客获客成本从 {A} 元降到 {B} 元',
      '建立 {私域} 社群 {M} 个，30 日留存 {X}%，复购率提升 {Y}%',
    ],
  },
  {
    key: 'sales', label: '销售/市场BD',
    keywords: ['渠道', '客户开发', '线索', '报价', '合同', '回款', '业绩', '复购', '谈判', '大客户', '经销商', 'CRM'],
    summary: '销售 3 年，年签单 {N} 万元，回款率 {X}%。打法是先把客户分类再定跟进节奏，不靠热情靠流程。客户平均成交周期从 {A} 天缩短到 {B} 天。',
    bullets: [
      '年度签单 {N} 万元，完成率 {X}%，回款率 {Y}%',
      '开发 {M} 家新渠道客户，贡献 {N} 万元增量业绩',
      '重建客户跟进节奏，成交周期从 {A} 天缩短至 {B} 天',
    ],
  },
  {
    key: 'fresh', label: '应届生/无经验',
    keywords: ['课程项目', '毕业设计', '竞赛', '实习', '自学', '团队协作', '快速学习', '开源', '社团', '实验室'],
    summary: '计算机相关专业应届，用 3 个真实项目代替工作经验：{项目A} 上线可访问，{项目B} 服务 {N} 人。学习靠做，做完就写文档；能在两周内接手陌生代码库。',
    bullets: [
      '独立完成 {项目}，从设计到上线全流程，累计 {N} 名真实用户在使用',
      '参加 {竞赛}，{队伍} 获得 {名次}，负责 {模块} 的实现与测试',
      '在 {实习/实验室} 承担 {任务}，产出 {N} 份可复用的文档/脚本',
    ],
  },
  {
    key: 'design', label: 'UI/UX 设计师',
    keywords: ['Figma', '交互', '视觉规范', '原型', '组件库', '可用性测试', '配色', '排版', '设计系统', '动效', '无障碍'],
    summary: '交互与视觉 3 年，做过 {N} 个产品的界面重构，沉淀 1 套可复用设计系统。习惯先跑可用性测试再定稿，改版后任务完成率提升 {X}%。',
    bullets: [
      '重构 {产品} 界面，任务完成率从 {A}% 提升到 {B}%，用户投诉减少 {X}%',
      '建立 {团队} 设计系统与组件库，设计交付时间缩短 {X}%',
      '主导 {N} 次可用性测试，定位 {M} 个关键交互问题并修复',
    ],
  },
  {
    key: 'finance', label: '财务/会计',
    keywords: ['对账', '报表', '成本核算', '预算', '税务申报', '凭证', '审计', 'Excel', '金蝶', '用友', '内控', '现金流'],
    summary: '财务 3 年，负责月度结账与税务申报，月结账周期从 {A} 天压到 {B} 天。做账靠流程，检查靠交叉核对，两年零差错。',
    bullets: [
      '优化结账流程，月结账周期从 {A} 天缩短到 {B} 天',
      '搭建 {科目} 成本核算模型，成本归集准确率提升 {X}%',
      '完成 {N} 次税务申报与 {M} 轮审计配合，零差错零罚款',
    ],
  },
  {
    key: 'hr', label: '人事/HR',
    keywords: ['招聘', '面试', '入职', '培训', '绩效', '离职', '制度', '用工风险', '薪酬', '雇主品牌', 'HRBP'],
    summary: 'HR 3 年，招聘 + 绩效双线。把招聘漏斗拆开看数据后，到岗周期从 {A} 天降到 {B} 天，试用期留存 {X}%。制度写得少但执行得实。',
    bullets: [
      '招聘 {N} 人，到岗周期从 {A} 天降至 {B} 天，试用期留存 {X}%',
      '重建绩效评估流程，覆盖 {M} 个部门，绩效申诉量下降 {X}%',
      '梳理用工风险清单，处理 {N} 起劳动争议，零败诉',
    ],
  },
  {
    key: 'teacher', label: '教师/培训',
    keywords: ['备课', '课堂管理', '成绩提升', '教研', '公开课', '带班', '教材', '辅导', '家长沟通', '教学评估'],
    summary: '教学 {N} 年，带过 {M} 个班、{K} 名学生。把薄弱知识点做成专项练习后，班级平均分提升 {X} 分。备课靠结构，课堂靠反馈。',
    bullets: [
      '带 {M} 个班 {K} 名学生，班级平均分提升 {X} 分，及格率从 {A}% 升到 {B}%',
      '设计 {科目} 专项练习与错题复盘，薄弱知识点通过率提升 {X}%',
      '开设 {N} 次公开教研课，被 {M} 位同事复用为教案模板',
    ],
  },
  {
    key: 'medical', label: '医护/药学',
    keywords: ['护理', '查房', '病历', '无菌', '三查七对', '交接班', '院感', '随访', '病历书写', '应急处理'],
    summary: '临床 {N} 年，负责 {科室} 床位 {M} 张。严格执行三查七对与交接班清单，{Y} 个月零差错。忙的时候靠流程，不靠记忆。',
    bullets: [
      '负责 {科室} {M} 张床位，{Y} 个月护理差错为 0，患者满意度 {X}%',
      '建立 {流程} 交接班清单，交接遗漏项从 {N} 处降到 0',
      '参与 {N} 次应急抢救，按流程完成 {任务}，记录完整可追溯',
    ],
  },
  {
    key: 'legal', label: '法务/合规',
    keywords: ['合同审查', '合规', '尽职调查', '诉讼', '条款', '风险清单', '知识产权', '劳动仲裁', '制度', '台账'],
    summary: '法务 {N} 年，审过 {M} 份合同，把高频风险沉淀成清单后，审查周期从 {A} 天压到 {B} 天。写条款时先想清楚争议会怎么发生。',
    bullets: [
      '审查 {M} 份合同，平均审查周期从 {A} 天降至 {B} 天，重大风险条款拦截 {N} 处',
      '建立 {业务} 风险清单与模板库，法务重复问答量下降 {X}%',
      '处理 {N} 起诉讼/仲裁，胜诉或和解率 {X}%',
    ],
  },
  {
    key: 'support', label: '客服/客户成功',
    keywords: ['工单', '响应时长', '首次解决率', '满意度', '话术', '知识库', '续费', '投诉', '升级', 'SLA'],
    summary: '客服 {N} 年，日均处理 {M} 条工单。把高频问题写成知识库后，首次解决率从 {A}% 提到 {B}%，响应时长降到 {C} 分钟。',
    bullets: [
      '日均处理 {M} 条工单，首次解决率从 {A}% 提升到 {B}%，平均响应 {C} 分钟',
      '沉淀 {N} 条知识库与话术，重复咨询量下降 {X}%',
      '负责 {M} 个重点客户续费，续费率从 {A}% 提升到 {B}%',
    ],
  },
  {
    key: 'supply', label: '物流/供应链',
    keywords: ['库存', '采购', '入库', '出库', '盘点', '交期', '损耗', '成本', '供应商', '调度', 'ERP'],
    summary: '供应链 {N} 年，管 {M} 个 SKU、月出库 {K} 单。换掉人工排单后，交期准时率从 {A}% 升到 {B}%，损耗下降 {X}%。',
    bullets: [
      '管理 {M} 个 SKU，月出库 {K} 单，交期准时率从 {A}% 提升到 {B}%',
      '重建盘点流程，库存差异率从 {A}% 降到 {B}%',
      '与 {N} 家供应商重新谈价与排期，采购成本下降 {X}%',
    ],
  },
  {
    key: 'qa', label: '测试/QA',
    keywords: ['用例', '自动化', '回归', '接口测试', '性能测试', '缺陷', '覆盖率', 'CI', '冒烟', '验收'],
    summary: '测试 {N} 年，把回归从人工点改成自动化后，版本回归耗时从 {A} 小时降到 {B} 分钟，线上缺陷逃逸减少 {X}%。测的是风险，不是流程。',
    bullets: [
      '搭建 {范围} 自动化回归，耗时从 {A} 小时降至 {B} 分钟，每版本执行 {N} 次',
      '设计 {M} 条用例覆盖 {模块}，缺陷逃逸从 {A} 起降到 {B} 起',
      '主导 {性能测试} 压测，发现 {N} 个瓶颈并推动修复',
    ],
  },
];

export const STAR_TEMPLATES = [
  { name: '结果前置', tpl: '{动词}{对象}，{方法}，{数字结果}', demo: '主导公众号内容体系，建立选题—写作—复盘闭环，3 个月粉丝从 0 增至 1.2 万' },
  { name: '对比式', tpl: '{指标}从 {A} 降到/升到 {B}，{附加影响}', demo: '接口响应从 800ms 降到 220ms，页面首屏提速 3 倍，客服投诉减少 40%' },
  { name: '规模式', tpl: '为 {规模} 的用户/团队 {动作}，{结果}', demo: '为 3 万日活用户重构结算流程，下单失败率从 6% 降到 1.2%' },
  { name: '从0到1', tpl: '从 0 搭建 {事物}，{时间} 做到 {数字}', demo: '从 0 搭建内部数据看板，2 个月内覆盖 5 个部门、14 个核心指标' },
  { name: '救火式', tpl: '{事故/问题} 定位 {原因}，{措施}，{结果}', demo: '线上支付重复扣款定位到缺少幂等键，补重试与去重后事故清零' },
  { name: '协作式', tpl: '与 {角色} 合作 {事项}，你负责 {部分}，{结果}', demo: '与设计、研发合作改版落地页，负责文案与信息架构，转化率提升 22%' },
];

/* 英文句式骨架（英文简历用同一套逻辑：动词 + 对象 + 方法 + 数字） */
export const STAR_TEMPLATES_EN = [
  { name: 'Result-first', tpl: '{Verb} {object} using {method}, {measured result}', demo: 'Rebuilt the checkout flow with batched writes, cutting failure rate from 6% to 1.2% for 30k daily users' },
  { name: 'Before/after', tpl: 'Reduced/raised {metric} from {A} to {B}, {side effect}', demo: 'Reduced API latency from 800ms to 220ms, cutting support tickets by 40%' },
  { name: 'Scale', tpl: 'Owned {scope} serving {N} users/teams, {outcome}', demo: 'Owned the reporting pipeline serving 5 departments and 14 core metrics' },
  { name: 'Zero to one', tpl: 'Built {thing} from scratch, reaching {number} within {time}', demo: 'Built an internal analytics dashboard from scratch, covering 5 departments in 2 months' },
  { name: 'Incident fix', tpl: 'Diagnosed {issue}, shipped {fix}, {result}', demo: 'Diagnosed duplicate charges caused by missing idempotency keys; incidents dropped to zero' },
  { name: 'Cross-functional', tpl: 'Partnered with {role} on {project}; owned {part}, {result}', demo: 'Partnered with design and engineering on the landing page redesign; owned copy and IA, conversion up 22%' },
];

export const SUMMARY_LIBRARY = [
  '3 年 {领域} 经验，最强的是 {能力}；最硬的成果是 {数字成果}。工作方式是先定指标再动手，做完必复盘。',
  '{领域} 出身，跨 {A} 与 {B} 两边干活。能在两周内接手陌生代码/陌生业务，并把流程写下来让别人接得住。',
  '应届生，用真实项目代替经验：{项目} 已上线并有 {N} 名用户；学习靠做，做完写文档，能被追问细节。',
  '转行者，过去在 {旧领域} 做到 {数字成果}，现在把同样的方法用在 {新领域}：{可迁移能力}。',
];

export const SUMMARY_LIBRARY_EN = [
  '{N} years in {field}; strongest at {skill}; hardest number to my name is {result}. I define the metric before building, then review the data after shipping.',
  '{field} background, working across {A} and {B}. I can take over an unfamiliar codebase or business in two weeks and write the process down so others can pick it up.',
  'Recent graduate using real shipped projects instead of work history: {project} is live with {N} users; I learn by building and document what I did.',
  'Career changer: I reached {result} in {old field} and now apply the same method in {new field} through {transferable skill}.',
];


export const REWRITE_RULES = [
  { test: /^参与了/, to: (s) => s.replace(/^参与了/, '参与并推动') + '，产出可验证的结果：____' },
  { test: /^协助/, to: (s) => s.replace(/^协助/, '承担') + '，明确自己独立完成的部分与数字' },
  { test: /^配合/, to: (s) => s.replace(/^配合/, '与××合作，负责') + '：____（写你独立的那一段）' },
  { test: /^负责(?!.*\d)/, to: (s) => s.replace(/^负责/, '主导') + '，并补上结果数字：____' },
  { test: /提升了效率|提高了效率|效率提升$/, to: () => '接口响应从 800ms 降到 220ms，首屏提速 3 倍（换成你的真实数字）' },
  { test: /沟通能力强|吃苦耐劳|认真负责$/, to: () => '把形容词换成事实：跨 3 个部门推进上线，交付零延期' },
  { test: /^(了解|熟悉|掌握了)/, to: (s) => s.replace(/^(了解|熟悉|掌握了)/, '用过') + '，在____项目里做过____（只写能被追问的）' },
];

export const REWRITE_RULES_EN = [
  { test: /^participated in/i, to: (s) => s.replace(/^participated in/i, 'Drove') + '; state the part you owned end-to-end and the number it moved: ____' },
  { test: /^assisted|helped/i, to: (s) => s.replace(/^assisted|helped/i, 'Owned') + ' — name your own deliverable and its measured result' },
  { test: /^was responsible for/i, to: (s) => s.replace(/^was responsible for/i, 'Owned') + ', and add the outcome number: ____' },
  { test: /^worked with/i, to: (s) => s.replace(/^worked with/i, 'Partnered with') + '; specify what you shipped and its impact: ____' },
  { test: /improved efficiency|increased efficiency/i, to: () => 'Cut API latency from 800ms to 220ms and first paint by 3x (replace with your real numbers)' },
  { test: /strong communicator|hard-working|detail-oriented|team player/i, to: () => 'Turn the adjective into a fact: shipped across 3 teams with zero missed deadlines' },
  { test: /^(familiar with|knowledge of|understood)/i, to: (s) => s.replace(/^(familiar with|knowledge of|understood)/i, 'Used') + ' in ____ to build ____ (keep only what you can defend in an interview)' },
];

export function rewriteBullet(text, lang = 'cn') {
  const rules = lang === 'en' ? REWRITE_RULES_EN : REWRITE_RULES;
  const t = String(text || '').trim();
  for (const r of rules) {
    if (r.test.test(t)) return r.to(t);
  }
  if (!/\d/.test(t)) return lang === 'en'
    ? t + ' (add a number: scale, duration, percentage, or revenue)'
    : t + '（补一个数字：规模、时长、百分比、金额）';
  return t;
}

/* ---------- 完整示例简历（可直接载入体验） ---------- */

export const SAMPLES = {
  frontend: {
    meta: { template: 'clean', accent: '#2563eb', targetJob: '前端工程师', targetCompany: '' },
    basics: { name: '林小舟', title: '前端工程师', phone: '138-0000-0000', email: 'lin.xiaozhou@example.com', location: '杭州', links: [{ label: 'GitHub', url: 'https://github.com/example' }], photo: '', wechat: '' },
    sections: {
      summary: '前端 3 年，擅长把设计稿落成可维护的组件体系。主导 2 个日活 10 万级页面的性能治理，首屏从 2.4s 压到 0.9s。改前先测，改后有回归。',
      experience: [
        { company: '某电商科技公司', role: '前端工程师', start: '2023.03', end: '', location: '杭州', tags: ['React', 'TypeScript'], bullets: [
          '重构商品详情页组件体系，将 32 个重复页面收敛为 9 个通用组件，需求交付周期缩短 45%',
          '主导移动端性能治理：打包拆分、懒加载、图片 WebP 化，首屏时间从 2.4s 降至 0.9s，跳出率下降 18%',
          '搭建前端错误监控（Sourcemap + 上报），上线首月定位 21 个线上问题，崩溃率从 1.6% 降到 0.4%',
        ] },
        { company: '某在线教育公司', role: '前端实习生', start: '2021.06', end: '2023.02', location: '杭州', tags: ['Vue'], bullets: [
          '实现课程播放页与断点续播，用户平均观看时长提升 22%',
          '编写组件单元测试 260 例，覆盖率从 35% 提到 82%',
        ] },
      ],
      projects: [
        { name: '自建简历站（本项目）', role: '独立开发', start: '2024.05', end: '', link: 'https://example.com', stack: 'React + Vite + 纯前端 PDF 导出', impact: '上线 3 个月 4,200 人使用，导出成功率 96%', bullets: [
          '设计表单驱动的实时预览架构，编辑与预览解耦，模板切换不丢数据',
          '实现零依赖导出：浏览器打印 PDF、Word 兼容文档、JSON 迁移',
        ] },
      ],
      education: [{ school: '浙江大学', degree: '本科', major: '计算机科学与技术', start: '2018.09', end: '2022.06', note: 'GPA 3.6 / 主修：数据结构、编译原理、Web 工程' }],
      skills: [
        { name: 'TypeScript / React', level: 'expert', group: '语言与框架' },
        { name: 'Vue 3', level: 'proficient', group: '语言与框架' },
        { name: '性能优化 / 打包调优', level: 'advanced', group: '工程能力' },
        { name: '单元测试（Vitest/Jest）', level: 'proficient', group: '工程能力' },
        { name: 'Node.js 服务端', level: 'basic', group: '其他' },
      ],
      certs: [{ name: 'AWS Cloud Practitioner', issuer: 'AWS', date: '2023.11', note: '' }],
      extras: [{ label: '开源', text: '向 3 个开源项目提交 PR，合计 12 个 issue 被关闭' }],
    },
  },
  ops: {
    meta: { template: 'editorial', accent: '#0f766e', targetJob: '内容运营', targetCompany: '' },
    basics: { name: '陈见微', title: '内容运营 / 新媒体', phone: '139-0000-0000', email: 'chen@example.com', location: '成都', links: [{ label: '作品合集', url: 'https://example.com/works' }], photo: '', wechat: 'chen_ops' },
    sections: {
      summary: '内容运营 2 年，独立操盘公众号与短视频矩阵。账号从 0 做到 1.8 万粉，单篇最高转化 340 单。相信选题决定 80% 的结果，剩下靠数据复盘。',
      experience: [
        { company: '某生活方式品牌', role: '内容运营', start: '2023.05', end: '', location: '成都', tags: ['公众号', '私域'], bullets: [
          '主导公众号内容体系，建立选题—写作—复盘闭环，12 个月粉丝从 0 增至 1.8 万',
          '策划 6 场上新活动，带来 2,400 个新客，单客获客成本从 68 元降到 31 元',
          '搭建私域社群 9 个，30 日留存 62%，复购率提升 27%',
        ] },
        { company: '某知识付费工作室', role: '内容编辑', start: '2022.01', end: '2023.04', location: '远程', tags: ['文案'], bullets: [
          '改写 42 篇课程文案，试读转化率从 11% 提升到 24%',
          '建立文案素材库与禁用词清单，稿件返稿率下降 55%',
        ] },
      ],
      projects: [{ name: '短视频矩阵冷启动', role: '主策划', start: '2023.09', end: '2024.03', link: '', stack: '选题库 + 批量剪辑流程', impact: '3 个账号合计播放 120 万次', bullets: ['制定选题库 180 条，按数据淘汰低效选题，爆款率从 3% 提到 11%'] },],
      education: [{ school: '四川大学', degree: '本科', major: '广告学', start: '2017.09', end: '2021.06', note: '校报主编 / 新媒体方向' }],
      skills: [
        { name: '选题与内容策划', level: 'expert', group: '内容能力' },
        { name: '公众号后台 / 排版', level: 'advanced', group: '工具' },
        { name: '数据复盘（阅读率、转化）', level: 'proficient', group: '数据' },
        { name: '短视频脚本', level: 'proficient', group: '内容能力' },
      ],
      certs: [{ name: '内容运营师（中级）', issuer: '行业协会', date: '2023.06', note: '' }],
      extras: [{ label: '写作', text: '个人周刊 40 期，平均打开率 38%' }],
    },
  },
  fresh: {
    meta: { template: 'compact', accent: '#7c3aed', targetJob: '后端工程师（应届）', targetCompany: '' },
    basics: { name: '苏一鸣', title: '后端工程师（应届）', phone: '137-0000-0000', email: 'su@example.com', location: '西安', links: [{ label: '项目仓库', url: 'https://github.com/example' }], photo: '', wechat: '' },
    sections: {
      summary: '计算机应届，用 3 个真实项目代替工作经验：课程调度系统已上线并有 600 名同学在用。学习靠做，做完写文档，两周内能接手陌生代码库。',
      experience: [{ company: '某软件公司', role: '后端实习', start: '2024.06', end: '2024.11', location: '西安', tags: ['Java', 'MySQL'], bullets: [
        '实现订单导出模块，支撑 5 万条批量导出，耗时从 12 分钟降到 40 秒',
        '修复 9 个并发竞态缺陷，补齐幂等与锁策略，重复提交事故清零',
      ] }],
      projects: [
        { name: '课程调度系统', role: '独立开发', start: '2023.10', end: '2024.05', link: 'https://example.com', stack: 'Java + Spring Boot + MySQL', impact: '600 名同学日常使用，冲突检测准确率 98%', bullets: [
          '设计课程冲突检测算法，把人工排课 4 小时压缩到 6 分钟',
          '用 Redis 缓存课表查询，响应时间从 320ms 降到 45ms',
        ] },
        { name: '开源贡献', role: '贡献者', start: '2024.02', end: '', link: '', stack: 'Go', impact: '5 个 PR 被合并', bullets: ['修复并发写 map 的数据竞争，附带回归测试 12 例'] },
      ],
      education: [{ school: '西安大学', degree: '本科', major: '软件工程', start: '2021.09', end: '2025.06', note: 'GPA 3.8 / ACM 校赛二等奖 / 主修：操作系统、数据库' }],
      skills: [
        { name: 'Java / Spring Boot', level: 'proficient', group: '语言与框架' },
        { name: 'MySQL / Redis', level: 'proficient', group: '存储' },
        { name: 'Go', level: 'basic', group: '语言与框架' },
        { name: 'Git / Docker', level: 'proficient', group: '工程能力' },
      ],
      certs: [{ name: 'CET-6', issuer: '教育部', date: '2023.06', note: '520 分' }],
      extras: [{ label: '竞赛', text: 'ACM 校赛二等奖（队伍第 4）' }],
    },
  },
};

export const JOBCHECK_LIST = [
  '投递前：文件名改成「岗位-姓名.pdf」，不要用「简历最终版(3).pdf」',
  '投递前：确认导出的是单栏 PDF，可被 ATS 复制文字（不是图片）',
  '投递前：把求职意向写进正文第一行，而不是邮件标题',
  '投递前：删掉照片、身份证、婚育、薪资期望（国企报名表除外）',
  '投递后：记录岗位、公司、渠道、日期；7 天无回复主动跟进一次',
  '面试前：把每条要点准备成 60 秒口述版本，含数字与你的独立贡献',
  '面试前：准备 3 个真实失败案例 + 你学到了什么',
  '谈薪前：查同岗位区间，用你的数字成果定价',
];
