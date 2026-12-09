(function (global) {
    "use strict";

    const api = global.HappyKidsApi;
    const ui = global.HappyKidsUI;

    const params = new URLSearchParams(global.location.search);
    const orderId = (params.get("order_id") || "").trim();

    const estadoEl = global.document.getElementById("pago-estado");
    const contenidoEl = global.document.getElementById("pago-contenido");

    // Sección de Detalle del Pedido
    const pedIdEl = global.document.getElementById("pedido-id");
    const pedStatusEl = global.document.getElementById("pedido-status");
    const pedDirEl = global.document.getElementById("pedido-direccion");
    const pedItemsLista = global.document.getElementById("pedido-items-lista");
    const pedMontoTotal = global.document.getElementById("pedido-monto-total");

    // Fase 1: Iniciar Pago
    const boxIniciar = global.document.getElementById("box-iniciar-pago");
    const btnIniciar = global.document.getElementById("btn-iniciar-transaccion");
    const alertaInicio = global.document.getElementById("alerta-inicio-pago");

    // Fase 2: Simulador Sandbox
    const boxSbx = global.document.getElementById("box-simulador-sandbox");
    const sbxTxId = global.document.getElementById("sbx-tx-id");
    const sbxMonto = global.document.getElementById("sbx-monto");
    const sbxMetodo = global.document.getElementById("sbx-metodo");
    const btnSbxAprobar = global.document.getElementById("btn-sbx-aprobar");
    const btnSbxRechazar = global.document.getElementById("btn-sbx-rechazar");
    const alertaSbx = global.document.getElementById("alerta-sandbox");

    // Fase 3: Resultado Final
    const boxResultado = global.document.getElementById("box-resultado-final");
    const resIcono = global.document.getElementById("resultado-icono");
    const resTitulo = global.document.getElementById("resultado-titulo");
    const resMensaje = global.document.getElementById("resultado-mensaje");
    const compBox = global.document.getElementById("comprobante-box");
    const compBoleta = global.document.getElementById("comp-boleta");
    const compPagoId = global.document.getElementById("comp-pago-id");
    const compPedidoId = global.document.getElementById("comp-pedido-id");
    const compMonto = global.document.getElementById("comp-monto");
    const btnReintentar = global.document.getElementById("btn-reintentar-pago");

    let pedidoActual = null;
    let transaccionActual = null;
    let idempotencyKeyPago = null;

    if (!api.getSession()) {
        global.location.href = `login.php?next=pago.php?order_id=${encodeURIComponent(orderId)}`;
        return;
    }

    if (!orderId) {
        ui.renderError(estadoEl, { message: "No se proporcionó un identificador de pedido válido." });
        return;
    }

    function getIdempotencyKeyPago() {
        if (!idempotencyKeyPago) {
            idempotencyKeyPago = api.generateIdempotencyKey();
        }
        return idempotencyKeyPago;
    }

    function mostrarAlerta(contenedor, tipo, mensaje, correlationId) {
        contenedor.className = `alert alert-${tipo} mb-3`;
        contenedor.replaceChildren();

        const p = global.document.createElement("div");
        p.textContent = mensaje;
        contenedor.appendChild(p);

        if (correlationId) {
            const small = global.document.createElement("div");
            small.className = "small mt-1 text-muted";
            small.textContent = `Operación: ${correlationId}`;
            contenedor.appendChild(small);
        }

        contenedor.classList.remove("d-none");
    }

    function renderInfoPedido(pedido) {
        pedidoActual = pedido;
        pedIdEl.textContent = pedido.orderId;

        pedStatusEl.textContent = pedido.status;
        pedStatusEl.className = "badge " + (
            pedido.status === "PAID" ? "bg-success" :
            pedido.status === "PENDING_PAYMENT" ? "bg-warning text-dark" :
            pedido.status === "CANCELLED" ? "bg-danger" : "bg-info"
        );

        if (pedido.shippingDetails) {
            pedDirEl.textContent = `${pedido.shippingDetails.direccion}, ${pedido.shippingDetails.comuna || ""} - ${pedido.shippingDetails.ciudad}`;
        } else {
            pedDirEl.textContent = "Dirección registrada";
        }

        pedItemsLista.replaceChildren();
        (pedido.items || []).forEach((it) => {
            const li = global.document.createElement("li");
            li.className = "list-group-item d-flex justify-content-between align-items-center px-0";

            const divInfo = global.document.createElement("div");
            const spanNombre = global.document.createElement("span");
            spanNombre.className = "fw-semibold";
            spanNombre.textContent = it.nombre || it.nombreProducto || `Juguete #${it.id_prod}`;

            const spanDetalle = global.document.createElement("span");
            spanDetalle.className = "text-muted d-block small";
            spanDetalle.textContent = `${it.cantidad} x ${ui.formatCLP(it.precioUnitario)}`;

            divInfo.append(spanNombre, spanDetalle);

            const strongSub = global.document.createElement("strong");
            strongSub.textContent = ui.formatCLP(it.subtotal);

            li.append(divInfo, strongSub);
            pedItemsLista.appendChild(li);
        });

        pedMontoTotal.textContent = ui.formatCLP(pedido.total);

        // Si el pedido ya está pagado en backend, mostrar resultado directamente
        if (pedido.status === "PAID") {
            mostrarPantallaResultado({
                aprobado: true,
                pedidoId: pedido.orderId,
                monto: pedido.total,
                mensaje: "Este pedido ya fue pagado previamente y se encuentra confirmado."
            });
            return;
        }

        // Si el pedido fue cancelado o expiró la reserva
        if (pedido.status === "CANCELLED") {
            mostrarPantallaResultado({
                aprobado: false,
                pedidoId: pedido.orderId,
                titulo: "Pedido Anulado o Reserva Vencida",
                mensaje: `El pedido no puede ser pagado porque se encuentra anulado (${pedido.cancellationReason || "Plazo expirado"}).`
            });
            return;
        }

        boxIniciar.classList.remove("d-none");
    }

    async function cargarPedido() {
        ui.renderLoading(estadoEl, "Cargando datos oficiales del pedido...");
        contenidoEl.classList.add("d-none");

        try {
            const res = await api.request(`/api/v1/orders/${encodeURIComponent(orderId)}`, {
                auth: "required"
            });
            estadoEl.replaceChildren();
            contenidoEl.classList.remove("d-none");
            renderInfoPedido(res.data);
        } catch (err) {
            estadoEl.replaceChildren();
            if (err.status === 403) {
                ui.renderError(estadoEl, {
                    message: "No tienes permiso para acceder a este pedido (pertenece a otra cuenta).",
                    correlationId: err.correlationId
                });
            } else if (err.status === 404) {
                ui.renderError(estadoEl, {
                    message: `El pedido '${orderId}' no existe en el sistema.`,
                    correlationId: err.correlationId
                });
            } else {
                ui.renderError(estadoEl, err, cargarPedido);
            }
        }
    }

    // Fase 1: Iniciar Transacción con payments_service
    btnIniciar.addEventListener("click", async function () {
        alertaInicio.classList.add("d-none");
        const metodo = global.document.querySelector('input[name="metodoPago"]:checked').value;

        btnIniciar.disabled = true;
        btnIniciar.textContent = "Conectando con pasarela...";

        try {
            const res = await api.request("/api/v1/payments", {
                method: "POST",
                auth: "required",
                idempotencyKey: getIdempotencyKeyPago(),
                body: {
                    orderId: pedidoActual.orderId,
                    metodoPago: metodo
                }
            });

            transaccionActual = res.data;

            // Transición a la vista del simulador sandbox
            boxIniciar.classList.add("d-none");
            sbxTxId.textContent = transaccionActual.providerTxId || transaccionActual.providerToken;
            sbxMonto.textContent = ui.formatCLP(transaccionActual.monto);
            sbxMetodo.textContent = transaccionActual.metodoPago;
            boxSbx.classList.remove("d-none");

        } catch (err) {
            btnIniciar.disabled = false;
            btnIniciar.textContent = "Conectar con Pasarela de Pago";

            if (err.status === 409 && err.code === "ORDER_ALREADY_PAID") {
                mostrarAlerta(alertaInicio, "info", "El pedido ya cuenta con un pago aprobado en el sistema.", err.correlationId);
                await cargarPedido();
            } else {
                mostrarAlerta(alertaInicio, "danger", err.message || "No fue posible iniciar el pago.", err.correlationId);
            }
        }
    });

    // Fase 2: Simulación en Sandbox (Aprobar / Rechazar)
    async function resolverEnSandbox(accion) {
        alertaSbx.classList.add("d-none");
        btnSbxAprobar.disabled = true;
        btnSbxRechazar.disabled = true;

        const token = transaccionActual.providerToken;
        ui.renderLoading(alertaSbx, "Procesando respuesta en pasarela y emitiendo webhook seguro...");
        alertaSbx.classList.remove("d-none");

        try {
            // Invoca al endpoint del sandbox externo (puerto 8090)
            const sbxRes = await api.sandboxRequest(`/transactions/${encodeURIComponent(token)}/${accion}`, {
                method: "POST"
            });

            // El sandbox devuelve el estado del webhook disparado hacia el API Gateway
            if (sbxRes.data.webhookStatus !== 200) {
                throw new Error("El API Gateway rechazó la firma del webhook (" + sbxRes.data.webhookStatus + ")");
            }

            // Esperar brevemente a que el worker/outbox asegure la transición
            await new Promise((r) => setTimeout(r, 800));

            // Consultar estado final oficial en el backend
            await verificarEstadoFinalPago(transaccionActual.paymentId);

        } catch (err) {
            btnSbxAprobar.disabled = false;
            btnSbxRechazar.disabled = false;
            mostrarAlerta(alertaSbx, "danger", "Fallo al comunicar con la pasarela: " + (err.message || "Error"), err.correlationId);
        }
    }

    btnSbxAprobar.addEventListener("click", () => resolverEnSandbox("approve"));
    btnSbxRechazar.addEventListener("click", () => resolverEnSandbox("reject"));

    // Sondeo de confirmación oficial contra payments_service con reintentos
    async function verificarEstadoFinalPago(paymentId, intento = 1, maxIntentos = 5) {
        try {
            const res = await api.request(`/api/v1/payments/${encodeURIComponent(paymentId)}`, {
                auth: "required"
            });
            const pago = res.data;

            if (pago.status === "PAID") {
                boxSbx.classList.add("d-none");
                mostrarPantallaResultado({
                    aprobado: true,
                    pedidoId: pago.orderId,
                    paymentId: pago.paymentId,
                    monto: pago.monto,
                    receiptNumber: pago.receiptNumber,
                    mensaje: "¡Tu pago ha sido aprobado exitosamente! Hemos confirmado tu pedido y reservado los juguetes."
                });
                return;
            }

            if (pago.status === "REJECTED") {
                boxSbx.classList.add("d-none");
                mostrarPantallaResultado({
                    aprobado: false,
                    pedidoId: pago.orderId,
                    paymentId: pago.paymentId,
                    titulo: "Pago Rechazado por la Pasarela",
                    mensaje: "La transacción fue rechazada en el entorno de pruebas. Tu pedido continúa pendiente."
                });
                return;
            }

            // Si aún está PENDING y quedan intentos, esperar y reintentar (espera procesamiento del webhook)
            if (pago.status === "PENDING" && intento < maxIntentos) {
                ui.renderLoading(alertaSbx, `Confirmando boleta con el servidor (intento ${intento} de ${maxIntentos})...`);
                await new Promise((r) => setTimeout(r, 1200));
                return await verificarEstadoFinalPago(paymentId, intento + 1, maxIntentos);
            }

            boxSbx.classList.add("d-none");
            mostrarPantallaResultado({
                aprobado: false,
                pedidoId: pago.orderId,
                paymentId: pago.paymentId,
                titulo: "Transacción Pendiente",
                mensaje: "El pago fue enviado pero aún no se confirma el comprobante. Puedes verificar en Mis Pedidos."
            });

        } catch (err) {
            boxSbx.classList.add("d-none");
            mostrarAlerta(alertaInicio, "warning", "Pago procesado pero no se pudo consultar el estado final: " + err.message);
        }
    }

    function mostrarPantallaResultado({ aprobado, pedidoId, paymentId, monto, receiptNumber, titulo, mensaje }) {
        boxIniciar.classList.add("d-none");
        boxSbx.classList.add("d-none");
        boxResultado.classList.remove("d-none");

        if (aprobado) {
            resIcono.textContent = "🎉";
            resTitulo.textContent = titulo || "¡Pago Confirmado!";
            resTitulo.className = "fw-bold mb-2 text-success";
            resMensaje.textContent = mensaje || "Transacción completada exitosamente.";

            compBoleta.textContent = receiptNumber || "HK-CONFIRMADO";
            compPagoId.textContent = paymentId || "-";
            compPedidoId.textContent = pedidoId;
            compMonto.textContent = ui.formatCLP(monto || pedidoActual.total);
            compBox.classList.remove("d-none");
            btnReintentar.classList.add("d-none");
        } else {
            resIcono.textContent = "❌";
            resTitulo.textContent = titulo || "Pago No Completado";
            resTitulo.className = "fw-bold mb-2 text-danger";
            resMensaje.textContent = mensaje || "La operación no fue aprobada.";
            compBox.classList.add("d-none");

            btnReintentar.classList.remove("d-none");
            btnReintentar.onclick = function () {
                idempotencyKeyPago = null; // Nuevo intento con nueva idempotency key
                boxResultado.classList.add("d-none");
                boxIniciar.classList.remove("d-none");
                btnIniciar.disabled = false;
                btnIniciar.textContent = "Conectar con Pasarela de Pago";
            };
        }
    }

    cargarPedido();
})(window);