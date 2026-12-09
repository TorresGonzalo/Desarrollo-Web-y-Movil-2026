<!DOCTYPE html>
<html lang="es">

<head>
    <title>Happy Kids | Iniciar Sesión</title>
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
            <div class="col-md-7 col-lg-5">
                <div class="card shadow-sm border-0 rounded-4 p-4 p-md-5">
                    <div class="text-center mb-4">
                        <span class="seccion-etiqueta">Acceso Seguro</span>
                        <h1 class="h3 fw-bold mt-2">Iniciar Sesión</h1>
                        <p class="text-muted small">Ingresa tus credenciales para acceder a tus pedidos y carrito.</p>
                    </div>

                    <div id="login-alerta" class="alert d-none" role="alert"></div>

                    <form id="form-login" novalidate>
                        <div class="mb-3">
                            <label for="login-email" class="form-label fw-semibold">Correo Electrónico</label>
                            <input type="email" class="form-control" id="login-email" name="email"
                                placeholder="ejemplo@happykids.cl" required autocomplete="email">
                        </div>

                        <div class="mb-4">
                            <label for="login-password" class="form-label fw-semibold">Contraseña</label>
                            <input type="password" class="form-control" id="login-password" name="password"
                                placeholder="••••••••" required autocomplete="current-password">
                        </div>

                        <button id="btn-login-submit" type="submit" class="btn btn-primary w-100 py-2 fw-bold">
                            Ingresar
                        </button>
                    </form>

                    <div class="text-center mt-4 pt-3 border-top">
                        <p class="text-muted small mb-1">¿No tienes una cuenta aún?</p>
                        <a href="registro.php" class="text-decoration-none fw-semibold">Crea tu cuenta aquí</a>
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
    <script src="js/login.js"></script>
</body>

</html>