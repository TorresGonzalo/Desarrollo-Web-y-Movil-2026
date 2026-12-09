(function (global) {
    "use strict";

    const api = global.HappyKidsApi;
    const form = global.document.getElementById("form-login");
    const emailInput = global.document.getElementById("login-email");
    const passInput = global.document.getElementById("login-password");
    const btnSubmit = global.document.getElementById("btn-login-submit");
    const alertBox = global.document.getElementById("login-alerta");

    const params = new URLSearchParams(global.location.search);
    const nextUrl = params.get("next") || "index.php";

    if (api.getSession()) {
        global.location.href = nextUrl;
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

        const email = emailInput.value.trim();
        const password = passInput.value;

        if (!email || !password) {
            mostrarAlerta("warning", "Por favor ingresa tu correo y contraseña.");
            return;
        }

        btnSubmit.disabled = true;
        btnSubmit.textContent = "Verificando...";

        try {
            const res = await api.request("/api/v1/auth/login", {
                method: "POST",
                auth: "none",
                body: { email, password }
            });

            api.saveLoginPayload(res.data);
            mostrarAlerta("success", "¡Inicio de sesión exitoso! Redirigiendo...");
            global.setTimeout(() => {
                global.location.href = nextUrl;
            }, 800);
        } catch (err) {
            btnSubmit.disabled = false;
            btnSubmit.textContent = "Ingresar";

            if (err.status === 401) {
                mostrarAlerta("danger", "Correo o contraseña incorrectos.", err.correlationId);
            } else if (err.status === 429) {
                mostrarAlerta(
                    "danger",
                    "Cuenta bloqueada temporalmente por exceso de intentos fallidos (15 min).",
                    err.correlationId
                );
            } else {
                mostrarAlerta("danger", err.message || "Error al iniciar sesión.", err.correlationId);
            }
        }
    });
})(window);