(function (global) {
    "use strict";

    const api = global.HappyKidsApi;
    const form = global.document.getElementById("form-registro");
    const btnSubmit = global.document.getElementById("btn-registro-submit");
    const alertBox = global.document.getElementById("registro-alerta");

    if (api.getSession()) {
        global.location.href = "index.php";
        return;
    }

    function mostrarAlerta(tipo, mensaje, correlationId) {
        alertBox.className = `alert alert-${tipo}`;
        alertBox.replaceChildren();

        const p = global.document.createElement("div");
        p.textContent = mensaje;
        alertBox.appendChild(p);

        if (correlationId) {
            const small = global.document.createElement("div");
            small.className = "small mt-1 text-muted";
            small.textContent = `Operación: ${correlationId}`;
            alertBox.appendChild(small);
        }

        alertBox.classList.remove("d-none");
    }

    form.addEventListener("submit", async function (e) {
        e.preventDefault();
        alertBox.classList.add("d-none");

        const nombre = global.document.getElementById("reg-nombre").value.trim();
        const email = global.document.getElementById("reg-email").value.trim();
        const password = global.document.getElementById("reg-password").value;
        const telefono = global.document.getElementById("reg-telefono").value.trim();
        const direccion = global.document.getElementById("reg-direccion").value.trim();
        const comuna = global.document.getElementById("reg-comuna").value.trim();
        const ciudad = global.document.getElementById("reg-ciudad").value.trim();
        const referencia = global.document.getElementById("reg-referencia").value.trim() || null;

        if (!nombre || !email || !password || !telefono || !direccion || !comuna || !ciudad) {
            mostrarAlerta("warning", "Por favor completa todos los campos requeridos.");
            return;
        }

        if (password.length < 8) {
            mostrarAlerta("warning", "La contraseña debe tener al menos 8 caracteres.");
            return;
        }

        btnSubmit.disabled = true;
        btnSubmit.textContent = "Registrando...";

        const payload = {
            nombre,
            email,
            password,
            telefono,
            direccion: { direccion, comuna, ciudad, referencia }
        };

        try {
            await api.request("/api/v1/clients/register", {
                method: "POST",
                auth: "none",
                body: payload
            });

            // Autenticación automática tras registro exitoso
            const loginRes = await api.request("/api/v1/auth/login", {
                method: "POST",
                auth: "none",
                body: { email, password }
            });
            api.saveLoginPayload(loginRes.data);

            mostrarAlerta("success", "¡Cuenta creada exitosamente! Bienvenido a Happy Kids.");
            global.setTimeout(() => {
                global.location.href = "juguetes.php";
            }, 1200);
        } catch (err) {
            btnSubmit.disabled = false;
            btnSubmit.textContent = "Registrarme y Comenzar";

            if (err.status === 409) {
                mostrarAlerta("danger", "Ya existe una cuenta con este correo electrónico.", err.correlationId);
            } else {
                mostrarAlerta("danger", err.message || "No fue posible completar el registro.", err.correlationId);
            }
        }
    });
})(window);