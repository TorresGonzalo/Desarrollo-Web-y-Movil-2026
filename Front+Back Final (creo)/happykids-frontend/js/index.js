(function (global) {
    "use strict";

    const api = global.HappyKidsApi;
    const ui = global.HappyKidsUI;
    const estadoEl = global.document.getElementById("destacados-estado");
    const listaEl = global.document.getElementById("lista-destacados");

    async function cargarDestacados() {
        if (!estadoEl || !listaEl) return;

        listaEl.replaceChildren();
        ui.renderLoading(estadoEl, "Cargando productos destacados...");

        try {
            let res = await api.request("/api/v1/inventory/products?available=true&size=3", { auth: "none" });
            let productos = Array.isArray(res.data) ? res.data : [];

            if (productos.length === 0) {
                res = await api.request("/api/v1/inventory/products?size=3", { auth: "none" });
                productos = Array.isArray(res.data) ? res.data : [];
            }

            estadoEl.replaceChildren();

            if (productos.length === 0) {
                const empty = global.document.createElement("div");
                empty.className = "alert alert-info text-center";
                empty.textContent = "Aún no hay juguetes publicados en el catálogo.";
                estadoEl.appendChild(empty);
                return;
            }

            const frag = global.document.createDocumentFragment();
            productos.slice(0, 3).forEach((prod) => {
                frag.appendChild(ui.buildProductCard(prod, { colClass: "col-md-4", showDetails: true }));
            });
            listaEl.appendChild(frag);
        } catch (err) {
            ui.renderError(estadoEl, err, cargarDestacados);
        }
    }

    cargarDestacados();
})(window);