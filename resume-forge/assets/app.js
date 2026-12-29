/* ============================================================
 * ResumeForge 编辑器主应用
 * ============================================================ */

import { emptyResume, normalize, newExperience, newProject, newEducation, newSkill, newCert, uid, flattenText } from './resume-schema.js';
import { renderResumeHTML, TEMPLATES, toPlainText } from './render.js';
import { scoreResume, matchJD, extractKeywords, skillKeysFor } from './scoring.js';
import { INDUSTRIES, STAR_TEMPLATES, STAR_TEMPLATES_EN, SUMMARY_LIBRARY, SUMMARY_LIBRARY_EN, SAMPLES, rewriteBullet } from './content.js';
import { parsePlain, parseSummary } from './parser.js';
import { buildLetter, buildMailKit } from './letter.js';
import { printPDF, exportDocx, exportDoc, exportJSON, exportTXT, exportMD, downloadBlob, safeName, drawResumeCanvas, canvasBlob } from './export.js';
import { fitPreview, watchPreview } from './fit.js';

const STORE_KEY = 'rf.resume.v1';
const LS_KEY = 'rf.list.v1';
const SNAP_KEY = 'rf.snap.v1';

let resume = loadResume();

function loadResume() {
  try {
    const raw = localStorage.getItem(STORE_KEY);
    if (raw) return normalize(JSON.parse(raw));
  } catch (e) { /* 容错：损坏则重来 */ }
  return emptyResume();
}

/** 落地页带 ?tpl=xxx 直接预选模板；带 ?job=xxx 预填岗位；带 ?load=frontend 载入示例简历（会覆盖本机当前简历） */
(function applyUrlParams() {
  const q = new URLSearchParams(location.search);
  const tpl = q.get('tpl');
  if (tpl && TEMPLATES.some(t => t.key === tpl)) resume.meta.template = tpl;
  const job = q.get('job');
  if (job) { resume.meta.targetJob = job; if (!resume.basics.title) resume.basics.title = job; }
  const load = q.get('load');
  if (load && SAMPLES[load]) {
    resume = normalize(SAMPLES[load]);
    try { localStorage.setItem(STORE_KEY, JSON.stringify(resume)); } catch (e) { /* 存储不可用就只在内存里展示 */ }
  }
})();

function save() {
  resume.meta.updatedAt = Date.now();
  localStorage.setItem(STORE_KEY, JSON.stringify(resume));
  saveList();
  snapshotThrottled();
  refresh();
}

/** 版本快照：每 30 秒最多一份，最多 12 份，可回滚 */
let lastSnap = 0;
function snapshotThrottled() {
  const now = Date.now();
  if (now - lastSnap < 30000) return;
  lastSnap = now;
  snapshotNow();
}

function snapshotNow() {
  let snaps = [];
  try { snaps = JSON.parse(localStorage.getItem(SNAP_KEY) || '[]'); } catch (e) { snaps = []; }
  snaps.unshift({ id: resume.meta.id + '@' + now0(), at: Date.now(), data: resume });
  localStorage.setItem(SNAP_KEY, JSON.stringify(snaps.slice(0, 12)));
}
function now0() { return Math.floor(Date.now() / 1000); }

function saveList() {
  let list = [];
  try { list = JSON.parse(localStorage.getItem(LS_KEY) || '[]'); } catch (e) { list = []; }
  const item = { id: resume.meta.id, name: resume.basics.name || '未命名', job: resume.meta.targetJob || resume.basics.title || '', updatedAt: resume.meta.updatedAt };
  const i = list.findIndex(x => x.id === item.id);
  if (i >= 0) list[i] = item; else list.unshift(item);
  localStorage.setItem(LS_KEY, JSON.stringify(list.slice(0, 20)));
}

/* ---------- DOM 工具 ---------- */
const el = (tag, cls, html) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (html != null) n.innerHTML = html;
  return n;
};
function toast(msg) {
  const t = el('div', 'toast', msg);
  document.body.appendChild(t);
  setTimeout(() => t.remove(), 2200);
}

/* ---------- 表单 ---------- */

function bindInput(parent, label, value, onChange, opts = {}) {
  const f = el('div', 'field');
  const l = el('label', 'label', label);
  f.appendChild(l);
  const isTextarea = opts.kind === 'textarea';
  const input = el(isTextarea ? 'textarea' : 'input', isTextarea ? 'textarea' : 'input');
  if (!isTextarea) input.type = opts.type || 'text';
  if (opts.placeholder) input.placeholder = opts.placeholder;
  input.value = value || '';
  input.addEventListener('input', () => { onChange(input.value); scheduleRefresh(); });
  f.appendChild(input);
  if (opts.hint) f.appendChild(el('div', 'bullet-tip', opts.hint));
  return f;
}

