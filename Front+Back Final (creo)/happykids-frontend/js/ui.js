(function (global) {
    "use strict";

    const CFG = global.HappyKidsConfig;
    if (!CFG) {
        throw new Error("HappyKidsConfig debe cargarse antes de ui.js");
    }

    const FALLBACK_CATEGORIES = [
        "Peluches",
        "Puzzles",
        "Construcción",
        "Educativos",
        "Manualidades",
        "Juegos de mesa"
    ];

    function formatCLP(amount) {
        return "$" + Math.round(Number(amount) || 0).toLocaleString("es-CL");
    }

    function createPlaceholderSvg(label) {
        const safeText = String(label || "Happy Kids").slice(0, 26).replace(/[<>&"']/g, "");
        const svg =
            `<svg xmlns="http://www.w3.org/2000/svg" width="600" height="400" viewBox="0 0 600 400">` +
            `<rect width="600" height="400" fill="#F8F7FA"/>` +
            `<rect x="20" y="20" width="560" height="360" rx="18" fill="#FFFFFF" stroke="#7F0BB1" stroke-width="4"/>` +
            `<text x="300" y="185" text-anchor="middle" font-family="Arial, sans-serif" font-size="24" font-weight="bold" fill="#7F0BB1">HAPPY KIDS</text>` +
            `<text x="300" y="225" text-anchor="middle" font-family="Arial, sans-serif" font-size="18" fill="#555555">${safeText}</text>` +
            `</svg>`;
        return "data:image/svg+xml;charset=UTF-8," + encodeURIComponent(svg);
    }

    function bindImageWithFallback(imgEl, src, altText) {
        imgEl.alt = altText || "Juguete Happy Kids";
        const fallback = createPlaceholderSvg(altText);
        let handled = false;
        imgEl.addEventListener("error", function () {
            if (handled) return;
            handled = true;
            imgEl.src = fallback;
        });
        imgEl.src = src && String(src).trim() ? src : fallback;
    }

    function getCart() {
        try {
            const raw = global.localStorage.getItem(CFG.CART_STORAGE_KEY);
            if (!raw) return [];
            const arr = JSON.parse(raw);
            if (!Array.isArray(arr)) return [];
            return arr
                .map((item) => {
                    const idProd = item && (item.id_prod !== undefined ? item.id_prod : item.id);
                    const qty = Number(item && item.cantidad);
                    if (!idProd || !Number.isFinite(qty) || qty <= 0) return null;
                    return { id_prod: String(idProd), cantidad: Math.floor(qty) };
                })
                .filter(Boolean);
        } catch (_err) {
            return [];
        }
    }

    function saveCart(items) {
        const normalized = (Array.isArray(items) ? items : [])
            .filter((it) => it && it.id_prod && Number(it.cantidad) > 0)
            .map((it) => ({ id_prod: String(it.id_prod), cantidad: Math.floor(Number(it.cantidad)) }));
        global.localStorage.setItem(CFG.CART_STORAGE_KEY, JSON.stringify(normalized));
        updateCartBadge();
        return normalized;
    }

    function updateCartBadge() {
        const badge = global.document.getElementById("nav-carrito-badge");
        if (!badge) return;
        const totalQty = getCart().reduce((acc, item) => acc + item.cantidad, 0);
        badge.textContent = String(totalQty);
        if (totalQty > 0) {
            badge.classList.remove("d-none");
        } else {
            badge.classList.add("d-none");
        }
    }

    function renderLoading(container, message = "Cargando...") {
        container.replaceChildren();
        const wrap = global.document.createElement("div");
        wrap.className = "text-center py-4";

        const spinner = global.document.createElement("div");
        spinner.className = "spinner-border text-primary";
        spinner.setAttribute("role", "status");

        const p = global.document.createElement("p");
        p.className = "mt-2 text-muted mb-0";
        p.textContent = message;

        wrap.append(spinner, p);
        container.appendChild(wrap);
    }

    function renderError(container, error, onRetry) {
        container.replaceChildren();
        const alert = global.document.createElement("div");
        alert.className = "alert alert-danger d-flex flex-column flex-md-row justify-content-between align-items-md-center gap-3";
        alert.setAttribute("role", "alert");

        const textBox = global.document.createElement("div");
        const title = global.document.createElement("strong");
        title.textContent = "No fue posible completar la operación. ";
        const msg = global.document.createElement("span");
        msg.textContent = (error && error.message) || "Error inesperado.";
        textBox.append(title, msg);

        if (error && error.correlationId) {
            const meta = global.document.createElement("div");
            meta.className = "small text-muted mt-1";
            meta.textContent = `Referencia de operación: ${error.correlationId}`;
            textBox.appendChild(meta);
        }

        alert.appendChild(textBox);

        if (typeof onRetry === "function") {
            const btn = global.document.createElement("button");
            btn.type = "button";
            btn.className = "btn btn-outline-danger btn-sm flex-shrink-0";
            btn.textContent = "Reintentar";
            btn.addEventListener("click", onRetry);
            alert.appendChild(btn);
        }

        container.appendChild(alert);
    }

    function buildProductCard(producto, options = {}) {
        const colClass = options.colClass || "col-md-6 col-lg-4";
        const col = global.document.createElement("div");
        col.className = colClass;

        const article = global.document.createElement("article");
        article.className = "card producto-card h-100";

        const img = global.document.createElement("img");
        img.className = "card-img-top";
        bindImageWithFallback(img, producto.imagen, producto.nombre);

        const body = global.document.createElement("div");
        body.className = "card-body text-center d-flex flex-column";

        const cat = global.document.createElement("span");
        cat.className = "producto-categoria";
        cat.textContent = producto.categoria || "Juguete";

        const title = global.document.createElement("h3");
        title.className = "card-title h5";
        title.textContent = producto.nombre;

        const desc = global.document.createElement("p");
        desc.className = options.showDetails ? "card-text" : "producto-edad mb-2";
        if (options.showDetails) {
            desc.textContent = producto.detalles || `Edad recomendada: ${producto.edadRecomendada || "3+ años"}`;
        } else {
            desc.textContent = `Edad recomendada: ${producto.edadRecomendada || "3+ años"}`;
        }

        const stockBadge = global.document.createElement("span");
        const disponible = Number(producto.stockDisponible ?? producto.stock ?? 0);
        stockBadge.className = disponible > 0
            ? "badge bg-success-subtle text-success-emphasis align-self-center mb-2"
            : "badge bg-danger-subtle text-danger-emphasis align-self-center mb-2";
        stockBadge.textContent = disponible > 0 ? `Disponible: ${disponible} u.` : "Agotado";

        const price = global.document.createElement("p");
        price.className = "precio mt-auto";
        price.textContent = formatCLP(producto.precio);

        const link = global.document.createElement("a");
        link.href = `juguete.php?id=${encodeURIComponent(producto.id_prod)}`;
        link.className = "btn btn-outline-primary";
        link.textContent = "Ver juguete";

        body.append(cat, title, desc, stockBadge, price, link);
        article.append(img, body);
        col.appendChild(article);
        return col;
    }

    function renderAuthSlot() {
        const slot = global.document.getElementById("nav-auth-slot");
        if (!slot) return;
        slot.replaceChildren();

        const api = global.HappyKidsApi;
        const session = api ? api.getSession() : null;

        if (!session) {
            const wrap = global.document.createElement("div");
            wrap.className = "d-flex gap-2 ms-lg-2 mt-2 mt-lg-0";

            const btnLogin = global.document.createElement("a");
            btnLogin.href = "login.php";
            btnLogin.className = "btn btn-sm btn-outline-light";
            btnLogin.textContent = "Iniciar sesión";

            const btnReg = global.document.createElement("a");
            btnReg.href = "registro.php";
            btnReg.className = "btn btn-sm btn-primary";
            btnReg.textContent = "Registrarse";

            wrap.append(btnLogin, btnReg);
            slot.appendChild(wrap);
            return;
        }

        const dropdown = global.document.createElement("div");
        dropdown.className = "dropdown ms-lg-2 mt-2 mt-lg-0";

        const btnToggle = global.document.createElement("button");
        btnToggle.className = "btn btn-sm btn-outline-light dropdown-toggle d-flex align-items-center gap-1";
        btnToggle.type = "button";
        btnToggle.setAttribute("data-bs-toggle", "dropdown");
        btnToggle.setAttribute("aria-expanded", "false");

        const userIcon = global.document.createElement("span");
        userIcon.textContent = "👤 ";
        const userName = global.document.createElement("span");
        userName.textContent = session.user.nombre.split(" ")[0];

        btnToggle.append(userIcon, userName);

        const menu = global.document.createElement("ul");
        menu.className = "dropdown-menu dropdown-menu-end shadow";

        const headerLi = global.document.createElement("li");
        headerLi.className = "dropdown-header";
        const rolesText = (session.user.roles || []).join(", ") || "CLIENTE";
        headerLi.textContent = `${session.user.nombre} (${rolesText})`;
        menu.appendChild(headerLi);

        const divider1 = global.document.createElement("li");
        divider1.innerHTML = '<hr class="dropdown-divider">';
        menu.appendChild(divider1);

        const perfilLi = global.document.createElement("li");
        perfilLi.innerHTML = '<a class="dropdown-item" href="perfil.php">📍 Mi Perfil y Direcciones</a>';
        menu.appendChild(perfilLi);

        const pedidosLi = global.document.createElement("li");
        pedidosLi.innerHTML = '<a class="dropdown-item" href="pedidos.php">📦 Mis Pedidos</a>';
        menu.appendChild(pedidosLi);

        if (session.user.roles && session.user.roles.includes("ADMIN")) {
            const adminLi = global.document.createElement("li");
            adminLi.innerHTML = '<a class="dropdown-item text-primary fw-bold" href="admin.php">⚙️ Panel Admin</a>';
            menu.appendChild(adminLi);
        }

        const divider2 = global.document.createElement("li");
        divider2.innerHTML = '<hr class="dropdown-divider">';
        menu.appendChild(divider2);

        const logoutLi = global.document.createElement("li");
        const btnLogout = global.document.createElement("button");
        btnLogout.type = "button";
        btnLogout.className = "dropdown-item text-danger";
        btnLogout.textContent = "🚪 Cerrar sesión";
        btnLogout.addEventListener("click", async function () {
            btnLogout.disabled = true;
            try {
                await api.logout();
            } finally {
                global.location.href = "index.php";
            }
        });
        logoutLi.appendChild(btnLogout);
        menu.appendChild(logoutLi);

        dropdown.append(btnToggle, menu);
        slot.appendChild(dropdown);
    }

    global.document.addEventListener("DOMContentLoaded", function () {
        updateCartBadge();
        renderAuthSlot();
    });

    global.addEventListener(global.HappyKidsApi ? global.HappyKidsApi.SESSION_EVENT : "hk:session-changed", function () {
        renderAuthSlot();
    });

    global.HappyKidsUI = Object.freeze({
        FALLBACK_CATEGORIES,
        formatCLP,
        bindImageWithFallback,
        getCart,
        saveCart,
        updateCartBadge,
        renderLoading,
        renderError,
        buildProductCard,
        renderAuthSlot
    });
})(window);