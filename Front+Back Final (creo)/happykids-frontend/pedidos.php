<!DOCTYPE html>
<html lang="es">

<head>
    <title>Happy Kids | Mis Pedidos</title>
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
            <span class="seccion-etiqueta">Historial de Compras</span>
            <h1>Mis Pedidos</h1>
            <p>Consulta el estado y seguimiento de tus pedidos didácticos mediante agregación GraphQL.</p>
        </div>
    </header>

    <main class="container py-5">
        <div id="pedidos-estado"></div>

        <div id="pedidos-vacio" class="text-center py-5 d-none">
            <div class="card border-0 shadow-sm rounded-4 p-5 mx-auto" style="max-width: 500px;">
                <span class="display-3 mb-3">📦</span>
                <h2 class="h4 fw-bold">Aún no tienes pedidos registrados</h2>
                <p class="text-muted mb-4">Cuando realices compras con tu cuenta, podrás consultar su avance aquí.</p>
                <a href="juguetes.php" class="btn btn-primary">Ir al catálogo</a>
            </div>
        </div>

        <div id="pedidos-contenedor" class="d-none">
            <div class="d-flex justify-content-between align-items-center mb-4 flex-wrap gap-2">
                <span id="pedidos-conteo" class="text-muted fw-semibold"></span>
                <button id="btn-refrescar-pedidos" type="button" class="btn btn-sm btn-outline-primary fw-bold">
                    🔄 Actualizar lista
                </button>
            </div>

            <div id="lista-pedidos" class="d-flex flex-column gap-3 mb-4"></div>

            <nav id="pedidos-paginacion" class="d-flex justify-content-center d-none">
                <ul class="pagination pagination-sm mb-0"></ul>
            </nav>
        </div>
    </main>

    <!-- Modal Detalle Agregado de Pedido (GraphQL pedidoResumen) -->
    <div class="modal fade" id="modal-detalle-pedido" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog modal-lg modal-dialog-centered modal-dialog-scrollable">
            <div class="modal-content rounded-4 border-0 shadow">
                <div class="modal-header border-bottom">
                    <div>
                        <span class="badge bg-primary-subtle text-primary-emphasis mb-1">Consulta GraphQL: pedidoResumen</span>
                        <h5 class="modal-title fw-bold" id="modal-detalle-titulo">Detalle del Pedido</h5>
                    </div>
                    <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Cerrar"></button>
                </div>
                <div class="modal-body p-4" id="modal-detalle-cuerpo">
                    <!-- Se inyecta dinámicamente con nodos DOM seguros -->
                </div>
                <div class="modal-footer border-top d-flex justify-content-between">
                    <div id="modal-acciones-pedido"></div>
                    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cerrar</button>
                </div>
            </div>
        </div>
    </div>

    <!-- Modal Anular Pedido (HK-R21) -->
    <div class="modal fade" id="modal-anular-pedido" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog modal-dialog-centered">
            <div class="modal-content rounded-4 border-0 shadow">
                <div class="modal-header border-bottom">
                    <h5 class="modal-title fw-bold text-danger">Anular Pedido</h5>
                    <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Cerrar"></button>
                </div>
                <div class="modal-body p-4">
                    <p class="text-muted small">
                        Esta acción cancelará el pedido y <strong>liberará el stock reservado</strong> en el inventario. Esta operación es definitiva.
                    </p>
                    <div id="alerta-anulacion" class="alert d-none"></div>
                    <div class="mb-3">
                        <label for="anulacion-motivo" class="form-label fw-semibold">Motivo de la anulación *</label>
                        <textarea id="anulacion-motivo" class="form-control" rows="3" minlength="5" maxlength="250"
                            placeholder="Ej: Modificación en los artículos del pedido"></textarea>
                        <div class="form-text">Mínimo 5 caracteres (requerido por el servidor).</div>
                    </div>
                </div>
                <div class="modal-footer border-top">
                    <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Conservar Pedido</button>
                    <button id="btn-confirmar-anulacion" type="button" class="btn btn-danger fw-bold">Confirmar Anulación</button>
                </div>
            </div>
        </div>
    </div>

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
    <script src="js/pedidos.js"></script>
</body>

</html>