function buildForm() {
  const form = document.getElementById('form');
  form.innerHTML = '';

  // 基本信息
  form.appendChild(sectionHead('基本信息', '姓名、求职意向、联系方式 —— ATS 第一眼就看这些', 'basics'));
  form.appendChild(bindInput(form, '姓名', resume.basics.name, v => resume.basics.name = v));
  form.appendChild(bindInput(form, '求职意向 / 头衔', resume.basics.title, v => { resume.basics.title = v; resume.meta.targetJob = v; }, { placeholder: '如：前端工程师 / 内容运营', hint: '岗位名要写准，关键词匹配靠它' }));
  const row = el('div', 'field');
  const r2 = el('div', 'row-2');
  const phone = el('input', 'input'); phone.placeholder = '手机号'; phone.value = resume.basics.phone;
  phone.addEventListener('input', () => { resume.basics.phone = phone.value; scheduleRefresh(); });
  const email = el('input', 'input'); email.placeholder = '邮箱'; email.value = resume.basics.email;
  email.addEventListener('input', () => { resume.basics.email = email.value; scheduleRefresh(); });
  r2.append(phone, email);
  row.appendChild(el('label', 'label', '手机号 / 邮箱'));
  row.appendChild(r2);
  form.appendChild(row);
  form.appendChild(bindInput(form, '所在城市', resume.basics.location, v => resume.basics.location = v, { placeholder: '如：上海' }));

  // 链接
  const linkCard = el('div', 'item-card');
  linkCard.appendChild(el('div', 'item-head', '<span class="item-title">链接（GitHub / 作品集 / 博客）</span>'));
  (resume.basics.links || []).forEach((ln, i) => {
    const rr = el('div', 'bullet-row');
    const lab = el('input', 'input'); lab.placeholder = '标签'; lab.value = ln.label; lab.style.width = '90px';
    lab.addEventListener('input', () => { ln.label = lab.value; scheduleRefresh(); });
    const url = el('input', 'input'); url.placeholder = 'https://…'; url.value = ln.url;
    url.addEventListener('input', () => { ln.url = url.value; scheduleRefresh(); });
    const del = el('button', 'btn btn-sm btn-ghost', '删除');
    del.addEventListener('click', () => { resume.basics.links.splice(i, 1); save(); buildForm(); });
    rr.append(lab, url, del);
    linkCard.appendChild(rr);
  });
  const addLink = el('button', 'btn btn-sm', '+ 添加链接');
  addLink.addEventListener('click', () => { resume.basics.links.push({ label: '', url: '' }); save(); buildForm(); });
  linkCard.appendChild(addLink);
  form.appendChild(linkCard);

  // 概述
  form.appendChild(sectionHead('个人概述', '3 句话：你是谁 + 最强能力 + 最硬的数字成果', 'summary'));
  form.appendChild(bindInput(form, '概述正文', resume.sections.summary, v => resume.sections.summary = v, { kind: 'textarea', placeholder: '例：3 年前端经验，擅长组件体系与性能治理；首屏从 2.4s 压到 0.9s。' }));

  // 经历
  form.appendChild(sectionHead('工作 / 实习经历', '时间倒序，最近的两段最重要', 'experience'));
  resume.sections.experience.forEach((e, i) => form.appendChild(expCard(e, i)));

  // 项目
  form.appendChild(sectionHead('项目', '应届生 / 转行者用项目补经验', 'projects'));
  resume.sections.projects.forEach((p, i) => form.appendChild(projCard(p, i)));

  // 教育
  form.appendChild(sectionHead('教育', '学校、专业、学历、起止时间；GPA 高才写', 'education'));
  resume.sections.education.forEach(ed => form.appendChild(eduCard(ed)));

  // 技能
  form.appendChild(sectionHead('技能', '只写能在面试里被追问的东西', 'skills'));
  resume.sections.skills.forEach(sk => form.appendChild(skillRow(sk)));

  // 证书 / 其他
  form.appendChild(sectionHead('证书 / 荣誉 / 其他', '精简，一条一句', 'certs'));
  resume.sections.certs.forEach(c => form.appendChild(certRow(c)));

  renderFillProgress();
  return form;
}

function sectionHead(title, sub, key) {
  const h = el('div', 'panel-head');
  if (key) h.id = 'sec-' + key;
  h.appendChild(el('h2', '', title));
  h.appendChild(el('span', 'label', sub));
  return h;
}

function expCard(e, i) {
  const card = el('div', 'item-card');
  const head = el('div', 'item-head');
  head.appendChild(el('span', 'item-title', e.company || `经历 ${i + 1}`));
  const tools = el('div', 'item-tools');
  const up = el('button', 'btn btn-sm btn-ghost', '↑'); up.title = '上移';
  up.addEventListener('click', () => { if (i > 0) { const a = resume.sections.experience; [a[i - 1], a[i]] = [a[i], a[i - 1]]; save(); buildForm(); } });
  const del = el('button', 'btn btn-sm btn-ghost', '删除');
  del.addEventListener('click', () => { resume.sections.experience.splice(i, 1); save(); buildForm(); });
  tools.append(up, del);
  head.appendChild(tools);
  card.appendChild(head);

  const rr = el('div', 'row-2');
  const comp = el('input', 'input'); comp.placeholder = '公司'; comp.value = e.company;
  comp.addEventListener('input', () => { e.company = comp.value; scheduleRefresh(); });
  const role = el('input', 'input'); role.placeholder = '岗位'; role.value = e.role;
  role.addEventListener('input', () => { e.role = role.value; scheduleRefresh(); });
  rr.append(comp, role);
  card.appendChild(rr);

  const rr2 = el('div', 'row-2');
  const st = el('input', 'input'); st.placeholder = '2023.06'; st.value = e.start;
  st.addEventListener('input', () => { e.start = st.value; scheduleRefresh(); });
  const en = el('input', 'input'); en.placeholder = '至今'; en.value = e.end;
  en.addEventListener('input', () => { e.end = en.value; scheduleRefresh(); });
  rr2.append(st, en);
  card.appendChild(rr2);

  card.appendChild(el('label', 'label', '要点（动词 + 对象 + 方法 + 数字）'));
  (e.bullets || []).forEach((b, bi) => {
    const rowb = el('div', 'bullet-row');
    const ta = el('textarea', 'textarea'); ta.value = b; ta.placeholder = '主导××，用××方法，把××指标从 A 提到 B';
    ta.addEventListener('input', () => { e.bullets[bi] = ta.value; scheduleRefresh(); });
    rowb.appendChild(ta);
    const opt = el('button', 'btn btn-sm', '优化措辞');
    opt.addEventListener('click', () => {
      const fixed = rewriteBullet(ta.value, resume.meta.lang || 'cn');
      ta.value = fixed;
      e.bullets[bi] = fixed;
      scheduleRefresh();
      toast('已按规则改写，把 ____ 换成你的真实数字');
    });
    const del = el('button', 'btn btn-sm btn-ghost', '✕');
    del.addEventListener('click', () => { e.bullets.splice(bi, 1); save(); buildForm(); });
    rowb.append(opt, del);
    card.appendChild(rowb);
  });
  const addB = el('button', 'btn btn-sm', '+ 加一条要点');
  addB.addEventListener('click', () => { e.bullets.push(''); save(); buildForm(); });
  card.appendChild(addB);

  const tagInput = el('input', 'input');
  tagInput.placeholder = '领域标签（逗号分隔，参与关键词匹配）';
  tagInput.value = (e.tags || []).join(', ');
  tagInput.addEventListener('input', () => { e.tags = tagInput.value.split(/[,，]/).map(x => x.trim()).filter(Boolean); scheduleRefresh(); });
  card.appendChild(el('label', 'label', '领域标签'));
  card.appendChild(tagInput);

  return card;
}

