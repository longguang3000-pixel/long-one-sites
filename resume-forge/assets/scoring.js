/* ============================================================
 * ResumeForge 评分引擎
 * 面向中文投递场景（HR 初筛 + ATS 解析）的 8 维打分。
 * 输出：总分、分项雷达、问题清单（每条带可执行的修法）。
 * ============================================================ */

import { flattenText, validate } from './resume-schema.js';
import { INDUSTRIES } from './content.js';

const WEIGHTS = {
  completeness: 18,
  quantification: 18,
  actionStructure: 16,
  relevance: 14,
  concision: 10,
  chronology: 8,
  signals: 8,
  readability: 6,
};

const ACTION_VERBS_CN = [
  '主导', '负责', '推动', '搭建', '设计', '实现', '优化', '重构', '提升', '降低',
  '完成', '交付', '上线', '落地', '策划', '执行', '协调', '统筹', '调研', '分析',
  '归纳', '梳理', '拓展', '转化', '挽回', '说服', '谈判', '带队', '从0到1', '孵化',
];

const ACTION_VERBS_EN = [
  'led', 'built', 'designed', 'implemented', 'optimized', 'reduced', 'increased',
  'launched', 'delivered', 'owned', 'drove', 'automated', 'migrated', 'analyzed',
  'architected', 'scaled', 'shipped', 'refactored', 'negotiated', 'grew',
];

const WEAK_OPENERS = ['参与了', '协助', '帮忙', '配合', '了解', '熟悉', '学习', '接触过', '负责日常', '负责相关'];

const NUM_PATTERN = /(\d+(\.\d+)?\s*(%|人|次|天|周|月|年|元|万元|亿|万|k|K|M|GB|MB|QPS|TPS|UV|PV|DAU|MAU|ROI|GMV|单|条|篇|个|家|倍))/;
const PLAIN_NUM = /\d+(\.\d+)?/;

export function scoreResume(resume, jdText = '') {
  const issues = [];
  const flat = flattenText(resume);
  const bullets = collectBullets(resume);

  // 1) 结构完整度
  const completeness = scoreCompleteness(resume, issues);

  // 2) 量化度
  const withNum = bullets.filter(b => NUM_PATTERN.test(b) || PLAIN_NUM.test(b)).length;
  const quantRatio = bullets.length ? withNum / bullets.length : 0;
  const quantification = clamp(quantRatio * WEIGHTS.quantification * 1.6, 0, WEIGHTS.quantification);
  if (quantRatio < 0.4) {
    issues.push({
      dim: 'quantification',
      level: 'warn',
      msg: `${bullets.length - withNum} 条要点没有数字。HR 只记得住数字。`,
      fix: '把「提升了效率」改成「接口响应从 800ms 降到 220ms，页面首屏加载提速 3 倍」这类可验证数字；没有真实数据就写范围与规模（服务 3 万人 / 覆盖 12 个城市）。',
    });
  }

  // 3) 动词与 STAR 结构
  const verbHit = bullets.filter(b => startsWithVerb(b)).length;
  const resultHit = bullets.filter(b => hasResult(b)).length;
  const actionStructure = clamp(
    (verbHit / Math.max(bullets.length, 1)) * WEIGHTS.actionStructure * 0.6 +
    (resultHit / Math.max(bullets.length, 1)) * WEIGHTS.actionStructure * 0.4,
    0, WEIGHTS.actionStructure
  );
  const weak = bullets.filter(b => WEAK_OPENERS.some(w => b.startsWith(w)));
  if (weak.length) {
    issues.push({
      dim: 'actionStructure',
      level: 'warn',
      msg: `${weak.length} 条要点以弱动词开头（参与/协助/配合），读起来像旁观者。`,
      fix: '改成「主导/搭建/推动 + 动作 + 对象 + 结果」。例：「协助运营公众号」→「主导公众号内容体系，3 个月产出 42 篇原创，粉丝从 0 增至 1.2 万」。',
    });
  }

  // 4) 岗位相关性
  const relevance = scoreRelevance(resume, jdText, issues);

  // 5) 篇幅与冗余
  const concision = scoreConcision(resume, bullets, issues);

  // 6) 时间线与倒序
  const chronology = scoreChronology(resume, issues);

  // 7) 负信号（第一人称、职责式描述、可疑字段）
  const signals = scoreSignals(resume, flat, bullets, issues);

  // 8) 可读性 / ATS 排版
  const readability = scoreReadability(resume, bullets, issues);

  const total = Math.round(completeness + quantification + actionStructure + relevance + concision + chronology + signals + readability);
  const grade = total >= 85 ? 'A' : total >= 70 ? 'B' : total >= 55 ? 'C' : total >= 40 ? 'D' : 'F';

  // 页数估算（A4 单栏 10.5pt）：正文每页约 700 字，条目带来结构开销
  const chars = flattenText(resume).replace(/\s/g, '').length;
  const itemPenalty = (resume.sections.experience.length + resume.sections.projects.length + resume.sections.education.length) * 0.055;
  const pages = Math.max(0.35, Math.round((chars / 700 + itemPenalty) * 10) / 10);
  if (pages > 1.15 && resume.sections.experience.length + resume.sections.projects.length > 4) {
    issues.push({ dim: 'concision', level: 'hint', msg: `排版约 ${pages} 页。多数岗位只读第一页。`, fix: '删掉最早的次要经历，或改用「紧凑」模板并把每段压到 3 条要点。' });
  }

  return {
    total,
    grade,
    pages,
    dims: {
      completeness: roundDim(completeness, WEIGHTS.completeness),
      quantification: roundDim(quantification, WEIGHTS.quantification),
      actionStructure: roundDim(actionStructure, WEIGHTS.actionStructure),
      relevance: roundDim(relevance, WEIGHTS.relevance),
      concision: roundDim(concision, WEIGHTS.concision),
      chronology: roundDim(chronology, WEIGHTS.chronology),
      signals: roundDim(signals, WEIGHTS.signals),
      readability: roundDim(readability, WEIGHTS.readability),
    },
    bulletsCount: bullets.length,
    issues: dedupeIssues(validate(resume), issues),
  };
}

