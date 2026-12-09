(function (global) {
    "use strict";

    const api = global.HappyKidsApi;
    const ui = global.HappyKidsUI;

    const params = new URLSearchParams(global.location.search);
    let categoriaActual = (params.get("categoria") || "").trim();
    let soloDisponibles = params.get("disponibles") === "true";

    const filtrosEl = global.document.getElementById("filtros-categorias");
    const chkDisponibles = global.document.getElementById("filtro-disponibles");
    const tituloEl = global.document.getElementById("titulo-filtro");
    const estadoEl = global.document.getElementById("catalogo-estado");
    const listaEl = global.document.getElementById("lista-juguetes");

    let categoriasConocidas = [...ui.FALLBACK_CATEGORIES];

    if (chkDisponibles) {
        chkDisponibles.checked = soloDisponibles;
        chkDisponibles.addEventListener("change", function () {
            soloDisponibles = chkDisponibles.checked;
            actualizarUrl();
            cargarCatalogo();
        });
    }

    function actualizarUrl() {
        const nextParams = new URLSearchParams();
        if (categoriaActual) nextParams.set("categoria", categoriaActual);
        if (soloDisponibles) nextParams.set("disponibles", "true");
        const qs = nextParams.toString();
        const nextUrl = qs ? `${global.location.pathname}?${qs}` : global.location.pathname;
        global.history.replaceState(null, "", nextUrl);
    }

    function renderTitulo() {
        tituloEl.replaceChildren();
        const h2 = global.document.createElement("h2");
        const p = global.document.createElement("p");

        if (categoriaActual) {
            h2.textContent = categoriaActual;
            p.textContent = `Juguetes de la categoría ${categoriaActual}.`;
        } else {
            h2.textContent = "Todos nuestros juguetes";
            p.textContent = "Explora nuestra colección completa.";
        }
        tituloEl.append(h2, p);
    }

    function renderFiltros() {
        filtrosEl.replaceChildren();

        const crearBoton = (texto, valorCategoria) => {
            const btn = global.document.createElement("button");
            btn.type = "button";
            const activo = valorCategoria === categoriaActual;
            btn.className = activo
                ? "btn btn-outline-primary filtro-btn active"
                : "btn btn-outline-primary filtro-btn";
            btn.textContent = texto;
            btn.addEventListener("click", function () {
                categoriaActual = valorCategoria;
                actualizarUrl();
                renderFiltros();
                renderTitulo();
                cargarCatalogo();
            });
            return btn;
        };

        filtrosEl.appendChild(crearBoton("Todos", ""));
        categoriasConocidas.forEach((cat) => {
            filtrosEl.appendChild(crearBoton(cat, cat));
        });
    }

    async function cargarCatalogo() {
        renderTitulo();
        renderFiltros();
        listaEl.replaceChildren();
        ui.renderLoading(estadoEl, "Consultando catálogo en inventario...");

        const query = new URLSearchParams({ size: "50" });
        if (categoriaActual) query.set("category", categoriaActual);
        if (soloDisponibles) query.set("available", "true");

        try {
            const res = await api.request(`/api/v1/inventory/products?${query.toString()}`, { auth: "none" });
            const juguetes = Array.isArray(res.data) ? res.data : [];

            let huboNuevasCategorias = false;
            juguetes.forEach((j) => {
                if (j.categoria && !categoriasConocidas.includes(j.categoria)) {
                    categoriasConocidas.push(j.categoria);
                    huboNuevasCategorias = true;
                }
            });
            if (categoriaActual && !categoriasConocidas.includes(categoriaActual)) {
                categoriasConocidas.push(categoriaActual);
                huboNuevasCategorias = true;
            }
            if (huboNuevasCategorias) {
                renderFiltros();
            }

            estadoEl.replaceChildren();

            if (juguetes.length === 0) {
                const wrap = global.document.createElement("div");
                wrap.className = "alert alert-warning text-center";

                const p = global.document.createElement("p");
                p.className = "mb-3";
                p.textContent = "No encontramos juguetes para los filtros seleccionados.";

                const btnReset = global.document.createElement("button");
                btnReset.type = "button";
                btnReset.className = "btn btn-outline-primary btn-sm";
                btnReset.textContent = "Ver todos los juguetes";
                btnReset.addEventListener("click", function () {
                    categoriaActual = "";
                    soloDisponibles = false;
                    if (chkDisponibles) chkDisponibles.checked = false;
                    actualizarUrl();
                    cargarCatalogo();
                });

                wrap.append(p, btnReset);
                estadoEl.appendChild(wrap);
                return;
            }

            const frag = global.document.createDocumentFragment();
            juguetes.forEach((juguete) => {
                frag.appendChild(ui.buildProductCard(juguete));
            });
            listaEl.appendChild(frag);
        } catch (err) {
            ui.renderError(estadoEl, err, cargarCatalogo);
        }
    }

    cargarCatalogo();
})(window);