function projCard(p, i) {
  const card = el('div', 'item-card');
  const head = el('div', 'item-head');
  head.appendChild(el('span', 'item-title', p.name || `项目 ${i + 1}`));
  const del = el('button', 'btn btn-sm btn-ghost', '删除');
  del.addEventListener('click', () => { resume.sections.projects.splice(i, 1); save(); buildForm(); });
  head.appendChild(del);
  card.appendChild(head);

  const rr = el('div', 'row-2');
  const nm = el('input', 'input'); nm.placeholder = '项目名'; nm.value = p.name;
  nm.addEventListener('input', () => { p.name = nm.value; scheduleRefresh(); });
  const rl = el('input', 'input'); rl.placeholder = '你的角色'; rl.value = p.role;
  rl.addEventListener('input', () => { p.role = rl.value; scheduleRefresh(); });
  rr.append(nm, rl);
  card.appendChild(rr);

  const rr2 = el('div', 'row-2');
  const st = el('input', 'input'); st.placeholder = '2024.05'; st.value = p.start;
  st.addEventListener('input', () => { p.start = st.value; scheduleRefresh(); });
  const en = el('input', 'input'); en.placeholder = '至今'; en.value = p.end;
  en.addEventListener('input', () => { p.end = en.value; scheduleRefresh(); });
  rr2.append(st, en);
  card.appendChild(rr2);

  const link = el('input', 'input'); link.placeholder = '链接 / 在线地址（可访问的东西比一句话有力）'; link.value = p.link;
  link.addEventListener('input', () => { p.link = link.value; scheduleRefresh(); });
  card.appendChild(el('label', 'label', '链接'));
  card.appendChild(link);

  const stack = el('input', 'input'); stack.placeholder = '技术栈 / 方法'; stack.value = p.stack;
  stack.addEventListener('input', () => { p.stack = stack.value; scheduleRefresh(); });
  card.appendChild(el('label', 'label', '技术栈 / 方法'));
  card.appendChild(stack);

  card.appendChild(el('label', 'label', '要点'));
  (p.bullets || []).forEach((b, bi) => {
    const rowb = el('div', 'bullet-row');
    const ta = el('textarea', 'textarea'); ta.value = b;
    ta.addEventListener('input', () => { p.bullets[bi] = ta.value; scheduleRefresh(); });
    const del = el('button', 'btn btn-sm btn-ghost', '✕');
    del.addEventListener('click', () => { p.bullets.splice(bi, 1); save(); buildForm(); });
    rowb.append(ta, del);
    card.appendChild(rowb);
  });
  const addB = el('button', 'btn btn-sm', '+ 加一条要点');
  addB.addEventListener('click', () => { p.bullets.push(''); save(); buildForm(); });
  card.appendChild(addB);

  const imp = el('input', 'input'); imp.placeholder = '一句话量化结果：上线后 600 名同学在用'; imp.value = p.impact;
  imp.addEventListener('input', () => { p.impact = imp.value; scheduleRefresh(); });
  card.appendChild(el('label', 'label', '量化结果'));
  card.appendChild(imp);

  return card;
}

function eduCard(ed) {
  const card = el('div', 'item-card');
  const head = el('div', 'item-head');
  head.appendChild(el('span', 'item-title', ed.school || '教育经历'));
  const del = el('button', 'btn btn-sm btn-ghost', '删除');
  del.addEventListener('click', () => { resume.sections.education.splice(ed.__i ?? 0, 1); save(); buildForm(); });
  head.appendChild(del);
  card.appendChild(head);

  const rr = el('div', 'row-2');
  const sc = el('input', 'input'); sc.placeholder = '学校'; sc.value = ed.school;
  sc.addEventListener('input', () => { ed.school = sc.value; scheduleRefresh(); });
  const dg = el('input', 'input'); dg.placeholder = '学历（本科/硕士）'; dg.value = ed.degree;
  dg.addEventListener('input', () => { ed.degree = dg.value; scheduleRefresh(); });
  rr.append(sc, dg);
  card.appendChild(rr);

  const rr2 = el('div', 'row-2');
  const mj = el('input', 'input'); mj.placeholder = '专业'; mj.value = ed.major;
  mj.addEventListener('input', () => { ed.major = mj.value; scheduleRefresh(); });
  const st = el('input', 'input'); st.placeholder = '2018.09 – 2022.06（起止两格）'; st.value = ed.start;
  st.addEventListener('input', () => { ed.start = st.value; scheduleRefresh(); });
  rr2.append(mj, st);
  card.appendChild(rr2);

  const en = el('input', 'input'); en.placeholder = '结束时间 2022.06'; en.value = ed.end;
  en.addEventListener('input', () => { ed.end = en.value; scheduleRefresh(); });
  card.appendChild(el('label', 'label', '结束时间'));
  card.appendChild(en);

  const note = el('input', 'input'); note.placeholder = 'GPA / 主修课程 / 奖学金（GPA 高才写）'; note.value = ed.note;
  note.addEventListener('input', () => { ed.note = note.value; scheduleRefresh(); });
  card.appendChild(el('label', 'label', '备注'));
  card.appendChild(note);

  return card;
}

