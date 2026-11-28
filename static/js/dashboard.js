document.addEventListener("DOMContentLoaded", function () {

    if (typeof Chart === "undefined") {
        return;
    }

    function obterValor(id) {

        const elemento = document.getElementById(id);

        if (!elemento) {
            return 0;
        }

        return Number(
            JSON.parse(elemento.textContent)
        ) || 0;

    }

    function criarGrafico(id, labels, dados, cores) {

        const canvas = document.getElementById(id);

        if (!canvas) {
            return;
        }

        const total = dados.reduce(
            (soma, valor) => soma + valor,
            0
        );

        if (total === 0) {

            const mensagem = document.createElement("p");

            mensagem.className = "text-muted text-center py-5";

            mensagem.textContent = "Nenhum dado disponível.";

            canvas.replaceWith(mensagem);

            return;

        }

        new Chart(canvas, {

            type: "doughnut",

            data: {

                labels: labels,

                datasets: [{

                    data: dados,

                    backgroundColor: cores,

                    borderWidth: 2,

                    borderColor: "#ffffff",

                }],

            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                cutout: "65%",

                plugins: {

                    legend: {

                        position: "bottom",

                    },

                    tooltip: {

                        callbacks: {

                            label: function (context) {

                                const valor = context.raw;

                                const percentual = (
                                    valor / total * 100
                                ).toFixed(1);

                                return (
                                    context.label + ": " +
                                    valor + " (" +
                                    percentual + "%)"
                                );

                            },

                        },

                    },

                },

            },

        });

    }

    criarGrafico(

        "graficoSexo",

        ["Machos", "Fêmeas", "Outros"],

        [
            obterValor("total-machos"),
            obterValor("total-femeas"),
            obterValor("total-outros"),
        ],

        ["#0d6efd", "#198754", "#6c757d"]

    );

    criarGrafico(

        "graficoPeso",

        [
            "Peso real",
            "Peso estimado",
            "Sem peso",
        ],

        [
            obterValor("peso-real"),
            obterValor("peso-estimado"),
            obterValor("sem-peso"),
        ],

        ["#198754", "#ffc107", "#dc3545"]

    );

});