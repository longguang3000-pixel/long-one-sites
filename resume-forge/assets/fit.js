/* 预览等比缩放：A4 文档宽 210mm(≈793px)，右侧列更窄时按比例缩到列宽内，
   避免预览内容被裁掉（手机上同样适用）。 */
const A4_PX = 793;

export function fitPreview(box) {
  if (!box) return;
  const doc = box.querySelector('.rf-doc');
  if (!doc) { box.style.height = ''; box.style.width = ''; box.style.overflowX = ''; return; }
  const avail = (box.parentElement ? box.parentElement.clientWidth : box.clientWidth) - 8;
  const s = Math.min(1, avail / A4_PX);
  doc.style.transformOrigin = 'top left';
  doc.style.transform = s < 1 ? `scale(${s})` : '';
  doc.style.width = s < 1 ? A4_PX + 'px' : '';
  // 缩放后仍按原宽参与布局，所以容器必须限宽并裁掉横向溢出，否则窄屏会撑出页面
  box.style.width = s < 1 ? Math.max(0, avail) + 'px' : '';
  box.style.overflowX = s < 1 ? 'hidden' : '';
  box.style.height = s < 1 ? Math.ceil(doc.offsetHeight * s) + 'px' : '';
}

export function watchPreview(box, onResize) {
  if (!box) return;
  let t = 0;
  window.addEventListener('resize', () => {
    clearTimeout(t);
    t = setTimeout(() => { fitPreview(box); if (onResize) onResize(); }, 150);
  });
}
