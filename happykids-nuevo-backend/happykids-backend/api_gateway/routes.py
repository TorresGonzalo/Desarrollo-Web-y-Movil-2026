"""
Tabla explícita de rutas permitidas en el API Gateway (HK-R01 a HK-R26).
Elimina por completo el proxy genérico {path:path} y cierra /introspect al exterior.
"""
from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True)
class RouteDef:
    route_id: str
    method: str
    external_path: str
    target: Literal["auth", "clients", "inventory", "orders", "payments", "graphql"]
    target_path: str
    secret_key: str
    access: Literal["anon", "optional", "jwt", "webhook"]
    roles: tuple[str, ...] = field(default_factory=tuple)
    require_idempotency: bool = False
    rate_limit: int = 120
    rate_window_sec: int = 60
    rate_by: Literal["ip", "user"] = "ip"
    max_body_bytes: int = 16384
    timeout_sec: float = 4.0
    summary: str = ""


ROUTES: list[RouteDef] = [
    # Inventario (mantiene rutas originales /api/v1/inventory/products*)
    RouteDef("HK-R01", "GET", "/api/v1/inventory/products", "inventory", "/api/v1/inventory/products", "gw_inventory_secret", "optional", rate_limit=600, summary="Listar catálogo de juguetes didácticos"),
    RouteDef("HK-R02", "GET", "/api/v1/inventory/products/{id_prod}", "inventory", "/api/v1/inventory/products/{id_prod}", "gw_inventory_secret", "optional", rate_limit=600, summary="Ver detalle de un juguete"),
    RouteDef("HK-R03", "POST", "/api/v1/inventory/products", "inventory", "/api/v1/inventory/products", "gw_inventory_secret", "jwt", roles=("ADMIN",), summary="Crear juguete (Admin)"),
    RouteDef("HK-R04", "PUT", "/api/v1/inventory/products/{id_prod}", "inventory", "/api/v1/inventory/products/{id_prod}", "gw_inventory_secret", "jwt", roles=("ADMIN",), summary="Actualizar juguete y stock (Admin)"),
    RouteDef("HK-R05", "POST", "/api/v1/inventory/reservations/expire", "inventory", "/internal/stock/expire-reservations", "gw_inventory_secret", "jwt", roles=("ADMIN",), summary="Ejecutar barrido manual de reservas vencidas (Admin)"),

    # Auth y Usuarios del personal
    RouteDef("HK-R06", "POST", "/api/v1/auth/login", "auth", "/login", "gw_auth_secret", "anon", rate_limit=60, summary="Iniciar sesión con email y contraseña"),
    RouteDef("HK-R07", "POST", "/api/v1/auth/refresh", "auth", "/refresh", "gw_auth_secret", "anon", rate_limit=60, summary="Renovar Access Token rotando Refresh Token"),
    RouteDef("HK-R08", "POST", "/api/v1/auth/logout", "auth", "/logout", "gw_auth_secret", "jwt", summary="Cerrar sesión y revocar Refresh Token"),
    RouteDef("HK-R09", "GET", "/api/v1/users", "auth", "/users", "gw_auth_secret", "jwt", roles=("ADMIN",), summary="Listar cuentas del personal"),
    RouteDef("HK-R10", "POST", "/api/v1/users", "auth", "/users", "gw_auth_secret", "jwt", roles=("ADMIN",), summary="Crear cuenta de personal"),
    RouteDef("HK-R11", "PATCH", "/api/v1/users/{user_id}", "auth", "/users/{user_id}", "gw_auth_secret", "jwt", roles=("ADMIN",), summary="Actualizar rol o estado de personal"),

    # Clientes
    RouteDef("HK-R12", "POST", "/api/v1/clients/register", "clients", "/clients/register", "gw_clients_secret", "anon", rate_limit=30, summary="Registrar nuevo cliente"),
    RouteDef("HK-R13", "GET", "/api/v1/clients/me", "clients", "/clients/me", "gw_clients_secret", "jwt", roles=("CLIENTE", "ADMIN"), summary="Obtener perfil propio y direcciones"),
    RouteDef("HK-R14", "POST", "/api/v1/clients/me/addresses", "clients", "/clients/me/addresses", "gw_clients_secret", "jwt", roles=("CLIENTE", "ADMIN"), summary="Agregar dirección de entrega propia"),
    RouteDef("HK-R15", "GET", "/api/v1/clients", "clients", "/clients", "gw_clients_secret", "jwt", roles=("ADMIN",), rate_by="user", summary="Listar clientes (Admin)"),
    RouteDef("HK-R16", "GET", "/api/v1/clients/{client_id}", "clients", "/clients/{client_id}", "gw_clients_secret", "jwt", roles=("CLIENTE", "ADMIN"), rate_by="user", summary="Detalle de cliente"),
    RouteDef("HK-R17", "PATCH", "/api/v1/clients/{client_id}/status", "clients", "/clients/{client_id}/status", "gw_clients_secret", "jwt", roles=("ADMIN",), summary="Habilitar/deshabilitar cliente (Admin)"),

    # Pedidos
    RouteDef("HK-R18", "POST", "/api/v1/orders", "orders", "/api/v1/orders", "gw_orders_secret", "jwt", roles=("CLIENTE", "ADMIN"), require_idempotency=True, rate_limit=120, rate_by="user", timeout_sec=6.0, summary="Crear pedido con cotización oficial y reserva atómica"),
    RouteDef("HK-R19", "GET", "/api/v1/orders", "orders", "/api/v1/orders", "gw_orders_secret", "jwt", rate_limit=120, rate_by="user", summary="Listar pedidos propios (o todos si Admin)"),
    RouteDef("HK-R20", "GET", "/api/v1/orders/{order_id}", "orders", "/api/v1/orders/{order_id}", "gw_orders_secret", "jwt", rate_limit=120, rate_by="user", summary="Consultar pedido por ID"),
    RouteDef("HK-R21", "POST", "/api/v1/orders/{order_id}/cancel", "orders", "/api/v1/orders/{order_id}/cancel", "gw_orders_secret", "jwt", roles=("CLIENTE", "ADMIN"), rate_by="user", summary="Anular pedido lógicamente y liberar stock"),
    RouteDef("HK-R22", "PATCH", "/api/v1/orders/{order_id}/status", "orders", "/api/v1/orders/{order_id}/status", "gw_orders_secret", "jwt", roles=("ADMIN", "DESPACHO"), summary="Actualizar estado logístico (PAID->PREPARING->SHIPPED->DELIVERED)"),

    # Pagos y Webhook firmado
    RouteDef("HK-R23", "POST", "/api/v1/payments", "payments", "/api/v1/payments", "gw_payments_secret", "jwt", roles=("CLIENTE", "ADMIN"), require_idempotency=True, rate_by="user", timeout_sec=6.0, summary="Iniciar pago con monto oficial desde orders_service"),
    RouteDef("HK-R24", "GET", "/api/v1/payments/{payment_id}", "payments", "/api/v1/payments/{payment_id}", "gw_payments_secret", "jwt", rate_by="user", summary="Consultar transacción de pago"),
    RouteDef("HK-R25", "POST", "/api/v1/payments/webhooks/provider", "payments", "/api/v1/payments/webhooks/provider", "gw_payments_secret", "webhook", max_body_bytes=8192, summary="Receptor de webhook HMAC del proveedor"),

    # GraphQL (solo POST)
    RouteDef("HK-R26", "POST", "/graphql", "graphql", "/graphql", "gw_graphql_secret", "jwt", roles=("CLIENTE", "ADMIN"), rate_limit=120, rate_by="user", timeout_sec=6.0, summary="Consultas agregadas GraphQL"),
]