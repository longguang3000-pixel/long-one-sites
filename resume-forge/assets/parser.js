/* ============================================================
 * ResumeForge 旧简历解析器：把粘贴的纯文本变成结构化数据
 * （用户从 Word/PDF 复制的简历文本 → 可编辑、可评分、可导出）
 * ============================================================ */

import { emptyResume, newExperience, newProject, newEducation, newSkill, uid } from './resume-schema.js';

const SECTION_HINTS = [
  { key: 'summary', words: ['自我评价', '个人概述', '个人总结', '自我介绍', 'about', 'summary'] },
  { key: 'experience', words: ['工作经历', '工作经验', '工作经历', '职业经历', '实习经历', 'experience', 'work'] },
  { key: 'projects', words: ['项目经历', '项目经验', '项目', 'projects'] },
  { key: 'education', words: ['教育经历', '教育背景', '学习经历', 'education'] },
  { key: 'skills', words: ['专业技能', '技能', '技术栈', 'skills'] },
  { key: 'certs', words: ['证书', '荣誉', '奖项', 'certifications', 'awards'] },
  { key: 'extras', words: ['其他', '兴趣爱好', 'additional'] },
];

const MONTH = /(\d{4})\s*[.\-/年]\s*(\d{1,2})?/;

function normLine(l) { return l.replace(/\s+/g, ' ').trim(); }

/** 主入口 */
export function parsePlain(text) {
  const r = emptyResume();
  const rawLines = String(text || '').split(/\r?\n/).map(normLine).filter(Boolean);
  if (!rawLines.length) return r;

  let section = 'header';
  let current = null;          // 当前经历/项目条目
  const headerLines = [];

  for (const line of rawLines) {
    const hint = SECTION_HINTS.find(h => h.words.some(w => line.toLowerCase().includes(w)) && line.length <= 24);
    if (hint) { section = hint.key; current = null; continue; }

    if (section === 'header') {
      headerLines.push(line);
      collectBasics(r, line);
      continue;
    }

    if (section === 'summary') {
      r.sections.summary = r.sections.summary ? r.sections.summary + ' ' + line : line;
      continue;
    }

    if (section === 'experience' || section === 'projects') {
      const item = tryItem(line, section);
      if (item) {
        current = item;
        (section === 'experience' ? r.sections.experience : r.sections.projects).push(current);
        continue;
      }
      if (current && isBullet(line)) {
        if (current.bullets.length === 1 && !current.bullets[0]) current.bullets = [line];
        else current.bullets.push(line);
        continue;
      }
      // 没有明确条目时的兜底：当作一条无名经历
      if (!current) {
        const fallback = section === 'experience' ? newExperience() : newProject();
        fallback.bullets = [line];
        current = fallback;
        (section === 'experience' ? r.sections.experience : r.sections.projects).push(current);
      } else {
        current.bullets.push(line);
      }
      continue;
    }

    if (section === 'education') {
      const ed = tryEducation(line);
      if (ed) r.sections.education.push(ed);
      else if (r.sections.education.length) r.sections.education[r.sections.education.length - 1].note += ' ' + line;
      continue;
    }

    if (section === 'skills') {
      const names = line.split(/[;；,，、|\/]+/).map(x => x.trim()).filter(Boolean);
      names.forEach(n => {
        const clean = n.replace(/[\d.]+$/,'').trim();
        if (clean && clean.length <= 30) r.sections.skills.push({ ...newSkill(), name: clean, group: guessSkillGroup(clean) });
      });
      continue;
    }

    if (section === 'certs') {
      r.sections.certs.push({ id: uid(), name: line.replace(/^[-•·\s]+/, ''), issuer: '', date: '', note: '' });
      continue;
    }

    r.sections.extras.push({ id: uid(), label: '', text: line });
  }

  // 头部兜底：第一行是姓名
  if (!r.basics.name && headerLines.length) r.basics.name = headerLines[0].split(/\s+/)[0];
  if (!r.basics.title) {
    const guess = headerLines.find(l => /工程师|专员|经理|运营|设计|分析|会计|人事|销售|教师|医生|护士|实习生/.test(l));
    if (guess) { r.basics.title = guess.replace(/\d{4}.*$/, '').trim(); r.meta.targetJob = r.basics.title; }
  }
  if (!r.sections.summary && r.basics.title) {
    r.sections.summary = `${r.basics.title}，从旧简历导入，请补一句最强数字成果。`;
  }
  return r;
}

