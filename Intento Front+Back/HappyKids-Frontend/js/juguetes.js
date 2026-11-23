const parametros = new URLSearchParams(window.location.search);
const categoriaSeleccionada = parametros.get("categoria");
const contenedor = document.getElementById("lista-juguetes");
const tituloFiltro = document.getElementById("titulo-filtro");

async function cargarCatalogo() {
    contenedor.innerHTML = `<div class="col-12 text-center py-4"><div class="spinner-border text-primary" role="status"></div><p class="mt-2">Conectando con API Gateway...</p></div>`;

    try {
        const juguetes = await obtenerJuguetesAPI();
        let juguetesMostrar = juguetes;

        if (categoriaSeleccionada) {
            const catNorm = normalizarTexto(categoriaSeleccionada);
            juguetesMostrar = juguetes.filter(j => j.categoria === catNorm);
        }

        if (categoriaSeleccionada && juguetesMostrar.length > 0) {
            const nombreCategoria = juguetesMostrar[0].categoriaNombre;
            tituloFiltro.innerHTML = `<h2>${nombreCategoria}</h2><p>Juguetes de la categoría ${nombreCategoria.toLowerCase()}.</p>`;
        } else {
            tituloFiltro.innerHTML = `<h2>Todos nuestros juguetes</h2><p>Explora nuestra colección completa en tiempo real.</p>`;
        }

        contenedor.innerHTML = "";
        if (juguetesMostrar.length === 0) {
            contenedor.innerHTML = `<div class="col-12 text-center"><div class="alert alert-warning">No encontramos juguetes en esta categoría.</div></div>`;
            return;
        }

        juguetesMostrar.forEach(juguete => {
            contenedor.innerHTML += `
                <div class="col-md-6 col-lg-4">
                    <article class="card producto-card h-100">
                        <img src="${juguete.imagen}" class="card-img-top" alt="${juguete.nombre}">
                        <div class="card-body text-center">
                            <span class="producto-categoria">${juguete.categoriaNombre}</span>
                            <h3 class="card-title">${juguete.nombre}</h3>
                            <p class="producto-edad">Stock disponible: ${juguete.stock} unidades</p>
                            <p class="precio">$${juguete.precio.toLocaleString("es-CL")}</p>
                            <a href="juguete.php?id=${juguete.id_prod}" class="btn btn-outline-primary">Ver juguete</a>
                        </div>
                    </article>
                </div>
            `;
        });
    } catch (error) {
        contenedor.innerHTML = `<div class="col-12 text-center"><div class="alert alert-danger">No se pudo conectar con el API Gateway (${error.message}). Verifica que los servicios estén activos.</div></div>`;
    }
}

cargarCatalogo();