function skillRow(sk) {
  const card = el('div', 'item-card');
  const rr = el('div', 'row-2');
  const nm = el('input', 'input'); nm.placeholder = '技能名（如 TypeScript）'; nm.value = sk.name;
  nm.addEventListener('input', () => { sk.name = nm.value; scheduleRefresh(); });
  const grp = el('input', 'input'); grp.placeholder = '分组（语言/工具/软技能）'; grp.value = sk.group;
  grp.addEventListener('input', () => { sk.group = grp.value; scheduleRefresh(); });
  rr.append(nm, grp);
  card.appendChild(rr);

  const sel = el('select', 'input');
  [['basic', '了解'], ['proficient', '熟练'], ['advanced', '掌握'], ['expert', '精通']].forEach(([v, t]) => {
    const o = document.createElement('option'); o.value = v; o.textContent = t; sel.appendChild(o);
  });
  sel.value = sk.level || 'proficient';
  sel.addEventListener('change', () => { sk.level = sel.value; scheduleRefresh(); });
  card.appendChild(el('label', 'label', '熟练度'));
  card.appendChild(sel);

  const del = el('button', 'btn btn-sm btn-ghost', '删除');
  del.addEventListener('click', () => { resume.sections.skills.splice(resume.sections.skills.indexOf(sk), 1); save(); buildForm(); });
  card.appendChild(del);
  return card;
}

function certRow(c) {
  const card = el('div', 'item-card');
  const rr = el('div', 'row-2');
  const nm = el('input', 'input'); nm.placeholder = '证书 / 荣誉名称'; nm.value = c.name;
  nm.addEventListener('input', () => { c.name = nm.value; scheduleRefresh(); });
  const iss = el('input', 'input'); iss.placeholder = '颁发方'; iss.value = c.issuer;
  iss.addEventListener('input', () => { c.issuer = iss.value; scheduleRefresh(); });
  rr.append(nm, iss);
  card.appendChild(rr);
  const dt = el('input', 'input'); dt.placeholder = '2023.11'; dt.value = c.date;
  dt.addEventListener('input', () => { c.date = dt.value; scheduleRefresh(); });
  card.appendChild(el('label', 'label', '时间'));
  card.appendChild(dt);
  const del = el('button', 'btn btn-sm btn-ghost', '删除');
  del.addEventListener('click', () => { resume.sections.certs.splice(resume.sections.certs.indexOf(c), 1); save(); buildForm(); });
  card.appendChild(del);
  return card;
}

/* ---------- 预览 ---------- */

function renderPreview() {
  const box = document.getElementById('preview');
  box.innerHTML = renderResumeHTML(resume, resume.meta.template, resume.meta.lang);
  const tplName = TEMPLATES.find(t => t.key === resume.meta.template)?.name || '';
  document.getElementById('tpl-label').textContent = tplName;
  fitPreview(box);
}

/* ---------- 评分与 JD ---------- */

let jdText = '';

function renderScore() {
  const res = scoreResume(resume, jdText);
  const num = document.getElementById('score-num');
  const grade = document.getElementById('score-grade');
  num.textContent = res.total;
  grade.textContent = res.grade;
  num.style.color = res.total >= 85 ? 'var(--ok)' : res.total >= 70 ? 'var(--brand)' : res.total >= 55 ? 'var(--warn)' : 'var(--bad)';
  const pageHint = document.getElementById('page-hint');
  if (pageHint) {
    pageHint.textContent = `排版约 ${res.pages} 页 · 要点 ${res.bulletsCount} 条 · 字数 ${flattenText(resume).replace(/\s/g, '').length}`;
    pageHint.style.color = res.pages > 1.15 ? 'var(--warn)' : 'var(--ink-3)';
  }

  const dims = document.getElementById('dims');
  dims.innerHTML = '';
  const toggle = document.getElementById('dims-toggle');
  const cnt = document.getElementById('dims-cnt');
  const names = { completeness: '结构完整', quantification: '量化程度', actionStructure: '动词与成果', relevance: '岗位相关', concision: '篇幅精炼', chronology: '时间线', signals: '负信号', readability: 'ATS 排版' };
  const weak = Object.values(res.dims).filter(v => v.score / v.max < .6).length;
  if (cnt) cnt.textContent = weak ? `${weak} 项待加强` : '8 项全达标';
  if (toggle && !toggle.dataset.wired) {
    toggle.dataset.wired = '1';
    toggle.addEventListener('click', () => {
      dims.hidden = !dims.hidden;
      cnt.textContent = dims.hidden ? (weak ? `${weak} 项待加强` : '8 项全达标') : '收起';
    });
  }
  for (const [k, v] of Object.entries(res.dims)) {
    const d = el('div', 'dim');
    d.appendChild(el('span', '', names[k]));
    const bar = el('div', 'dim-bar');
    const fill = el('div', 'dim-fill');
    fill.style.width = Math.round(v.score / v.max * 100) + '%';
    fill.style.background = v.score / v.max >= .8 ? 'var(--ok)' : v.score / v.max >= .5 ? 'var(--brand)' : 'var(--warn)';
    bar.appendChild(fill);
    d.appendChild(bar);
    d.appendChild(el('span', '', `${v.score}/${v.max}`));
    dims.appendChild(d);
  }

  const issues = document.getElementById('issues');
  issues.innerHTML = '';
  if (!res.issues.length) issues.appendChild(el('div', 'issue fix', '没有明显问题：这版可以直接投。'));
  const errs = res.issues.filter(i => i.level === 'error');
  const rest = res.issues.filter(i => i.level !== 'error');
  const showOne = is => {
    issues.appendChild(el('div', `issue ${is.level === 'error' ? 'error' : ''}`, is.msg));
    if (is.fix) issues.appendChild(el('div', 'issue fix', '修法：' + is.fix));
  };
  errs.slice(0, 6).forEach(showOne);
  if (errs.length > 6) issues.appendChild(el('div', 'issue error', `还有 ${errs.length - 6} 条必填没补（往下滚动看）`));
  if (rest.length) {
    const more = el('button', 'fold', `<b>改进建议</b><span class="cnt">${rest.length} 条</span>`);
    more.type = 'button';
    const box = el('div', '');
    box.hidden = true;
    more.addEventListener('click', () => {
      box.hidden = !box.hidden;
      more.querySelector('.cnt').textContent = box.hidden ? `${rest.length} 条` : '收起';
    });
    rest.forEach(is => box.appendChild(el('div', `issue ${is.level === 'warn' ? '' : 'fix'}`, is.msg + (is.fix ? `　修法：${is.fix}` : ''))));
    issues.appendChild(more);
    issues.appendChild(box);
  }
}

