/* ============================================================
 * ResumeForge 渲染器：同一份数据 → 同一份 HTML
 * 用于：屏幕预览 / 打印 PDF / Word 文档 / 纯文本抽取
 * ============================================================ */

export const TEMPLATES = [
  { key: 'clean', name: '清爽·通用', desc: '单栏、强层次，ATS 与 HR 通吃' },
  { key: 'editorial', name: '编辑·文科', desc: '衬线标题，适合运营/市场/设计' },
  { key: 'compact', name: '紧凑·双列', desc: '一页装更多，适合经历多的人' },
  { key: 'classic', name: '经典·正式', desc: '国企/银行/学术偏好' },
  { key: 'tech', name: '技术·硬核', desc: '技能条 + 项目优先，适合工程师' },
  { key: 'fresh', name: '应届·潜力', desc: '教育与项目前置，弱化经验空缺' },
];

const LEVEL_LABEL = { basic: '了解', proficient: '熟练', advanced: '掌握', expert: '精通' };
const LEVEL_EN = { basic: 'Basic', proficient: 'Proficient', advanced: 'Advanced', expert: 'Expert' };
const SEC_EN = { summary: 'Summary', experience: 'Experience', projects: 'Projects', education: 'Education', skills: 'Skills', certs: 'Certifications & Awards', extras: 'Additional' };

function fmtDateEn(v) {
  const s = String(v || '').trim();
  const m = s.match(/(\d{4})[.\-/](\d{1,2})/);
  if (!m) return s;
  const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  return `${MON[Number(m[2]) - 1] || m[2]} ${m[1]}`;
}

function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function range(start, end, en = false) {
  const s = en ? fmtDateEn(start) : fmtDate(start);
  const e = end ? (en ? fmtDateEn(end) : fmtDate(end)) : (en ? 'Present' : '至今');
  return s ? `${s} – ${e}` : e;
}

function fmtDate(v) {
  const s = String(v || '').trim();
  const m = s.match(/(\d{4})[.\-/]\d{1,2}/);
  if (m) return m[0].replace(/[.\-/]/, '.');
  const y = s.match(/(\d{4})/);
  return y ? y[1] : s;
}

/**
 * 生成简历 HTML（不含 <html> 外壳），class 由模板决定。
 * @param {object} r normalize 后的简历
 * @param {string} tpl 模板 key
 */