/* 同一件事只说一次：校验与维度评分会各自报「姓名必填 / 缺少 姓名」，合并后按字段归并，
   保留更强的级别与可执行修法，并按 error → warn → hint 排序。 */
const ISSUE_WORDS = ['姓名', '邮箱', '手机号', '求职意向', '概述', '城市', '经历', '项目', '教育', '技能', '薪资', '婚育'];
const FIELD_TO_WORD = {
  'basics.name': '姓名', 'basics.email': '邮箱', 'basics.phone': '手机号',
  'basics.title': '求职意向', 'basics.location': '城市',
  'sections.summary': '概述', 'sections.experience': '经历', 'sections.projects': '项目',
  'sections.education': '教育', 'sections.skills': '技能',
};
function issueKey(it) {
  if (it.field) {
    const w = FIELD_TO_WORD[it.field];
    return w ? 'w:' + w : 'f:' + it.field;
  }
  const w = ISSUE_WORDS.find(x => it.msg.includes(x));
  return w ? 'w:' + w : 'm:' + it.msg.slice(0, 12);
}
const LEVEL_RANK = { error: 0, warn: 1, hint: 2 };
export function dedupeIssues(base, extra) {
  const byKey = new Map();
  for (const it of [...base, ...extra]) {
    const k = issueKey(it);
    const prev = byKey.get(k);
    if (!prev) { byKey.set(k, { ...it }); continue; }
    if (LEVEL_RANK[prev.level] > LEVEL_RANK[it.level]) prev.level = it.level;
    if (!prev.fix && it.fix) prev.fix = it.fix;
    if (!prev.msg.includes('ATS') && it.msg.includes('ATS')) prev.msg = it.msg;
    if (!prev.field && it.field) prev.field = it.field;
  }
  return [...byKey.values()].sort((a, b) => LEVEL_RANK[a.level] - LEVEL_RANK[b.level]);
}

function scoreCompleteness(resume, issues) {
  let got = 0;
  const checks = [
    ['basics.name', !!resume.basics.name.trim()],
    ['basics.email', !!resume.basics.email.trim()],
    ['basics.phone', !!resume.basics.phone.trim()],
    ['basics.title', !!resume.basics.title.trim()],
    ['basics.location', !!resume.basics.location.trim()],
    ['sections.summary', resume.sections.summary.trim().length >= 40],
    ['sections.experience', resume.sections.experience.length > 0],
    ['sections.projects', resume.sections.projects.length > 0],
    ['sections.education', resume.sections.education.length > 0],
    ['sections.skills', resume.sections.skills.length >= 4],
  ];
  const w = WEIGHTS.completeness / checks.length;
  for (const [k, ok] of checks) {
    if (ok) got += w;
    else issues.push({ dim: 'completeness', level: k.startsWith('sections') ? 'warn' : 'error', msg: `缺少 ${LABELS[k]}`, fix: FIXES[k] });
  }
  return got;
}

