(function (global) {
    "use strict";

    const api = global.HappyKidsApi;
    const ui = global.HappyKidsUI;

    const estadoEl = global.document.getElementById("perfil-estado");
    const contenidoEl = global.document.getElementById("perfil-contenido");
    const listaDirEl = global.document.getElementById("lista-direcciones");
    const formDir = global.document.getElementById("form-nueva-direccion");
    const btnGuardarDir = global.document.getElementById("btn-guardar-dir");

    if (!api.getSession()) {
        global.location.href = "login.php?next=perfil.php";
        return;
    }

    async function cargarPerfil() {
        ui.renderLoading(estadoEl, "Obteniendo datos de tu perfil...");
        contenidoEl.classList.add("d-none");

        try {
            const res = await api.request("/api/v1/clients/me", { auth: "required" });
            const data = res.data;

            estadoEl.replaceChildren();

            global.document.getElementById("perfil-nombre").textContent = data.nombre;
            global.document.getElementById("perfil-email").textContent = data.email;
            global.document.getElementById("perfil-telefono").textContent = data.telefono;
            global.document.getElementById("perfil-status").textContent = data.status || "ACTIVE";

            renderDirecciones(data.direcciones || []);
            contenidoEl.classList.remove("d-none");
        } catch (err) {
            ui.renderError(estadoEl, err, cargarPerfil);
        }
    }

    function renderDirecciones(direcciones) {
        listaDirEl.replaceChildren();

        if (direcciones.length === 0) {
            const col = global.document.createElement("div");
            col.className = "col-12 text-muted fst-italic";
            col.textContent = "No tienes direcciones registradas.";
            listaDirEl.appendChild(col);
            return;
        }

        direcciones.forEach((dir) => {
            const col = global.document.createElement("div");
            col.className = "col-md-6";

            const card = global.document.createElement("div");
            card.className = "card h-100 p-3 border rounded-3 bg-white";

            const top = global.document.createElement("div");
            top.className = "d-flex justify-content-between align-items-start mb-2";

            const calle = global.document.createElement("strong");
            calle.textContent = dir.direccion;
            top.appendChild(calle);

            if (dir.isDefault) {
                const b = global.document.createElement("span");
                b.className = "badge bg-primary-subtle text-primary-emphasis";
                b.textContent = "Predeterminada";
                top.appendChild(b);
            }

            const pLugar = global.document.createElement("p");
            pLugar.className = "small text-muted mb-1";
            pLugar.textContent = `${dir.comuna}, ${dir.ciudad}`;

            card.append(top, pLugar);

            if (dir.referencia) {
                const pRef = global.document.createElement("p");
                pRef.className = "small fst-italic text-secondary mb-0";
                pRef.textContent = `Ref: ${dir.referencia}`;
                card.appendChild(pRef);
            }

            col.appendChild(card);
            listaDirEl.appendChild(col);
        });
    }

    formDir.addEventListener("submit", async function (e) {
        e.preventDefault();
        btnGuardarDir.disabled = true;
        btnGuardarDir.textContent = "Guardando...";

        const direccion = global.document.getElementById("nueva-calle").value.trim();
        const comuna = global.document.getElementById("nueva-comuna").value.trim();
        const ciudad = global.document.getElementById("nueva-ciudad").value.trim();
        const referencia = global.document.getElementById("nueva-ref").value.trim() || null;

        try {
            await api.request("/api/v1/clients/me/addresses", {
                method: "POST",
                auth: "required",
                body: { direccion, comuna, ciudad, referencia }
            });
            formDir.reset();
            const collapseEl = global.document.getElementById("box-nueva-direccion");
            if (global.bootstrap && global.bootstrap.Collapse) {
                const bsCollapse = global.bootstrap.Collapse.getInstance(collapseEl);
                if (bsCollapse) bsCollapse.hide();
            }
            await cargarPerfil();
        } catch (err) {
            global.alert(err.message || "No fue posible guardar la dirección.");
        } finally {
            btnGuardarDir.disabled = false;
            btnGuardarDir.textContent = "Guardar Dirección";
        }
    });

    cargarPerfil();
})(window);