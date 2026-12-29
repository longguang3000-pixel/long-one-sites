/* ============================================================
 * ResumeForge 数据模型 (Schema v1)
 * 单一数据源：电脑端编辑器 / 公众号 H5 共用同一 JSON 结构。
 * ============================================================ */

export const SCHEMA_VERSION = 1;

/** 空简历骨架 */
export function emptyResume() {
  return {
    schemaVersion: SCHEMA_VERSION,
    meta: {
      id: uid(),
      createdAt: Date.now(),
      updatedAt: Date.now(),
      template: 'clean',
      accent: '#2563eb',
      lang: 'cn',            // 'cn' | 'en'
      targetJob: '',
      targetCompany: '',
    },
    basics: {
      name: '',
      title: '',            // 求职意向 / 头衔
      phone: '',
      email: '',
      location: '',
      links: [],            // [{label,url}]
      photo: '',            // 仅国内部分场景使用，默认不渲染
      wechat: '',
    },
    sections: {
      summary: '',          // 自我评价 / 个人概述
      experience: [],       // 工作/实习经历
      projects: [],         // 项目
      education: [],        // 教育
      skills: [],           // 技能（含熟练度）
      certs: [],            // 证书 / 荣誉
      extras: [],           // 其他（语言、志愿、开源）
    },
  };
}

/** 经历条目 */
export function newExperience(seed) {
  return {
    id: uid(),
    company: '',
    role: '',
    start: '',            // 'YYYY-MM'
    end: '',              // 'YYYY-MM' 或 '' 表示至今
    location: '',
    bullets: [''],        // STAR 句式要点
    tags: [],             // 领域标签，参与关键词匹配
  };
}

export function newProject(seed) {
  return {
    id: uid(),
    name: '',
    role: '',
    start: '',
    end: '',
    link: '',
    stack: '',
    bullets: [''],
    impact: '',           // 一句话量化结果
  };
}

export function newEducation(seed) {
  return {
    id: uid(),
    school: '',
    degree: '',
    major: '',
    start: '',
    end: '',
    note: '',             // GPA / 主修课程 / 奖学金
  };
}

export function newSkill(seed) {
  return {
    id: uid(),
    name: '',
    level: 'proficient',  // basic | proficient | advanced | expert
    group: '',            // 分组：编程语言 / 工具 / 软技能
  };
}

export function newCert(seed) {
  return {
    id: uid(),
    name: '',
    issuer: '',
    date: '',
    note: '',
  };
}

export function uid() {
  return 'r' + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
}

/** 归一化：容忍来自旧版本或其他端导入的残缺数据 */
export function normalize(raw) {
  const base = emptyResume();
  if (!raw || typeof raw !== 'object') return base;
  const r = { ...base, ...raw };
  r.meta = { ...base.meta, ...(raw.meta || {}) };
  r.basics = { ...base.basics, ...(raw.basics || {}) };
  const s = raw.sections || {};
  r.sections = {
    summary: typeof s.summary === 'string' ? s.summary : '',
    experience: arr(s.experience).map(x => ({ ...newExperience(), ...x })),
    projects: arr(s.projects).map(x => ({ ...newProject(), ...x })),
    education: arr(s.education).map(x => ({ ...newEducation(), ...x })),
    skills: arr(s.skills).map(x => ({ ...newSkill(), ...x })),
    certs: arr(s.certs).map(x => ({ ...newCert(), ...x })),
    extras: arr(s.extras).map(x => ({ id: uid(), label: '', text: '', ...x })),
  };
  if (!r.meta.id) r.meta.id = uid();
  return r;
}

function arr(v) { return Array.isArray(v) ? v : []; }

/** 把所有文本摊平成一个纯字符串（用于 ATS/关键词比对） */
export function flattenText(resume) {
  const parts = [];
  parts.push(resume.basics.name, resume.basics.title, resume.meta.targetJob);
  parts.push(resume.sections.summary);
  for (const e of resume.sections.experience) {
    parts.push(e.company, e.role, ...(e.bullets || []), ...(e.tags || []));
  }
  for (const p of resume.sections.projects) {
    parts.push(p.name, p.role, p.stack, p.impact, ...(p.bullets || []));
  }
  for (const ed of resume.sections.education) parts.push(ed.school, ed.degree, ed.major, ed.note);
  for (const sk of resume.sections.skills) parts.push(sk.name, sk.group);
  for (const c of resume.sections.certs) parts.push(c.name, c.issuer, c.note);
  for (const x of resume.sections.extras) parts.push(x.label, x.text);
  return parts.filter(Boolean).join('\n');
}

/** 校验：返回 [{field,msg,level}] */
export function validate(resume) {
  const issues = [];
  const b = resume.basics;
  if (!b.name.trim()) issues.push({ field: 'basics.name', msg: '姓名必填', level: 'error' });
  if (!b.email.trim()) issues.push({ field: 'basics.email', msg: '缺少邮箱，HR 无法联系你', level: 'error' });
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(b.email)) issues.push({ field: 'basics.email', msg: '邮箱格式不正确', level: 'error' });
  if (!b.phone.trim()) issues.push({ field: 'basics.phone', msg: '缺少手机号', level: 'warn' });
  else if (!/^[\d+\-\s()]{7,}$/.test(b.phone)) issues.push({ field: 'basics.phone', msg: '手机号格式可疑', level: 'warn' });
  if (!b.title.trim()) issues.push({ field: 'basics.title', msg: '缺少求职意向/头衔，ATS 靠它定位岗位', level: 'warn' });
  if (!resume.sections.summary.trim()) issues.push({ field: 'sections.summary', msg: '缺少 2–4 句个人概述', level: 'warn' });
  if (!resume.sections.experience.length && !resume.sections.projects.length) {
    issues.push({ field: 'sections.experience', msg: '没有任何经历或项目，简历等于空白', level: 'error' });
  }
  for (const e of resume.sections.experience) {
    if (!e.company.trim()) issues.push({ field: e.id, msg: '有一条经历没写公司名', level: 'warn' });
    if (!e.start) issues.push({ field: e.id, msg: `${e.company || '某条经历'} 缺少开始时间`, level: 'warn' });
    const filled = (e.bullets || []).filter(x => x.trim());
    if (filled.length < 2) issues.push({ field: e.id, msg: `${e.company || '某条经历'} 要点少于 2 条`, level: 'warn' });
    for (const bl of filled) {
      if (bl.length > 160) issues.push({ field: e.id, msg: '一条要点超过 160 字，ATS 与 HR 都会跳读', level: 'hint' });
    }
  }
  return issues;
}