/* ---------- 填空进度：一眼知道还缺哪一节 ---------- */
const FILL_SECTIONS = [
  { key: 'basics', label: '基本信息', need: true, done: r => !!(r.basics.name.trim() && r.basics.title.trim() && r.basics.phone.trim() && r.basics.email.trim()) },
  { key: 'summary', label: '个人概述', need: true, done: r => r.sections.summary.replace(/\s/g, '').length >= 40 },
  { key: 'experience', label: '经历/项目', need: true, done: r => [...r.sections.experience, ...r.sections.projects].some(x => (x.bullets || []).some(b => b.trim())) },
  { key: 'education', label: '教育', need: true, done: r => r.sections.education.some(e => (e.school || '').trim() && (e.major || '').trim()) },
  { key: 'skills', label: '技能', need: true, done: r => r.sections.skills.some(s => (s.name || '').trim()) },
  { key: 'certs', label: '证书/荣誉', need: false, done: r => r.sections.certs.some(c => (c.name || '').trim()) },
];

function renderFillProgress() {
  const nav = document.getElementById('fill-nav');
  if (!nav) return;
  nav.innerHTML = '';
  const doneAll = FILL_SECTIONS.filter(s => s.done(resume));
  const needDone = FILL_SECTIONS.filter(s => s.need && s.done(resume)).length;
  const pct = Math.round(doneAll.length / FILL_SECTIONS.length * 100);
  const num = document.getElementById('fill-num');
  if (num) num.textContent = `必填 ${needDone} / 5`;
  const bar = document.getElementById('fill-fill');
  if (bar) { bar.style.width = pct + '%'; bar.classList.toggle('done', needDone === 5); }
  const hint = document.getElementById('fill-hint');
  if (hint) {
    const miss = FILL_SECTIONS.find(s => s.need && !s.done(resume));
    hint.textContent = miss ? `还缺：${miss.label}` : '必填都齐了 —— 接下来补数字和岗位关键词';
  }
  FILL_SECTIONS.forEach(s => {
    const ok = s.done(resume);
    const b = el('button', ok ? 'ok' : (s.need ? 'miss' : ''), `${s.label}${ok ? ' ✓' : (s.need ? ' 待填' : ' 可选')}`);
    b.type = 'button';
    b.addEventListener('click', () => {
      const target = document.getElementById('sec-' + s.key);
      if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      else toast('这一节还没内容：先点「新建空白」里的添加按钮');
    });
    nav.appendChild(b);
  });
}

function renderJD() {
  const out = document.getElementById('jd-out');
  if (!jdText.trim()) { out.innerHTML = '<p class="sec-sub">粘贴一段 JD（岗位描述），我会给出关键词命中、缺失清单与建议投放位置。</p>'; return; }
  const m = matchJD(resume, jdText);
  out.innerHTML = '';
  const top = el('div', 'score-top');
  const n = el('div', 'score-num', String(m.percent) + '%');
  n.style.color = m.percent >= 60 ? 'var(--ok)' : m.percent >= 35 ? 'var(--warn)' : 'var(--bad)';
  top.append(n, el('span', 'score-grade', m.verdict));
  out.appendChild(top);
  const chips = el('div', 'kw-chips');
  m.hit.slice(0, 24).forEach(k => chips.appendChild(el('span', 'chip', k)));
  m.miss.slice(0, 24).forEach(k => chips.appendChild(el('span', 'chip miss', k)));
  out.appendChild(chips);
  const adv = el('ul', 'checklist');
  m.advice.forEach(a => adv.appendChild(el('li', '', a)));
  out.appendChild(adv);
}

/* ---------- 素材面板 ---------- */

