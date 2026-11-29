
document.addEventListener("DOMContentLoaded", function () {

    const opcoes = document.querySelectorAll(
        'input[name="tipo_acesso"]'
    );

    const propriedades = document.querySelectorAll(
        'input[name="propriedades"]'
    );

    const painel = document.getElementById(
        "painelPropriedades"
    );

    const contador = document.getElementById(
        "contadorPropriedades"
    );

    const aviso = document.getElementById(
        "avisoSemPropriedades"
    );

    const selecionarTodas = document.getElementById(
        "selecionarTodas"
    );

    const limparSelecao = document.getElementById(
        "limparSelecao"
    );

    function tipoSelecionado() {
        return document.querySelector(
            'input[name="tipo_acesso"]:checked'
        )?.value;
    }

    function atualizarInterface() {

        const restrito = (
            tipoSelecionado() === "restrito"
        );

        painel.hidden = !restrito;

        let quantidade = 0;

        propriedades.forEach(function (campo) {

            campo.disabled = !restrito;

            if (restrito && campo.checked) {
                quantidade++;
            }

        });

        contador.textContent = (
            quantidade + " selecionada(s)"
        );

        aviso.hidden = (
            !restrito || quantidade > 0
        );

    }

    opcoes.forEach(function (campo) {
        campo.addEventListener(
            "change",
            atualizarInterface
        );
    });

    propriedades.forEach(function (campo) {
        campo.addEventListener(
            "change",
            atualizarInterface
        );
    });

    selecionarTodas.addEventListener(
        "click",
        function () {
            propriedades.forEach(function (campo) {
                campo.checked = true;
            });

            atualizarInterface();
        }
    );

    limparSelecao.addEventListener(
        "click",
        function () {
            propriedades.forEach(function (campo) {
                campo.checked = false;
            });

            atualizarInterface();
        }
    );

    atualizarInterface();

});
