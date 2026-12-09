(function (global) {
    "use strict";

    const api = global.HappyKidsApi;
    const ui = global.HappyKidsUI;

    const alertaGlobal = global.document.getElementById("admin-alerta-global");
    const bloqueadoEl = global.document.getElementById("admin-bloqueado");
    const panelEl = global.document.getElementById("admin-panel");

    // Pestaña Inventario
    const invEstado = global.document.getElementById("inventario-estado");
    const tbodyJuguetes = global.document.getElementById("tabla-juguetes-cuerpo");
    const btnNuevoJuguete = global.document.getElementById("btn-nuevo-juguete");
    const formJuguete = global.document.getElementById("form-juguete");
    const btnGuardarJuguete = global.document.getElementById("btn-guardar-juguete");
    const alertaModalJuguete = global.document.getElementById("modal-juguete-alerta");

    // Pestaña Clientes
    const clientesEstado = global.document.getElementById("clientes-estado");
    const tbodyClientes = global.document.getElementById("tabla-clientes-cuerpo");

    // Pestaña Staff
    const staffEstado = global.document.getElementById("staff-estado");
    const tbodyStaff = global.document.getElementById("tabla-staff-cuerpo");
    const formStaff = global.document.getElementById("form-staff");
    const btnGuardarStaff = global.document.getElementById("btn-guardar-staff");
    const alertaModalStaff = global.document.getElementById("modal-staff-alerta");

    // Pestaña Barrido
    const btnBarrido = global.document.getElementById("btn-ejecutar-barrido");
    const resBarrido = global.document.getElementById("resultado-barrido");

    let bsModalJuguete = null;
    let bsModalStaff = null;
    let cacheJuguetes = new Map();

    function initModals() {
        if (global.bootstrap && global.bootstrap.Modal) {
            bsModalJuguete = new global.bootstrap.Modal(global.document.getElementById("modal-juguete"));
            bsModalStaff = new global.bootstrap.Modal(global.document.getElementById("modal-staff"));
        }
    }

    // 1. Verificación de Rol ADMIN (Doble frontera: cliente + backend)
    function verificarAutorizacion() {
        const session = api.getSession();
        if (!session || !api.hasRole("ADMIN")) {
            panelEl.classList.add("d-none");
            bloqueadoEl.classList.remove("d-none");
            return false;
        }
        bloqueadoEl.classList.add("d-none");
        panelEl.classList.remove("d-none");
        return true;
    }

    // 2. Cargar Catálogo Completo (HK-R01 con include_inactive)
    async function cargarInventario() {
        ui.renderLoading(invEstado, "Cargando catálogo oficial desde inventory_service...");
        tbodyJuguetes.replaceChildren();

        try {
            const res = await api.request("/api/v1/inventory/products?include_inactive=true&size=50", {
                auth: "required"
            });
            const productos = Array.isArray(res.data) ? res.data : [];
            cacheJuguetes.clear();
            productos.forEach((p) => cacheJuguetes.set(String(p.id_prod), p));

            invEstado.replaceChildren();
            renderTablaInventario(productos);
        } catch (err) {
            ui.renderError(invEstado, err, cargarInventario);
        }
    }

    function renderTablaInventario(productos) {
        tbodyJuguetes.replaceChildren();

        productos.forEach((p) => {
            const tr = global.document.createElement("tr");

            const tdId = global.document.createElement("td");
            tdId.innerHTML = `<code>${p.id_prod}</code>`;

            const tdNombre = global.document.createElement("td");
            tdNombre.className = "fw-semibold";
            tdNombre.textContent = p.nombre;

            const tdCat = global.document.createElement("td");
            tdCat.textContent = p.categoria;

            const tdPrecio = global.document.createElement("td");
            tdPrecio.textContent = ui.formatCLP(p.precio);

            const tdStock = global.document.createElement("td");
            const disp = Number(p.stockDisponible ?? p.stock ?? 0);
            tdStock.innerHTML = `<strong>${disp}</strong> <span class="text-muted small">unidades</span>`;

            const tdEstado = global.document.createElement("td");
            tdEstado.innerHTML = p.activo
                ? '<span class="badge bg-success">Activo</span>'
                : '<span class="badge bg-secondary">Inactivo</span>';

            const tdAcciones = global.document.createElement("td");
            tdAcciones.className = "text-end";

            const btnEdit = global.document.createElement("button");
            btnEdit.type = "button";
            btnEdit.className = "btn btn-sm btn-outline-primary fw-bold";
            btnEdit.textContent = "Editar / Stock";
            btnEdit.addEventListener("click", () => abrirModalEditar(p.id_prod));

            tdAcciones.appendChild(btnEdit);
            tr.append(tdId, tdNombre, tdCat, tdPrecio, tdStock, tdEstado, tdAcciones);
            tbodyJuguetes.appendChild(tr);
        });
    }

    function abrirModalCrear() {
        global.document.getElementById("modal-juguete-titulo").textContent = "Nuevo Juguete Didáctico";
        global.document.getElementById("juguete-modo").value = "crear";
        global.document.getElementById("juguete-id").disabled = false;
        formJuguete.reset();
        global.document.getElementById("juguete-activo").checked = true;
        alertaModalJuguete.classList.add("d-none");
    }

    function abrirModalEditar(idProd) {
        const prod = cacheJuguetes.get(String(idProd));
        if (!prod) return;

        global.document.getElementById("modal-juguete-titulo").textContent = `Editar Juguete (${prod.id_prod})`;
        global.document.getElementById("juguete-modo").value = "editar";
        const inputId = global.document.getElementById("juguete-id");
        inputId.value = prod.id_prod;
        inputId.disabled = true;

        global.document.getElementById("juguete-nombre").value = prod.nombre;
        global.document.getElementById("juguete-precio").value = prod.precio;
        global.document.getElementById("juguete-stock").value = prod.stockFisico !== undefined ? prod.stockFisico : prod.stock;
        global.document.getElementById("juguete-categoria").value = prod.categoria || "Puzzles";
        global.document.getElementById("juguete-edad").value = prod.edadRecomendada || "3+ años";
        global.document.getElementById("juguete-imagen").value = prod.imagen || "";
        global.document.getElementById("juguete-detalles").value = prod.detalles || "";
        global.document.getElementById("juguete-activo").checked = prod.activo !== false;

        alertaModalJuguete.classList.add("d-none");
        if (!bsModalJuguete) initModals();
        bsModalJuguete.show();
    }

    btnGuardarJuguete.addEventListener("click", async function () {
        alertaModalJuguete.classList.add("d-none");

        const modo = global.document.getElementById("juguete-modo").value;
        const idProd = global.document.getElementById("juguete-id").value.trim();
        const nombre = global.document.getElementById("juguete-nombre").value.trim();
        const precio = Number(global.document.getElementById("juguete-precio").value);
        const stockFisico = Number(global.document.getElementById("juguete-stock").value);
        const categoria = global.document.getElementById("juguete-categoria").value;
        const edadRecomendada = global.document.getElementById("juguete-edad").value.trim() || "3+ años";
        const imagen = global.document.getElementById("juguete-imagen").value.trim() || "img/bloques-creativos.webp";
        const detalles = global.document.getElementById("juguete-detalles").value.trim();
        const activo = global.document.getElementById("juguete-activo").checked;

        if (!nombre || isNaN(precio) || isNaN(stockFisico) || precio <= 0) {
            alertaModalJuguete.className = "alert alert-warning";
            alertaModalJuguete.textContent = "Por favor completa el nombre, precio y stock físico válido.";
            alertaModalJuguete.classList.remove("d-none");
            return;
        }

        const payload = {
            nombre,
            precio,
            stockFisico,
            categoria,
            edadRecomendada,
            imagen,
            detalles,
            activo
        };
        if (idProd) payload.id_prod = idProd;

        btnGuardarJuguete.disabled = true;
        btnGuardarJuguete.textContent = "Guardando en servidor...";

        try {
            if (modo === "crear") {
                await api.request("/api/v1/inventory/products", {
                    method: "POST",
                    auth: "required",
                    body: payload
                });
            } else {
                await api.request(`/api/v1/inventory/products/${encodeURIComponent(idProd)}`, {
                    method: "PUT",
                    auth: "required",
                    body: payload
                });
            }

            bsModalJuguete.hide();
            await cargarInventario();
        } catch (err) {
            alertaModalJuguete.className = "alert alert-danger";
            alertaModalJuguete.textContent = err.message || "Error al guardar el producto.";
            alertaModalJuguete.classList.remove("d-none");
        } finally {
            btnGuardarJuguete.disabled = false;
            btnGuardarJuguete.textContent = "Guardar Producto";
        }
    });

    btnNuevoJuguete.addEventListener("click", abrirModalCrear);

    // 3. Cargar Clientes (HK-R15) y Cambiar Estado (HK-R17)
    async function cargarClientes() {
        ui.renderLoading(clientesEstado, "Consultando clientes registrados...");
        tbodyClientes.replaceChildren();

        try {
            const res = await api.request("/api/v1/clients?page=1&size=50", { auth: "required" });
            const items = res.data.items || [];
            clientesEstado.replaceChildren();
            renderTablaClientes(items);
        } catch (err) {
            ui.renderError(clientesEstado, err, cargarClientes);
        }
    }

    function renderTablaClientes(clientes) {
        tbodyClientes.replaceChildren();

        clientes.forEach((cli) => {
            const tr = global.document.createElement("tr");

            const tdId = global.document.createElement("td");
            tdId.innerHTML = `<code class="small">${cli.clientId}</code>`;

            const tdNombre = global.document.createElement("td");
            tdNombre.className = "fw-semibold";
            tdNombre.textContent = cli.nombre;

            const tdEmail = global.document.createElement("td");
            tdEmail.textContent = cli.email;

            const tdTel = global.document.createElement("td");
            tdTel.textContent = cli.telefonoEnmascarado || "****";

            const tdStatus = global.document.createElement("td");
            tdStatus.innerHTML = cli.status === "ACTIVE"
                ? '<span class="badge bg-success">Activo</span>'
                : '<span class="badge bg-danger">Deshabilitado</span>';

            const tdAccion = global.document.createElement("td");
            tdAccion.className = "text-end";

            const btnStatus = global.document.createElement("button");
            btnStatus.type = "button";
            const esActivo = cli.status === "ACTIVE";
            btnStatus.className = esActivo ? "btn btn-sm btn-outline-danger" : "btn btn-sm btn-outline-success";
            btnStatus.textContent = esActivo ? "Deshabilitar" : "Reactivar";
            btnStatus.addEventListener("click", () => toggleEstadoCliente(cli.clientId, esActivo ? "DISABLED" : "ACTIVE"));

            tdAccion.appendChild(btnStatus);
            tr.append(tdId, tdNombre, tdEmail, tdTel, tdStatus, tdAccion);
            tbodyClientes.appendChild(tr);
        });
    }

    async function toggleEstadoCliente(clientId, nuevoEstado) {
        if (!global.confirm(`¿Confirmas cambiar el estado del cliente a ${nuevoEstado}?`)) return;

        try {
            await api.request(`/api/v1/clients/${encodeURIComponent(clientId)}/status`, {
                method: "PATCH",
                auth: "required",
                body: { status: nuevoEstado }
            });
            await cargarClientes();
        } catch (err) {
            global.alert("Error al actualizar estado del cliente: " + err.message);
        }
    }

    // 4. Cargar Personal (HK-R09) y Crear Staff (HK-R10)
    async function cargarStaff() {
        ui.renderLoading(staffEstado, "Consultando personal autorizado...");
        tbodyStaff.replaceChildren();

        try {
            const res = await api.request("/api/v1/users", { auth: "required" });
            const usuarios = res.data.items || [];
            staffEstado.replaceChildren();
            renderTablaStaff(usuarios);
        } catch (err) {
            ui.renderError(staffEstado, err, cargarStaff);
        }
    }

    function renderTablaStaff(usuarios) {
        tbodyStaff.replaceChildren();

        usuarios.forEach((u) => {
            const tr = global.document.createElement("tr");

            const tdNom = global.document.createElement("td");
            tdNom.className = "fw-semibold";
            tdNom.textContent = u.nombre;

            const tdMail = global.document.createElement("td");
            tdMail.textContent = u.email;

            const tdRol = global.document.createElement("td");
            const rolesStr = (u.roles || []).join(", ");
            tdRol.innerHTML = `<span class="badge ${rolesStr.includes("ADMIN") ? "bg-primary" : "bg-info text-dark"}">${rolesStr}</span>`;

            const tdStatus = global.document.createElement("td");
            tdStatus.innerHTML = u.status === "ACTIVE"
                ? '<span class="badge bg-success">Activo</span>'
                : '<span class="badge bg-secondary">Inactivo</span>';

            tr.append(tdNom, tdMail, tdRol, tdStatus);
            tbodyStaff.appendChild(tr);
        });
    }

    btnGuardarStaff.addEventListener("click", async function () {
        alertaModalStaff.classList.add("d-none");

        const nombre = global.document.getElementById("staff-nombre").value.trim();
        const email = global.document.getElementById("staff-email").value.trim();
        const password = global.document.getElementById("staff-pass").value;
        const role = global.document.getElementById("staff-rol").value;

        if (!nombre || !email || password.length < 8) {
            alertaModalStaff.className = "alert alert-warning";
            alertaModalStaff.textContent = "Completa todos los campos (contraseña mín. 8 caracteres).";
            alertaModalStaff.classList.remove("d-none");
            return;
        }

        btnGuardarStaff.disabled = true;
        btnGuardarStaff.textContent = "Creando cuenta...";

        try {
            await api.request("/api/v1/users", {
                method: "POST",
                auth: "required",
                body: { nombre, email, password, role }
            });
            formStaff.reset();
            bsModalStaff.hide();
            await cargarStaff();
        } catch (err) {
            alertaModalStaff.className = "alert alert-danger";
            alertaModalStaff.textContent = err.message || "Error al crear usuario de personal.";
            alertaModalStaff.classList.remove("d-none");
        } finally {
            btnGuardarStaff.disabled = false;
            btnGuardarStaff.textContent = "Crear Usuario";
        }
    });

    // 5. Herramienta de Barrido de Reservas (HK-R05)
    btnBarrido.addEventListener("click", async function () {
        btnBarrido.disabled = true;
        btnBarrido.textContent = "Ejecutando barrido en inventory_service...";
        resBarrido.classList.add("d-none");

        try {
            const res = await api.request("/api/v1/inventory/reservations/expire", {
                method: "POST",
                auth: "required"
            });
            const data = res.data;
            resBarrido.className = "alert alert-info mt-3";
            resBarrido.innerHTML = `
                <strong>Barrido completado exitosamente:</strong>
                <div>Reservas vencidas liberadas: <strong>${data.expiredCount}</strong></div>
                ${data.expiredOrderIds && data.expiredOrderIds.length > 0 ? `<div class="small text-muted mt-1">Órdenes anuladas por expiración: <code>${data.expiredOrderIds.join(", ")}</code></div>` : ""}
            `;
            resBarrido.classList.remove("d-none");
            await cargarInventario();
        } catch (err) {
            resBarrido.className = "alert alert-danger mt-3";
            resBarrido.textContent = "Error al ejecutar barrido: " + err.message;
            resBarrido.classList.remove("d-none");
        } finally {
            btnBarrido.disabled = false;
            btnBarrido.textContent = "🧹 Ejecutar Barrido de Reservas Vencidas Ahora";
        }
    });

    // Carga perezosa por pestaña
    global.document.getElementById("tab-clientes-btn").addEventListener("click", cargarClientes);
    global.document.getElementById("tab-staff-btn").addEventListener("click", cargarStaff);

    global.document.addEventListener("DOMContentLoaded", function () {
        initModals();
        if (verificarAutorizacion()) {
            cargarInventario();
        }
    });

})(window);