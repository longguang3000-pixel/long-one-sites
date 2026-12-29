/* ============================================================
 * ResumeForge 导出引擎（纯前端，零第三方库）
 * PDF（浏览器打印） · DOCX（手写 OOXML） · DOC（HTML） · JSON · TXT · MD · PNG
 * ============================================================ */

import { renderResumeHTML, toPlainText, toMarkdown } from './render.js';

/* ---------- 通用下载 ---------- */

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.rel = 'noopener';
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(url); a.remove(); }, 400);
}

export function safeName(resume) {
  const job = (resume.meta.targetJob || resume.basics.title || '简历').replace(/[\\/:*?"<>|]/g, '');
  const name = (resume.basics.name || 'resume').replace(/[\\/:*?"<>|]/g, '');
  return `${job}-${name}`;
}

/* ---------- PDF：打印视图（可被 ATS 复制文字，不是图片） ---------- */

export function printPDF(resume, tpl, lang = 'cn') {
  const html = renderResumeHTML(resume, tpl, lang);
  const win = window.open('', '_blank', 'noopener');
  if (!win) return false;
  win.document.write(`<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>${safeName(resume)}</title>
<link rel="stylesheet" href="./assets/templates.css">
<style>@page{size:A4;margin:14mm}html,body{background:#fff}
@media print{.rf-doc{box-shadow:none;border:0;margin:0}}</style>
</head><body>${html}<script>setTimeout(function(){window.focus();window.print();},350);<\/script></body></html>`);
  win.document.close();
  return true;
}

/* ---------- DOCX：手写 OOXML（store 打包，无压缩依赖） ---------- */

function crc32(bytes) {
  let table = crc32.table;
  if (!table) {
    table = crc32.table = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let c = i;
      for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
      table[i] = c >>> 0;
    }
  }
  let crc = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) crc = table[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

function zipStore(files) {
  // files: [{name, data:Uint8Array}]
  const enc = new TextEncoder();
  const parts = [];
  const central = [];
  let offset = 0;
  for (const f of files) {
    const nameBytes = enc.encode(f.name);
    const crc = crc32(f.data);
    const local = new Uint8Array(30 + nameBytes.length);
    const dv = new DataView(local.buffer);
    dv.setUint32(0, 0x04034b50, true);
    dv.setUint16(4, 20, true);              // version needed
    dv.setUint16(6, 0, true);               // flags
    dv.setUint16(8, 0, true);               // method = store（不压缩）
    dv.setUint32(12, crc, true);
    dv.setUint32(16, f.data.length, true);  // compressed size
    dv.setUint32(20, f.data.length, true);  // uncompressed size
    dv.setUint16(24, nameBytes.length, true);
    dv.setUint16(26, 0, true);              // extra field length
    local.set(nameBytes, 30);
    parts.push(local, f.data);
    const cen = new Uint8Array(46 + nameBytes.length);
    const cd = new DataView(cen.buffer);
    cd.setUint32(0, 0x02014b50, true);      // "PK\x01\x02" 中央目录头
    cd.setUint16(4, 20, true);
    cd.setUint16(6, 20, true);
    cd.setUint16(8, 0, true);
    cd.setUint32(12, crc, true);
    cd.setUint32(16, f.data.length, true);
    cd.setUint32(20, f.data.length, true);
    cd.setUint16(24, nameBytes.length, true);
    cd.setUint32(40, offset, true);         // local header offset
    cen.set(nameBytes, 46);
    central.push(cen);
    offset += local.length + f.data.length;
  }
  const cenLen = central.reduce((a, b) => a + b.length, 0);
  const eocd = new Uint8Array(22);
  const ed = new DataView(eocd.buffer);
  ed.setUint32(0, 0x06054b50, true);
  ed.setUint16(8, files.length, true);
  ed.setUint16(10, files.length, true);
  ed.setUint32(12, cenLen, true);
  ed.setUint32(16, offset, true);
  return new Blob([...parts, ...central, eocd], { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });
}

function xmlEsc(s) {
  return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function para(text, opts = {}) {
  const { bold = false, size = 22, color, spacingBefore = 0, spacingAfter = 60, indent = 0 } = opts;
  const pPr = `<w:pPr><w:spacing w:before="${spacingBefore}" w:after="${spacingAfter}"/>${indent ? `<w:ind w:left="${indent}"/>` : ''}</w:pPr>`;
  const rPr = `<w:rPr>${bold ? '<w:b/>' : ''}<w:sz w:val="${size}"/>${color ? `<w:color w:val="${color}"/>` : ''}<w:rFonts w:ascii="Microsoft YaHei" w:eastAsia="Microsoft YaHei"/></w:rPr>`;
  return `<w:p>${pPr}<w:r>${rPr}<w:t xml:space="preserve">${xmlEsc(text)}</w:t></w:r></w:p>`;
}

export function exportDocx(resume, lang = 'cn') {
  const en = lang === 'en';
  const b = resume.basics, s = resume.sections;
  const accent = (resume.meta.accent || '#2563eb').replace('#', '');
  const body = [];
  body.push(para(b.name || '姓名', { bold: true, size: 40, spacingAfter: 40 }));
  if (b.title) body.push(para(b.title, { bold: true, size: 26, color: accent, spacingAfter: 80 }));
  const contact = [b.phone, b.email, b.location, b.wechat && `微信 ${b.wechat}`, ...(b.links || []).filter(l => l.url).map(l => `${l.label}: ${l.url}`)].filter(Boolean);
  if (contact.length) body.push(para(contact.join(' | '), { size: 20, spacingAfter: 140 }));
  if (s.summary) { body.push(para(en ? 'Summary' : '个人概述', { bold: true, size: 26, color: accent, spacingBefore: 120 })); body.push(para(s.summary, { size: 22 })); }

  const section = (title, items) => {
    if (!items.length) return;
    body.push(para(title, { bold: true, size: 26, color: accent, spacingBefore: 140 }));
    for (const it of items) body.push(...it);
  };

  section(en ? 'Experience' : '工作 / 实习经历', s.experience.map(e => {
    const lines = [para(`${e.role || ''} — ${e.company || ''}　${fmt(e.start, e.end)}`, { bold: true, size: 24, spacingBefore: 60 })];
    (e.bullets || []).filter(Boolean).forEach(x => lines.push(para('• ' + x, { size: 22, indent: 240 })));
    return lines;
  }));

  section('项目', s.projects.map(p => {
    const lines = [para(`${p.name || ''}${p.role ? ` — ${p.role}` : ''}　${fmt(p.start, p.end)}`, { bold: true, size: 24, spacingBefore: 60 })];
    if (p.stack) lines.push(para((en ? 'Stack: ' : '技术栈：') + p.stack, { size: 20 }));
    (p.bullets || []).filter(Boolean).forEach(x => lines.push(para('• ' + x, { size: 22, indent: 240 })));
    if (p.impact) lines.push(para((en ? 'Impact: ' : '结果：') + p.impact, { size: 22, color: accent }));
    return lines;
  }));

  section(en ? 'Education' : '教育', s.education.map(e => [
    para(`${e.school || ''} — ${e.degree || ''} ${e.major || ''}　${fmt(e.start, e.end)}`, { bold: true, size: 24 }),
    e.note ? para(e.note, { size: 20 }) : '',
  ].filter(Boolean)));

  if (s.skills.length) {
    body.push(para(en ? 'Skills' : '技能', { bold: true, size: 26, color: accent, spacingBefore: 140 }));
    const groups = new Map();
    for (const sk of s.skills) { const g = sk.group || '综合'; if (!groups.has(g)) groups.set(g, []); groups.get(g).push(sk); }
    const L = { basic: '了解', proficient: '熟练', advanced: '掌握', expert: '精通' };
    for (const [g, items] of groups) body.push(para(`${g}：${items.map(x => `${x.name}（${L[x.level] || x.level}）`).join('、')}`, { size: 22 }));
  }

  if (s.certs.length) {
    body.push(para(en ? 'Certifications & Awards' : '证书 / 荣誉', { bold: true, size: 26, color: accent, spacingBefore: 140 }));
    s.certs.forEach(c => body.push(para(`${c.name}${c.issuer ? ` — ${c.issuer}` : ''}${c.date ? `　${fmt(c.date, c.date)}` : ''}`, { size: 22 })));
  }
  if (s.extras.length) {
    body.push(para(en ? 'Additional' : '其他', { bold: true, size: 26, color: accent, spacingBefore: 140 }));
    s.extras.forEach(x => body.push(para(`${x.label ? x.label + '：' : ''}${x.text}`, { size: 22 })));
  }

  const document = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body>${body.join('')}
<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="850" w:right="850" w:bottom="850" w:left="850"/></w:sectPr>
</w:body></w:document>`;

  const contentTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>`;

  const rels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>`;

  const enc = new TextEncoder();
  return zipStore([
    { name: '[Content_Types].xml', data: enc.encode(contentTypes) },
    { name: '_rels/.rels', data: enc.encode(rels) },
    { name: 'word/document.xml', data: enc.encode(document) },
  ]);
}

function fmt(start, end) {
  const s = String(start || ''), e = end ? String(end) : '至今';
  return s ? `${s} – ${e}` : e;
}

/* ---------- DOC：HTML 兼容文档（Word/WPS 直接打开） ---------- */

export function exportDoc(resume, tpl, lang = 'cn') {
  const html = `<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word"><head><meta charset="utf-8">
<style>body{font-family:"Microsoft YaHei",sans-serif;color:#222;line-height:1.6}h1{font-size:22px}h2{font-size:15px;color:${resume.meta.accent || '#2563eb'}}ul{margin:6px 0 12px 18px}</style>
</head><body>${renderResumeHTML(resume, tpl, lang)}</body></html>`;
  return new Blob([html], { type: 'application/msword' });
}

/* ---------- PNG：自绘 A4 图片（微信长按保存 / 直接发给 HR） ---------- */

export function drawResumeCanvas(resume, opts = {}) {
  const en = opts.lang === 'en';
  const W = opts.width || 1240;          // A4 @ ~147dpi 宽度
  const H = opts.height || 1754;
  const pad = 64;
  const canvas = document.createElement('canvas');
  canvas.width = W; canvas.height = H;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, W, H);

  const accent = resume.meta.accent || '#2563eb';
  let y = pad;
  const maxW = W - pad * 2;

  const wrap = (text, size, weight, color, indent = 0) => {
    ctx.font = `${weight} ${size}px "Microsoft YaHei","PingFang SC",sans-serif`;
    ctx.fillStyle = color;
    const chars = String(text || '');
    let line = '';
    const lines = [];
    for (const ch of chars) {
      const test = line + ch;
      if (ctx.measureText(test).width > maxW - indent) { lines.push(line); line = ch; }
      else line = test;
    }
    if (line) lines.push(line);
    for (const l of lines) { ctx.fillText(l, pad + indent, y); y += size * 1.55; }
    return lines.length;
  };

  const b = resume.basics, s = resume.sections;
  wrap(b.name || '姓名', 44, '700', '#111');
  if (b.title) wrap(b.title, 24, '600', accent);
  const contact = [b.phone, b.email, b.location, b.wechat && `微信 ${b.wechat}`, ...(b.links || []).filter(l => l.url).map(l => `${l.label}: ${l.url}`)].filter(Boolean);
  if (contact.length) wrap(contact.join('  |  '), 18, '400', '#666');
  y += 14;

  const sec = (title) => {
    ctx.strokeStyle = accent; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(pad, y - 8); ctx.lineTo(W - pad, y - 8); ctx.stroke();
    wrap(title, 22, '700', accent);
    y += 6;
  };

  if (s.summary) { sec(en ? 'Summary' : '个人概述'); wrap(s.summary, 18, '400', '#333'); y += 12; }

  if (s.experience.length) {
    sec(en ? 'Experience' : '工作 / 实习经历');
    for (const e of s.experience) {
      wrap(`${e.role || ''} — ${e.company || ''}　${fmt(e.start, e.end)}`, 20, '600', '#222');
      (e.bullets || []).filter(Boolean).forEach(x => wrap('• ' + x, 18, '400', '#444', 10));
      y += 10;
    }
  }
  if (s.projects.length) {
    sec(en ? 'Projects' : '项目');
    for (const p of s.projects) {
      wrap(`${p.name || ''}${p.role ? ` — ${p.role}` : ''}　${fmt(p.start, p.end)}`, 20, '600', '#222');
      if (p.stack) wrap('技术栈：' + p.stack, 17, '400', '#777', 10);
      (p.bullets || []).filter(Boolean).forEach(x => wrap('• ' + x, 18, '400', '#444', 10));
      if (p.impact) wrap('结果：' + p.impact, 18, '600', accent, 10);
      y += 10;
    }
  }
  if (s.education.length) {
    sec(en ? 'Education' : '教育');
    for (const e of s.education) {
      wrap(`${e.school || ''} — ${e.degree || ''} ${e.major || ''}　${fmt(e.start, e.end)}`, 20, '600', '#222');
      if (e.note) wrap(e.note, 17, '400', '#666', 10);
    }
    y += 10;
  }
  if (s.skills.length) {
    sec(en ? 'Skills' : '技能');
    const L = en
      ? { basic: 'Basic', proficient: 'Proficient', advanced: 'Advanced', expert: 'Expert' }
      : { basic: '了解', proficient: '熟练', advanced: '掌握', expert: '精通' };
    const groups = new Map();
    for (const sk of s.skills) { const g = sk.group || '综合'; if (!groups.has(g)) groups.set(g, []); groups.get(g).push(sk); }
    for (const [g, items] of groups) wrap(`${en ? g + ': ' : g + '：'}${items.map(x => `${x.name}（${L[x.level] || x.level}）`).join(en ? '; ' : '、')}`, 18, '400', '#333');
    y += 10;
  }
  if (s.certs.length) { sec(en ? 'Certifications & Awards' : '证书 / 荣誉'); s.certs.forEach(c => wrap(`${c.name}${c.issuer ? ` — ${c.issuer}` : ''}${c.date ? `　${fmt(c.date, c.date)}` : ''}`, 18, '400', '#333')); y += 10; }
  if (s.extras.length) { sec(en ? 'Additional' : '其他'); s.extras.forEach(x => wrap(`${x.label ? x.label + (en ? ': ' : '：') : ''}${x.text}`, 18, '400', '#333')); }

  if (y > H - 30) canvas.setAttribute('data-overflow', 'true');
  return canvas;
}

export function canvasBlob(canvas) {
  return new Promise(resolve => canvas.toBlob(b => resolve(b), 'image/png', 0.95));
}

/* ---------- JSON / TXT / MD ---------- */

export function exportJSON(resume) { return new Blob([JSON.stringify(resume, null, 2)], { type: 'application/json' }); }
export function exportTXT(resume, lang = 'cn') { return new Blob([toPlainText(resume, lang)], { type: 'text/plain;charset=utf-8' }); }
export function exportMD(resume, lang = 'cn') { return new Blob([toMarkdown(resume, lang)], { type: 'text/markdown;charset=utf-8' }); }

