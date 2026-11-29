
document.addEventListener(
    "DOMContentLoaded",
    function () {

        const elemento = document.getElementById(
            "dadosPainelRebanho"
        );

        if (
            !elemento ||
            typeof Chart === "undefined"
        ) {
            return;
        }

        const dados = JSON.parse(
            elemento.textContent
        );

        const paleta = [

            "#198754",
            "#4285a4",
            "#d5a344",
            "#7356a8",
            "#789c65",
            "#c4775c",
            "#527d83",
            "#98a2ad",
            "#bb8b52"

        ];

        // ======================================
        // GRÁFICO DE BARRAS
        // ======================================

        function criarBarras(
            id,
            registros,
            horizontal = false
        ) {

            const canvas = (
                document.getElementById(id)
            );

            if (
                !canvas ||
                !Array.isArray(registros) ||
                !registros.length
            ) {
                return;
            }

            new Chart(canvas, {

                type: "bar",

                data: {

                    labels: registros.map(
                        item => item.descricao
                    ),

                    datasets: [{

                        label: "Animais",

                        data: registros.map(
                            item => Number(item.total)
                        ),

                        backgroundColor: "#198754",

                        borderRadius: 5,

                        maxBarThickness: 45

                    }]

                },

                options: {

                    indexAxis: (
                        horizontal ? "y" : "x"
                    ),

                    responsive: true,

                    maintainAspectRatio: false,

                    plugins: {

                        legend: {

                            display: false

                        }

                    },

                    scales: {

                        x: {

                            beginAtZero: true,

                            ticks: {

                                precision: 0

                            }

                        },

                        y: {

                            beginAtZero: true,

                            ticks: {

                                precision: 0

                            }

                        }

                    }

                }

            });

        }

        // ======================================
        // GRÁFICO DE ROSCA
        // ======================================

        function criarRosca(
            id,
            registros
        ) {

            const canvas = (
                document.getElementById(id)
            );

            if (
                !canvas ||
                !Array.isArray(registros) ||
                !registros.some(
                    item => Number(item.total) > 0
                )
            ) {
                return;
            }

            new Chart(canvas, {

                type: "doughnut",

                data: {

                    labels: registros.map(
                        item => item.descricao
                    ),

                    datasets: [{

                        data: registros.map(
                            item => Number(item.total)
                        ),

                        backgroundColor: [

                            "#198754",

                            "#d5a344",

                            "#9ca3af"

                        ],

                        borderWidth: 2

                    }]

                },

                options: {

                    responsive: true,

                    maintainAspectRatio: false,

                    cutout: "68%",

                    plugins: {

                        legend: {

                            position: "bottom"

                        }

                    }

                }

            });

        }

        // ======================================
        // INICIALIZAÇÃO
        // ======================================

        criarBarras(

            "graficoCategorias",

            dados.categorias,

            true

        );

        criarBarras(

            "graficoIdades",

            dados.idades

        );

        criarBarras(

            "graficoRacas",

            dados.racas

        );

        criarRosca(

            "graficoOrigemPesos",

            dados.origem_pesos

        );

    }
);
