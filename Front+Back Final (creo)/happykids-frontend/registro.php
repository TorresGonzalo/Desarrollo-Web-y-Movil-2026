<!DOCTYPE html>
<html lang="es">

<head>
    <title>Happy Kids | Registro de Cliente</title>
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

    <main class="container py-5">
        <div class="row justify-content-center">
            <div class="col-md-9 col-lg-7">
                <div class="card shadow-sm border-0 rounded-4 p-4 p-md-5">
                    <div class="text-center mb-4">
                        <span class="seccion-etiqueta">Nuevo Cliente</span>
                        <h1 class="h3 fw-bold mt-2">Crea tu Cuenta</h1>
                        <p class="text-muted small">Regístrate para comprar y recibir tus juguetes en todo Chile.</p>
                    </div>

                    <div id="registro-alerta" class="alert d-none" role="alert"></div>

                    <form id="form-registro" novalidate>
                        <h5 class="fw-bold mb-3 text-primary">1. Datos Personales y de Cuenta</h5>
                        <div class="row g-3 mb-4">
                            <div class="col-md-6">
                                <label for="reg-nombre" class="form-label fw-semibold">Nombre Completo</label>
                                <input type="text" class="form-control" id="reg-nombre" required minlength="2" maxlength="120" placeholder="Ej: Marcela Gómez">
                            </div>
                            <div class="col-md-6">
                                <label for="reg-email" class="form-label fw-semibold">Correo Electrónico</label>
                                <input type="email" class="form-control" id="reg-email" required placeholder="marcela@correo.cl">
                            </div>
                            <div class="col-md-6">
                                <label for="reg-password" class="form-label fw-semibold">Contraseña</label>
                                <input type="password" class="form-control" id="reg-password" required minlength="8" placeholder="Mínimo 8 caracteres">
                            </div>
                            <div class="col-md-6">
                                <label for="reg-telefono" class="form-label fw-semibold">Teléfono Celular</label>
                                <input type="tel" class="form-control" id="reg-telefono" required placeholder="+56912345678">
                            </div>
                        </div>

                        <h5 class="fw-bold mb-3 text-primary">2. Dirección de Entrega Inicial</h5>
                        <div class="row g-3 mb-4">
                            <div class="col-12">
                                <label for="reg-direccion" class="form-label fw-semibold">Dirección (Calle y Número)</label>
                                <input type="text" class="form-control" id="reg-direccion" required minlength="4" maxlength="150" placeholder="Av. Siempre Viva 742">
                            </div>
                            <div class="col-md-6">
                                <label for="reg-comuna" class="form-label fw-semibold">Comuna</label>
                                <input type="text" class="form-control" id="reg-comuna" required minlength="2" maxlength="80" placeholder="Santiago / Providencia / etc.">
                            </div>
                            <div class="col-md-6">
                                <label for="reg-ciudad" class="form-label fw-semibold">Ciudad / Región</label>
                                <input type="text" class="form-control" id="reg-ciudad" required minlength="2" maxlength="80" placeholder="Santiago">
                            </div>
                            <div class="col-12">
                                <label for="reg-referencia" class="form-label fw-semibold">Referencia (Opcional)</label>
                                <input type="text" class="form-control" id="reg-referencia" maxlength="150" placeholder="Depto 402 / Portón verde">
                            </div>
                        </div>

                        <button id="btn-registro-submit" type="submit" class="btn btn-primary w-100 py-2 fw-bold">
                            Registrarme y Comenzar
                        </button>
                    </form>

                    <div class="text-center mt-4 pt-3 border-top">
                        <p class="text-muted small mb-1">¿Ya tienes una cuenta?</p>
                        <a href="login.php" class="text-decoration-none fw-semibold">Inicia sesión aquí</a>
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
    <script src="js/registro.js"></script>
</body>

</html>