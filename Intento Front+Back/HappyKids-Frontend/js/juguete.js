const parametrosProducto = new URLSearchParams(window.location.search);
const idProducto = parametrosProducto.get("id");
const contenedorDetalle = document.getElementById("detalle-juguete");
const productoNoEncontrado = document.getElementById("producto-no-encontrado");

async function cargarDetalleJuguete() {
    if (!idProducto) {
        contenedorDetalle.classList.add("d-none");
        productoNoEncontrado.classList.remove("d-none");
        return;
    }

    try {
        const producto = await obtenerJuguetePorIdAPI(idProducto);

        document.title = `Happy Kids | ${producto.nombre}`;
        document.getElementById("imagen-juguete").src = producto.imagen;
        document.getElementById("imagen-juguete").alt = producto.nombre;
        document.getElementById("categoria-juguete").textContent = producto.categoriaNombre;
        document.getElementById("nombre-juguete").textContent = producto.nombre;
        document.getElementById("edad-juguete").textContent = `Stock disponible: ${producto.stock} unidades | ${producto.edad}`;
        document.getElementById("precio-juguete").textContent = `$${producto.precio.toLocaleString("es-CL")}`;
        document.getElementById("descripcion-juguete").textContent = producto.descripcion;

        let cantidad = 1;
        const textoCantidad = document.getElementById("cantidad-juguete");

        document.getElementById("sumar-cantidad").addEventListener("click", () => {
            cantidad++;
            textoCantidad.textContent = cantidad;
        });

        document.getElementById("restar-cantidad").addEventListener("click", () => {
            if (cantidad > 1) {
                cantidad--;
                textoCantidad.textContent = cantidad;
            }
        });

        document.getElementById("agregar-carrito").addEventListener("click", () => {
            let carrito = JSON.parse(localStorage.getItem("happyKidsCarrito")) || [];
            const productoExistente = carrito.find(item => Number(item.id) === producto.id);

            if (productoExistente) {
                productoExistente.cantidad += cantidad;
            } else {
                carrito.push({ id: producto.id, cantidad: cantidad });
            }

            localStorage.setItem("happyKidsCarrito", JSON.stringify(carrito));
            const mensaje = document.getElementById("mensaje-carrito");
            mensaje.classList.remove("d-none");
            setTimeout(() => mensaje.classList.add("d-none"), 2500);
        });
    } catch (error) {
        contenedorDetalle.classList.add("d-none");
        productoNoEncontrado.classList.remove("d-none");
    }
}

cargarDetalleJuguete();