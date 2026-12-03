"use strict";
document.querySelectorAll('[data-san-selection]:not([data-san-url])').forEach(root => {
  const boxes = Array.from(root.querySelectorAll('input[type=checkbox][name]'));
  const search = root.querySelector('[data-san-search]');
  const count = root.querySelector('[data-san-count]');
  const warning = root.querySelector('[data-san-warning]');
  const limit = 500;
  const selected = () => boxes.filter(box => box.checked).length;
  const row = box => box.closest('label')?.parentElement || box.parentElement;
  const visible = box => !row(box).hidden;
  const normalize = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  function update() { count.textContent = `${selected()} de ${limit} animais selecionados`; }
  search.addEventListener('input', () => {
    const term = normalize(search.value.trim());
    boxes.forEach(box => { row(box).hidden = !normalize(row(box).textContent).includes(term); });
  });
  root.querySelector('[data-san-mark]').addEventListener('click', () => {
    let n = selected(); let truncated = false;
    boxes.filter(visible).forEach(box => { if (!box.checked && !box.disabled) { if (n < limit) { box.checked = true; n++; } else truncated = true; } });
    warning.hidden = !truncated; update();
  });
  root.querySelector('[data-san-clear]').addEventListener('click', () => { boxes.forEach(box => { if (!box.disabled) box.checked = false; }); warning.hidden = true; update(); });
  boxes.forEach(box => box.addEventListener('change', () => { if (box.checked && selected() > limit) { box.checked = false; warning.hidden = false; } else warning.hidden = true; update(); }));
  update();
});