function buildMaterial() {
  const box = document.getElementById('material');
  box.innerHTML = '';

  const tabs = el('div', 'tabs');
  const views = [
    { key: 'industry', label: '行业关键词' },
    { key: 'star', label: '句式模板' },
    { key: 'summary', label: '概述写法' },
    { key: 'samples', label: '示例简历' },
  ];
  let cur = 'industry';
  views.forEach(v => {
    const t = el('button', `tab ${v.key === cur ? 'active' : ''}`, v.label);
    t.addEventListener('click', () => { cur = v.key; buildMaterial(); });
    tabs.appendChild(t);
  });
  box.appendChild(tabs);

  const body = el('div', 'drawer');
  if (cur === 'industry') {
    const sel = el('select', 'input');
    INDUSTRIES.forEach(ind => { const o = document.createElement('option'); o.value = ind.key; o.textContent = ind.label; sel.appendChild(o); });
    sel.value = pickIndustryKey();
    body.appendChild(el('label', 'label', '目标行业'));
    body.appendChild(sel);
    sel.addEventListener('change', () => {
      const ind = INDUSTRIES.find(i => i.key === sel.value);
      if (ind) { resume.meta.targetJob = ind.label; resume.basics.title = ind.label; save(); buildMaterial(); }
    });
    const ind = INDUSTRIES.find(i => i.key === sel.value) || INDUSTRIES[0];
    const chips = el('div', 'kw-chips');
    ind.keywords.forEach(k => {
      const c = el('span', 'chip', k);
      c.style.cursor = 'pointer';
      c.title = '点击插入到技能栏';
      c.addEventListener('click', () => {
        if (!resume.sections.skills.some(s => s.name.toLowerCase() === k.toLowerCase())) {
          resume.sections.skills.push({ ...newSkill(), name: k, group: ind.label });
          save();
          toast(`已加入技能：${k}`);
        }
      });
      chips.appendChild(c);
    });
    body.appendChild(chips);
    body.appendChild(el('p', 'sec-sub', '点关键词可直接写进技能栏。只保留你真的能在面试里被追问的东西。'));
  } else if (cur === 'star') {
    const en = (resume.meta.lang || 'cn') === 'en';
    const list = en ? STAR_TEMPLATES_EN : STAR_TEMPLATES;
    list.forEach(t => {
      const c = el('div', 'card');
      c.appendChild(el('div', 'card-num', t.name));
      c.appendChild(el('p', '', t.tpl));
      c.appendChild(el('p', 'sec-sub', '例：' + t.demo));
      const btn = el('button', 'btn btn-sm', en ? 'Insert into last experience bullet' : '插入到最后一段经历的要点');
      btn.addEventListener('click', () => {
        if (!resume.sections.experience.length) resume.sections.experience.push(newExperience());
        resume.sections.experience[resume.sections.experience.length - 1].bullets.push(t.tpl);
        save(); buildForm();
        toast(en ? 'Skeleton inserted — replace placeholders with your facts' : '已插入句式骨架，把占位符换成你的事实');
      });
      c.appendChild(btn);
      body.appendChild(c);
    });
  } else if (cur === 'summary') {
    const en = (resume.meta.lang || 'cn') === 'en';
    const list = en ? SUMMARY_LIBRARY_EN : SUMMARY_LIBRARY;
    list.forEach(s => {
      const c = el('div', 'card');
      c.appendChild(el('p', '', s));
      const btn = el('button', 'btn btn-sm', en ? 'Use as summary' : '填入个人概述');
      btn.addEventListener('click', () => { resume.sections.summary = s; save(); buildForm(); toast(en ? 'Filled — swap placeholders for your facts' : '已填入，把占位符换成你的事实'); });
      c.appendChild(btn);
      body.appendChild(c);
    });
  } else {
    Object.entries(SAMPLES).forEach(([k, s]) => {
      const c = el('div', 'card');
      c.appendChild(el('div', 'card-num', k));
      c.appendChild(el('h3', '', s.meta.targetJob));
      c.appendChild(el('p', 'sec-sub', s.sections.summary.slice(0, 60) + '…'));
      const btn = el('button', 'btn btn-sm btn-primary', '载入这个示例');
      btn.addEventListener('click', () => { resume = normalize(s); save(); buildForm(); toast('已载入示例（可任意改写）'); });
      c.appendChild(btn);
      body.appendChild(c);
    });
  }
  box.appendChild(body);
}

function pickIndustryKey() {
  const t = (resume.meta.targetJob || '').toLowerCase();
  const hit = INDUSTRIES.find(i => i.label.toLowerCase().includes(t.slice(0, 2)) || t.includes(i.label.slice(0, 2).toLowerCase()));
  return hit ? hit.key : INDUSTRIES[0].key;
}

/* ---------- 投递信 ---------- */

let letterChannel = 'email';
const LETTER_CHANNELS = [
  { key: 'email', label: '邮件投递' },
  { key: 'short', label: '招聘平台打招呼' },
  { key: 'wechat', label: '微信自荐' },
  { key: 'long', label: '正式自荐信' },
];

function buildLetterTabs() {
  const tabs = document.getElementById('letter-tabs');
  tabs.innerHTML = '';
  LETTER_CHANNELS.forEach(c => {
    const t = el('button', `tab ${c.key === letterChannel ? 'active' : ''}`, c.label);
    t.addEventListener('click', () => { letterChannel = c.key; buildLetterTabs(); renderLetter(); });
    tabs.appendChild(t);
  });
}

function renderLetter() {
  const out = document.getElementById('letter-out');
  const l = buildLetter(resume, { channel: letterChannel, jdText, lang: resume.meta.lang });
  out.innerHTML = '';
  if (l.subject) out.appendChild(el('div', 'label', '邮件标题：' + l.subject));
  const pre = el('div', '', l.body.replace(/\n/g, '<br>'));
  pre.style.fontSize = '13px';
  pre.style.color = 'var(--ink-2)';
  out.appendChild(pre);
}

document.getElementById('letter-copy')?.addEventListener('click', async () => {
  const l = buildLetter(resume, { channel: letterChannel, jdText, lang: resume.meta.lang });
  const text = (l.subject ? `${resume.meta.lang === 'en' ? 'Subject' : '标题'}：${l.subject}\n\n` : '') + l.body;
  try {
    await navigator.clipboard.writeText(text);
    toast('已复制到剪贴板');
  } catch (e) {
    const ta = document.createElement('textarea');
    ta.value = text; document.body.appendChild(ta); ta.select();
    document.execCommand('copy'); ta.remove();
    toast('已复制（兼容模式）');
  }
});

