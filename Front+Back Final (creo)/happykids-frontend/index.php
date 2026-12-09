<!DOCTYPE html>
<html lang="es">

<head>
    <title>Happy Kids | Inicio</title>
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
            <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#menuPrincipal"
                aria-controls="menuPrincipal" aria-expanded="false" aria-label="Abrir menú">
                <span class="navbar-toggler-icon"></span>
            </button>
            <div class="collapse navbar-collapse" id="menuPrincipal">
                <ul class="navbar-nav ms-auto align-items-lg-center">
                    <li class="nav-item">
                        <a class="nav-link active" aria-current="page" href="index.php">Inicio</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="juguetes.php">Juguetes</a>
                    </li>
                    <li class="nav-item dropdown">
                        <a class="nav-link dropdown-toggle" href="#" role="button" data-bs-toggle="dropdown" aria-expanded="false">
                            Categorías
                        </a>
                        <ul class="dropdown-menu">
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Peluches">🧸 Peluches</a></li>
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Puzzles">🧩 Puzzles</a></li>
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Construcci%C3%B3n">🧱 Construcción</a></li>
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Educativos">🧠 Educativos</a></li>
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Manualidades">🎨 Manualidades</a></li>
                            <li><a class="dropdown-item" href="juguetes.php?categoria=Juegos%20de%20mesa">🎲 Juegos de mesa</a></li>
                        </ul>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="nosotros.php">Nosotros</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="contacto.php">Contacto</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link carrito-link" href="carrito.php">
                            🛒 Carrito
                            <span id="nav-carrito-badge" class="badge bg-warning text-dark ms-1 d-none">0</span>
                        </a>
                    </li>
                    <li class="nav-item" id="nav-auth-slot"></li>
                </ul>
            </div>
        </div>
    </nav>

    <main>
        <section class="hero-principal">
            <div class="container">
                <div class="hero-contenido text-center">
                    <span class="hero-etiqueta">Jugar, descubrir y aprender</span>
                    <h1>HAPPY KIDS</h1>
                    <p class="hero-eslogan">Aprende jugando</p>
                    <p class="hero-descripcion">
                        Descubre juguetes didácticos que convierten cada momento de juego en una nueva oportunidad para imaginar, crear y aprender.
                    </p>
                    <a href="juguetes.php" class="btn btn-primary btn-lg">Ver juguetes</a>
                </div>
            </div>
        </section>

        <section class="productos-destacados py-5">
            <div class="container">
                <div class="text-center seccion-titulo mb-5">
                    <span class="seccion-etiqueta">Descubre nuestros favoritos</span>
                    <h2>Productos destacados</h2>
                    <p>Conoce algunos de los juguetes disponibles en nuestro inventario actual.</p>
                </div>

                <div id="destacados-estado"></div>
                <div id="lista-destacados" class="row g-4"></div>

                <div class="text-center mt-5">
                    <a href="juguetes.php" class="btn btn-primary">Ver todos los juguetes</a>
                </div>
            </div>
        </section>

        <section class="seccion-informativa py-5">
            <div class="container text-center">
                <span class="seccion-etiqueta">Nuestra propuesta</span>
                <h2>Jugar también es aprender</h2>
                <p class="lead">
                    En Happy Kids buscamos que cada juguete sea una nueva experiencia para descubrir, crear y aprender.
                </p>
                <a href="nosotros.php" class="btn btn-outline-dark">Conoce Happy Kids</a>
            </div>
        </section>
    </main>

    <footer class="footer-happy">
        <div class="container text-center">
            <strong class="footer-logo">HAPPY KIDS</strong>
            <p class="footer-eslogan">Aprende jugando</p>
            <div class="footer-enlaces">
                <a href="contacto.php">Contáctanos</a>
                <span>•</span>
                <a href="#">X</a>
                <a href="#">Instagram</a>
                <a href="#">Facebook</a>
            </div>
            <p class="footer-copy">2026 © Happy Kids. Todos los derechos reservados.</p>
        </div>
    </footer>

    <script src="js/config.js"></script>
    <script src="js/api.js"></script>
    <script src="js/ui.js"></script>
    <script src="js/index.js"></script>

</body>

</html>