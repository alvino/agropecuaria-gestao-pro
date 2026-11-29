
document.addEventListener(
    "DOMContentLoaded",
    function () {

        const canvas = document.getElementById(
            "graficoDesenvolvimento"
        );

        const elementoDados = document.getElementById(
            "dadosDesenvolvimento"
        );

        if (
            !canvas ||
            !elementoDados ||
            typeof Chart === "undefined"
        ) {
            return;
        }

        const dados = JSON.parse(
            elementoDados.textContent
        );

        if (!Array.isArray(dados) || !dados.length) {
            return;
        }

        const formatadorData = new Intl.DateTimeFormat(
            "pt-BR",
            { timeZone: "UTC" }
        );

        const formatadorPeso = new Intl.NumberFormat(
            "pt-BR",
            {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            }
        );

        const pontos = dados.map(item => ({

            x: Date.parse(
                item.data + "T00:00:00Z"
            ),

            y: Number(item.peso)

        }));

        new Chart(canvas, {

            type: "line",

            data: {

                datasets: [{

                    label: "Peso real",

                    data: pontos,

                    borderColor: "#198754",

                    backgroundColor: "rgba(25, 135, 84, 0.08)",

                    pointBackgroundColor: "#198754",

                    pointRadius: 4,

                    pointHoverRadius: 6,

                    borderWidth: 2,

                    tension: 0,

                    fill: true

                }]

            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                interaction: {

                    mode: "nearest",

                    intersect: false

                },

                plugins: {

                    legend: {

                        display: false

                    },

                    tooltip: {

                        callbacks: {

                            title: function (items) {

                                return formatadorData.format(
                                    items[0].parsed.x
                                );

                            },

                            label: function (contexto) {

                                return (
                                    formatadorPeso.format(
                                        contexto.parsed.y
                                    ) + " kg"
                                );

                            }

                        }

                    }

                },

                scales: {

                    x: {

                        type: "linear",

                        ticks: {

                            maxTicksLimit: 6,

                            callback: function (valor) {

                                return formatadorData.format(
                                    valor
                                );

                            }

                        },

                        grid: {

                            display: false

                        }

                    },

                    y: {

                        beginAtZero: false,

                        title: {

                            display: true,

                            text: "Peso (kg)"

                        }

                    }

                }

            }

        });

    }
);
