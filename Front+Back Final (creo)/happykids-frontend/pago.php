<!DOCTYPE html>
<html lang="es">

<head>
    <title>Happy Kids | Pago Seguro</title>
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
                    <li class="nav-item"><a class="nav-link" href="nosotros.php">Nosotros</a></li>
                    <li class="nav-item"><a class="nav-link" href="contacto.php">Contacto</a></li>
                    <li class="nav-item">
                        <a class="nav-link carrito-link" href="carrito.php">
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
            <span class="seccion-etiqueta">Pasarela de Pago</span>
            <h1>Finalizar Compra</h1>
            <p>Procesa el pago de tu pedido mediante el entorno seguro de pruebas bancarias.</p>
        </div>
    </header>

    <main class="container py-5">
        <div id="pago-estado"></div>

        <div id="pago-contenido" class="d-none">
            <div class="row g-4 justify-content-center">

                <!-- Columna Izquierda: Detalle del Pedido -->
                <div class="col-lg-5">
                    <div class="card border-0 shadow-sm rounded-4 p-4 mb-4">
                        <h4 class="fw-bold mb-3 text-primary">Detalle del Pedido</h4>
                        <div class="d-flex justify-content-between py-2 border-bottom">
                            <span class="text-muted">N° de Pedido:</span>
                            <code id="pedido-id" class="fw-bold">-</code>
                        </div>
                        <div class="d-flex justify-content-between py-2 border-bottom">
                            <span class="text-muted">Estado actual:</span>
                            <span id="pedido-status" class="badge bg-secondary">-</span>
                        </div>
                        <div class="d-flex justify-content-between py-2 border-bottom">
                            <span class="text-muted">Dirección de despacho:</span>
                            <span id="pedido-direccion" class="small fw-semibold text-end">-</span>
                        </div>

                        <h6 class="fw-bold mt-4 mb-2">Artículos cotizados:</h6>
                        <ul id="pedido-items-lista" class="list-group list-group-flush mb-3 small"></ul>

                        <div class="d-flex justify-content-between align-items-center pt-3 border-top">
                            <span class="h5 mb-0 fw-bold">Total Oficial:</span>
                            <span id="pedido-monto-total" class="h4 mb-0 fw-bold text-primary">$0</span>
                        </div>
                    </div>
                </div>

                <!-- Columna Derecha: Interfaz de Pago y Simulador Sandbox -->
                <div class="col-lg-7">

                    <!-- Fase 1: Selección de Método e Inicio de Pago -->
                    <div id="box-iniciar-pago" class="card border-0 shadow-sm rounded-4 p-4 mb-4">
                        <h4 class="fw-bold mb-3 text-primary">Método de Pago</h4>
                        <p class="small text-muted mb-4">Selecciona el medio de pago para conectar con la pasarela de prueba:</p>

                        <div class="form-check p-3 border rounded-3 mb-3">
                            <input class="form-check-input ms-0 me-3" type="radio" name="metodoPago" id="metodo-webpay" value="WEBPAY_SANDBOX" checked>
                            <label class="form-check-label fw-semibold" for="metodo-webpay">
                                💳 Webpay Plus (Simulador Sandbox)
                                <span class="d-block small text-muted fw-normal">Transbank Sandbox con validación criptográfica HMAC-SHA256.</span>
                            </label>
                        </div>

                        <div class="form-check p-3 border rounded-3 mb-4">
                            <input class="form-check-input ms-0 me-3" type="radio" name="metodoPago" id="metodo-transferencia" value="TRANSFERENCIA_SANDBOX">
                            <label class="form-check-label fw-semibold" for="metodo-transferencia">
                                🏦 Transferencia Electrónica (Simulador Sandbox)
                                <span class="d-block small text-muted fw-normal">Comprobación bancaria automática simulada.</span>
                            </label>
                        </div>

                        <div id="alerta-inicio-pago" class="alert d-none mb-3"></div>

                        <button id="btn-iniciar-transaccion" type="button" class="btn btn-primary btn-lg w-100 fw-bold">
                            Conectar con Pasarela de Pago
                        </button>
                    </div>

                    <!-- Fase 2: Simulador de Pasarela Externa (Sandbox Interactivo) -->
                    <div id="box-simulador-sandbox" class="card border-primary shadow rounded-4 p-4 mb-4 d-none">
                        <div class="d-flex align-items-center justify-content-between pb-3 mb-3 border-bottom">
                            <div>
                                <span class="badge bg-primary mb-1">Entorno Sandbox Externo</span>
                                <h5 class="fw-bold mb-0">Pasarela de Pagos Happy Kids</h5>
                            </div>
                            <span class="fs-2">🔐</span>
                        </div>

                        <div class="bg-light p-3 rounded-3 mb-4">
                            <div class="d-flex justify-content-between mb-1 small">
                                <span class="text-muted">Transacción Proveedor:</span>
                                <code id="sbx-tx-id">-</code>
                            </div>
                            <div class="d-flex justify-content-between mb-1 small">
                                <span class="text-muted">Monto Requerido:</span>
                                <strong id="sbx-monto">-</strong>
                            </div>
                            <div class="d-flex justify-content-between small">
                                <span class="text-muted">Medio:</span>
                                <span id="sbx-metodo" class="fw-semibold">-</span>
                            </div>
                        </div>

                        <p class="small text-muted mb-4">
                            Simula la respuesta del proveedor bancario. Al hacer clic se emitirá un webhook firmado con <strong>HMAC-SHA256</strong> directamente hacia el API Gateway.
                        </p>

                        <div id="alerta-sandbox" class="alert d-none mb-3"></div>

                        <div class="row g-2">
                            <div class="col-md-6">
                                <button id="btn-sbx-aprobar" type="button" class="btn btn-success btn-lg w-100 fw-bold">
                                    ✓ Simular Pago Aprobado
                                </button>
                            </div>
                            <div class="col-md-6">
                                <button id="btn-sbx-rechazar" type="button" class="btn btn-outline-danger btn-lg w-100 fw-bold">
                                    ✗ Simular Pago Rechazado
                                </button>
                            </div>
                        </div>
                    </div>

                    <!-- Fase 3: Comprobante y Resultado Final Oficial -->
                    <div id="box-resultado-final" class="card border-0 shadow-sm rounded-4 p-4 mb-4 d-none text-center">
                        <div id="resultado-icono" class="display-3 mb-3"></div>
                        <h3 id="resultado-titulo" class="fw-bold mb-2"></h3>
                        <p id="resultado-mensaje" class="text-muted mb-4"></p>

                        <div id="comprobante-box" class="bg-light p-3 rounded-3 text-start mb-4 d-none mx-auto" style="max-width: 450px;">
                            <h6 class="fw-bold border-bottom pb-2 mb-2 text-primary">Boleta Electrónica Oficial</h6>
                            <div class="d-flex justify-content-between small mb-1">
                                <span>N° de Comprobante:</span>
                                <strong id="comp-boleta" class="text-dark">-</strong>
                            </div>
                            <div class="d-flex justify-content-between small mb-1">
                                <span>ID Transacción Pago:</span>
                                <code id="comp-pago-id">-</code>
                            </div>
                            <div class="d-flex justify-content-between small mb-1">
                                <span>N° Pedido:</span>
                                <span id="comp-pedido-id" class="fw-semibold">-</span>
                            </div>
                            <div class="d-flex justify-content-between small">
                                <span>Monto Pagado:</span>
                                <strong id="comp-monto" class="text-success">-</strong>
                            </div>
                        </div>

                        <div class="d-flex justify-content-center gap-2">
                            <a id="btn-ir-pedidos" href="pedidos.php" class="btn btn-primary fw-bold">Ver Mis Pedidos</a>
                            <button id="btn-reintentar-pago" type="button" class="btn btn-outline-primary fw-bold d-none">Reintentar Pago</button>
                            <a href="juguetes.php" class="btn btn-outline-secondary">Seguir explorando</a>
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
    <script src="js/pago.js"></script>
</body>

</html>