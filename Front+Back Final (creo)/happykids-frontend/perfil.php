<!DOCTYPE html>
<html lang="es">

<head>
    <title>Happy Kids | Mi Perfil</title>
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
            <span class="seccion-etiqueta">Tu Cuenta</span>
            <h1>Mi Perfil y Direcciones</h1>
            <p>Gestiona tus datos de entrega oficiales registrados en Happy Kids.</p>
        </div>
    </header>

    <main class="container py-5">
        <div id="perfil-estado"></div>

        <div id="perfil-contenido" class="d-none">
            <div class="row g-4">
                <div class="col-lg-4">
                    <div class="card border-0 shadow-sm rounded-4 p-4">
                        <h4 class="fw-bold mb-3 text-primary">Información Personal</h4>
                        <div class="mb-3">
                            <span class="text-muted small d-block">Nombre</span>
                            <strong id="perfil-nombre" class="h5">-</strong>
                        </div>
                        <div class="mb-3">
                            <span class="text-muted small d-block">Correo Electrónico</span>
                            <span id="perfil-email" class="fw-semibold">-</span>
                        </div>
                        <div class="mb-3">
                            <span class="text-muted small d-block">Teléfono</span>
                            <span id="perfil-telefono" class="fw-semibold">-</span>
                        </div>
                        <div class="mb-0">
                            <span class="text-muted small d-block">Estado de Cuenta</span>
                            <span id="perfil-status" class="badge bg-success">ACTIVA</span>
                        </div>
                    </div>
                </div>

                <div class="col-lg-8">
                    <div class="card border-0 shadow-sm rounded-4 p-4">
                        <div class="d-flex justify-content-between align-items-center mb-4">
                            <h4 class="fw-bold mb-0 text-primary">Direcciones de Despacho</h4>
                            <button class="btn btn-sm btn-outline-primary fw-bold" type="button" data-bs-toggle="collapse" data-bs-target="#box-nueva-direccion">
                                + Agregar Dirección
                            </button>
                        </div>

                        <div class="collapse mb-4" id="box-nueva-direccion">
                            <div class="card card-body bg-light border-0 rounded-3">
                                <h6 class="fw-bold mb-3">Nueva Dirección de Entrega</h6>
                                <form id="form-nueva-direccion">
                                    <div class="row g-2 mb-3">
                                        <div class="col-12">
                                            <input type="text" id="nueva-calle" class="form-control" placeholder="Calle y número" required minlength="4">
                                        </div>
                                        <div class="col-md-6">
                                            <input type="text" id="nueva-comuna" class="form-control" placeholder="Comuna" required minlength="2">
                                        </div>
                                        <div class="col-md-6">
                                            <input type="text" id="nueva-ciudad" class="form-control" placeholder="Ciudad" required minlength="2">
                                        </div>
                                        <div class="col-12">
                                            <input type="text" id="nueva-ref" class="form-control" placeholder="Referencia opcional">
                                        </div>
                                    </div>
                                    <button type="submit" id="btn-guardar-dir" class="btn btn-primary btn-sm fw-bold">Guardar Dirección</button>
                                </form>
                            </div>
                        </div>

                        <div id="lista-direcciones" class="row g-3"></div>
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
    <script src="js/perfil.js"></script>
</body>

</html>