document.getElementById('letter-txt')?.addEventListener('click', () => {
  const kit = buildMailKit(resume, toPlainText(resume, resume.meta.lang), { channel: letterChannel, jdText });
  downloadBlob(new Blob([kit], { type: 'text/plain;charset=utf-8' }), safeName(resume) + '-投递包.txt');
  toast('投递包已下载（信 + 简历正文）');
});

/* ---------- 刷新调度 ---------- */
let raf = null;
function scheduleRefresh() {
  if (raf) cancelAnimationFrame(raf);
  raf = requestAnimationFrame(() => { renderPreview(); renderScore(); renderJD(); renderLetter(); });
}

function refresh() { renderPreview(); renderScore(); renderJD(); renderLetter(); renderFillProgress(); }

/* ---------- 导出 ---------- */

function wireExport() {
  const on = (id, fn) => document.getElementById(id)?.addEventListener('click', fn);

  on('exp-pdf', () => {
    const ok = printPDF(resume, resume.meta.template, resume.meta.lang);
    toast(ok ? '打印面板已打开：目标选「另存为 PDF」，A4，边距默认' : '浏览器拦截了新窗口，请在站内用「打印」按钮');
  });

  on('exp-docx', () => { downloadBlob(exportDocx(resume, resume.meta.lang), safeName(resume) + '.docx'); toast('DOCX 已生成（Word/WPS 可直接打开）'); });
  on('exp-doc', () => { downloadBlob(exportDoc(resume, resume.meta.template, resume.meta.lang), safeName(resume) + '.doc'); toast('DOC 已生成'); });
  on('exp-json', () => { downloadBlob(exportJSON(resume), safeName(resume) + '.json'); toast('JSON 已导出（换设备或手机版可导入同一份）'); });
  on('exp-txt', () => { downloadBlob(exportTXT(resume, resume.meta.lang), safeName(resume) + '.txt'); toast('纯文本已导出（ATS 兜底 / 邮件正文）'); });
  on('exp-md', () => { downloadBlob(exportMD(resume, resume.meta.lang), safeName(resume) + '.md'); toast('Markdown 已导出'); });

  on('exp-png', async () => {
    const canvas = drawResumeCanvas(resume, { lang: resume.meta.lang });
    const blob = await canvasBlob(canvas);
    downloadBlob(blob, safeName(resume) + '.png');
    toast('PNG 已导出（微信里长按图片发送/保存）');
  });

  on('exp-import', () => document.getElementById('file-input').click());
  document.getElementById('file-input')?.addEventListener('change', ev => {
    const f = ev.target.files?.[0];
    if (!f) return;
    f.text().then(txt => {
      try { resume = normalize(JSON.parse(txt)); save(); buildForm(); toast('已导入简历'); }
      catch (e) { toast('导入失败：文件不是有效 JSON'); }
    });
  });

  // 模板切换
  const tplSel = document.getElementById('tpl-select');
  TEMPLATES.forEach(t => { const o = document.createElement('option'); o.value = t.key; o.textContent = t.name; tplSel.appendChild(o); });
  tplSel.value = resume.meta.template;
  tplSel.addEventListener('change', () => { resume.meta.template = tplSel.value; save(); refresh(); });

  // 主题色
  const color = document.getElementById('accent-color');
  color.value = resume.meta.accent;
  color.addEventListener('input', () => { resume.meta.accent = color.value; save(); refresh(); });

  // 清空 / 新简历
  document.getElementById('exp-new')?.addEventListener('click', () => {
    resume = emptyResume(); save(); buildForm(); toast('已新建空白简历（旧版本仍在我的简历列表里）');
  });

  // JD
  const jd = document.getElementById('jd-input');
  jd.addEventListener('input', () => { jdText = jd.value; scheduleRefresh(); });

  // 版本列表（快照，可回滚）
  const listBtn = document.getElementById('exp-list');
  listBtn?.addEventListener('click', () => {
    let snaps = [];
    try { snaps = JSON.parse(localStorage.getItem(SNAP_KEY) || '[]'); } catch (e) { snaps = []; }
    const box = document.getElementById('version-list');
    box.innerHTML = '';
    box.appendChild(el('div', 'label', '本机版本（最近 12 份，点击回滚）'));
    if (!snaps.length) box.appendChild(el('p', 'sec-sub', '还没有版本。填内容后每 30 秒自动存一份快照。'));
    snaps.forEach((s, i) => {
      const c = el('div', 'card');
      const name = s.data.basics.name || '未命名';
      c.appendChild(el('h3', '', `${name} · ${s.data.meta.targetJob || '未填岗位'} · 版本 ${i + 1}`));
      c.appendChild(el('p', 'sec-sub', new Date(s.at).toLocaleString('zh-CN')));
      const use = el('button', 'btn btn-sm', '回滚到这一版');
      use.addEventListener('click', () => {
        snapshotNow();
        resume = normalize(s.data);
        save(); buildForm();
        toast('已回滚，当前内容已另存为新版本');
      });
      c.appendChild(use);
      box.appendChild(c);
    });
  });

  // 旧简历文本解析
  document.getElementById('exp-parse')?.addEventListener('click', () => {
    const text = document.getElementById('import-text').value;
    if (!text.trim()) { toast('先粘贴一段简历文本'); return; }
    snapshotNow();
    resume = parsePlain(text);
    save(); buildForm();
    const box = document.getElementById('parse-summary');
    box.innerHTML = '';
    box.appendChild(el('div', 'issue fix', parseSummary(resume).join(' ／ ')));
    box.appendChild(el('div', 'issue', '解析是启发式的：核对时间、公司名与要点归属，再按左侧建议逐条改写。'));
    toast('已解析并载入');
  });

  document.getElementById('exp-parse-append')?.addEventListener('click', () => {
    const text = document.getElementById('import-text').value;
    if (!text.trim()) { toast('先粘贴一段简历文本'); return; }
    const parsed = parsePlain(text);
    const box = document.getElementById('parse-summary');
    box.innerHTML = '';
    box.appendChild(el('div', 'issue fix', parseSummary(parsed).join(' ／ ')));
    box.appendChild(el('div', 'issue', '未改动当前简历。点「解析并载入」才会替换（替换前自动留快照）。'));
    toast('只解析，未改动当前内容');
  });

  // 键盘：Ctrl/⌘+P 走站内打印而不是浏览器默认
  document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'p') { e.preventDefault(); printPDF(resume, resume.meta.template, resume.meta.lang); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); save(); toast('已保存（本机 localStorage）'); }
  });
}

