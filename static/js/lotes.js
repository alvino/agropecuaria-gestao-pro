// Melhoria progressiva: a validação e a autorização permanecem no servidor.
document.addEventListener("DOMContentLoaded", () => {
    const modulo = document.querySelector(".modulo-lotes");
    if (!modulo) return;
    const modal = modulo.querySelector("#modalSituacaoLote");
    if (modal) document.body.appendChild(modal);
    const formulario = modulo.querySelector("[data-lote-form]");
    if (!formulario) return;
    const invalido = formulario.querySelector(".lote-campo-invalido input:not(:disabled), .lote-campo-invalido select:not(:disabled), .lote-campo-invalido textarea:not(:disabled)");
    if (invalido) invalido.focus();
});
