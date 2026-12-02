document.addEventListener('DOMContentLoaded', () => {
  const root = document.querySelector('.modulo-reproducao');
  if (!root) return;
  root.querySelectorAll('[data-iatf-confirm]').forEach(button => {
    button.addEventListener('click', event => {
      if (!window.confirm(button.dataset.iatfConfirm)) event.preventDefault();
    });
  });
  const area = root.querySelector('[data-iatf-selecao]');
  if (!area) return;
  const form = area.closest('form');
  const boxes = [...area.querySelectorAll('input[type="checkbox"]')];
  const search = area.querySelector('[data-iatf-busca]');
  const counter = area.querySelector('[data-iatf-contador]');
  const submit = form.querySelector('[data-iatf-submit]');
  const normalize = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  const row = box => box.closest('label') || box.parentElement;
  const selected = () => boxes.filter(box => box.checked).length;
  const update = () => { const n = selected(); counter.textContent = `${n} selecionada(s) / 500`; submit.disabled = n === 0 || n > 500; };
  search.addEventListener('input', () => boxes.forEach(box => { row(box).hidden = !normalize(row(box).textContent).includes(normalize(search.value)); }));
  area.querySelector('[data-iatf-marcar]').addEventListener('click', () => { let n = selected(); for (const box of boxes) if (!row(box).hidden && !box.checked && !box.disabled && n < 500) { box.checked = true; n++; } update(); });
  area.querySelector('[data-iatf-limpar]').addEventListener('click', () => { boxes.forEach(box => { box.checked = false; }); update(); });
  boxes.forEach(box => box.addEventListener('change', update));
  form.addEventListener('submit', event => { if (selected() === 0 || selected() > 500) event.preventDefault(); });
  const lote = form.querySelector('select[name="lote"]');
  if (lote) { const inicial = lote.value; lote.addEventListener('change', () => { boxes.forEach(box => { box.checked = false; box.disabled = lote.value !== inicial; }); update(); }); }
  update();
});
