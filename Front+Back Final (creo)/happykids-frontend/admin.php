<!DOCTYPE html>
<html lang="es">

<head>
    <title>Happy Kids | Panel de Administración</title>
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
            <span class="seccion-etiqueta">Acceso Restringido</span>
            <h1>Panel Administrativo</h1>
            <p>Control del inventario oficial, clientes registrados y mantenimiento del sistema.</p>
        </div>
    </header>

    <main class="container py-5">
        <div id="admin-alerta-global" class="alert d-none mb-4" role="alert"></div>

        <div id="admin-bloqueado" class="text-center py-5 d-none">
            <div class="card border-0 shadow-sm rounded-4 p-5 mx-auto" style="max-width: 520px;">
                <span class="display-3 mb-3">⛔</span>
                <h2 class="h4 fw-bold text-danger">Acceso Denegado (403 Forbidden)</h2>
                <p class="text-muted mb-4">Esta vista requiere una sesión activa con el rol <strong>ADMIN</strong> en el backend.</p>
                <a href="login.php" class="btn btn-primary">Iniciar como Administrador</a>
            </div>
        </div>

        <div id="admin-panel" class="d-none">

            <!-- Navegación por pestañas -->
            <ul class="nav nav-pills mb-4 gap-2" id="admin-tabs" role="tablist">
                <li class="nav-item">
                    <button class="nav-link active fw-bold" id="tab-inventario-btn" data-bs-toggle="pill" data-bs-target="#tab-inventario" type="button">
                        🧸 Catálogo e Inventario
                    </button>
                </li>
                <li class="nav-item">
                    <button class="nav-link fw-bold" id="tab-clientes-btn" data-bs-toggle="pill" data-bs-target="#tab-clientes" type="button">
                        👥 Clientes Registrados
                    </button>
                </li>
                <li class="nav-item">
                    <button class="nav-link fw-bold" id="tab-staff-btn" data-bs-toggle="pill" data-bs-target="#tab-staff" type="button">
                        🛡️ Personal y Staff
                    </button>
                </li>
                <li class="nav-item">
                    <button class="nav-link fw-bold text-danger" id="tab-sistema-btn" data-bs-toggle="pill" data-bs-target="#tab-sistema" type="button">
                        ⚙️ Herramientas de Sistema
                    </button>
                </li>
            </ul>

            <div class="tab-content" id="admin-tabs-content">

                <!-- PESTAÑA 1: INVENTARIO / CATÁLOGO -->
                <div class="tab-pane fade show active" id="tab-inventario" role="tabpanel">
                    <div class="card border-0 shadow-sm rounded-4 p-4">
                        <div class="d-flex justify-content-between align-items-center mb-4 flex-wrap gap-2">
                            <h4 class="fw-bold text-primary mb-0">Gestión de Juguetes</h4>
                            <button id="btn-nuevo-juguete" type="button" class="btn btn-primary fw-bold" data-bs-toggle="modal" data-bs-target="#modal-juguete">
                                + Nuevo Juguete Didáctico
                            </button>
                        </div>

                        <div id="inventario-estado"></div>
                        <div class="table-responsive">
                            <table class="table table-hover align-middle">
                                <thead class="table-light">
                                    <tr>
                                        <th>ID</th>
                                        <th>Producto</th>
                                        <th>Categoría</th>
                                        <th>Precio</th>
                                        <th>Stock Disponible</th>
                                        <th>Estado</th>
                                        <th class="text-end">Acciones</th>
                                    </tr>
                                </thead>
                                <tbody id="tabla-juguetes-cuerpo"></tbody>
                            </table>
                        </div>
                    </div>
                </div>

                <!-- PESTAÑA 2: CLIENTES -->
                <div class="tab-pane fade" id="tab-clientes" role="tabpanel">
                    <div class="card border-0 shadow-sm rounded-4 p-4">
                        <h4 class="fw-bold text-primary mb-4">Clientes Registrados (clients_service)</h4>
                        <div id="clientes-estado"></div>
                        <div class="table-responsive">
                            <table class="table table-hover align-middle">
                                <thead class="table-light">
                                    <tr>
                                        <th>ID Cliente</th>
                                        <th>Nombre</th>
                                        <th>Correo Electrónico</th>
                                        <th>Teléfono Enmascarado</th>
                                        <th>Estado</th>
                                        <th class="text-end">Acción</th>
                                    </tr>
                                </thead>
                                <tbody id="tabla-clientes-cuerpo"></tbody>
                            </table>
                        </div>
                    </div>
                </div>

                <!-- PESTAÑA 3: PERSONAL / STAFF -->
                <div class="tab-pane fade" id="tab-staff" role="tabpanel">
                    <div class="card border-0 shadow-sm rounded-4 p-4">
                        <div class="d-flex justify-content-between align-items-center mb-4 flex-wrap gap-2">
                            <h4 class="fw-bold text-primary mb-0">Cuentas del Personal (auth_service)</h4>
                            <button type="button" class="btn btn-primary fw-bold" data-bs-toggle="modal" data-bs-target="#modal-staff">
                                + Crear Cuenta de Personal
                            </button>
                        </div>
                        <div id="staff-estado"></div>
                        <div class="table-responsive">
                            <table class="table table-hover align-middle">
                                <thead class="table-light">
                                    <tr>
                                        <th>Nombre</th>
                                        <th>Correo</th>
                                        <th>Rol</th>
                                        <th>Estado</th>
                                    </tr>
                                </thead>
                                <tbody id="tabla-staff-cuerpo"></tbody>
                            </table>
                        </div>
                    </div>
                </div>

                <!-- PESTAÑA 4: HERRAMIENTAS Y BARRIDO DE RESERVAS -->
                <div class="tab-pane fade" id="tab-sistema" role="tabpanel">
                    <div class="card border-0 shadow-sm rounded-4 p-4">
                        <h4 class="fw-bold text-danger mb-3">Mantenimiento de Reservas de Stock</h4>
                        <p class="text-muted">
                            El worker en segundo plano de <code>inventory_service</code> revisa automáticamente cada 15 segundos las reservas vencidas (TTL de 15 minutos).
                            Mediante esta herramienta de administración puedes forzar un <strong>barrido manual inmediato</strong> (HK-R05).
                        </p>

                        <div class="p-4 border rounded-3 bg-light mb-3">
                            <button id="btn-ejecutar-barrido" type="button" class="btn btn-outline-danger fw-bold">
                                🧹 Ejecutar Barrido de Reservas Vencidas Ahora
                            </button>
                            <div id="resultado-barrido" class="mt-3 d-none"></div>
                        </div>
                    </div>
                </div>

            </div>
        </div>
    </main>

    <!-- Modal Crear/Editar Juguete (HK-R03 / HK-R04) -->
    <div class="modal fade" id="modal-juguete" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog modal-lg modal-dialog-centered">
            <div class="modal-content rounded-4 border-0 shadow">
                <div class="modal-header border-bottom">
                    <h5 class="modal-title fw-bold" id="modal-juguete-titulo">Juguete Didáctico</h5>
                    <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Cerrar"></button>
                </div>
                <div class="modal-body p-4">
                    <div id="modal-juguete-alerta" class="alert d-none"></div>
                    <form id="form-juguete">
                        <input type="hidden" id="juguete-modo" value="crear">
                        <div class="row g-3">
                            <div class="col-md-4">
                                <label for="juguete-id" class="form-label fw-semibold">ID Identificador</label>
                                <input type="text" class="form-control" id="juguete-id" placeholder="Ej: toy-9 o autogenerado">
                                <div class="form-text">Si se deja vacío se autogenera.</div>
                            </div>
                            <div class="col-md-8">
                                <label for="juguete-nombre" class="form-label fw-semibold">Nombre del Juguete *</label>
                                <input type="text" class="form-control" id="juguete-nombre" required minlength="2">
                            </div>
                            <div class="col-md-4">
                                <label for="juguete-precio" class="form-label fw-semibold">Precio (CLP) *</label>
                                <input type="number" class="form-control" id="juguete-precio" required min="100" step="10">
                            </div>
                            <div class="col-md-4">
                                <label for="juguete-stock" class="form-label fw-semibold">Stock Físico *</label>
                                <input type="number" class="form-control" id="juguete-stock" required min="0">
                            </div>
                            <div class="col-md-4">
                                <label for="juguete-categoria" class="form-label fw-semibold">Categoría *</label>
                                <select class="form-select" id="juguete-categoria" required>
                                    <option value="Peluches">Peluches</option>
                                    <option value="Puzzles">Puzzles</option>
                                    <option value="Construcción">Construcción</option>
                                    <option value="Educativos">Educativos</option>
                                    <option value="Manualidades">Manualidades</option>
                                    <option value="Juegos de mesa">Juegos de mesa</option>
                                </select>
                            </div>
                            <div class="col-md-6">
                                <label for="juguete-edad" class="form-label fw-semibold">Edad Recomendada</label>
                                <input type="text" class="form-control" id="juguete-edad" placeholder="3+ años">
                            </div>
                            <div class="col-md-6">
                                <label for="juguete-imagen" class="form-label fw-semibold">Ruta de Imagen</label>
                                <input type="text" class="form-control" id="juguete-imagen" placeholder="img/bloques-creativos.webp">
                            </div>
                            <div class="col-12">
                                <label for="juguete-detalles" class="form-label fw-semibold">Detalles y Descripción</label>
                                <textarea class="form-control" id="juguete-detalles" rows="3"></textarea>
                            </div>
                            <div class="col-12">
                                <div class="form-check form-switch">
                                    <input class="form-check-input" type="checkbox" id="juguete-activo" checked>
                                    <label class="form-check-label fw-semibold" for="juguete-activo">Producto activo para la venta pública</label>
                                </div>
                            </div>
                        </div>
                    </form>
                </div>
                <div class="modal-footer border-top">
                    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancelar</button>
                    <button id="btn-guardar-juguete" type="button" class="btn btn-primary fw-bold">Guardar Producto</button>
                </div>
            </div>
        </div>
    </div>

    <!-- Modal Crear Staff (HK-R10) -->
    <div class="modal fade" id="modal-staff" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog modal-dialog-centered">
            <div class="modal-content rounded-4 border-0 shadow">
                <div class="modal-header border-bottom">
                    <h5 class="modal-title fw-bold">Nueva Cuenta de Personal</h5>
                    <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Cerrar"></button>
                </div>
                <div class="modal-body p-4">
                    <div id="modal-staff-alerta" class="alert d-none"></div>
                    <form id="form-staff">
                        <div class="mb-3">
                            <label for="staff-nombre" class="form-label fw-semibold">Nombre Completo *</label>
                            <input type="text" class="form-control" id="staff-nombre" required minlength="2">
                        </div>
                        <div class="mb-3">
                            <label for="staff-email" class="form-label fw-semibold">Correo Electrónico *</label>
                            <input type="email" class="form-control" id="staff-email" required placeholder="personal@happykids.cl">
                        </div>
                        <div class="mb-3">
                            <label for="staff-pass" class="form-label fw-semibold">Contraseña *</label>
                            <input type="password" class="form-control" id="staff-pass" required minlength="8" placeholder="Mínimo 8 caracteres">
                        </div>
                        <div class="mb-3">
                            <label for="staff-rol" class="form-label fw-semibold">Rol Asignado *</label>
                            <select class="form-select" id="staff-rol" required>
                                <option value="ADMIN">ADMIN (Administrador Completo)</option>
                                <option value="DESPACHO">DESPACHO (Logística)</option>
                            </select>
                        </div>
                    </form>
                </div>
                <div class="modal-footer border-top">
                    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Cancelar</button>
                    <button id="btn-guardar-staff" type="button" class="btn btn-primary fw-bold">Crear Usuario</button>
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
    <script src="js/admin.js"></script>
</body>

</html>