
document.addEventListener("DOMContentLoaded", function () {

    "use strict";

    const form = document.getElementById(
        "formMovimentacaoColetiva"
    );

    if (!form) {
        return;
    }

    const linhas = Array.from(
        form.querySelectorAll("[data-animal]")
    );

    const busca = document.getElementById("buscaAnimal");
    const sexo = document.getElementById("filtroSexo");
    const categoria = document.getElementById("filtroCategoria");
    const todos = document.getElementById("selecionarTodos");
    const total = document.getElementById("totalSelecionados");
    const botao = document.getElementById("btnConfirmarColetivo");
    const confirmacao = form.querySelector("[name='confirmacao']");

    const categorias = new Set(
        linhas.map(linha => linha.dataset.categoria)
    );

    Array.from(categorias).sort().forEach(valor => {

        const opcao = document.createElement("option");

        opcao.value = valor;
        opcao.textContent = valor;

        categoria.appendChild(opcao);

    });

    function normalizar(valor) {

        return String(valor || "")
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase()
            .trim();

    }

    function caixas() {

        return Array.from(
            form.querySelectorAll(".animal-checkbox")
        );

    }

    function caixasVisiveis() {

        return linhas
            .filter(linha => !linha.hidden)
            .map(linha => linha.querySelector(".animal-checkbox"));

    }

    function atualizarSelecao() {

        const selecionados = caixas()
            .filter(caixa => caixa.checked);

        const visiveis = caixasVisiveis();

        const marcados = visiveis
            .filter(caixa => caixa.checked);

        total.textContent = selecionados.length;

        todos.checked = (
            visiveis.length > 0 &&
            marcados.length === visiveis.length
        );

        todos.indeterminate = (
            marcados.length > 0 &&
            marcados.length < visiveis.length
        );

        botao.disabled = (
            selecionados.length === 0 ||
            selecionados.length > 500 ||
            !confirmacao.checked
        );

    }

    function filtrar() {

        linhas.forEach(linha => {

            const correspondeBusca = normalizar(
                linha.dataset.identificacao
            ).includes(
                normalizar(busca.value)
            );

            const correspondeSexo = (
                !sexo.value ||
                linha.dataset.sexo === sexo.value
            );

            const correspondeCategoria = (
                !categoria.value ||
                linha.dataset.categoria === categoria.value
            );

            linha.hidden = !(
                correspondeBusca &&
                correspondeSexo &&
                correspondeCategoria
            );

        });

        atualizarSelecao();

    }

    busca.addEventListener("input", filtrar);

    sexo.addEventListener("change", filtrar);

    categoria.addEventListener("change", filtrar);

    todos.addEventListener("change", function () {

        caixasVisiveis().forEach(caixa => {

            caixa.checked = todos.checked;

        });

        atualizarSelecao();

    });

    caixas().forEach(caixa => {

        caixa.addEventListener(
            "change",
            atualizarSelecao
        );

    });

    confirmacao.addEventListener(
        "change",
        atualizarSelecao
    );

    form.addEventListener("submit", function (evento) {

        const quantidade = caixas()
            .filter(caixa => caixa.checked)
            .length;

        if (
            quantidade === 0 ||
            quantidade > 500 ||
            !confirmacao.checked
        ) {

            evento.preventDefault();

            return;

        }

        botao.disabled = true;

        botao.textContent = "Processando...";

    });

    atualizarSelecao();

});
