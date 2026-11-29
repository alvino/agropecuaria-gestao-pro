
document.addEventListener("DOMContentLoaded", function () {

    "use strict";

    const formulario = document.getElementById(
        "formAnimal"
    );

    if (!formulario) {
        return;
    }

    const sexo = document.getElementById("id_sexo");

    const nascimento = document.getElementById(
        "id_data_nascimento"
    );

    const categoriaManual = document.getElementById(
        "id_categoria_manual"
    );

    const previaIdade = document.getElementById(
        "previaIdade"
    );

    const previaCategoria = document.getElementById(
        "previaCategoria"
    );

    const previaOrigem = document.getElementById(
        "previaOrigemCategoria"
    );

    const categoriasPermitidas = {

        M: [
            "bezerro",
            "garrote",
            "novilho",
            "boi",
            "touro"
        ],

        F: [
            "bezerra",
            "novilha",
            "vaca"
        ]

    };

    // ==========================================
    // CALCULAR IDADE EM MESES COMPLETOS
    // ==========================================

    function calcularIdade(dataNascimento) {

        if (!dataNascimento) {
            return null;
        }

        const partes = dataNascimento.split("-");

        if (partes.length !== 3) {
            return null;
        }

        const ano = Number(partes[0]);
        const mes = Number(partes[1]);
        const dia = Number(partes[2]);

        const hoje = new Date();

        const data = new Date(
            ano,
            mes - 1,
            dia
        );

        if (
            Number.isNaN(data.getTime()) ||
            data.getFullYear() !== ano ||
            data.getMonth() !== mes - 1 ||
            data.getDate() !== dia ||
            data > hoje
        ) {
            return null;
        }

        let idade = (
            (hoje.getFullYear() - ano) * 12
        ) + (
            hoje.getMonth() + 1 - mes
        );

        if (hoje.getDate() < dia) {
            idade--;
        }

        return idade >= 0 ? idade : null;

    }

    // ==========================================
    // FORMATAR IDADE
    // ==========================================

    function formatarIdade(idade) {

        if (idade === null) {
            return "Não informada";
        }

        const anos = Math.floor(idade / 12);

        const meses = idade % 12;

        const textoAnos = anos === 1
            ? "ano"
            : "anos";

        const textoMeses = meses === 1
            ? "mês"
            : "meses";

        if (anos === 0) {

            return `${meses} ${textoMeses}`;

        }

        if (meses === 0) {

            return `${anos} ${textoAnos}`;

        }

        return (
            `${anos} ${textoAnos} e ` +
            `${meses} ${textoMeses}`
        );

    }

    // ==========================================
    // CATEGORIA AUTOMÁTICA
    // ==========================================

    function obterCategoriaAutomatica(
        sexoAnimal,
        idade
    ) {

        if (
            idade === null ||
            !["M", "F"].includes(sexoAnimal)
        ) {

            return "Indefinida";

        }

        if (idade <= 12) {

            return sexoAnimal === "M"
                ? "Bezerro"
                : "Bezerra";

        }

        if (idade <= 24) {

            return sexoAnimal === "M"
                ? "Garrote"
                : "Novilha";

        }

        if (idade <= 36) {

            return sexoAnimal === "M"
                ? "Novilho"
                : "Novilha";

        }

        return sexoAnimal === "M"
            ? "Boi"
            : "Vaca";

    }

    // ==========================================
    // CATEGORIAS COMPATÍVEIS COM O SEXO
    // ==========================================

    function atualizarOpcoesCategoria(
        limparIncompativel = false
    ) {

        if (!sexo || !categoriaManual) {
            return;
        }

        const permitidas = (
            categoriasPermitidas[sexo.value] || []
        );

        if (
            limparIncompativel &&
            categoriaManual.value &&
            !permitidas.includes(categoriaManual.value)
        ) {

            categoriaManual.value = "";

        }

        Array.from(
            categoriaManual.options
        ).forEach(function (opcao) {

            const selecionada = (
                opcao.value === categoriaManual.value
            );

            const permitida = (
                opcao.value === "" ||
                permitidas.includes(opcao.value) ||
                selecionada
            );

            opcao.hidden = !permitida;

            opcao.disabled = !permitida;

        });

    }

    // ==========================================
    // ATUALIZAR PRÉVIA
    // ==========================================

    function atualizarPrevia() {

        if (
            !sexo ||
            !nascimento ||
            !categoriaManual ||
            !previaIdade ||
            !previaCategoria ||
            !previaOrigem
        ) {

            return;

        }

        const idade = calcularIdade(
            nascimento.value
        );

        previaIdade.textContent = formatarIdade(
            idade
        );

        const categoria = categoriaManual.value;

        const permitidas = (
            categoriasPermitidas[sexo.value] || []
        );

        if (
            categoria &&
            permitidas.includes(categoria)
        ) {

            previaCategoria.textContent = (
                categoriaManual.selectedOptions[0].text
            );

            previaOrigem.textContent = "Manual";

        } else {

            previaCategoria.textContent = (
                obterCategoriaAutomatica(
                    sexo.value,
                    idade
                )
            );

            previaOrigem.textContent = "Automática";

        }

    }

    // ==========================================
    // EVENTOS
    // ==========================================

    if (sexo) {

        sexo.addEventListener(
            "change",
            function () {

                atualizarOpcoesCategoria(true);

                atualizarPrevia();

            }
        );

    }

    if (nascimento) {

        nascimento.addEventListener(
            "change",
            atualizarPrevia
        );

    }

    if (categoriaManual) {

        categoriaManual.addEventListener(
            "change",
            atualizarPrevia
        );

    }

    atualizarOpcoesCategoria();

    atualizarPrevia();

});
