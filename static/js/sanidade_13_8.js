"use strict";
document.querySelectorAll('[data-san-selection][data-san-url]').forEach(root => {
  const form = root.closest('form');
  const prop = form.querySelector('[name="propriedade"]');
  const lote = form.querySelector('[name="lote_origem"]');
  const data = form.querySelector('[name="data_aplicacao"]');
  const search = root.querySelector('[data-san-search]');
  const load = root.querySelector('[data-san-load]');
  const status = root.querySelector('[data-san-status]');
  const count = root.querySelector('[data-san-count]');
  const mark = root.querySelector('[data-san-mark]');
  const clear = root.querySelector('[data-san-clear]');
  const warning = root.querySelector('[data-san-warning]');
  const boxes = Array.from(root.querySelectorAll('input[type=checkbox][name]'));
  const row = b => b.closest('label')?.parentElement || b.parentElement;
  let allowed = null, sequence = 0, pending = false;
  const normalize = t => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  function update() {
    const term = normalize(search.value.trim());
    boxes.forEach(b => {
      const valid = !allowed || allowed.has(b.value);
      row(b).hidden = !valid || !normalize(row(b).textContent).includes(term);
      if (!valid) b.checked = false;
      b.disabled = pending || !valid;
    });
    count.textContent = `${boxes.filter(b=>b.checked).length} de 500 animais selecionados`;
    mark.disabled = pending;
  }
  async function refresh() {
    const current = ++sequence;
    if (!prop?.value) { allowed = new Set(); pending = false; status.textContent = 'Selecione uma propriedade.'; update(); return; }
    pending = true; update(); status.textContent = 'Consultando animais autorizados...';
    const params = new URLSearchParams({propriedade:prop.value, lote:lote?.value||'', data:data?.value||''});
    try {
      const response = await fetch(`${root.dataset.sanUrl}?${params}`, {credentials:'same-origin', headers:{Accept:'application/json'}});
      if (!response.ok) throw new Error('Consulta indisponível');
      const result = await response.json();
      if (current !== sequence) return;
      allowed = new Set(result.ids.map(String));
      status.textContent = `${allowed.size} animais disponíveis no contexto. Seleções incompatíveis foram removidas.`;
    } catch (_) {
      if (current !== sequence) return;
      allowed = new Set(); status.textContent = 'Não foi possível carregar os animais. Confira os filtros e tente novamente.';
    } finally { if (current === sequence) { pending = false; update(); } }
  }
  load.addEventListener('click', refresh);
  [prop,lote,data].filter(Boolean).forEach(el=>el.addEventListener('change',refresh));
  search.addEventListener('input',update);
  mark.addEventListener('click',()=>{
    let n=boxes.filter(b=>b.checked).length;
    let trunc=false;
    boxes.forEach(b=>{if(!b.disabled&&!row(b).hidden&&!b.checked){if(n<500){b.checked=true;n++;}else trunc=true;}});
    warning.hidden=!trunc; update();
  });
  clear.addEventListener('click',()=>{boxes.forEach(b=>b.checked=false);warning.hidden=true;update();});
  boxes.forEach(b=>b.addEventListener('change',()=>{if(b.checked&&boxes.filter(x=>x.checked).length>500){b.checked=false;warning.hidden=false;}update();}));
  form.addEventListener('submit',e=>{if(pending){e.preventDefault();status.textContent='Aguarde a consulta dos animais.';}});
  // Não apagar seleção de um POST inválido antes de o usuário poder corrigi-lo.
  update();
  if (!boxes.some(b=>b.checked)) refresh();
});