export function renderResumeHTML(r, tpl = 'clean', lang = 'cn') {
  const en = lang === 'en';
  const accent = r.meta.accent || '#2563eb';
  const b = r.basics;
  const s = r.sections;
  const links = (b.links || []).filter(l => l.url);
  const H = (key, zh) => `<h2 class="rf-h">${en ? SEC_EN[key] : zh}</h2>`;

  const header = `
    <header class="rf-head">
      <div class="rf-id">
        <h1 class="rf-name">${esc(b.name || (en ? 'Your Name' : '你的姓名'))}</h1>
        <p class="rf-title">${esc(b.title || r.meta.targetJob || '')}</p>
      </div>
      <ul class="rf-contact">
        ${b.phone ? `<li>${esc(b.phone)}</li>` : ''}
        ${b.email ? `<li>${esc(b.email)}</li>` : ''}
        ${b.location ? `<li>${esc(b.location)}</li>` : ''}
        ${b.wechat ? `<li>${en ? 'WeChat' : '微信'} ${esc(b.wechat)}</li>` : ''}
        ${links.map(l => `<li>${esc(l.label || (en ? 'Link' : '链接'))} · ${esc(l.url)}</li>`).join('')}
      </ul>
    </header>`;

  const summary = s.summary.trim() ? `<section class="rf-sec">${H('summary', '个人概述')}<p class="rf-p">${esc(s.summary)}</p></section>` : '';

  const exp = s.experience.length ? `<section class="rf-sec">${H('experience', '工作 / 实习经历')}
    ${s.experience.map(e => `
      <article class="rf-item">
        <div class="rf-row">
          <div><span class="rf-strong">${esc(e.role || '')}</span><span class="rf-org"> · ${esc(e.company || '')}${e.location ? ` · ${esc(e.location)}` : ''}</span></div>
          <div class="rf-date">${esc(range(e.start, e.end, en))}</div>
        </div>
        ${bullets(e.bullets)}
        ${e.tags && e.tags.length ? `<div class="rf-tags">${e.tags.map(t => `<span>${esc(t)}</span>`).join('')}</div>` : ''}
      </article>`).join('')}
  </section>` : '';

  const proj = s.projects.length ? `<section class="rf-sec">${H('projects', '项目')}
    ${s.projects.map(p => `
      <article class="rf-item">
        <div class="rf-row">
          <div><span class="rf-strong">${esc(p.name || '')}</span>${p.role ? `<span class="rf-org"> · ${esc(p.role)}</span>` : ''}${p.link ? `<span class="rf-org"> · ${esc(p.link)}</span>` : ''}</div>
          <div class="rf-date">${esc(range(p.start, p.end, en))}</div>
        </div>
        ${p.stack ? `<p class="rf-meta">${en ? 'Stack: ' : '技术栈：'}${esc(p.stack)}</p>` : ''}
        ${bullets(p.bullets)}
        ${p.impact ? `<p class="rf-impact">${esc(p.impact)}</p>` : ''}
      </article>`).join('')}
  </section>` : '';

  const edu = s.education.length ? `<section class="rf-sec">${H('education', '教育')}
    ${s.education.map(e => `
      <article class="rf-item rf-edu">
        <div class="rf-row">
          <div><span class="rf-strong">${esc(e.school || '')}</span><span class="rf-org"> · ${esc(e.degree || '')}${e.major ? ` · ${esc(e.major)}` : ''}</span></div>
          <div class="rf-date">${esc(range(e.start, e.end, en))}</div>
        </div>
        ${e.note ? `<p class="rf-meta">${esc(e.note)}</p>` : ''}
      </article>`).join('')}
  </section>` : '';

  const skills = s.skills.length ? `<section class="rf-sec">${H('skills', '技能')}
    <div class="rf-skill-grid">
      ${groupBy(s.skills).map(g => `<div class="rf-skill-group">
        <span class="rf-skill-name">${esc(en ? 'Skills' : (g.group || '综合'))}</span>
        <span class="rf-skill-list">${g.items.map(x => `${esc(x.name)}${en ? ' — ' + (LEVEL_EN[x.level] || x.level) : `（${LEVEL_LABEL[x.level] || x.level}）`}`).join(en ? '; ' : '、')}</span>
      </div>`).join('')}
    </div>
  </section>` : '';

  const certs = s.certs.length ? `<section class="rf-sec">${H('certs', '证书 / 荣誉')}
    <ul class="rf-ul">${s.certs.map(c => `<li>${esc(c.name)}${c.issuer ? ` · ${esc(c.issuer)}` : ''}${c.date ? ` · ${en ? fmtDateEn(c.date) : fmtDate(c.date)}` : ''}${c.note ? ` — ${esc(c.note)}` : ''}</li>`).join('')}</ul>
  </section>` : '';

  const extras = s.extras.length ? `<section class="rf-sec">${H('extras', '其他')}
    <ul class="rf-ul">${s.extras.map(x => `<li>${x.label ? `${esc(x.label)}${en ? ': ' : '：'}` : ''}${esc(x.text)}</li>`).join('')}</ul>
  </section>` : '';

  return `<div class="rf-doc rf-tpl-${tpl}" style="--accent:${accent}">
    ${header}${summary}${exp}${proj}${edu}${skills}${certs}${extras}
  </div>`;
}

function bullets(list) {
  const items = (list || []).filter(x => x && x.trim());
  if (!items.length) return '';
  return `<ul class="rf-ul">${items.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`;
}

function groupBy(skills) {
  const map = new Map();
  for (const sk of skills) {
    const g = sk.group || '综合';
    if (!map.has(g)) map.set(g, []);
    map.get(g).push(sk);
  }
  return [...map.entries()].map(([group, items]) => ({ group, items }));
}

