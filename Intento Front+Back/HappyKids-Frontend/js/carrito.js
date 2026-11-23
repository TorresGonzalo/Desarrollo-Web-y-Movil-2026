const listaCarrito = document.getElementById("lista-carrito");
const carritoVacio = document.getElementById("carrito-vacio");
const carritoConProductos = document.getElementById("carrito-con-productos");
const subtotalCarrito = document.getElementById("subtotal-carrito");
const panelCheckout = document.getElementById("panel-checkout");
const estadoSesion = document.getElementById("estado-sesion");
const resultadoCompra = document.getElementById("resultado-compra");

let carrito = JSON.parse(localStorage.getItem("happyKidsCarrito")) || [];
let catalogoCache = [];
let subtotalActual = 0;

function guardarCarrito() {
    localStorage.setItem("happyKidsCarrito", JSON.stringify(carrito));
}

function actualizarBannerSesion() {
    const token = sessionStorage.getItem("happyKidsToken");
    const user = sessionStorage.getItem("happyKidsUser");
    if (token && user) {
        estadoSesion.className = "alert alert-success py-2";
        estadoSesion.innerHTML = `<strong>Autenticado como:</strong> ${user}<br><small>Bearer Token activo listo para Gateway.</small>`;
    } else {
        estadoSesion.className = "alert alert-warning py-2";
        estadoSesion.textContent = "Sesión no iniciada (Si intentas confirmar sin token, el Gateway bloqueará con 401).";
    }
}

async function inicializarCarrito() {
    if (carrito.length === 0) {
        carritoVacio.classList.remove("d-none");
        carritoConProductos.classList.add("d-none");
        return;
    }

    try {
        catalogoCache = await obtenerJuguetesAPI();
        mostrarCarrito();
        actualizarBannerSesion();
    } catch (error) {
        listaCarrito.innerHTML = `<div class="alert alert-danger">Error conectando con API Gateway: ${error.message}</div>`;
    }
}

function mostrarCarrito() {
    listaCarrito.innerHTML = "";
    subtotalActual = 0;

    if (carrito.length === 0) {
        carritoVacio.classList.remove("d-none");
        carritoConProductos.classList.add("d-none");
        return;
    }

    carritoVacio.classList.add("d-none");
    carritoConProductos.classList.remove("d-none");

    carrito.forEach(item => {
        const producto = catalogoCache.find(j => j.id === Number(item.id));
        if (!producto) return;

        const subtotalProducto = producto.precio * item.cantidad;
        subtotalActual += subtotalProducto;

        listaCarrito.innerHTML += `
            <div class="col-12">
                <div class="card carrito-item">
                    <div class="card-body">
                        <div class="row align-items-center g-3">
                            <div class="col-md-2">
                                <img src="${producto.imagen}" alt="${producto.nombre}" class="carrito-imagen">
                            </div>
                            <div class="col-md-4">
                                <h3 class="h5">${producto.nombre}</h3>
                                <p class="mb-0 producto-edad">${producto.categoriaNombre}</p>
                            </div>
                            <div class="col-md-3">
                                <div class="cantidad-control">
                                    <button class="btn btn-outline-secondary" onclick="cambiarCantidad(${producto.id}, -1)">-</button>
                                    <span>${item.cantidad}</span>
                                    <button class="btn btn-outline-secondary" onclick="cambiarCantidad(${producto.id}, 1)">+</button>
                                </div>
                            </div>
                            <div class="col-md-2 text-md-end">
                                <strong class="precio-carrito">$${subtotalProducto.toLocaleString("es-CL")}</strong>
                            </div>
                            <div class="col-md-1 text-md-end">
                                <button class="btn btn-sm btn-outline-danger" onclick="eliminarProducto(${producto.id})">🗑</button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    });

    subtotalCarrito.textContent = `$${subtotalActual.toLocaleString("es-CL")}`;
}

function cambiarCantidad(id, cambio) {
    const item = carrito.find(p => Number(p.id) === Number(id));
    if (!item) return;
    item.cantidad += cambio;
    if (item.cantidad <= 0) {
        carrito = carrito.filter(p => Number(p.id) !== Number(id));
    }
    guardarCarrito();
    mostrarCarrito();
}

function eliminarProducto(id) {
    carrito = carrito.filter(p => Number(p.id) !== Number(id));
    guardarCarrito();
    mostrarCarrito();
}

document.getElementById("vaciar-carrito").addEventListener("click", () => {
    carrito = [];
    guardarCarrito();
    mostrarCarrito();
});

document.getElementById("continuar-compra").addEventListener("click", () => {
    panelCheckout.classList.remove("d-none");
    panelCheckout.scrollIntoView({ behavior: "smooth" });
});

// Login en el Frontend -> Auth Service vía Gateway
document.getElementById("form-login-checkout").addEventListener("submit", async (e) => {
    e.preventDefault();
    const user = document.getElementById("login-user").value.trim();
    const pass = document.getElementById("login-pass").value.trim();

    try {
        await iniciarSesionAPI(user, pass);
        actualizarBannerSesion();
        resultadoCompra.classList.add("d-none");
    } catch (error) {
        resultadoCompra.className = "alert alert-danger mt-4";
        resultadoCompra.textContent = `Error de autenticación: ${error.message}`;
        resultadoCompra.classList.remove("d-none");
    }
});

// Confirmar pedido y pago -> Orders + Payments vía Gateway
document.getElementById("form-confirmar-pedido").addEventListener("submit", async (e) => {
    e.preventDefault();
    const direccion = document.getElementById("checkout-direccion").value.trim();
    const ciudad = document.getElementById("checkout-ciudad").value.trim();
    const metodoPago = document.getElementById("checkout-metodo").value;

    const itemsPayload = carrito.map(item => ({
        id_prod: String(item.id),
        cantidad: item.cantidad
    }));

    try {
        // 1. Crear Pedido (Requiere Bearer Token)
        const ordenCreada = await crearPedidoAPI(itemsPayload, { direccion, ciudad });

        // 2. Procesar Pago (Requiere Bearer Token)
        const pagoCreado = await procesarPagoAPI(ordenCreada.orderId, ordenCreada.total, metodoPago);

        resultadoCompra.className = "alert alert-success mt-4";
        resultadoCompra.innerHTML = `
            <h4 class="alert-heading">¡Compra confirmada y persistida en MongoDB!</h4>
            <p class="mb-1"><strong>ID Orden:</strong> ${ordenCreada.orderId}</p>
            <p class="mb-1"><strong>ID Pago:</strong> ${pagoCreado.paymentId} (Tx: ${pagoCreado.proveedor_tx_id})</p>
            <p class="mb-0"><strong>Estado final:</strong> PAID | <strong>Total Servidor:</strong> $${ordenCreada.total.toLocaleString("es-CL")}</p>
        `;
        resultadoCompra.classList.remove("d-none");

        carrito = [];
        guardarCarrito();
        mostrarCarrito();
        panelCheckout.classList.add("d-none");
    } catch (error) {
        resultadoCompra.className = "alert alert-danger mt-4";
        resultadoCompra.innerHTML = `<strong>Operación bloqueada por API Gateway:</strong> ${error.message}`;
        resultadoCompra.classList.remove("d-none");
    }
});

inicializarCarrito();