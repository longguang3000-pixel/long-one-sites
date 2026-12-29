/* ============================================================
 * ResumeForge 公众号 H5 · 分步向导（微信 webview 兼容）
 * 数据结构与电脑版编辑器共用同一 schema，JSON 可双向导入导出。
 * ============================================================ */

import { emptyResume, normalize, newExperience, newProject, newEducation, newSkill } from '../assets/resume-schema.js';
import { renderResumeHTML, TEMPLATES } from '../assets/render.js';
import { scoreResume, matchJD } from '../assets/scoring.js';
import { SAMPLES, STAR_TEMPLATES, rewriteBullet, INDUSTRIES } from '../assets/content.js';
import { parsePlain, parseSummary } from '../assets/parser.js';
import { buildLetter } from '../assets/letter.js';
import { drawResumeCanvas, exportDocx, downloadBlob, safeName } from '../assets/export.js';

const STORE_KEY = 'rf.mp.resume.v1';
const STEPS = [
  { key: 'basics', title: '你是谁', hint: '姓名 + 求职意向 + 联系方式，30 秒搞定' },
  { key: 'summary', title: '一句话概括自己', hint: '3 句：年限/领域、最强能力、最硬的数字成果' },
  { key: 'experience', title: '做过的事', hint: '时间倒序，每条：动词 + 对象 + 方法 + 数字' },
  { key: 'projects', title: '拿得出的项目', hint: '能访问、能演示的比一句话有力' },
  { key: 'edu', title: '教育与技能', hint: '学校专业 + 能被追问的技能' },
  { key: 'export', title: '生成与导出', hint: 'PNG 长按保存直接发给 HR；DOCX 在电脑打开' },
];

let step = 0;
let resume = loadResume();
let jdText = '';

function loadResume() {
  try {
    const raw = localStorage.getItem(STORE_KEY);
    if (raw) return normalize(JSON.parse(raw));
  } catch (e) { /* ignore */ }
  return emptyResume();
}
function save() {
  resume.meta.updatedAt = Date.now();
  localStorage.setItem(STORE_KEY, JSON.stringify(resume));
}

const $ = id => document.getElementById(id);
function toast(msg) {
  const t = document.createElement('div');
  t.className = 'm-toast'; t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), 2000);
}

function field(label, value, onChange, opts = {}) {
  const wrap = document.createElement('div');
  wrap.className = 'm-field';
  const l = document.createElement('label');
  l.className = 'm-label'; l.textContent = label;
  wrap.appendChild(l);
  const input = document.createElement(opts.kind === 'area' ? 'textarea' : 'input');
  input.className = opts.kind === 'area' ? 'm-area' : 'm-input';
  if (opts.placeholder) input.placeholder = opts.placeholder;
  input.value = value || '';
  input.addEventListener('input', () => { onChange(input.value); save(); schedule(); });
  wrap.appendChild(input);
  return wrap;
}

function row2(a, b) {
  const r = document.createElement('div');
  r.className = 'm-row'; r.append(a, b);
  const wrap = document.createElement('div');
  wrap.className = 'm-field'; wrap.appendChild(r);
  return wrap;
}

