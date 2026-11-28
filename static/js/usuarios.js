document.addEventListener("DOMContentLoaded", function () {

    function obterNumero(id) {

        const elemento = document.getElementById(id);

        if (!elemento) {
            return 0;
        }

        try {

            return Number(
                JSON.parse(elemento.textContent)
            ) || 0;

        } catch {

            return 0;

        }

    }


    // =====================================
    // GRÁFICO DE USUÁRIOS
    // =====================================

    const canvas = document.getElementById(
        "graficoUsuarios"
    );

    if (
        canvas &&
        typeof Chart !== "undefined"
    ) {

        const valores = [

            obterNumero("usuarios-administradores"),
            obterNumero("usuarios-gerentes"),
            obterNumero("usuarios-operadores"),
            obterNumero("usuarios-consultas")

        ];

        const total = valores.reduce(
            (soma, valor) => soma + valor,
            0
        );

        if (total > 0) {

            new Chart(canvas, {

                type: "doughnut",

                data: {

                    labels: [

                        "Administradores",
                        "Gerentes",
                        "Operadores",
                        "Somente consulta"

                    ],

                    datasets: [{

                        data: valores,

                        backgroundColor: [

                            "#173e30",
                            "#3b82f6",
                            "#eab308",
                            "#94a3b8"

                        ],

                        borderWidth: 2,

                        hoverOffset: 5

                    }]

                },

                options: {

                    responsive: true,

                    maintainAspectRatio: false,

                    cutout: "65%",

                    plugins: {

                        legend: {

                            position: "bottom"

                        },

                        tooltip: {

                            callbacks: {

                                label: function (contexto) {

                                    const valor = contexto.raw;

                                    const percentual = (
                                        valor / total * 100
                                    ).toFixed(1);

                                    return (
                                        contexto.label +
                                        ": " + valor +
                                        " (" + percentual + "%)"
                                    );

                                }

                            }

                        }

                    }

                }

            });

        }

    }


    // =====================================
    // DESCRIÇÃO DOS PERFIS
    // =====================================

    const descricoes = {

        administrador:
            "Gerencia usuários, propriedades, " +
            "configurações e operações do cliente.",

        gerente:
            "Visualiza, cadastra, edita e exclui " +
            "registros dos módulos operacionais.",

        operador:
            "Visualiza, cadastra e edita registros " +
            "operacionais. Não pode excluir.",

        consulta:
            "Permite somente visualizar os registros."

    };

    const seletorPapel = document.getElementById(
        "id_papel"
    );

    const descricaoPerfil = document.getElementById(
        "descricaoPerfil"
    );

    function atualizarDescricao() {

        if (!seletorPapel || !descricaoPerfil) {
            return;
        }

        descricaoPerfil.textContent =
            descricoes[seletorPapel.value] ||
            "Selecione um perfil de acesso.";

    }

    if (seletorPapel && descricaoPerfil) {

        seletorPapel.addEventListener(
            "change",
            atualizarDescricao
        );

        atualizarDescricao();

    }


    // =====================================
    // MOSTRAR E OCULTAR SENHA
    // =====================================

    document.querySelectorAll(
        "[data-password-toggle]"
    ).forEach(function (botao) {

        botao.addEventListener("click", function () {

            const campo = document.getElementById(
                botao.dataset.passwordToggle
            );

            if (!campo) {
                return;
            }

            const mostrar = campo.type === "password";

            campo.type = mostrar
                ? "text"
                : "password";

            botao.textContent = mostrar
                ? "Ocultar senha"
                : "Mostrar senha";

        });

    });

});