function scoreRelevance(resume, jdText, issues) {
  const target = resume.meta.targetJob || resume.basics.title;
  if (!jdText && !target) {
    issues.push({ dim: 'relevance', level: 'warn', msg: '没填求职意向，也没粘贴 JD：评分按通用标准给，相关性维度拿不满。', fix: '在「求职意向」里写目标岗位（如「前端工程师」），或粘贴 JD 做关键词匹配。' });
    return WEIGHTS.relevance * 0.45;
  }
  const flat = flattenText(resume).toLowerCase();
  const keys = jdText ? extractKeywords(jdText).map(k => k.toLowerCase()) : skillKeysFor(target).map(k => k.toLowerCase());
  if (!keys.length) return WEIGHTS.relevance * 0.5;
  let hit = 0;
  const missing = [];
  for (const k of keys) {
    if (variants(k.toLowerCase()).some(v => flat.includes(v))) hit++;
    else missing.push(k);
  }
  const ratio = hit / keys.length;
  if (missing.length) {
    issues.push({
      dim: 'relevance',
      level: 'warn',
      msg: `目标岗位要求的 ${missing.length} 个关键词没出现在简历里：${missing.slice(0, 8).join('、')}${missing.length > 8 ? '…' : ''}`,
      fix: '把缺失关键词写进真实做过的事情里（技能栏、项目要点、自我评价），不要凭空罗列没做过的技术。',
    });
  }
  return clamp(ratio * WEIGHTS.relevance, WEIGHTS.relevance * 0.25, WEIGHTS.relevance);
}

function scoreConcision(resume, bullets, issues) {
  const words = flattenText(resume).replace(/\s/g, '').length;
  let s = WEIGHTS.concision;
  if (words > 900) {
    s -= 4;
    issues.push({ dim: 'concision', level: 'warn', msg: `正文 ${words} 字，超过一页简历的承载量（建议 ≤ 750 字）。`, fix: '删掉最早的次要经历，每条经历保留 3 条最强要点；把自我评价压到 3 句。' });
  }
  const longB = bullets.filter(b => b.length > 150).length;
  if (longB) {
    s -= 2;
    issues.push({ dim: 'concision', level: 'hint', msg: `${longB} 条要点超过 150 字。`, fix: '一条要点只说一件事：动作 + 对象 + 方法 + 数字结果。' });
  }
  return clamp(s, 0, WEIGHTS.concision);
}

function scoreChronology(resume, issues) {
  const ranges = [...resume.sections.experience, ...resume.sections.projects, ...resume.sections.education]
    .map(x => x.start).filter(Boolean);
  let s = WEIGHTS.chronology;
  if (ranges.length === 0) {
    issues.push({ dim: 'chronology', level: 'error', msg: '没有任何时间信息，HR 无法判断你的资历与空档。', fix: '统一写成 2023.06 – 2024.09；在职写「至今」。' });
    return 0;
  }
  const exp = resume.sections.experience;
  const parsed = exp.map(e => toMonth(e.start));
  let desc = true;
  for (let i = 1; i < parsed.length; i++) if (parsed[i] > parsed[i - 1]) { desc = false; break; }
  if (!desc) {
    s -= 4;
    issues.push({ dim: 'chronology', level: 'warn', msg: '经历不是时间倒序（最近的应排在最前）。', fix: '按开始时间从新到旧排列；HR 只看前两段。' });
  }
  const gap = detectGap(parsed);
  if (gap) {
    s -= 2;
    issues.push({ dim: 'chronology', level: 'hint', msg: `检测到 ${gap.months} 个月空档（${gap.from} → ${gap.to}）。`, fix: '空档期写一段真实内容：自学/接单/备考/家庭，一句即可，别留白。' });
  }
  return clamp(s, 0, WEIGHTS.chronology);
}