function renderStep() {
  const box = $('step-body');
  box.innerHTML = '';
  const s = STEPS[step];
  const card = document.createElement('div');
  card.className = 'm-card';
  card.innerHTML = `<div class="m-title">${step + 1}. ${s.title}</div><div class="m-hint">${s.hint}</div>`;

  if (s.key === 'basics') {
    card.appendChild(field('姓名', resume.basics.name, v => resume.basics.name = v));
    card.appendChild(field('求职意向（岗位名）', resume.basics.title, v => { resume.basics.title = v; resume.meta.targetJob = v; }, { placeholder: '如：内容运营 / 前端工程师' }));
    card.appendChild(row2(
      field('手机号', resume.basics.phone, v => resume.basics.phone = v),
      field('邮箱', resume.basics.email, v => resume.basics.email = v)
    ));
    card.appendChild(field('所在城市', resume.basics.location, v => resume.basics.location = v, { placeholder: '如：成都' }));

    const lab = document.createElement('label');
    lab.className = 'm-label';
    lab.textContent = '行业（用于关键词建议，会自动补齐技能栏）';
    const sel = document.createElement('select');
    sel.className = 'm-input';
    INDUSTRIES.forEach(i => { const o = document.createElement('option'); o.value = i.key; o.textContent = i.label; sel.appendChild(o); });
    sel.value = INDUSTRIES.find(i => i.label.includes(resume.meta.targetJob))?.key || INDUSTRIES[0].key;
    card.appendChild(lab);
    card.appendChild(sel);
    sel.addEventListener('change', () => {
      const ind = INDUSTRIES.find(i => i.key === sel.value);
      if (ind) {
        resume.meta.targetJob = ind.label; resume.basics.title = ind.label;
        ind.keywords.slice(0, 6).forEach(k => {
          if (!resume.sections.skills.some(x => x.name.toLowerCase() === k.toLowerCase())) {
            resume.sections.skills.push({ ...newSkill(), name: k, group: ind.label });
          }
        });
        save(); schedule(); toast('已按行业补齐技能关键词，删掉你没做过的');
      }
    });
  }

  if (s.key === 'summary') {
    card.appendChild(field('个人概述', resume.sections.summary, v => resume.sections.summary = v, { kind: 'area', placeholder: '例：3 年内容运营，独立操盘公众号；账号从 0 做到 1.8 万粉，单篇最高转化 340 单。' }));
    const tips = document.createElement('div');
    tips.className = 'm-tip';
    tips.textContent = '骨架：' + STAR_TEMPLATES[0].tpl + ' ｜ 例：' + STAR_TEMPLATES[0].demo;
    card.appendChild(tips);
  }

  if (s.key === 'experience') {
    resume.sections.experience.forEach((e, i) => card.appendChild(expItem(e, i)));
    if (!resume.sections.experience.length) {
      const empty = document.createElement('div');
      empty.className = 'm-tip';
      empty.textContent = '没有工作经历也没关系：这一段可以填实习、兼职、家族生意、志愿活动。写你独立做完的部分。';
      card.appendChild(empty);
    }
    const add = document.createElement('button');
    add.className = 'm-btn ghost'; add.textContent = '+ 加一段经历';
    add.addEventListener('click', () => { resume.sections.experience.push(newExperience()); save(); renderStep(); });
    card.appendChild(add);
  }

  if (s.key === 'projects') {
    resume.sections.projects.forEach((p, i) => card.appendChild(projItem(p, i)));
    if (!resume.sections.projects.length) {
      const empty = document.createElement('div');
      empty.className = 'm-tip';
      empty.textContent = '课程作业、比赛作品、自己搭的站、帮朋友做的事，都算项目。能打开的链接最有说服力。';
      card.appendChild(empty);
    }
    const add = document.createElement('button');
    add.className = 'm-btn ghost'; add.textContent = '+ 加一个项目';
    add.addEventListener('click', () => { resume.sections.projects.push(newProject()); save(); renderStep(); });
    card.appendChild(add);
  }

  if (s.key === 'edu') {
    resume.sections.education.forEach((ed, i) => card.appendChild(eduItem(ed, i)));
    const add = document.createElement('button');
    add.className = 'm-btn ghost'; add.textContent = '+ 加教育经历';
    add.addEventListener('click', () => { resume.sections.education.push(newEducation()); save(); renderStep(); });
    card.appendChild(add);

    card.appendChild(document.createElement('div')).className = 'm-label';
    card.lastChild.textContent = '技能（一行一个，逗号分隔）';
    const ta = document.createElement('textarea');
    ta.className = 'm-area';
    ta.placeholder = '例：公众号排版, 数据复盘, Excel, Figma';
    ta.value = resume.sections.skills.map(s => s.name).join(', ');
    ta.addEventListener('input', () => {
      const names = ta.value.split(/[,，]/).map(x => x.trim()).filter(Boolean);
      resume.sections.skills = names.map(n => ({ ...newSkill(), name: n, group: '综合' }));
      save(); schedule();
    });
    card.appendChild(ta);
  }

  if (s.key === 'export') {
    const scoreWrap = document.createElement('div');
    scoreWrap.id = 'mp-score';
    card.appendChild(scoreWrap);

    const pv = document.createElement('div');
    pv.className = 'm-preview';
    pv.innerHTML = renderResumeHTML(resume, resume.meta.template, resume.meta.lang || 'cn');
    card.appendChild(pv);

    const tplSel = document.createElement('select');
    tplSel.className = 'm-input';
    TEMPLATES.forEach(t => { const o = document.createElement('option'); o.value = t.key; o.textContent = t.name; tplSel.appendChild(o); });
    tplSel.value = resume.meta.template;
    tplSel.addEventListener('change', () => { resume.meta.template = tplSel.value; save(); renderStep(); });
    const tl = document.createElement('label'); tl.className = 'm-label'; tl.textContent = '模板';
    card.appendChild(tl); card.appendChild(tplSel);

    const langSel = document.createElement('select');
    langSel.className = 'm-input';
    [['cn', '中文排版'], ['en', 'English 排版']].forEach(([v, t]) => {
      const o = document.createElement('option'); o.value = v; o.textContent = t; langSel.appendChild(o);
    });
    langSel.value = resume.meta.lang || 'cn';
    langSel.addEventListener('change', () => { resume.meta.lang = langSel.value; save(); renderStep(); toast('已切换排版语言'); });
    const lgl = document.createElement('label'); lgl.className = 'm-label'; lgl.textContent = '语言';
    card.appendChild(lgl); card.appendChild(langSel);

    const jdTa = document.createElement('textarea');
    jdTa.className = 'm-area';
    jdTa.placeholder = '粘贴 JD（岗位描述），看关键词命中情况';
    jdTa.value = jdText;
    jdTa.addEventListener('input', () => { jdText = jdTa.value; schedule(); });
    const jl = document.createElement('label'); jl.className = 'm-label'; jl.textContent = 'JD 匹配';
    card.appendChild(jl); card.appendChild(jdTa);
    const jdOut = document.createElement('div'); jdOut.id = 'mp-jd';
    card.appendChild(jdOut);

    const letterBox = document.createElement('div');
    letterBox.className = 'm-item';
    const ll = document.createElement('label');
    ll.className = 'm-label'; ll.textContent = '投递信（自动从你的亮点生成）';
    letterBox.appendChild(ll);
    const lt = document.createElement('textarea');
    lt.className = 'm-area';
    const l = buildLetter(resume, { channel: 'short', jdText, lang: resume.meta.lang || 'cn' });
    lt.value = l.body;
    letterBox.appendChild(lt);
    const copyBtn = document.createElement('button');
    copyBtn.className = 'm-btn small ghost'; copyBtn.textContent = '复制投递信';
    copyBtn.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(lt.value); toast('已复制'); }
      catch (e) { lt.select(); document.execCommand('copy'); toast('已复制（兼容模式）'); }
    });
    letterBox.appendChild(copyBtn);
    const regen = document.createElement('button');
    regen.className = 'm-btn small ghost'; regen.textContent = '换成邮件版';
    regen.addEventListener('click', () => {
      const mail = buildLetter(resume, { channel: 'email', jdText });
      lt.value = (mail.subject ? '标题：' + mail.subject + '\n\n' : '') + mail.body;
      toast('已切换邮件版');
    });
    letterBox.appendChild(regen);
    card.appendChild(letterBox);

    const rows = document.createElement('div');
    rows.className = 'm-btn-row';
    const pngBtn = document.createElement('button');
    pngBtn.className = 'm-btn primary'; pngBtn.textContent = '生成图片（长按保存）';
    pngBtn.addEventListener('click', makeImage);
    const docxBtn = document.createElement('button');
    docxBtn.className = 'm-btn'; docxBtn.textContent = '下载 DOCX';
    docxBtn.addEventListener('click', () => {
      try { downloadBlob(exportDocx(resume), safeName(resume) + '.docx'); toast('已发起下载；微信内若无反应请点右上角在浏览器打开'); }
      catch (e) { toast('微信内下载受限：用图片版，或在浏览器打开本页面'); }
    });
    rows.append(pngBtn, docxBtn);
    card.appendChild(rows);
    card.appendChild(document.createElement('div')).className = 'm-tip';
    card.lastChild.textContent = '微信里最稳的投递方式：生成图片 → 长按保存 → 发给 HR 或存相册。需要 PDF 请在电脑/浏览器版（builder.html）用打印导出。';
  }

  box.appendChild(card);

  // 步骤进度
  const dots = $('dots');
  dots.innerHTML = '';
  STEPS.forEach((_, i) => {
    const d = document.createElement('div');
    d.className = 'step-dot' + (i <= step ? ' done' : '');
    dots.appendChild(d);
  });

  $('prev').disabled = step === 0;
  $('next').textContent = step === STEPS.length - 1 ? '重新检查' : '下一步';
}

