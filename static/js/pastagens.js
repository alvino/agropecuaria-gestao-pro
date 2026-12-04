(() => {
  'use strict';
  const root = document.querySelector('.modulo-pastagens');
  if (!root) return;
  root.querySelectorAll('[data-past-progress]').forEach(el => {
    const n = Number(el.dataset.pastProgress);
    if (!Number.isFinite(n)) return;
    const bounded = Math.max(0, Math.min(100, n));
    el.setAttribute('aria-valuenow', String(bounded));
    el.setAttribute('aria-valuetext', `${n.toFixed(2)}%`);
    el.querySelector('.progress-bar').style.width = `${bounded}%`;
  });
  const form = root.querySelector('[data-past-form]');
  const script = document.getElementById('pastagens-opcoes');
  if (!form || !script) return;
  const meta = JSON.parse(script.textContent);
  const field = name => form.elements.namedItem(name);
  const notice = form.querySelector('[data-past-aviso]');
  const prop = field('propriedade');
  const pairs = [['pasto','piquete'],['pasto_destino','piquete_destino']];
  function filter(name, predicate, changed) {
    const select = field(name);
    if (!select || !meta[name] || select.disabled) return false;
    let cleared = false;
    for (const option of select.options) {
      const valid = !option.value || (meta[name][option.value] && predicate(meta[name][option.value]));
      // Preserve submitted values on initial rendering, so server errors remain legible.
      const keep = valid || (option.selected && !changed);
      if (!keep && option.selected) { select.value = ''; cleared = true; }
      option.hidden = !keep;
      option.disabled = !keep;
    }
    return cleared;
  }
  function refresh(changed = false) {
    let cleared = false;
    const p = prop?.value;
    for (const [parent, child] of pairs) {
      cleared = filter(parent, row => !p || String(row.propriedade_id) === p, changed) || cleared;
      const area = field(parent)?.value;
      cleared = filter(child, row => (!p || String(row.pasto__propriedade_id) === p) && (!area || String(row.pasto_id) === area), changed) || cleared;
    }
    cleared = filter('lote', row => !p || String(row.propriedade_id) === p, changed) || cleared;
    if (notice && changed) notice.textContent = cleared ? 'Seleções incompatíveis foram limpas. Confira os campos.' : '';
  }
  function capacity() {
    const box = form.querySelector('[data-past-capacidade]');
    if (!box) return;
    const area = Number(field('area_hectares')?.value.replace(',', '.'));
    const cap = Number(field('capacidade_ua_ha')?.value.replace(',', '.'));
    box.hidden = !(Number.isFinite(area) && Number.isFinite(cap) && area > 0 && cap > 0);
    if (!box.hidden) box.querySelector('[data-past-capacidade-valor]').textContent = (area * cap).toLocaleString('pt-BR', {maximumFractionDigits: 3});
  }
  form.addEventListener('change', e => { if (['propriedade','pasto','pasto_destino'].includes(e.target.name)) refresh(true); });
  form.addEventListener('input', capacity);
  refresh(); capacity();
})();
