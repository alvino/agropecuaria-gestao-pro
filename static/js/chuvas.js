if (typeof Chart !== "undefined") {
    const canvas = document.getElementById("graficoChuvas");
    const dados = JSON.parse(document.getElementById("dadosGraficoChuvas").textContent);
    const corTema = getComputedStyle(canvas).getPropertyValue("--agro-secundaria").trim();
    const formatarVolume = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });

    document.getElementById("areaGraficoChuvas").hidden = false;
    new Chart(canvas, {
        type: "bar",
        data: {
            labels: dados.rotulos,
            datasets: [{
                label: "Volume de chuva",
                data: dados.valores,
                backgroundColor: corTema || "#198754",
                maxBarThickness: 48,
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: { ticks: { maxRotation: 0 } },
                y: { beginAtZero: true, title: { display: true, text: "mm" } },
            },
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: (contexto) => `${formatarVolume.format(contexto.parsed.y)} mm`,
                    },
                },
            },
        },
    });
    document.getElementById("avisoGraficoChuvas").hidden = true;
}