function expItem(e, i) {
  const c = document.createElement('div');
  c.className = 'm-item';
  const head = document.createElement('div');
  head.className = 'm-item-head';
  head.innerHTML = `<span>${e.company || `经历 ${i + 1}`}</span>`;
  const del = document.createElement('button');
  del.className = 'm-btn small ghost'; del.textContent = '删除';
  del.addEventListener('click', () => { resume.sections.experience.splice(i, 1); save(); renderStep(); });
  head.appendChild(del);
  c.appendChild(head);

  c.appendChild(row2(field('公司', e.company, v => e.company = v), field('岗位', e.role, v => e.role = v)));
  c.appendChild(row2(field('开始 2023.06', e.start, v => e.start = v), field('结束（留空=至今）', e.end, v => e.end = v)));

  (e.bullets || []).forEach((b, bi) => {
    c.appendChild(field(`要点 ${bi + 1}`, b, v => e.bullets[bi] = v, { kind: 'area', placeholder: '主导××，用××方法，把××从 A 提到 B' }));
    const opt = document.createElement('button');
    opt.className = 'm-btn small ghost'; opt.textContent = '优化这条措辞';
    opt.addEventListener('click', () => {
      e.bullets[bi] = rewriteBullet(e.bullets[bi], resume.meta.lang || 'cn');
      save(); renderStep(); toast('已改写，把占位符换成真实数字');
    });
    c.appendChild(opt);
  });
  const addB = document.createElement('button');
  addB.className = 'm-btn small ghost'; addB.textContent = '+ 加要点';
  addB.addEventListener('click', () => { e.bullets.push(''); save(); renderStep(); });
  c.appendChild(addB);
  return c;
}

