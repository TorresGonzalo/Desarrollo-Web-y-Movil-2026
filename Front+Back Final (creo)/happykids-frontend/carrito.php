<!DOCTYPE html>
<html lang="es">

<head>
    <title>Happy Kids | Carrito y Checkout</title>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/js/bootstrap.bundle.min.js"></script>
    <link href="css/paleta-de-colores.css" rel="stylesheet">
    <link href="css/estilos.css" rel="stylesheet">
</head>

<body>

    <nav class="navbar navbar-expand-lg navbar-dark">
        <div class="container">
            <a class="navbar-brand" href="index.php">HAPPY KIDS</a>
            <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#menuPrincipal">
                <span class="navbar-toggler-icon"></span>
            </button>
            <div class="collapse navbar-collapse" id="menuPrincipal">
                <ul class="navbar-nav ms-auto align-items-lg-center">
                    <li class="nav-item"><a class="nav-link" href="index.php">Inicio</a></li>
                    <li class="nav-item"><a class="nav-link" href="juguetes.php">Juguetes</a></li>
                    <li class="nav-item dropdown">
                        <a class="nav-link dropdown-toggle" href="#" role="button" data-bs-toggle="dropdown">Categorías</a>
                        <ul class="dropdown-menu">
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Peluches">🧸 Peluches</a></li>
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Puzzles">🧩 Puzzles</a></li>
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Construcci%C3%B3n">🧱 Construcción</a></li>
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Educativos">🧠 Educativos</a></li>
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Manualidades">🎨 Manualidades</a></li>
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Juegos%20de%20mesa">🎲 Juegos de mesa</a></li>
                        </ul>
                    </li>
                    <li class="nav-item"><a class="nav-link" href="nosotros.php">Nosotros</a></li>
                    <li class="nav-item"><a class="nav-link" href="contacto.php">Contacto</a></li>
                    <li class="nav-item">
                        <a class="nav-link active carrito-link" href="carrito.php">
                            🛒 Carrito <span id="nav-carrito-badge" class="badge bg-warning text-dark ms-1 d-none">0</span>
                        </a>
                    </li>
                    <li class="nav-item" id="nav-auth-slot"></li>
                </ul>
            </div>
        </div>
    </nav>

    <header class="pagina-encabezado text-center">
        <div class="container">
            <span class="seccion-etiqueta">Proceso de Compra</span>
            <h1>Mi Carrito</h1>
            <p>Revisa tus juguetes seleccionados y confirma tu solicitud con reserva oficial de inventario.</p>
        </div>
    </header>

    <main class="container py-5">

        <div id="carrito-estado"></div>

        <div id="carrito-vacio" class="text-center py-5 d-none">
            <div class="card border-0 shadow-sm rounded-4 p-5 mx-auto" style="max-width: 520px;">
                <span class="display-3 mb-3">🛒</span>
                <h2 class="h4 fw-bold">Tu carrito está vacío</h2>
                <p class="text-muted mb-4">Todavía no has agregado ningún juguete a tu pedido.</p>
                <a href="juguetes.php" class="btn btn-primary btn-lg">Explorar juguetes</a>
            </div>
        </div>

        <div id="carrito-con-productos" class="d-none">
            <div class="row g-4 align-items-start">

                <!-- Columna Izquierda: Listado dinámico de juguetes -->
                <div class="col-lg-7">
                    <div class="card border-0 shadow-sm rounded-4 p-4 mb-3">
                        <div class="d-flex justify-content-between align-items-center mb-3">
                            <h2 class="h5 fw-bold mb-0 text-primary">Juguetes en tu Pedido</h2>
                            <button id="btn-vaciar-carrito" type="button" class="btn btn-outline-danger btn-sm">
                                🗑 Vaciar carrito
                            </button>
                        </div>
                        <div id="lista-carrito" class="d-flex flex-column gap-3"></div>
                    </div>
                </div>

                <!-- Columna Derecha: Panel de Checkout -->
                <div class="col-lg-5">
                    <div class="card border-0 shadow-sm rounded-4 p-4 sticky-top" style="top: 20px;">
                        <h2 class="h5 fw-bold text-primary mb-3">Resumen del Pedido</h2>

                        <div class="d-flex justify-content-between align-items-center py-2 border-bottom">
                            <span class="text-muted">Cantidad de productos:</span>
                            <strong id="resumen-cant-total">0</strong>
                        </div>
                        <div class="d-flex justify-content-between align-items-center py-3 border-bottom mb-3">
                            <span class="h5 mb-0 fw-bold">Total Estimado:</span>
                            <span id="resumen-total-clp" class="h4 mb-0 fw-bold text-primary">$0</span>
                        </div>
                        <p class="small text-muted mb-4">
                            * El total definitivo y la disponibilidad son confirmados en tiempo real por el servicio oficial de inventario.
                        </p>

                        <!-- Bloque de Autenticación Requerida -->
                        <div id="checkout-login-aviso" class="alert alert-warning d-none">
                            <strong class="d-block mb-1">Debes iniciar sesión para comprar</strong>
                            <p class="small mb-3">Para reservar stock oficial y registrar tu pedido necesitas una cuenta de cliente.</p>
                            <div class="d-flex gap-2">
                                <a href="login.php?next=carrito.php" class="btn btn-primary btn-sm flex-fill">Iniciar Sesión</a>
                                <a href="registro.php" class="btn btn-outline-primary btn-sm flex-fill">Crear Cuenta</a>
                            </div>
                        </div>

                        <!-- Formulario de Checkout (Visible solo para usuarios con sesión) -->
                        <div id="checkout-form-box" class="d-none">
                            <h3 class="h6 fw-bold mb-2">Dirección de Entrega</h3>

                            <!-- Opción 1: Direcciones guardadas en perfil -->
                            <div id="box-direcciones-guardadas" class="mb-3 d-none">
                                <label for="select-direccion-guardada" class="form-label small text-muted">Seleccionar dirección guardada:</label>
                                <select id="select-direccion-guardada" class="form-select form-select-sm mb-2"></select>
                                <div class="form-check">
                                    <input class="form-check-input" type="checkbox" id="chk-usar-manual">
                                    <label class="form-check-label small" for="chk-usar-manual">Ingresar una dirección diferente para este pedido</label>
                                </div>
                            </div>

                            <!-- Opción 2: Formulario de dirección manual -->
                            <div id="box-direccion-manual" class="bg-light p-3 rounded-3 mb-3">
                                <div class="mb-2">
                                    <label for="envio-direccion" class="form-label small fw-semibold">Calle y Número *</label>
                                    <input type="text" class="form-control form-control-sm" id="envio-direccion" placeholder="Ej: Av. Providencia 1234">
                                </div>
                                <div class="row g-2 mb-2">
                                    <div class="col-6">
                                        <label for="envio-comuna" class="form-label small fw-semibold">Comuna *</label>
                                        <input type="text" class="form-control form-control-sm" id="envio-comuna" placeholder="Providencia">
                                    </div>
                                    <div class="col-6">
                                        <label for="envio-ciudad" class="form-label small fw-semibold">Ciudad *</label>
                                        <input type="text" class="form-control form-control-sm" id="envio-ciudad" placeholder="Santiago">
                                    </div>
                                </div>
                            </div>

                            <div id="checkout-alerta" class="alert d-none mb-3" role="alert"></div>

                            <button id="btn-confirmar-pedido" type="button" class="btn btn-primary btn-lg w-100 fw-bold">
                                🔒 Confirmar Solicitud de Pedido
                            </button>
                            <p class="text-center small text-muted mt-2 mb-0">
                                Reserva de stock atómica por 15 minutos en el backend.
                            </p>
                        </div>

                    </div>
                </div>

            </div>
        </div>

    </main>

    <footer class="footer-happy">
        <div class="container text-center">
            <strong class="footer-logo">HAPPY KIDS</strong>
            <p class="footer-eslogan">Aprende jugando</p>
            <p class="footer-copy">2026 © Happy Kids. Todos los derechos reservados.</p>
        </div>
    </footer>

    <script src="js/config.js"></script>
    <script src="js/api.js"></script>
    <script src="js/ui.js"></script>
    <script src="js/carrito.js"></script>
</body>

</html>