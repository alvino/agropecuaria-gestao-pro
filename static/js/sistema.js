document.addEventListener("DOMContentLoaded", function () {

    const botao = document.getElementById("btn-menu");
    const sidebar = document.getElementById("sidebar");
    const mobile = window.matchMedia("(max-width: 768px)");

    function atualizarEstadoMenu() {

        if (!botao || !sidebar) {
            return;
        }

        const aberto = mobile.matches
            ? sidebar.classList.contains("aberto")
            : !sidebar.classList.contains("recolhido");

        botao.setAttribute("aria-expanded", String(aberto));
    }

    if (botao && sidebar) {

        botao.addEventListener("click", function () {

            if (mobile.matches) {

                sidebar.classList.toggle("aberto");

            } else {

                sidebar.classList.toggle("recolhido");

            }

            atualizarEstadoMenu();

        });

        mobile.addEventListener("change", function () {

            sidebar.classList.remove("aberto");
            sidebar.classList.remove("recolhido");

            atualizarEstadoMenu();

        });

        atualizarEstadoMenu();

    }

    const caminhoAtual = window.location.pathname;

    document.querySelectorAll(
        ".menu-link, .submenu a"
    ).forEach(function (link) {

        const href = link.getAttribute("href");

        if (href && href !== "#") {

            const url = new URL(
                href,
                window.location.origin
            );

            if (url.pathname === caminhoAtual &&
                !href.startsWith("#")) {

                link.classList.add("active");
                link.setAttribute("aria-current", "page");

                const submenu = link.closest(".collapse");

                if (submenu) {

                    submenu.classList.add("show");

                    const controle = Array.from(
                        document.querySelectorAll(
                            '[data-bs-toggle="collapse"]'
                        )
                    ).find(function (elemento) {

                        const destino = `#${submenu.id}`;

                        return (
                            elemento.getAttribute("href") === destino ||
                            elemento.getAttribute("data-bs-target") === destino
                        );

                    });

                    if (controle) {
                        controle.setAttribute(
                            "aria-expanded",
                            "true"
                        );
                    }

                }

            }

        }

    });

});