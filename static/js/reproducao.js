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
  const submit = form ? form.querySelector('[data-iatf-submit]') : null;

  const normalize = value => value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();

  const row = box => box.closest('label') || box.parentElement;
  const selected = () => boxes.filter(box => box.checked).length;

  const update = () => {
    const total = selected();
    if (counter) counter.textContent = `${total} selecionada(s) / 500`;
    if (submit) submit.disabled = total === 0 || total > 500;
  };

  if (search) {
    search.addEventListener('input', () => {
      const termo = normalize(search.value);
      boxes.forEach(box => {
        const item = row(box);
        if (item) item.hidden = !normalize(item.textContent).includes(termo);
      });
    });
  }

  const marcar = area.querySelector('[data-iatf-marcar]');
  if (marcar) {
    marcar.addEventListener('click', () => {
      let total = selected();
      for (const box of boxes) {
        const item = row(box);
        if ((!item || !item.hidden) && !box.checked && !box.disabled && total < 500) {
          box.checked = true;
          total++;
        }
      }
      update();
    });
  }

  const limpar = area.querySelector('[data-iatf-limpar]');
  if (limpar) {
    limpar.addEventListener('click', () => {
      boxes.forEach(box => { box.checked = false; });
      update();
    });
  }

  boxes.forEach(box => box.addEventListener('change', update));

  if (form) {
    form.addEventListener('submit', event => {
      const total = selected();
      if (total === 0 || total > 500) event.preventDefault();
    });
  }

  const lote = form ? form.querySelector('select[name="lote"]') : null;
  if (lote) {
    const inicial = lote.value;
    lote.addEventListener('change', () => {
      boxes.forEach(box => {
        box.checked = false;
        box.disabled = lote.value !== inicial;
      });
      update();
    });
  }

  update();
});
