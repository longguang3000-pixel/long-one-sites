/* ============================================================
 * ResumeForge 投递信生成（自荐信 / 打招呼语 / 邮件正文）
 * 亮点从简历里挑：含数字与动词的要点优先；若粘了 JD，按关键词命中排序。
 * ============================================================ */

import { extractKeywords } from './scoring.js';

/** 给要点打分：数字 > 动词开头 > 长度适中 > JD 命中 */
function bulletScore(b, jdKeys) {
  let s = 0;
  if (/\d/.test(b)) s += 3;
  if (/^\d*\s*(主导|搭建|设计|实现|优化|重构|提升|降低|交付|上线|推动|策划|从0到1)/.test(b)) s += 2;
  if (b.length >= 28 && b.length <= 120) s += 1;
  if (b.length > 160) s -= 1;
  for (const k of jdKeys) if (b.toLowerCase().includes(k)) s += 1;
  return s;
}

export function pickHighlights(resume, jdText = '', n = 3) {
  const jdKeys = jdText ? extractKeywords(jdText).map(k => k.toLowerCase()) : [];
  const pool = [];
  resume.sections.experience.forEach(e => (e.bullets || []).filter(x => x.trim()).forEach(b => pool.push({ b, ctx: `${e.role}@${e.company}` })));
  resume.sections.projects.forEach(p => (p.bullets || []).filter(x => x.trim()).forEach(b => pool.push({ b, ctx: p.name })));
  if (resume.sections.summary.trim()) pool.unshift({ b: resume.sections.summary.trim(), ctx: '概述' });
  pool.sort((a, c) => bulletScore(c.b, jdKeys) - bulletScore(a.b, jdKeys));
  return pool.slice(0, n);
}

/** 三种渠道的投递文案 */
export function buildLetter(resume, opts = {}) {
  const { channel = 'email', jdText = '', tone = '克制' } = opts;
  const b = resume.basics;
  const en = opts.lang === 'en';
  const job = resume.meta.targetJob || b.title || (en ? 'the target role' : '目标岗位');
  const hi = pickHighlights(resume, jdText, channel === 'short' ? 2 : 3);
  const years = (resume.sections.experience[0] && resume.sections.experience[0].start) ? yearsSince(resume.sections.experience[0].start) : '';
  const link = (b.links || []).find(l => l.url);

  const bullets = hi.map(x => x.b);
  const highlightBlock = bullets.map((x, i) => `${i + 1}. ${x}`).join('\n');
  const name = b.name || (en ? 'Your Name' : '姓名');
  const tail = `${name}  ${b.phone || ''}  ${b.email || ''}`;

  if (channel === 'email') {
    const subject = en
      ? `${job} — ${name}${years ? ` (${years} years experience)` : ''}`
      : `${job}-${name}${years ? `（${years}年经验）` : ''}`;
    const body = en ? [
      'Hello,',
      '',
      `I am applying for the ${job} role. The three results in my resume most relevant to it:`,
      '',
      highlightBlock,
      '',
      `Resume attached (${job}-${name}.pdf).${link ? ` Workable project/repo: ${link.url}` : ''}`,
      '',
      tail,
    ].join('\n') : [
      '招聘负责人你好：',
      '',
      tone === '直接' ? `我投的是${job}。简历里最相关的是这几条：` : `你好，我申请${job.endsWith('岗位') ? job : job + '岗位'}。`,
      '',
      highlightBlock,
      '',
      `简历见附件（${job}-${name}.pdf）。${link ? `可访问的作品/仓库：${link.url}` : ''}`,
      '',
      `${name}　${b.phone || ''}　${b.email || ''}`,
    ].join('\n');
    return { subject, body };
  }

  if (channel === 'short') {
    const body = en
      ? `Hi, I'm applying for the ${job} role.${years ? ` ${years} years of relevant experience.` : ''}${bullets[0] ? ` Strongest result: ${bullets[0]}` : ''}${bullets[1] ? ` Also: ${bullets[1]}` : ''}. Resume attached, available to start anytime.`
      : `您好，我投${job}。${years ? `${years} 年相关经验。` : ''}${bullets[0] ? '最强的一条：' + bullets[0] : ''}${bullets[1] ? '；另外：' + bullets[1] : ''}。简历已附上，随时可到岗。`;
    return { subject: '', body };
  }

  if (channel === 'wechat') {
    const body = en
      ? `Hello, I saw the ${job} opening and would like to apply.${bullets[0] ? ` Relevant result: ${bullets[0]}` : ''}${link ? `, project link ${link.url}` : ''}. Image resume attached; happy to arrange a call.`
      : `您好，看到贵司在招${job}，我投一份简历。${bullets[0] ? '相关成果：' + bullets[0] : ''}${link ? `，作品链接 ${link.url}` : ''}。图片版简历见附件，方便的话希望能约一次沟通。`;
    return { subject: '', body };
  }

  // long：正式自荐信 / formal cover letter
  const body = en ? [
    'Hello,',
    '',
    `I am applying for the ${job} role.${years ? ` I have ${years} years of relevant experience, and ` : ''}the results below are the closest match:`,
    '',
    highlightBlock,
    '',
    `Across these projects the pattern is the same: define the metric first, ship, then review the numbers.${link ? ` Verifiable work: ${link.url}` : ''}`,
    '',
    'Resume attached. I would welcome a conversation.',
    '',
    tail,
  ].join('\n') : [
    '招聘负责人你好：',
    '',
    `我申请${job.endsWith('岗位') ? job : job + '岗位'}。${years ? `我有 ${years} 年相关经验，` : ''}下面三条是我认为与岗位最相关的成果：`,
    '',
    highlightBlock,
    '',
    `这些工作的共同点是：先定指标，再动手，做完有复盘。${link ? `可验证的作品在 ${link.url}。` : ''}`,
    '',
    '简历详见附件，期待一次沟通。',
    '',
    `${name}　${b.phone || ''}　${b.email || ''}`,
  ].join('\n');
  return { subject: en ? `${job} — ${name} cover letter` : `${job}-${name} 自荐`, body };
}

function yearsSince(start) {
  const m = String(start).match(/(\d{4})/);
  if (!m) return '';
  const y = Number(m[1]);
  const n = new Date().getFullYear() - y;
  return n > 0 && n < 40 ? n : '';
}

/** 纯文本投递包：邮件正文 + 简历纯文本，一次复制粘贴 */
export function buildMailKit(resume, plainText, opts) {
  const l = buildLetter(resume, opts);
  const en = opts && opts.lang === 'en';
  return `${l.subject ? `${en ? 'Subject' : '标题'}：${l.subject}\n\n` : ''}${l.body}\n\n---- ${en ? 'Resume text (paste-ready)' : '简历正文（可直接粘贴）'} ----\n${plainText}`;
}
