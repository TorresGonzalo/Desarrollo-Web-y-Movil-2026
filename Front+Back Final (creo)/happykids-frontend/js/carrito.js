(function (global) {
    "use strict";

    const api = global.HappyKidsApi;
    const ui = global.HappyKidsUI;

    const estadoEl = global.document.getElementById("carrito-estado");
    const vacioEl = global.document.getElementById("carrito-vacio");
    const conProductosEl = global.document.getElementById("carrito-con-productos");
    const listaEl = global.document.getElementById("lista-carrito");
    const btnVaciar = global.document.getElementById("btn-vaciar-carrito");
    const cantTotalEl = global.document.getElementById("resumen-cant-total");
    const totalClpEl = global.document.getElementById("resumen-total-clp");

    const avisoLogin = global.document.getElementById("checkout-login-aviso");
    const formBox = global.document.getElementById("checkout-form-box");
    const boxDirsGuardadas = global.document.getElementById("box-direcciones-guardadas");
    const selectDir = global.document.getElementById("select-direccion-guardada");
    const chkUsarManual = global.document.getElementById("chk-usar-manual");
    const boxDirManual = global.document.getElementById("box-direccion-manual");

    const inputDir = global.document.getElementById("envio-direccion");
    const inputComuna = global.document.getElementById("envio-comuna");
    const inputCiudad = global.document.getElementById("envio-ciudad");

    const alertaCheckout = global.document.getElementById("checkout-alerta");
    const btnConfirmar = global.document.getElementById("btn-confirmar-pedido");

    let catalogoOficial = new Map();
    let direccionesCliente = [];
    let idempotencyKeyActual = null;

    function obtenerIdempotencyKey() {
        if (!idempotencyKeyActual) {
            idempotencyKeyActual = api.generateIdempotencyKey();
        }
        return idempotencyKeyActual;
    }

    function resetearIdempotencyKey() {
        idempotencyKeyActual = null;
    }

    function mostrarAlertaCheckout(tipo, mensaje, correlationId) {
        alertaCheckout.className = `alert alert-${tipo} mb-3`;
        alertaCheckout.replaceChildren();

        const divMsg = global.document.createElement("div");
        divMsg.textContent = mensaje;
        alertaCheckout.appendChild(divMsg);

        if (correlationId) {
            const meta = global.document.createElement("div");
            meta.className = "small mt-1 text-muted";
            meta.textContent = `Operación: ${correlationId}`;
            alertaCheckout.appendChild(meta);
        }

        alertaCheckout.classList.remove("d-none");
    }

    function ocultarAlertaCheckout() {
        alertaCheckout.classList.add("d-none");
    }

    async function sincronizarCatalogo() {
        try {
            const res = await api.request("/api/v1/inventory/products?size=50", { auth: "none" });
            const lista = Array.isArray(res.data) ? res.data : [];
            catalogoOficial.clear();
            lista.forEach((p) => {
                catalogoOficial.set(String(p.id_prod), p);
            });
        } catch (_err) {
            // Se conserva el catálogo existente en memoria si falla una sincronización intermedia
        }
    }

    async function cargarDireccionesCliente() {
        direccionesCliente = [];
        if (!api.getSession()) return;

        try {
            const res = await api.request("/api/v1/clients/me", { auth: "required" });
            direccionesCliente = Array.isArray(res.data.direcciones) ? res.data.direcciones : [];
        } catch (_err) {
            direccionesCliente = [];
        }
    }

    function renderPanelCheckout() {
        const session = api.getSession();

        if (!session) {
            avisoLogin.classList.remove("d-none");
            formBox.classList.add("d-none");
            return;
        }

        avisoLogin.classList.add("d-none");
        formBox.classList.remove("d-none");

        if (direccionesCliente.length > 0) {
            boxDirsGuardadas.classList.remove("d-none");
            selectDir.replaceChildren();

            direccionesCliente.forEach((d) => {
                const opt = global.document.createElement("option");
                opt.value = d.addressId;
                const defTag = d.isDefault ? " (Predeterminada)" : "";
                opt.textContent = `${d.direccion}, ${d.comuna} - ${d.ciudad}${defTag}`;
                if (d.isDefault) opt.selected = true;
                selectDir.appendChild(opt);
            });

            if (chkUsarManual.checked) {
                boxDirManual.classList.remove("d-none");
                selectDir.disabled = true;
            } else {
                boxDirManual.classList.add("d-none");
                selectDir.disabled = false;
            }
        } else {
            boxDirsGuardadas.classList.add("d-none");
            boxDirManual.classList.remove("d-none");
        }
    }

    function renderCarrito() {
        const carrito = ui.getCart();

        if (carrito.length === 0) {
            conProductosEl.classList.add("d-none");
            vacioEl.classList.remove("d-none");
            ui.updateCartBadge();
            return;
        }

        vacioEl.classList.add("d-none");
        conProductosEl.classList.remove("d-none");
        listaEl.replaceChildren();

        let cantTotal = 0;
        let subtotalTotal = 0;

        carrito.forEach((item) => {
            const prod = catalogoOficial.get(String(item.id_prod));
            const nombre = prod ? prod.nombre : `Juguete #${item.id_prod}`;
            const precioUnit = prod ? Number(prod.precio) : 0;
            const disponible = prod ? Number(prod.stockDisponible ?? prod.stock ?? 0) : 0;
            const activo = prod ? prod.activo !== false : true;
            const subtotalItem = precioUnit * item.cantidad;

            cantTotal += item.cantidad;
            subtotalTotal += subtotalItem;

            const card = global.document.createElement("div");
            card.className = "card border rounded-3 p-3";

            const row = global.document.createElement("div");
            row.className = "row align-items-center g-3";

            // Imagen
            const colImg = global.document.createElement("div");
            colImg.className = "col-3 col-md-2";
            const img = global.document.createElement("img");
            img.className = "img-fluid rounded";
            img.style.maxHeight = "75px";
            img.style.objectFit = "cover";
            ui.bindImageWithFallback(img, prod ? prod.imagen : "", nombre);
            colImg.appendChild(img);

            // Título y categoría
            const colInfo = global.document.createElement("div");
            colInfo.className = "col-9 col-md-4";
            const h4 = global.document.createElement("h3");
            h4.className = "h6 fw-bold mb-1";
            h4.textContent = nombre;

            const smallCat = global.document.createElement("div");
            smallCat.className = "small text-muted";
            smallCat.textContent = prod ? (prod.categoria || "Juguete didáctico") : "Catálogo";

            const pUnit = global.document.createElement("div");
            pUnit.className = "small text-primary fw-semibold";
            pUnit.textContent = ui.formatCLP(precioUnit) + " c/u";

            colInfo.append(h4, smallCat, pUnit);

            if (!activo || disponible <= 0) {
                const badgeAgotado = global.document.createElement("span");
                badgeAgotado.className = "badge bg-danger mt-1";
                badgeAgotado.textContent = "Agotado en inventario";
                colInfo.appendChild(badgeAgotado);
            }

            // Control de cantidad
            const colCant = global.document.createElement("div");
            colCant.className = "col-6 col-md-3";
            const cantWrap = global.document.createElement("div");
            cantWrap.className = "input-group input-group-sm";

            const btnMinus = global.document.createElement("button");
            btnMinus.className = "btn btn-outline-secondary";
            btnMinus.type = "button";
            btnMinus.textContent = "-";
            btnMinus.addEventListener("click", () => cambiarCantidad(item.id_prod, -1));

            const spanQty = global.document.createElement("span");
            spanQty.className = "input-group-text bg-white fw-bold px-3";
            spanQty.textContent = String(item.cantidad);

            const btnPlus = global.document.createElement("button");
            btnPlus.className = "btn btn-outline-secondary";
            btnPlus.type = "button";
            btnPlus.textContent = "+";
            btnPlus.addEventListener("click", () => cambiarCantidad(item.id_prod, 1));

            cantWrap.append(btnMinus, spanQty, btnPlus);
            colCant.appendChild(cantWrap);

            // Subtotal y botón eliminar
            const colSub = global.document.createElement("div");
            colSub.className = "col-6 col-md-3 text-end d-flex align-items-center justify-content-end gap-2";

            const strongSub = global.document.createElement("strong");
            strongSub.className = "text-primary";
            strongSub.textContent = ui.formatCLP(subtotalItem);

            const btnDel = global.document.createElement("button");
            btnDel.className = "btn btn-sm btn-outline-danger";
            btnDel.type = "button";
            btnDel.title = "Eliminar";
            btnDel.textContent = "🗑";
            btnDel.addEventListener("click", () => eliminarItem(item.id_prod));

            colSub.append(strongSub, btnDel);

            row.append(colImg, colInfo, colCant, colSub);
            card.appendChild(row);
            listaEl.appendChild(card);
        });

        cantTotalEl.textContent = String(cantTotal);
        totalClpEl.textContent = ui.formatCLP(subtotalTotal);
        ui.updateCartBadge();
        renderPanelCheckout();
    }

    function cambiarCantidad(idProd, delta) {
        const carrito = ui.getCart();
        const item = carrito.find((it) => it.id_prod === String(idProd));
        if (!item) return;

        const prod = catalogoOficial.get(String(idProd));
        const maxStock = prod ? Number(prod.stockDisponible ?? prod.stock ?? 0) : 50;

        const nuevaCant = item.cantidad + delta;
        if (nuevaCant <= 0) {
            eliminarItem(idProd);
            return;
        }

        if (nuevaCant > maxStock) {
            global.alert(`Solo hay ${maxStock} unidades disponibles en inventario.`);
            return;
        }

        item.cantidad = nuevaCant;
        ui.saveCart(carrito);
        resetearIdempotencyKey();
        renderCarrito();
    }

    function eliminarItem(idProd) {
        const carrito = ui.getCart().filter((it) => it.id_prod !== String(idProd));
        ui.saveCart(carrito);
        resetearIdempotencyKey();
        renderCarrito();
    }

    btnVaciar.addEventListener("click", function () {
        if (global.confirm("¿Seguro que deseas vaciar tu carrito?")) {
            ui.saveCart([]);
            resetearIdempotencyKey();
            renderCarrito();
        }
    });

    if (chkUsarManual) {
        chkUsarManual.addEventListener("change", function () {
            renderPanelCheckout();
        });
    }

    // Proceso de Checkout y Creación Idempotente de Pedido
    btnConfirmar.addEventListener("click", async function () {
        ocultarAlertaCheckout();

        const session = api.getSession();
        if (!session) {
            mostrarAlertaCheckout("warning", "Debes iniciar sesión para confirmar el pedido.");
            return;
        }

        const carrito = ui.getCart();
        if (carrito.length === 0) {
            mostrarAlertaCheckout("warning", "El carrito está vacío.");
            return;
        }

        // Construcción segura del payload sin campos de precio
        const itemsPayload = carrito.map((it) => ({
            id_prod: String(it.id_prod),
            cantidad: Math.floor(Number(it.cantidad))
        }));

        const body = { items: itemsPayload };

        const usaManual = chkUsarManual.checked || direccionesCliente.length === 0;
        if (!usaManual && selectDir.value) {
            body.addressId = selectDir.value;
        } else {
            const dir = inputDir.value.trim();
            const com = inputComuna.value.trim();
            const ciu = inputCiudad.value.trim();

            if (!dir || !com || !ciu) {
                mostrarAlertaCheckout("warning", "Por favor completa todos los campos de la dirección de entrega.");
                return;
            }

            body.shippingDetails = { direccion: dir, comuna: com, ciudad: ciu };
        }

        const idempotencyKey = obtenerIdempotencyKey();

        btnConfirmar.disabled = true;
        btnConfirmar.textContent = "Reservando inventario y creando pedido...";

        try {
            const res = await api.request("/api/v1/orders", {
                method: "POST",
                auth: "required",
                idempotencyKey: idempotencyKey,
                body: body
            });

            const pedido = res.data;

            // Limpieza del carrito local tras confirmación oficial
            ui.saveCart([]);
            resetearIdempotencyKey();

            mostrarAlertaCheckout(
                "success",
                `¡Pedido creado exitosamente con N° ${pedido.orderId}! Total oficial: ${ui.formatCLP(pedido.total)}. Redirigiendo a pasarela de pago...`,
                res.correlationId
            );

            // Redirección al flujo de pago (Bloque 5)
            global.setTimeout(() => {
                global.location.href = `pago.php?order_id=${encodeURIComponent(pedido.orderId)}`;
            }, 1500);

        } catch (err) {
            btnConfirmar.disabled = false;
            btnConfirmar.textContent = "🔒 Confirmar Solicitud de Pedido";

            if (err.status === 409 && err.code === "INSUFFICIENT_STOCK") {
                mostrarAlertaCheckout("danger", `Stock insuficiente: ${err.message}`, err.correlationId);
                await sincronizarCatalogo();
                renderCarrito();
            } else if (err.status === 401) {
                mostrarAlertaCheckout("warning", "Tu sesión ha expirado. Por favor vuelve a iniciar sesión.", err.correlationId);
            } else {
                mostrarAlertaCheckout("danger", err.message || "No fue posible procesar el pedido.", err.correlationId);
            }
        }
    });

    global.addEventListener(api.SESSION_EVENT, async function () {
        await cargarDireccionesCliente();
        renderPanelCheckout();
    });

    async function init() {
        ui.renderLoading(estadoEl, "Cotizando inventario...");
        await sincronizarCatalogo();
        await cargarDireccionesCliente();
        estadoEl.replaceChildren();
        renderCarrito();
    }

    init();
})(window);