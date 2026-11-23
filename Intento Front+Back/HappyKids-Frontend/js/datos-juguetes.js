const API_GATEWAY_URL = "http://localhost:8000";

function normalizarTexto(texto) {
    return (texto || "")
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase()
        .trim();
}

function mapearProductoBackend(p) {
    return {
        id: Number(p.id_prod),
        id_prod: String(p.id_prod),
        nombre: p.nombre,
        precio: Number(p.precio),
        stock: p.stock ?? 10,
        categoria: normalizarTexto(p.categoria || "general"),
        categoriaNombre: p.categoria || "General",
        edad: "3+ años",
        imagen: p.imagen || "img/puzzle-animales.png",
        descripcion: p.detalles || "Juguete didáctico seleccionado de nuestro catálogo."
    };
}

// 1. Consulta pública al catálogo (GET /api/v1/inventory/products)
async function obtenerJuguetesAPI() {
    const respuesta = await fetch(`${API_GATEWAY_URL}/api/v1/inventory/products`);
    if (!respuesta.ok) {
        throw new Error(`Error HTTP ${respuesta.status} al consultar catálogo`);
    }
    const datos = await respuesta.json();
    return datos.map(mapearProductoBackend);
}

// 2. Consulta pública de detalle (GET /api/v1/inventory/products/{id})
async function obtenerJuguetePorIdAPI(idProd) {
    const respuesta = await fetch(`${API_GATEWAY_URL}/api/v1/inventory/products/${idProd}`);
    if (!respuesta.ok) {
        throw new Error(`Producto no encontrado (HTTP ${respuesta.status})`);
    }
    const dato = await respuesta.json();
    return mapearProductoBackend(dato);
}

// 3. Autenticación contra Auth Service vía Gateway (POST /api/v1/auth/login)
async function iniciarSesionAPI(username, password) {
    const respuesta = await fetch(`${API_GATEWAY_URL}/api/v1/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password })
    });
    const datos = await respuesta.json();
    if (!respuesta.ok) {
        throw new Error(datos.detail || "Credenciales inválidas");
    }
    sessionStorage.setItem("happyKidsToken", datos.access_token);
    sessionStorage.setItem("happyKidsUser", username);
    return datos;
}

// 4. Crear pedido protegido (POST /api/v1/orders)
async function crearPedidoAPI(items, shippingDetails) {
    const token = sessionStorage.getItem("happyKidsToken") || "";
    const headers = { "Content-Type": "application/json" };
    if (token) {
        headers["Authorization"] = `Bearer ${token}`;
    }

    const respuesta = await fetch(`${API_GATEWAY_URL}/api/v1/orders`, {
        method: "POST",
        headers: headers,
        body: JSON.stringify({ items, shippingDetails })
    });
    const datos = await respuesta.json();
    if (!respuesta.ok) {
        throw new Error(datos.detail || `Error HTTP ${respuesta.status}`);
    }
    return datos;
}

// 5. Procesar pago protegido (POST /api/v1/payments) y actualizar orden (PUT /api/v1/orders/{id})
async function procesarPagoAPI(orderId, monto, metodoPago) {
    const token = sessionStorage.getItem("happyKidsToken") || "";
    const headers = {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${token}`
    };

    const respPago = await fetch(`${API_GATEWAY_URL}/api/v1/payments`, {
        method: "POST",
        headers: headers,
        body: JSON.stringify({ orderId, monto, metodoPago })
    });
    const datosPago = await respPago.json();
    if (!respPago.ok) {
        throw new Error(datosPago.detail || "Error procesando pago");
    }

    // Actualizar estado del pedido a PAID en MongoDB
    await fetch(`${API_GATEWAY_URL}/api/v1/orders/${orderId}`, {
        method: "PUT",
        headers: headers,
        body: JSON.stringify({ status: "PAID" })
    });

    return datosPago;
}