/** 纯文本（ATS 投递 / 邮件正文） */
export function toPlainText(r, lang = 'cn') {
  const en = lang === 'en';
  const lines = [];
  const b = r.basics, s = r.sections;
  lines.push(b.name || '');
  if (b.title) lines.push(b.title);
  const contact = [b.phone, b.email, b.location, ...(b.links || []).filter(l => l.url).map(l => `${l.label}: ${l.url}`)].filter(Boolean);
  if (contact.length) lines.push(contact.join(' | '));
  lines.push('', en ? '--- Summary ---' : '--- 个人概述 ---', s.summary);
  if (s.experience.length) {
    lines.push('', en ? '--- Experience ---' : '--- 工作 / 实习经历 ---');
    for (const e of s.experience) {
      lines.push(`${e.role} — ${e.company} (${range(e.start, e.end, en)})`);
      (e.bullets || []).filter(Boolean).forEach(x => lines.push(`  · ${x}`));
    }
  }
  if (s.projects.length) {
    lines.push('', en ? '--- Projects ---' : '--- 项目 ---');
    for (const p of s.projects) {
      lines.push(`${p.name}${p.role ? ` — ${p.role}` : ''} (${range(p.start, p.end, en)})`);
      if (p.stack) lines.push(`  ${en ? 'Stack' : '技术栈'}: ${p.stack}`);
      (p.bullets || []).filter(Boolean).forEach(x => lines.push(`  · ${x}`));
      if (p.impact) lines.push(`  ${en ? 'Impact' : '结果'}: ${p.impact}`);
    }
  }
  if (s.education.length) {
    lines.push('', en ? '--- Education ---' : '--- 教育 ---');
    for (const e of s.education) lines.push(`${e.school} — ${e.degree} ${e.major} (${range(e.start, e.end, en)})${e.note ? ` | ${e.note}` : ''}`);
  }
  if (s.skills.length) {
    lines.push('', en ? '--- Skills ---' : '--- 技能 ---');
    groupBy(s.skills).forEach(g => lines.push(`${en ? 'Skills' : g.group}: ${g.items.map(x => `${x.name}(${en ? (LEVEL_EN[x.level] || x.level) : (LEVEL_LABEL[x.level] || x.level)})`).join(en ? '; ' : ', ')}`));
  }
  if (s.certs.length) lines.push('', en ? '--- Certifications ---' : '--- 证书 / 荣誉 ---', ...s.certs.map(c => `${c.name}${c.issuer ? ` (${c.issuer}, ${en ? fmtDateEn(c.date) : fmtDate(c.date)})` : ''}`));
  if (s.extras.length) lines.push('', en ? '--- Additional ---' : '--- 其他 ---', ...s.extras.map(x => `${x.label ? x.label + (en ? ': ' : '：') : ''}${x.text}`));
  return lines.filter(l => l !== '').join('\n');
}

/** Markdown */
export function toMarkdown(r, lang = 'cn') {
  const en = lang === 'en';
  const b = r.basics, s = r.sections;
  const md = [];
  md.push(`# ${b.name || '姓名'}`);
  if (b.title) md.push(`**${b.title}**`);
  const contact = [b.phone, b.email, b.location].filter(Boolean).join(' · ');
  if (contact) md.push(contact);
  if ((b.links || []).length) md.push((b.links || []).filter(l => l.url).map(l => `[${l.label || '链接'}](${l.url})`).join(' · '));
  if (s.summary) md.push('\n## ' + (en ? 'Summary' : '个人概述') + '\n' + s.summary);
  if (s.experience.length) {
    md.push('\n## ' + (en ? 'Experience' : '工作 / 实习经历'));
    for (const e of s.experience) {
      md.push(`### ${e.role} — ${e.company} (${range(e.start, e.end, en)})`);
      (e.bullets || []).filter(Boolean).forEach(x => md.push(`- ${x}`));
    }
  }
  if (s.projects.length) {
    md.push('\n## ' + (en ? 'Projects' : '项目'));
    for (const p of s.projects) {
      md.push(`### ${p.name}${p.role ? ` — ${p.role}` : ''} (${range(p.start, p.end, en)})`);
      if (p.stack) md.push(`${en ? 'Stack' : '技术栈'}：${p.stack}`);
      (p.bullets || []).filter(Boolean).forEach(x => md.push(`- ${x}`));
      if (p.impact) md.push(`${en ? 'Impact' : '结果'}：${p.impact}`);
    }
  }
  if (s.education.length) {
    md.push('\n## ' + (en ? 'Education' : '教育'));
    for (const e of s.education) md.push(`- ${e.school} · ${e.degree} · ${e.major} (${range(e.start, e.end, en)})${e.note ? ` — ${e.note}` : ''}`);
  }
  if (s.skills.length) {
    md.push('\n## ' + (en ? 'Skills' : '技能'));
    groupBy(s.skills).forEach(g => md.push(`- **${en ? 'Skills' : g.group}**：${g.items.map(x => `${x.name}（${en ? (LEVEL_EN[x.level] || x.level) : (LEVEL_LABEL[x.level] || x.level)}）`).join(en ? '; ' : '、')}`));
  }
  if (s.certs.length) md.push('\n## ' + (en ? 'Certifications' : '证书 / 荣誉'), ...s.certs.map(c => `- ${c.name}${c.issuer ? `（${c.issuer}，${en ? fmtDateEn(c.date) : fmtDate(c.date)}）` : ''}`));
  return md.join('\n');
}