function scoreSignals(resume, flat, bullets, issues) {
  let s = WEIGHTS.signals;
  const firstPerson = (flat.match(/(^|[^一-龥])我[的一]/g) || []).length;
  if (firstPerson > 3) {
    s -= 3;
    issues.push({ dim: 'signals', level: 'hint', msg: `${firstPerson} 处出现「我的/我做」。简历应去第一人称。`, fix: '删掉「我」，直接以动词开头：「搭建……」「主导……」。' });
  }
  const dutyStyle = bullets.filter(b => /^负责/.test(b) && !NUM_PATTERN.test(b)).length;
  if (dutyStyle > 2) {
    s -= 3;
    issues.push({ dim: 'signals', level: 'warn', msg: `${dutyStyle} 条是「负责××」的职责描述，没有成果。`, fix: '职责改成果：「负责公众号运营」→「公众号从 0 做到 1.2 万粉，单篇最高转化 340 单」。' });
  }
  if (/政治面貌|婚否|生育|身高|体重|身份证号|户籍/.test(flat)) {
    s -= 2;
    issues.push({ dim: 'signals', level: 'hint', msg: '简历包含婚育/身高/身份证等字段，企业招聘不要求且可能触发歧视审查。', fix: '删除这些字段（国企/公务员报名表格除外）。' });
  }
  if (/期望薪资|薪资要求/.test(flat)) {
    issues.push({ dim: 'signals', level: 'hint', msg: '简历上写了期望薪资，议价空间会被提前锁死。', fix: '删除薪资，留到面试或投递表单里谈。' });
  }
  return clamp(s, 0, WEIGHTS.signals);
}

function scoreReadability(resume, bullets, issues) {
  let s = WEIGHTS.readability;
  const inconsistentDate = [...resume.sections.experience, ...resume.sections.education]
    .some(x => x.start && !/^\d{4}[.\-/]?\d{0,2}$/.test(x.start.replace(/\s/g, '')));
  if (inconsistentDate) {
    s -= 2;
    issues.push({ dim: 'readability', level: 'hint', msg: '日期格式不统一（2023/6、2023年6月混用），ATS 解析会失败。', fix: '全站统一为 2023.06。' });
  }
  const mixedBullets = bullets.filter(b => b && /[；;]$/.test(b)).length;
  if (mixedBullets) {
    s -= 1;
    issues.push({ dim: 'readability', level: 'hint', msg: `${mixedBullets} 条要点结尾有多余符号。`, fix: '要点末尾不加句号或分号。' });
  }
  return clamp(s, 0, WEIGHTS.readability);
}

/* ---------- 工具 ---------- */

export function collectBullets(resume) {
  const out = [];
  for (const e of resume.sections.experience) out.push(...(e.bullets || []).filter(b => b.trim()));
  for (const p of resume.sections.projects) out.push(...(p.bullets || []).filter(b => b.trim()));
  if (resume.sections.summary.trim()) out.push(resume.sections.summary.trim());
  return out;
}

function startsWithVerb(b) {
  return ACTION_VERBS_CN.some(v => b.startsWith(v)) || ACTION_VERBS_EN.some(v => b.toLowerCase().startsWith(v));
}

function hasResult(b) {
  return /(提升|降低|提高|减少|增长|达到|实现|完成|上线|转化|节省|翻倍|缩短|从\s*\d+\s*(到|至))/i.test(b) || NUM_PATTERN.test(b);
}

function toMonth(s) {
  const m = String(s).match(/(\d{4})\D?(\d{1,2})?/);
  if (!m) return null;
  return Number(m[1]) * 12 + (m[2] ? Number(m[2]) - 1 : 0);
}

function detectGap(parsed) {
  const xs = parsed.filter(v => v != null).sort((a, b) => a - b);
  for (let i = 1; i < xs.length; i++) {
    if (xs[i] - xs[i - 1] > 7) return { months: xs[i] - xs[i - 1], from: xs[i - 1], to: xs[i] };
  }
  return null;
}

function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function roundDim(v, max) { return { score: Math.round(v), max }; }

const LABELS = {
  'basics.name': '姓名', 'basics.email': '邮箱', 'basics.phone': '手机号',
  'basics.title': '求职意向', 'basics.location': '所在城市',
  'sections.summary': '个人概述', 'sections.experience': '工作/实习经历',
  'sections.projects': '项目', 'sections.education': '教育经历', 'sections.skills': '技能（至少 4 项）',
};