function collectBasics(r, line) {
  const email = line.match(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/);
  if (email && !r.basics.email) r.basics.email = email[0];
  const phone = line.match(/(?<!\d)(?:1[3-9]\d{9}|[+\d][\d\s-]{7,13})(?!\d)/);
  if (phone && !r.basics.phone) r.basics.phone = phone[0].trim();
  const city = line.match(/(北京|上海|广州|深圳|杭州|成都|西安|武汉|南京|苏州|重庆|天津|长沙|郑州|青岛|东莞|宁波|佛山|合肥|厦门|昆明|大连)/);
  if (city && !r.basics.location) r.basics.location = city[1];
  const url = line.match(/https?:\/\/\S+/);
  if (url) r.basics.links.push({ label: '链接', url: url[0] });
  const intent = line.match(/(求职意向|期望职位|意向岗位|应聘岗位)[:：]?\s*(.+)/);
  if (intent) { r.basics.title = intent[2].trim(); r.meta.targetJob = r.basics.title; }
  // 姓名：短行且无邮箱/数字
  if (!r.basics.name && line.length <= 8 && !/@|\d/.test(line)) r.basics.name = line;
}

function tryItem(line, section) {
  // 例：某电商公司 | 前端工程师 | 2023.03-至今
  const dateMatch = line.match(/(\d{4}\s*[.\-/]\d{1,2}\s*[-–~至]\s*(?:\d{4}\s*[.\-/]\d{1,2}|至今|现在|current))|(\d{4}[-–~至]至今)/);
  if (!dateMatch) return null;
  const rest = line.replace(dateMatch[0], '').replace(/[|｜,，;；·]+/g, ' ');
  const parts = rest.split(/\s+/).filter(Boolean);
  const seed = section === 'experience' ? newExperience() : newProject();
  seed.end = /至今|现在|current/.test(dateMatch[0]) ? '' : (dateMatch[0].match(/(\d{4}\s*[.\-/]\d{1,2})/g) || [])[1] || '';
  seed.start = (dateMatch[0].match(/(\d{4}\s*[.\-/]\d{1,2})/g) || [])[0] || dateMatch[0].slice(0, 4);
  if (section === 'experience') {
    seed.company = parts[0] || '';
    seed.role = parts.slice(1).join(' ') || '';
  } else {
    seed.name = parts[0] || '';
    seed.role = parts.slice(1).join(' ') || '';
  }
  seed.bullets = [''];
  return seed;
}

function isBullet(line) {
  return /^[-•·▪●\d+[.、]]/.test(line) || line.length > 12;
}

function tryEducation(line) {
  const school = line.match(/[\u4e00-\u9fa5]{2,10}(大学|学院|学校)/);
  if (!school) return null;
  const ed = newEducation();
  ed.school = school[0];
  const deg = line.match(/(博士|硕士|研究生|本科|大专|高中|中专)/);
  if (deg) ed.degree = deg[1];
  const major = line.match(/(专业|方向)[:：]?\s*([\u4e00-\u9fa5A-Za-z]{2,12})/);
  if (major) ed.major = major[2];
  else {
    const m2 = line.replace(school[0], '').match(/[\u4e00-\u9fa5]{2,12}(?=专业|学士|硕士|本科)/);
    if (m2) ed.major = m2[0];
  }
  const dates = line.match(/(\d{4})\s*[.\-/年]?\s*(\d{1,2})?\s*[-–~至]\s*(\d{4})/);
  if (dates) { ed.start = `${dates[1]}.${(dates[2] || '09').padStart(2, '0')}`; ed.end = `${dates[3]}.06`; }
  return ed;
}

function guessSkillGroup(name) {
  if (/^(java|python|go|c\+|c#|js|typescript|vue|react|php|ruby|kotlin|swift|rust|sql|html|css)/i.test(name)) return '语言与框架';
  if (/mysql|redis|mongo|docker|kubernetes|git|linux|nginx|webpack|excel|figma|jira|sap|kafka/.test(name.toLowerCase())) return '工具';
  if (/英语|日语|韩语|驾驶证|普通话/.test(name)) return '其他';
  return '综合';
}

/** 解析结果摘要，用于导入前给用户看 */
export function parseSummary(r) {
  const s = r.sections;
  return [
    `姓名：${r.basics.name || '未识别'}`,
    `求职意向：${r.basics.title || '未识别（请手填）'}`,
    `邮箱：${r.basics.email || '未识别'}`,
    `经历 ${s.experience.length} 段 / 项目 ${s.projects.length} 个 / 教育 ${s.education.length} 条 / 技能 ${s.skills.length} 项`,
  ];
}
