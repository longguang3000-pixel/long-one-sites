/* ============================================================
 * 首页增强：滚动 reveal、快速开始骨架、改写前后对比、真实分数演示
 * 全部用站内引擎计算，不写死数字；尊重 prefers-reduced-motion。
 * ============================================================ */
import { emptyResume, normalize, newExperience, newEducation, newSkill } from './resume-schema.js';
import { scoreResume, skillKeysFor } from './scoring.js';
import { rewriteBullet, SAMPLES } from './content.js';

const STORE_KEY = 'rf.resume.v1';

/* ---------- 滚动 reveal ---------- */
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const io = new IntersectionObserver(entries => {
  entries.forEach(e => {
    if (!e.isIntersecting) return;
    e.target.classList.add('in');
    io.unobserve(e.target);
  });
}, { threshold: 0.12 });
document.querySelectorAll('.reveal').forEach(n => {
  if (reduce) { n.classList.add('in'); return; }
  io.observe(n);
});

/* ---------- 快速开始：一行岗位名 → 生成骨架并进编辑器 ---------- */
const jobInput = document.getElementById('quick-job');
const goBtn = document.getElementById('quick-go');

function buildSkeleton(title) {
  const r = emptyResume();
  r.basics.title = title;
  r.meta.targetJob = title;
  r.meta.template = 'clean';
  r.meta.lang = 'cn';
  r.sections.summary = `${title}｜把下面三句换成你的事实：①做过什么（年限/场景）②最强能力 ③最硬的数字结果。`;
  const exp = newExperience({ company: '公司或实习单位', role: title, start: '2023.06', end: '至今' });
  exp.bullets = [
    '搭建〈系统/内容〉，服务〈N 人〉，把〈指标〉从〈A〉改到〈B〉',
    '主导〈项目〉上线，用〈方法〉把〈指标〉提升〈百分比〉',
    '建立〈流程〉，使〈错误率/耗时〉下降〈百分比〉',
  ];
  r.sections.experience.push(exp);
  r.sections.education.push(newEducation({ school: '学校', major: '专业', degree: '本科', start: '2019.09', end: '2023.06' }));
  skillKeysFor(title).slice(0, 6).forEach(k => r.sections.skills.push(newSkill({ name: k, level: 'proficient' })));
  return normalize(r);
}

if (goBtn && jobInput) {
  goBtn.addEventListener('click', () => {
    const title = jobInput.value.trim() || '目标岗位';
    try { localStorage.setItem(STORE_KEY, JSON.stringify(buildSkeleton(title))); }
    catch { /* 存储不可用就直接进编辑器，手动填 */ }
    location.href = './builder.html';
  });
  jobInput.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); goBtn.click(); } });
}

/* ---------- 改写前后对比（用站内改写引擎实时算） ---------- */
const WEAK_LINES = [
  '负责公众号运营和日常发文',
  '协助优化首屏加载速度',
  '配合团队做数据看板',
];
const baBox = document.getElementById('ba-box');
if (baBox) {
  WEAK_LINES.forEach(w => {
    const after = rewriteBullet(w, 'cn');
    if (!after || after === w) return;
    const wrap = document.createElement('div');
    wrap.style.marginTop = '12px';
    wrap.innerHTML = `<div class="ba-line before"><span class="ba-tag">原文</span>${w}</div>`
      + `<div class="ba-line after"><span class="ba-tag">改写</span>${after}</div>`;
    baBox.appendChild(wrap);
  });
}

/* ---------- 同一份内容，改写前后的真实分数 ---------- */
const demo = document.getElementById('score-demo');
if (demo) {
  const good = normalize(SAMPLES.frontend);
  const weak = JSON.parse(JSON.stringify(good));
  weak.sections.summary = '本人工作认真负责，学习能力较强，团队合作良好。';
  weak.sections.experience.forEach(e => {
    e.bullets = (e.bullets || []).map(b => b
      .replace(/\d+(\.\d+)?/g, '若干')
      .replace(/^(搭建|主导|优化|重构|提升|降低|上线|交付)/, '参与'));
  });
  const a = scoreResume(weak).total;
  const b = scoreResume(good).total;
  demo.innerHTML = `
    <div class="demo-row"><span class="demo-label">职责式流水账</span>
      <div class="demo-bar"><div class="demo-fill bad" style="width:${a}%"></div></div><span class="demo-num">${a}</span></div>
    <div class="demo-row"><span class="demo-label">动词 + 对象 + 数字</span>
      <div class="demo-bar"><div class="demo-fill ok" style="width:${b}%"></div></div><span class="demo-num">${b}</span></div>
    <p class="demo-note">同一份经历，只是把「参与××」换成动作与数字，分数从 ${a} 到 ${b} —— 这就是评分引擎给出的真实结果。</p>`;
}