const FIXES = {
  'basics.name': '写真实姓名，不要用网名或英文名缩写。',
  'basics.email': '用个人邮箱（非公司邮箱），格式如 name@gmail.com。',
  'basics.phone': '写常用手机号，只写号码不加空格以外的修饰。',
  'basics.title': '写岗位名，如「前端工程师」「内容运营」，ATS 用它做岗位匹配。',
  'basics.location': '写城市，如「上海」，异地求职注明可到岗时间。',
  'sections.summary': '3 句话：你是谁 + 最强能力 + 最硬的数字成果。',
  'sections.experience': '至少一段真实经历：公司、岗位、时间、3 条要点。',
  'sections.projects': '应届生或转行者用项目补足：课程项目、开源、自建网站、竞赛。',
  'sections.education': '学校、专业、学历、起止时间；GPA 高才写。',
  'sections.skills': '按分组写技能与熟练度，只写能在面试里被追问的东西。',
};

/* ---------- 关键词抽取 ---------- */

const STOP = new Set('的 了 与 及 或 在 和 是 有 对 从 到 为 我 你 他 我们 可以 需要 具备 优先 要求 工作 经验 年 以上 以下 等 以及 通过 进行 使用 提供 完成 相关 基本 良好 强 能力 熟悉 了解 掌握 岗位 职责 团队 公司 项目 一个 这个 那些 什么 如果 由于 因为 所以 并 也 还 就 更 最 非常 十分 必须 应 会 能 要 将 已 不 无 很 些 年工作经验 岗位职责 任职要求 工作职责 任职条件 岗位要求 加分项 优先录用 三年以上 三年 两年 一年 五年 入职 上岗 全职 兼职 月薪 薪资 待遇 福利 沟通 协作 抗压 认真 细致 负责'.split(' '));

/** 去掉尾部的通用容器词，让「组件库」也能命中「组件」 */
function variants(k) {
  const out = [k];
  const trimmed = k.replace(/(库|系统|平台|工具|方案|框架|经验|能力|指标)$/u, '');
  if (trimmed && trimmed !== k && trimmed.length >= 2) out.push(trimmed);
  return out;
}

/** 岗位常见词表：JD 里的中文关键词按词表命中，避免连续汉字被切成无意义长串 */
const KNOWN_ZH = new Set([
  ...INDUSTRIES.flatMap(i => i.keywords).filter(k => /^[一-龥]{2,8}$/.test(k)),
  '内容选题', '公众号', '短视频', '私域', '社群', '活动策划', '数据复盘', '投放', '转化', '留存', '涨粉', '选题', '增长', '矩阵',
  '性能优化', '首屏时间', '组件化', '组件库', '单元测试', '无障碍', '响应式', '埋点', '监控', '错误监控',
  '接口设计', '高并发', '分布式', '微服务', '幂等', '限流', '压测', '容器化', '数据模型',
  '需求分析', '用户调研', '原型', '竞品分析', '灰度', '上线', '迭代', '优先级', '数据驱动', '指标体系',
  '对账', '成本核算', '税务申报', '审计', '内控', '现金流', '预算', '凭证', '科目',
  '招聘', '面试', '入职', '培训', '绩效', '离职', '制度', '用工风险', '薪酬', '雇主品牌', 'HRBP',
  '合同审查', '合规', '尽职调查', '诉讼', '劳动仲裁', '风险清单', '知识产权', '条款',
  '库存', '采购', '盘点', '交期', '损耗', '供应商', '调度', '出库', '入库',
  '用例', '自动化', '回归', '覆盖率', '缺陷', '接口测试', '性能测试', '冒烟', '验收',
  '备课', '课堂管理', '成绩提升', '教研', '公开课', '带班', '教材', '辅导', '教学评估',
  '护理', '查房', '病历', '无菌', '院感', '随访', '交接班', '应急处理', '三查七对',
  '工单', '响应时长', '首次解决率', '满意度', '话术', '知识库', '续费', '投诉', '升级',
  '漏斗', '归因', '口径', '看板', '数据治理', '数据仓库', '报表', '指标', 'AB 实验', '实验设计',
]);

const ZH_SPLIT = /[^一-龥]+/;
const ZH_INNER = /[与和及的、，；;／|（）()【】\s]+/;

