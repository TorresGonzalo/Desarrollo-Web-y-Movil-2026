<!DOCTYPE html>
<html lang="es">

<head>
    <title>Happy Kids | Nosotros</title>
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
                    <li class="nav-item"><a class="nav-link active" href="nosotros.php">Nosotros</a></li>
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
            <span class="seccion-etiqueta">Conoce Happy Kids</span>
            <h1>Sobre Nosotros</h1>
            <p>Una juguetería donde aprender y divertirse van de la mano.</p>
        </div>
    </header>

    <main>
        <section class="container py-5">
            <div class="row align-items-center g-5">
                <div class="col-md-6">
                    <span class="seccion-etiqueta">Nuestra historia</span>
                    <h2 class="titulo-seccion">¿Quiénes Somos?</h2>
                    <p>
                        Happy Kids es una juguetería enfocada en ofrecer juguetes didácticos que combinan diversión, creatividad y aprendizaje temprano.
                    </p>
                    <p>
                        Creemos que jugar es la mejor manera de descubrir ideas nuevas, ejercitar la lógica espacial y desarrollar habilidades motoras.
                    </p>
                </div>
                <div class="col-md-6">
                    <img src="img/nosotros-aprendiendo.jpg" class="img-fluid imagen-nosotros" alt="Niños jugando y aprendiendo">
                </div>
            </div>
        </section>

        <section class="nosotros-mision-vision py-5">
            <div class="container">
                <div class="row g-4">
                    <div class="col-md-6">
                        <div class="info-nosotros h-100">
                            <span class="seccion-etiqueta">Nuestro propósito</span>
                            <h2>Nuestra Misión</h2>
                            <p>Entregar juguetes didácticos que estimulen la curiosidad infantil mediante experiencias significativas.</p>
                        </div>
                    </div>
                    <div class="col-md-6">
                        <div class="info-nosotros h-100">
                            <span class="seccion-etiqueta">Hacia dónde vamos</span>
                            <h2>Nuestra Visión</h2>
                            <p>Ser un referente en juguetes educativos infantiles reconocidos por su calidad y aporte al desarrollo psicomotriz.</p>
                        </div>
                    </div>
                </div>
            </div>
        </section>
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
</body>

</html>