(function (global) {
    "use strict";

    const api = global.HappyKidsApi;
    const ui = global.HappyKidsUI;

    const estadoEl = global.document.getElementById("pedidos-estado");
    const vacioEl = global.document.getElementById("pedidos-vacio");
    const contEl = global.document.getElementById("pedidos-contenedor");
    const listaEl = global.document.getElementById("lista-pedidos");
    const conteoEl = global.document.getElementById("pedidos-conteo");
    const btnRefrescar = global.document.getElementById("btn-refrescar-pedidos");

    const modalDetalleEl = global.document.getElementById("modal-detalle-pedido");
    const modalDetalleTitulo = global.document.getElementById("modal-detalle-titulo");
    const modalDetalleCuerpo = global.document.getElementById("modal-detalle-cuerpo");
    const modalAcciones = global.document.getElementById("modal-acciones-pedido");

    const modalAnularEl = global.document.getElementById("modal-anular-pedido");
    const txtMotivo = global.document.getElementById("anulacion-motivo");
    const alertaAnular = global.document.getElementById("alerta-anulacion");
    const btnConfirmarAnular = global.document.getElementById("btn-confirmar-anulacion");

    let bsModalDetalle = null;
    let bsModalAnular = null;
    let paginaActual = 1;
    const tamanoPagina = 10;
    let pedidoParaAnular = null;

    if (!api.getSession()) {
        global.location.href = "login.php?next=pedidos.php";
        return;
    }

    function initModals() {
        if (global.bootstrap && global.bootstrap.Modal) {
            bsModalDetalle = new global.bootstrap.Modal(modalDetalleEl);
            bsModalAnular = new global.bootstrap.Modal(modalAnularEl);
        }
    }

    function getBadgeEstado(status) {
        const badge = global.document.createElement("span");
        switch (status) {
            case "PAID":
                badge.className = "badge bg-success";
                badge.textContent = "Pagado";
                break;
            case "PENDING_PAYMENT":
                badge.className = "badge bg-warning text-dark";
                badge.textContent = "Pendiente de Pago";
                break;
            case "PREPARING":
                badge.className = "badge bg-info text-dark";
                badge.textContent = "En Preparación";
                break;
            case "SHIPPED":
                badge.className = "badge bg-primary";
                badge.textContent = "Despachado";
                break;
            case "DELIVERED":
                badge.className = "badge bg-success-subtle text-success-emphasis border border-success";
                badge.textContent = "Entregado";
                break;
            case "CANCELLED":
                badge.className = "badge bg-danger";
                badge.textContent = "Anulado";
                break;
            default:
                badge.className = "badge bg-secondary";
                badge.textContent = status || "Desconocido";
        }
        return badge;
    }

    const QUERY_MIS_PEDIDOS = `
        query MisPedidos($page: Int!, $size: Int!) {
            misPedidos(page: $page, size: $size) {
                page
                size
                total
                items {
                    orderId
                    status
                    total
                    createdAt
                    items {
                        id_prod
                        nombreProducto
                        cantidad
                        precioUnitario
                        subtotal
                    }
                    pago {
                        paymentId
                        status
                        metodoPago
                        monto
                        receiptNumber
                    }
                }
            }
        }
    `;

    const QUERY_PEDIDO_RESUMEN = `
        query PedidoResumen($id: String!) {
            pedidoResumen(orderId: $id) {
                orderId
                userId
                status
                total
                createdAt
                items {
                    id_prod
                    nombreProducto
                    cantidad
                    precioUnitario
                    subtotal
                    producto {
                        id_prod
                        nombre
                        precio
                        categoria
                        imagen
                    }
                }
                pago {
                    paymentId
                    status
                    metodoPago
                    monto
                    receiptNumber
                }
            }
        }
    `;

    async function cargarPedidos(page = 1) {
        paginaActual = page;
        ui.renderLoading(estadoEl, "Consultando pedidos mediante GraphQL Gateway...");
        vacioEl.classList.add("d-none");
        contEl.classList.add("d-none");

        try {
            const res = await api.graphql(QUERY_MIS_PEDIDOS, {
                page: paginaActual,
                size: tamanoPagina
            });

            if (res.errors && res.errors.length > 0 && !res.data) {
                throw new Error(res.errors[0].message || "Error al consultar GraphQL");
            }

            const pedidosData = res.data && res.data.misPedidos ? res.data.misPedidos : { items: [], total: 0 };
            estadoEl.replaceChildren();

            if (!pedidosData.items || pedidosData.items.length === 0) {
                vacioEl.classList.remove("d-none");
                return;
            }

            renderListaPedidos(pedidosData);
            contEl.classList.remove("d-none");

        } catch (err) {
            ui.renderError(estadoEl, err, () => cargarPedidos(paginaActual));
        }
    }

    function renderListaPedidos(pedidosPaginados) {
        listaEl.replaceChildren();
        const total = pedidosPaginados.total || 0;
        conteoEl.textContent = `Mostrando ${pedidosPaginados.items.length} de ${total} pedidos`;

        pedidosPaginados.items.forEach((p) => {
            const card = global.document.createElement("div");
            card.className = "card border rounded-4 shadow-sm p-3 p-md-4";

            // Encabezado de tarjeta
            const headerRow = global.document.createElement("div");
            headerRow.className = "d-flex justify-content-between align-items-center flex-wrap gap-2 border-bottom pb-3 mb-3";

            const idCol = global.document.createElement("div");
            const spanFecha = global.document.createElement("span");
            spanFecha.className = "small text-muted d-block";
            spanFecha.textContent = new Date(p.createdAt).toLocaleString("es-CL");

            const strongId = global.document.createElement("strong");
            strongId.className = "h6 mb-0 text-primary";
            strongId.textContent = p.orderId;
            idCol.append(spanFecha, strongId);

            const badgeCol = global.document.createElement("div");
            badgeCol.appendChild(getBadgeEstado(p.status));

            headerRow.append(idCol, badgeCol);

            // Resumen de ítems
            const bodyRow = global.document.createElement("div");
            bodyRow.className = "row align-items-center g-3";

            const colDesc = global.document.createElement("div");
            colDesc.className = "col-md-7";

            const ulItems = global.document.createElement("ul");
            ulItems.className = "list-unstyled small mb-0 text-muted";
            (p.items || []).forEach((it) => {
                const li = global.document.createElement("li");
                li.textContent = `• ${it.cantidad}x ${it.nombreProducto || it.id_prod} (${ui.formatCLP(it.subtotal)})`;
                ulItems.appendChild(li);
            });
            colDesc.appendChild(ulItems);

            if (p.pago && p.pago.receiptNumber) {
                const boletaDiv = global.document.createElement("div");
                boletaDiv.className = "small text-success mt-2 fw-semibold";
                boletaDiv.textContent = `Boleta: ${p.pago.receiptNumber}`;
                colDesc.appendChild(boletaDiv);
            }

            // Total y botón acción
            const colTotal = global.document.createElement("div");
            colTotal.className = "col-md-5 text-md-end d-flex flex-column align-items-md-end justify-content-center gap-2";

            const divTotal = global.document.createElement("div");
            const lblTotal = global.document.createElement("span");
            lblTotal.className = "text-muted small me-2";
            lblTotal.textContent = "Total:";
            const valTotal = global.document.createElement("span");
            valTotal.className = "h5 mb-0 fw-bold text-primary";
            valTotal.textContent = ui.formatCLP(p.total);
            divTotal.append(lblTotal, valTotal);

            const btnDetalle = global.document.createElement("button");
            btnDetalle.type = "button";
            btnDetalle.className = "btn btn-outline-primary btn-sm fw-bold";
            btnDetalle.textContent = "Ver Detalle Completo";
            btnDetalle.addEventListener("click", () => abrirDetallePedido(p.orderId));

            colTotal.append(divTotal, btnDetalle);
            bodyRow.append(colDesc, colTotal);

            card.append(headerRow, bodyRow);
            listaEl.appendChild(card);
        });
    }

    async function abrirDetallePedido(orderId) {
        if (!bsModalDetalle) initModals();
        modalDetalleTitulo.textContent = `Pedido ${orderId}`;
        modalDetalleCuerpo.replaceChildren();
        modalAcciones.replaceChildren();
        ui.renderLoading(modalDetalleCuerpo, "Obteniendo datos agregados (Orders + Inventory + Payments)...");
        bsModalDetalle.show();

        try {
            const res = await api.graphql(QUERY_PEDIDO_RESUMEN, { id: orderId });

            if (res.errors && res.errors.length > 0 && !res.data) {
                throw new Error(res.errors[0].message || "Error consultando detalle");
            }

            const p = res.data && res.data.pedidoResumen;
            if (!p) {
                throw new Error("Pedido no encontrado o no autorizado");
            }

            renderDetalleModal(p);

        } catch (err) {
            ui.renderError(modalDetalleCuerpo, err);
        }
    }

    function renderDetalleModal(p) {
        modalDetalleCuerpo.replaceChildren();

        const wrap = global.document.createElement("div");

        // Fila 1: Metadatos del Pedido
        const metaCard = global.document.createElement("div");
        metaCard.className = "bg-light p-3 rounded-3 mb-3";

        const r1 = global.document.createElement("div");
        r1.className = "d-flex justify-content-between align-items-center mb-2";
        const tId = global.document.createElement("span");
        tId.className = "fw-bold";
        tId.textContent = "Estado del Pedido:";
        r1.append(tId, getBadgeEstado(p.status));

        const r2 = global.document.createElement("div");
        r2.className = "d-flex justify-content-between text-muted small";
        r2.innerHTML = `<span>Fecha de Solicitud:</span><span>${new Date(p.createdAt).toLocaleString("es-CL")}</span>`;

        metaCard.append(r1, r2);
        wrap.appendChild(metaCard);

        // Fila 2: Ítems y Productos Agregados
        const titItems = global.document.createElement("h6");
        titItems.className = "fw-bold text-primary mb-2";
        titItems.textContent = "Artículos en el Pedido (Inventario Oficial)";
        wrap.appendChild(titItems);

        const listGroup = global.document.createElement("div");
        listGroup.className = "list-group mb-3";

        (p.items || []).forEach((it) => {
            const itemDiv = global.document.createElement("div");
            itemDiv.className = "list-group-item d-flex align-items-center gap-3 py-2";

            const img = global.document.createElement("img");
            img.style.width = "48px";
            img.style.height = "48px";
            img.style.objectFit = "cover";
            img.className = "rounded";
            ui.bindImageWithFallback(img, it.producto ? it.producto.imagen : "", it.nombreProducto);

            const divInfo = global.document.createElement("div");
            divInfo.className = "flex-grow-1";
            const pNombre = global.document.createElement("div");
            pNombre.className = "fw-semibold small";
            pNombre.textContent = it.nombreProducto || (it.producto ? it.producto.nombre : `Juguete #${it.id_prod}`);
            const pDet = global.document.createElement("div");
            pDet.className = "text-muted small";
            pDet.textContent = `${it.cantidad} unidad(es) a ${ui.formatCLP(it.precioUnitario)} c/u`;
            divInfo.append(pNombre, pDet);

            const pSub = global.document.createElement("strong");
            pSub.className = "text-primary small";
            pSub.textContent = ui.formatCLP(it.subtotal);

            itemDiv.append(img, divInfo, pSub);
            listGroup.appendChild(itemDiv);
        });

        wrap.appendChild(listGroup);

        // Fila 3: Información de Pago
        if (p.pago) {
            const payCard = global.document.createElement("div");
            payCard.className = "border border-success-subtle bg-success-subtle p-3 rounded-3 mb-3";

            const hPay = global.document.createElement("div");
            hPay.className = "fw-bold text-success-emphasis mb-2";
            hPay.textContent = "Comprobante de Pago Confirmado";

            const dBoleta = global.document.createElement("div");
            dBoleta.className = "small d-flex justify-content-between mb-1";
            dBoleta.innerHTML = `<span>Boleta Electrónica:</span><strong>${p.pago.receiptNumber || "-"}</strong>`;

            const dMetodo = global.document.createElement("div");
            dMetodo.className = "small d-flex justify-content-between mb-1";
            dMetodo.innerHTML = `<span>Medio Utilizado:</span><span>${p.pago.metodoPago}</span>`;

            const dPagoId = global.document.createElement("div");
            dPagoId.className = "small d-flex justify-content-between";
            dPagoId.innerHTML = `<span>ID Transacción:</span><code>${p.pago.paymentId}</code>`;

            payCard.append(hPay, dBoleta, dMetodo, dPagoId);
            wrap.appendChild(payCard);
        }

        // Fila 4: Total
        const totalDiv = global.document.createElement("div");
        totalDiv.className = "d-flex justify-content-between align-items-center pt-2 border-top";
        totalDiv.innerHTML = `<span class="h6 fw-bold mb-0">Total Pagado:</span><span class="h5 fw-bold text-primary mb-0">${ui.formatCLP(p.total)}</span>`;
        wrap.appendChild(totalDiv);

        modalDetalleCuerpo.appendChild(wrap);

        // Acciones disponibles según estado
        modalAcciones.replaceChildren();

        if (p.status === "PENDING_PAYMENT") {
            const btnPagar = global.document.createElement("a");
            btnPagar.href = `pago.php?order_id=${encodeURIComponent(p.orderId)}`;
            btnPagar.className = "btn btn-primary btn-sm fw-bold me-2";
            btnPagar.textContent = "💳 Pagar Pedido";

            const btnAnular = global.document.createElement("button");
            btnAnular.type = "button";
            btnAnular.className = "btn btn-outline-danger btn-sm fw-bold";
            btnAnular.textContent = "Anular Pedido";
            btnAnular.addEventListener("click", () => {
                bsModalDetalle.hide();
                abrirModalAnular(p.orderId);
            });

            modalAcciones.append(btnPagar, btnAnular);
        }
    }

    function abrirModalAnular(orderId) {
        if (!bsModalAnular) initModals();
        pedidoParaAnular = orderId;
        txtMotivo.value = "";
        alertaAnular.classList.add("d-none");
        btnConfirmarAnular.disabled = false;
        btnConfirmarAnular.textContent = "Confirmar Anulación";
        bsModalAnular.show();
    }

    btnConfirmarAnular.addEventListener("click", async function () {
        const motivo = txtMotivo.value.trim();
        if (motivo.length < 5) {
            alertaAnular.className = "alert alert-warning mb-3";
            alertaAnular.textContent = "Por favor ingresa un motivo de al menos 5 caracteres.";
            alertaAnular.classList.remove("d-none");
            return;
        }

        btnConfirmarAnular.disabled = true;
        btnConfirmarAnular.textContent = "Anulando en el servidor...";

        try {
            const res = await api.request(`/api/v1/orders/${encodeURIComponent(pedidoParaAnular)}/cancel`, {
                method: "POST",
                auth: "required",
                body: { motivo }
            });

            alertaAnular.className = "alert alert-success mb-3";
            alertaAnular.textContent = "Pedido anulado correctamente y stock liberado.";
            alertaAnular.classList.remove("d-none");

            global.setTimeout(async () => {
                bsModalAnular.hide();
                await cargarPedidos(paginaActual);
            }, 1000);

        } catch (err) {
            btnConfirmarAnular.disabled = false;
            btnConfirmarAnular.textContent = "Confirmar Anulación";
            alertaAnular.className = "alert alert-danger mb-3";
            alertaAnular.textContent = err.message || "No fue posible anular el pedido.";
            alertaAnular.classList.remove("d-none");
        }
    });

    btnRefrescar.addEventListener("click", () => cargarPedidos(paginaActual));

    global.document.addEventListener("DOMContentLoaded", initModals);
    cargarPedidos(1);

})(window);