export function extractKeywords(text) {
  const clean = String(text || '').replace(/[\r\n]+/g, ' ');
  const en = (clean.match(/[A-Za-z][A-Za-z0-9+#.\-_]{1,20}/g) || []).map(x => x.toLowerCase());
  const known = [...KNOWN_ZH].filter(k => clean.includes(k));
  const segs = clean.split(ZH_SPLIT).flatMap(seg => seg.split(ZH_INNER))
    .filter(s => s.length >= 2 && s.length <= 6 && !STOP.has(s) && !KNOWN_ZH.has(s));
  const counts = new Map();
  for (const t of [...en, ...known, ...segs]) {
    if (STOP.has(t)) continue;
    counts.set(t, (counts.get(t) || 0) + 1);
  }
  let keys = [...counts.entries()].sort((a, b) => b[1] - a[1]).map(([k]) => k);
  // 去掉被更长关键词完全覆盖的词（如「选题」在「内容选题」里）
  keys = keys.filter(k => !keys.some(o => o !== k && o.toLowerCase().includes(k.toLowerCase())));
  return keys.slice(0, 40);
}

/** 岗位 → 常见关键词库（用于没粘贴 JD 时的相关性估算） */
export function skillKeysFor(title) {
  const t = (title || '').toLowerCase();
  const lib = [
    { match: /前端|web|html|css|react|vue/, keys: ['javascript', 'typescript', 'react', 'vue', 'css', 'html', 'webpack', '响应式', '性能优化', '组件', 'typescript'] },
    { match: /后端|服务端|java|go|python|node/, keys: ['java', 'spring', 'go', 'python', 'mysql', 'redis', '接口', '高并发', '数据库', '微服务', '分布式'] },
    { match: /算法|ai|机器学习|nlp|模型/, keys: ['机器学习', '模型', '训练', '数据集', 'python', 'pytorch', '召回', '准确率', '推理', '特征'] },
    { match: /数据|分析|bi/, keys: ['sql', '数据分析', '指标', '报表', '埋点', 'ab测试', '漏斗', '归因', 'excel', '看板'] },
    { match: /产品|pm/, keys: ['需求', '原型', '用户调研', 'prd', '迭代', '优先级', '上线', '数据驱动', '跨部门', 'roadmap'] },
    { match: /运营|增长|内容|公众号|私域/, keys: ['内容', '涨粉', '转化', '私域', '社群', '活动策划', '留存', '数据', '选题', '投放'] },
    { match: /市场|营销|销售|bd/, keys: ['渠道', '客户', '转化', '报价', '合同', '业绩', '复购', '线索', '谈判', '回款'] },
    { match: /设计|ui|ux|视觉/, keys: ['figma', '交互', '视觉', '规范', '原型', '配色', '排版', '可用性', '组件库'] },
    { match: /财务|会计|审计/, keys: ['报表', '对账', '成本', '预算', '税务', '凭证', '审计', 'excel', '金蝶', '用友'] },
    { match: /人事|hr|招聘/, keys: ['招聘', '面试', '入职', '培训', '绩效', '离职', '制度', '用工风险', '薪酬'] },
    { match: /测试|qa|质量/, keys: ['用例', '自动化', '回归', '缺陷', 'jenkins', 'pytest', '接口测试', '覆盖率'] },
    { match: /应届生|实习|校招|无经验/, keys: ['课程项目', '竞赛', '实习', '自学', '团队协作', '快速学习', '毕业设计', '社团'] },
  ];
  for (const e of lib) if (e.match.test(t)) return e.keys;
  return ['沟通', '协作', '执行力', '数据', '结果', '文档', '流程', '客户'];
}

/** JD 匹配报告 */
export function matchJD(resume, jdText) {
  const keys = extractKeywords(jdText);
  const flat = flattenText(resume).toLowerCase();
  const hit = [], miss = [];
  for (const k of keys) {
    const vs = variants(k.toLowerCase());
    (vs.some(v => flat.includes(v)) ? hit : miss).push(k);
  }
  const ratio = keys.length ? hit.length / keys.length : 0;
  return {
    percent: Math.round(ratio * 100),
    hit, miss,
    verdict: ratio >= 0.6 ? '可以直接投' : ratio >= 0.35 ? '补关键词后再投' : '匹配过低，换岗位或补经历',
    advice: buildAdvice(hit, miss),
  };
}

function buildAdvice(hit, miss) {
  const out = [];
  if (miss.length) {
    out.push(`把这些写进真实经历里：${miss.slice(0, 12).join('、')}`);
    out.push('优先放进「技能」与最近一段经历的要点，其次放自我评价。');
  }
  if (hit.length) out.push(`已命中 ${hit.length} 个关键词，保持它们出现在要点的前半句。`);
  out.push('JD 里的硬性年限/学历门槛若达不到，在自我评价里写等效事实（同等规模的真实项目经验）。');
  return out;
}