/* ---------- 投递记录（本机 + CSV） ---------- */
const TRACK_KEY = 'rf.track.v1';
const TRACK_STATUS = ['已投递', '已查看', '约面', '被拒', '放弃'];

function loadTrack() {
  try { return JSON.parse(localStorage.getItem(TRACK_KEY) || '[]'); } catch (e) { return []; }
}
function saveTrack(list) { localStorage.setItem(TRACK_KEY, JSON.stringify(list)); }

function buildTrack() {
  const box = document.getElementById('track-list');
  if (!box) return;
  const list = loadTrack();
  box.innerHTML = '';
  if (!list.length) { box.appendChild(el('p', 'sec-sub', '还没有记录。投一家记一条，分数与渠道留痕，第 7 天没回复就跟进。')); return; }
  list.forEach((t, i) => {
    const row = el('div', 'item-card');
    const head = el('div', 'item-head');
    head.appendChild(el('span', 'item-title', `${t.company || '未填公司'} · ${t.job || '未填岗位'}`));
    const tools = el('div', 'item-tools');
    const sel = el('select', 'input'); sel.style.width = 'auto';
    TRACK_STATUS.forEach(s => { const o = document.createElement('option'); o.value = s; o.textContent = s; sel.appendChild(o); });
    sel.value = t.status || '已投递';
    sel.addEventListener('change', () => { t.status = sel.value; t.updatedAt = Date.now(); saveTrack(list); buildTrack(); });
    const fu = el('button', 'btn btn-sm btn-ghost', '+跟进');
    fu.addEventListener('click', () => { t.followups = (t.followups || 0) + 1; t.updatedAt = Date.now(); saveTrack(list); buildTrack(); });
    const del = el('button', 'btn btn-sm btn-ghost', '✕');
    del.addEventListener('click', () => { list.splice(i, 1); saveTrack(list); buildTrack(); });
    tools.append(sel, fu, del);
    head.appendChild(tools);
    row.appendChild(head);
    row.appendChild(el('div', 'bullet-tip', `${t.date || ''} · 渠道 ${t.channel || '未填'} · 评分 ${t.score ?? '—'}（${t.grade || '—'}）· 跟进 ${t.followups || 0} 次`));
    box.appendChild(row);
  });
}

function wireTrack() {
  const add = document.getElementById('track-add');
  if (!add) return;

  add.addEventListener('click', () => {
    const list = loadTrack();
    const res = scoreResume(resume, jdText);
    list.unshift({
      id: uid(),
      company: document.getElementById('track-company').value.trim(),
      job: document.getElementById('track-job').value.trim() || resume.meta.targetJob || '',
      channel: document.getElementById('track-channel').value.trim(),
      date: document.getElementById('track-date').value.trim() || new Date().toISOString().slice(0, 10),
      status: '已投递',
      score: res.total,
      grade: res.grade,
      resumeId: resume.meta.id,
      followups: 0,
      updatedAt: Date.now(),
    });
    saveTrack(list);
    ['track-company', 'track-job', 'track-channel', 'track-date'].forEach(id => { document.getElementById(id).value = ''; });
    buildTrack();
    toast(`已记录（当前评分 ${res.total}）`);
  });

  document.getElementById('track-csv')?.addEventListener('click', () => {
    const list = loadTrack();
    if (!list.length) { toast('没有记录可导出'); return; }
    const esc = v => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const header = ['日期', '公司', '岗位', '渠道', '状态', '简历评分', '等级', '跟进次数', '更新时间'];
    const rows = list.map(t => [
      t.date, t.company, t.job, t.channel, t.status || '已投递', t.score, t.grade, t.followups || 0,
      new Date(t.updatedAt || Date.now()).toLocaleString('zh-CN'),
    ].map(esc).join(','));
    const csv = '\uFEFF' + [header.map(esc).join(','), ...rows].join('\n');
    downloadBlob(new Blob([csv], { type: 'text/csv;charset=utf-8' }), '投递记录.csv');
    toast('CSV 已导出（Excel / WPS 可直接打开）');
  });

  document.getElementById('track-clear')?.addEventListener('click', () => {
    localStorage.removeItem(TRACK_KEY);
    buildTrack();
    toast('记录已清空');
  });

  buildTrack();
}

/* ---------- 语言切换 ---------- */
function wireLang() {
  const sel = document.getElementById('lang-select');
  if (!sel) return;
  sel.value = resume.meta.lang || 'cn';
  sel.addEventListener('change', () => {
    resume.meta.lang = sel.value;
    save();
    refresh();
    toast(sel.value === 'en' ? '已切换英文排版（标题与日期转英文，内容请自己换成英文）' : '已切换中文排版');
  });
}

/* ---------- 启动 ---------- */

buildForm();
wireExport();
wireTrack();
buildMaterial();
buildLetterTabs();
wireLang();
refresh();
watchPreview(document.getElementById('preview'));