function projItem(p, i) {
  const c = document.createElement('div');
  c.className = 'm-item';
  const head = document.createElement('div');
  head.className = 'm-item-head';
  head.innerHTML = `<span>${p.name || `项目 ${i + 1}`}</span>`;
  const del = document.createElement('button');
  del.className = 'm-btn small ghost'; del.textContent = '删除';
  del.addEventListener('click', () => { resume.sections.projects.splice(i, 1); save(); renderStep(); });
  head.appendChild(del);
  c.appendChild(head);

  c.appendChild(row2(field('项目名', p.name, v => p.name = v), field('你的角色', p.role, v => p.role = v)));
  c.appendChild(row2(field('开始时间', p.start, v => p.start = v), field('链接 / 地址', p.link, v => p.link = v)));
  c.appendChild(field('技术栈 / 方法', p.stack, v => p.stack = v));
  (p.bullets || []).forEach((b, bi) => c.appendChild(field(`要点 ${bi + 1}`, b, v => p.bullets[bi] = v, { kind: 'area' })));
  const addB = document.createElement('button');
  addB.className = 'm-btn small ghost'; addB.textContent = '+ 加要点';
  addB.addEventListener('click', () => { p.bullets.push(''); save(); renderStep(); });
  c.appendChild(addB);
  c.appendChild(field('量化结果', p.impact, v => p.impact = v, { placeholder: '上线后 600 名同学在用' }));
  return c;
}

function eduItem(ed, i) {
  const c = document.createElement('div');
  c.className = 'm-item';
  const head = document.createElement('div');
  head.className = 'm-item-head';
  head.innerHTML = `<span>${ed.school || '教育经历'}</span>`;
  const del = document.createElement('button');
  del.className = 'm-btn small ghost'; del.textContent = '删除';
  del.addEventListener('click', () => { resume.sections.education.splice(i, 1); save(); renderStep(); });
  head.appendChild(del);
  c.appendChild(head);
  c.appendChild(row2(field('学校', ed.school, v => ed.school = v), field('学历', ed.degree, v => ed.degree = v)));
  c.appendChild(row2(field('专业', ed.major, v => ed.major = v), field('起止 2018.09 / 2022.06', ed.start, v => ed.start = v)));
  c.appendChild(field('备注（GPA / 主修课）', ed.note, v => ed.note = v));
  return c;
}

