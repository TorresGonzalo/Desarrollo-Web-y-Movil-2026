(function (global) {
    "use strict";

    const api = global.HappyKidsApi;
    const ui = global.HappyKidsUI;

    const params = new URLSearchParams(global.location.search);
    const idProd = (params.get("id") || "").trim();

    const estadoEl = global.document.getElementById("juguete-estado");
    const detalleEl = global.document.getElementById("detalle-juguete");
    const noEncontradoEl = global.document.getElementById("producto-no-encontrado");

    const imgEl = global.document.getElementById("imagen-juguete");
    const catEl = global.document.getElementById("categoria-juguete");
    const nombreEl = global.document.getElementById("nombre-juguete");
    const edadEl = global.document.getElementById("edad-juguete");
    const stockEl = global.document.getElementById("stock-juguete");
    const precioEl = global.document.getElementById("precio-juguete");
    const descEl = global.document.getElementById("descripcion-juguete");
    const textoCantidad = global.document.getElementById("cantidad-juguete");
    const btnRestar = global.document.getElementById("restar-cantidad");
    const btnSumar = global.document.getElementById("sumar-cantidad");
    const btnAgregar = global.document.getElementById("agregar-carrito");
    const msgOk = global.document.getElementById("mensaje-carrito");
    const msgErr = global.document.getElementById("mensaje-carrito-error");

    let productoActual = null;
    let cantidad = 1;
    let listenersRegistrados = false;

    function mostrarAvisoStock(texto) {
        msgOk.classList.add("d-none");
        msgErr.textContent = texto;
        msgErr.classList.remove("d-none");
    }

    function ocultarAvisos() {
        msgOk.classList.add("d-none");
        msgErr.classList.add("d-none");
    }

    function registrarControles() {
        if (listenersRegistrados) return;
        listenersRegistrados = true;

        btnSumar.addEventListener("click", function () {
            if (!productoActual) return;
            const maxStock = Number(productoActual.stockDisponible ?? productoActual.stock ?? 0);
            if (cantidad < maxStock) {
                cantidad += 1;
                textoCantidad.textContent = String(cantidad);
                ocultarAvisos();
            } else {
                mostrarAvisoStock(`Solo hay ${maxStock} unidades disponibles en inventario.`);
            }
        });

        btnRestar.addEventListener("click", function () {
            if (cantidad > 1) {
                cantidad -= 1;
                textoCantidad.textContent = String(cantidad);
                ocultarAvisos();
            }
        });

        btnAgregar.addEventListener("click", function () {
            if (!productoActual) return;
            const maxStock = Number(productoActual.stockDisponible ?? productoActual.stock ?? 0);
            if (maxStock <= 0 || productoActual.activo === false) {
                mostrarAvisoStock("Este juguete se encuentra agotado actualmente.");
                return;
            }

            const carrito = ui.getCart();
            const existente = carrito.find((it) => it.id_prod === productoActual.id_prod);
            const enCarrito = existente ? existente.cantidad : 0;

            if (enCarrito + cantidad > maxStock) {
                mostrarAvisoStock(
                    `No puedes agregar ${cantidad} más: ya tienes ${enCarrito} en el carrito y el stock disponible es ${maxStock}.`
                );
                return;
            }

            if (existente) {
                existente.cantidad += cantidad;
            } else {
                carrito.push({ id_prod: productoActual.id_prod, cantidad });
            }

            ui.saveCart(carrito);
            msgErr.classList.add("d-none");
            msgOk.classList.remove("d-none");
            global.setTimeout(() => msgOk.classList.add("d-none"), 2500);
        });
    }

    function renderProducto(producto) {
        productoActual = producto;
        cantidad = 1;
        textoCantidad.textContent = "1";
        ocultarAvisos();

        global.document.title = `Happy Kids | ${producto.nombre}`;
        ui.bindImageWithFallback(imgEl, producto.imagen, producto.nombre);
        catEl.textContent = producto.categoria || "Juguete";
        nombreEl.textContent = producto.nombre;
        edadEl.textContent = `Edad recomendada: ${producto.edadRecomendada || "3+ años"}`;
        precioEl.textContent = ui.formatCLP(producto.precio);
        descEl.textContent = producto.detalles || "Sin descripción adicional.";

        const disponible = Number(producto.stockDisponible ?? producto.stock ?? 0);
        const comprable = disponible > 0 && producto.activo !== false;

        stockEl.replaceChildren();
        const badge = global.document.createElement("span");
        badge.className = comprable
            ? "badge bg-success-subtle text-success-emphasis"
            : "badge bg-danger-subtle text-danger-emphasis";
        badge.textContent = comprable
            ? `Stock disponible: ${disponible} unidades`
            : "Producto agotado";
        stockEl.appendChild(badge);

        btnSumar.disabled = !comprable;
        btnRestar.disabled = !comprable;
        btnAgregar.disabled = !comprable;
        btnAgregar.textContent = comprable ? "🛒 Agregar al carrito" : "Agotado";

        registrarControles();
        detalleEl.classList.remove("d-none");
    }

    async function cargarDetalle() {
        detalleEl.classList.add("d-none");
        noEncontradoEl.classList.add("d-none");

        if (!idProd) {
            estadoEl.replaceChildren();
            noEncontradoEl.classList.remove("d-none");
            return;
        }

        ui.renderLoading(estadoEl, "Cargando detalle del juguete...");

        try {
            const res = await api.request(`/api/v1/inventory/products/${encodeURIComponent(idProd)}`, {
                auth: "none"
            });
            estadoEl.replaceChildren();
            renderProducto(res.data);
        } catch (err) {
            estadoEl.replaceChildren();
            if (err && err.status === 404) {
                noEncontradoEl.classList.remove("d-none");
            } else {
                ui.renderError(estadoEl, err, cargarDetalle);
            }
        }
    }

    cargarDetalle();
})(window);