async function makeImage() {
  const canvas = drawResumeCanvas(resume);
  const url = canvas.toDataURL('image/png');
  const out = $('img-out');
  out.innerHTML = '';
  const img = document.createElement('img');
  img.className = 'm-img';
  img.src = url;
  img.alt = '简历图片';
  out.appendChild(img);
  const tip = document.createElement('div');
  tip.className = 'm-tip';
  tip.textContent = '长按图片 → 保存至相册 / 发送给朋友。这是微信里最稳的投递方式。';
  out.appendChild(tip);
  toast('图片已生成');
}

/* ---------- 评分 / JD ---------- */
let raf = null;
function schedule() {
  if (raf) cancelAnimationFrame(raf);
  raf = requestAnimationFrame(() => { renderMpScore(); renderMpJD(); });
}

function renderMpScore() {
  const box = $('mp-score');
  if (!box) return;
  const res = scoreResume(resume, jdText);
  box.innerHTML = '';
  const top = document.createElement('div');
  top.className = 'm-score';
  const num = document.createElement('div');
  num.className = 'm-score-num'; num.textContent = res.total;
  num.style.color = res.total >= 85 ? 'var(--ok)' : res.total >= 70 ? 'var(--brand)' : res.total >= 55 ? 'var(--warn)' : 'var(--bad)';
  const grade = document.createElement('div');
  grade.className = 'm-grade'; grade.textContent = res.grade;
  top.append(num, grade);
  box.appendChild(top);
  res.issues.slice(0, 8).forEach(is => {
    const d = document.createElement('div');
    d.className = 'm-issue' + (is.level === 'error' ? ' error' : '');
    d.textContent = is.msg + (is.fix ? '（修法：' + is.fix + '）' : '');
    box.appendChild(d);
  });
}

function renderMpJD() {
  const box = $('mp-jd');
  if (!box) return;
  box.innerHTML = '';
  if (!jdText.trim()) return;
  const m = matchJD(resume, jdText);
  const top = document.createElement('div');
  top.className = 'm-score';
  const pct = document.createElement('div');
  pct.className = 'm-score-num'; pct.textContent = m.percent + '%';
  pct.style.color = m.percent >= 60 ? 'var(--ok)' : m.percent >= 35 ? 'var(--warn)' : 'var(--bad)';
  top.append(pct, Object.assign(document.createElement('div'), { className: 'm-grade', textContent: m.verdict }));
  box.appendChild(top);
  const chips = document.createElement('div');
  chips.className = 'm-chips';
  m.hit.slice(0, 18).forEach(k => chips.appendChild(Object.assign(document.createElement('span'), { className: 'm-chip', textContent: k })));
  m.miss.slice(0, 18).forEach(k => chips.appendChild(Object.assign(document.createElement('span'), { className: 'm-chip miss', textContent: k })));
  box.appendChild(chips);
  const tip = document.createElement('div');
  tip.className = 'm-tip';
  tip.textContent = m.advice[0] || '';
  box.appendChild(tip);
}

/* ---------- 示例载入 ---------- */
$('load-sample')?.addEventListener('click', () => {
  resume = normalize(SAMPLES.ops);
  save(); renderStep(); toast('已载入示例，改成你自己的事实');
});

/* ---------- 旧简历文本解析 ---------- */
$('parse-import')?.addEventListener('click', () => {
  const text = ($('import-text')?.value || '');
  if (!text.trim()) { toast('先粘贴一段简历文本'); return; }
  const parsed = parsePlain(text);
  resume = normalize(parsed);
  save();
  renderStep();
  $('parse-out').textContent = parseSummary(resume).join(' ／ ') + ' —— 解析是启发式的，请核对时间与要点归属';
  toast('已解析并载入');
});

$('prev').addEventListener('click', () => { if (step > 0) { step--; renderStep(); window.scrollTo(0, 0); } });
$('next').addEventListener('click', () => {
  if (step < STEPS.length - 1) { step++; renderStep(); window.scrollTo(0, 0); }
  else { schedule(); toast('已重新检查评分'); }
});

renderStep();
schedule();
