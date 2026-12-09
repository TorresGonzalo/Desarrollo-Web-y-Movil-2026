"""
Happy Kids - GraphQL Gateway Privado (Strawberry)
- Solo acepta llamadas del API Gateway con gw_graphql_secret.
- Propaga X-User-Token (JWT RS256) hacia orders_service y payments_service (herencia segura de propiedad 403/404).
- DataLoader real para eliminar consultas N+1 a inventory_service.
- Manejo explícito de errores parciales en errors[] cuando inventory o payments no responden.
"""
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, HTTPException, Request
from graphql import GraphQLError
import strawberry
from strawberry.dataloader import DataLoader
from strawberry.extensions import AddValidationRules
from strawberry.fastapi import GraphQLRouter

from shared.app_factory import create_service_app
from shared.config import ServiceSettings
from shared.http_client import call_service
from shared.secrets import VaultSecretProvider
from shared.security import JWKSVerifier, make_service_auth_dependency

from .schema import (
    DepthAndCostRule,
    ItemAgregado,
    MetricsExtension,
    NoIntrospectionRule,
    PagoResumen,
    PedidoAgregado,
    PedidosPaginados,
    ProductoDetalle,
)

settings = ServiceSettings(service_name="graphql_gateway", port=8004, vault_secret_path="happykids/graphql")
secret_provider = VaultSecretProvider(
    vault_addr=settings.vault_addr,
    role_id_file=settings.vault_role_id_file,
    secret_id_file=settings.vault_secret_id_file,
    secret_path=settings.vault_secret_path,
)

jwks_verifier: Optional[JWKSVerifier] = None


@asynccontextmanager
async def lifespan(_app):
    global jwks_verifier
    await secret_provider.load_all()
    jwks_verifier = JWKSVerifier(
        jwks_url=f"{settings.auth_url}/.well-known/jwks.json",
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        ttl_seconds=settings.jwks_cache_ttl_seconds,
    )
    yield


require_gateway = make_service_auth_dependency(secret_provider.load_all, {"gateway": "gw_graphql_secret"})


async def _fetch_payment_for_order(order_id: str, user_token: str, secrets_map: dict[str, str]) -> Optional[PagoResumen]:
    try:
        resp = await call_service(
            "GET",
            f"{settings.payments_url}/internal/payments/by-order/{order_id}",
            service_token=secrets_map["gql_payments_read"],
            user_token=user_token,
            timeout=2.0,
        )
    except Exception as exc:
        raise GraphQLError(
            "Servicio de pagos no disponible",
            extensions={"code": "PAYMENTS_UNAVAILABLE"},
        ) from exc

    if resp.status_code == 403:
        raise GraphQLError("No autorizado para ver el pago", extensions={"code": "FORBIDDEN"})
    if resp.status_code != 200:
        raise GraphQLError("Error consultando pagos", extensions={"code": "PAYMENTS_UNAVAILABLE"})

    data = resp.json()
    if not data:
        return None
    return PagoResumen(
        paymentId=data["paymentId"],
        status=data["status"],
        metodoPago=data["metodoPago"],
        monto=float(data["monto"]),
        receiptNumber=data.get("receiptNumber"),
    )


def _map_order_to_gql(order_data: dict) -> PedidoAgregado:
    items = [
        ItemAgregado(
            id_prod=it["id_prod"],
            nombreProducto=it.get("nombre", it.get("nombreProducto", "Juguete")),
            cantidad=int(it["cantidad"]),
            precioUnitario=float(it["precioUnitario"]),
            subtotal=float(it["subtotal"]),
        )
        for it in order_data["items"]
    ]
    return PedidoAgregado(
        orderId=order_data["orderId"],
        userId=order_data["userId"],
        status=order_data["status"],
        total=float(order_data["total"]),
        createdAt=order_data["createdAt"],
        items=items,
    )


@strawberry.type
class Query:
    @strawberry.field
    async def pedido_resumen(self, order_id: str, info: strawberry.Info) -> Optional[PedidoAgregado]:
        user_token = info.context["user_token"]
        secrets_map = info.context["secrets_map"]

        try:
            ord_resp = await call_service(
                "GET",
                f"{settings.orders_url}/api/v1/orders/{order_id}",
                service_token=secrets_map["gql_orders_read"],
                user_token=user_token,
                timeout=2.0,
            )
        except Exception as exc:
            raise GraphQLError("Servicio de pedidos no disponible", extensions={"code": "ORDERS_UNAVAILABLE"}) from exc

        if ord_resp.status_code == 404:
            raise GraphQLError("Pedido no encontrado", extensions={"code": "NOT_FOUND"})
        if ord_resp.status_code == 403:
            raise GraphQLError("No tienes permiso para acceder a este pedido", extensions={"code": "FORBIDDEN"})
        if ord_resp.status_code != 200:
            raise GraphQLError("Error al consultar el pedido", extensions={"code": "ORDERS_UNAVAILABLE"})

        return _map_order_to_gql(ord_resp.json())

    @strawberry.field
    async def mis_pedidos(
        self,
        info: strawberry.Info,
        page: int = 1,
        size: int = 20,
    ) -> PedidosPaginados:
        if page < 1 or size < 1 or size > 50:
            raise GraphQLError("Parámetros de paginación inválidos (size entre 1 y 50)", extensions={"code": "BAD_REQUEST"})

        user_token = info.context["user_token"]
        secrets_map = info.context["secrets_map"]

        try:
            ord_resp = await call_service(
                "GET",
                f"{settings.orders_url}/api/v1/orders",
                service_token=secrets_map["gql_orders_read"],
                user_token=user_token,
                params={"page": page, "size": size},
                timeout=2.0,
            )
        except Exception as exc:
            raise GraphQLError("Servicio de pedidos no disponible", extensions={"code": "ORDERS_UNAVAILABLE"}) from exc

        if ord_resp.status_code != 200:
            raise GraphQLError("Error listando pedidos", extensions={"code": "ORDERS_UNAVAILABLE"})

        data = ord_resp.json()
        return PedidosPaginados(
            items=[_map_order_to_gql(o) for o in data["items"]],
            page=data["page"],
            size=data["size"],
            total=data["total"],
        )


schema = strawberry.Schema(
    query=Query,
    extensions=[
        AddValidationRules([NoIntrospectionRule, DepthAndCostRule]),
        MetricsExtension,
    ],
)


async def get_context(request: Request):
    user_token = request.headers.get("X-User-Token")
    if not user_token:
        raise HTTPException(status_code=401, detail="Autenticación requerida")
    principal = await jwks_verifier.verify_token(user_token)
    if not any(r in principal.roles for r in ("CLIENTE", "ADMIN")):
        raise HTTPException(status_code=403, detail="Rol sin permisos para GraphQL")

    secrets_map = await secret_provider.load_all()
    ctx: dict = {
        "request": request,
        "user": principal,
        "user_token": user_token,
        "secrets_map": secrets_map,
        "inventory_calls": [0],
        "fetch_payment": lambda oid: _fetch_payment_for_order(oid, user_token, secrets_map),
    }

    async def batch_load_products(keys: list[str]) -> list[Optional[ProductoDetalle] | GraphQLError]:
        ctx["inventory_calls"][0] += 1
        unique_ids = list(dict.fromkeys(keys))
        try:
            resp = await call_service(
                "GET",
                f"{settings.inventory_url}/internal/products",
                service_token=secrets_map["gql_inventory_read"],
                params={"ids": ",".join(unique_ids)},
                timeout=2.0,
            )
            if resp.status_code != 200:
                raise RuntimeError(f"status {resp.status_code}")
            products_by_id = {p["id_prod"]: p for p in resp.json()}
        except Exception:
            err = GraphQLError(
                "Inventario temporalmente no disponible",
                extensions={"code": "INVENTORY_UNAVAILABLE"},
            )
            return [err for _ in keys]

        results: list[Optional[ProductoDetalle] | GraphQLError] = []
        for k in keys:
            p = products_by_id.get(k)
            if p:
                results.append(
                    ProductoDetalle(
                        id_prod=p["id_prod"],
                        nombre=p["nombre"],
                        precio=float(p["precio"]),
                        categoria=p.get("categoria"),
                        imagen=p.get("imagen", ""),
                    )
                )
            else:
                results.append(None)
        return results

    ctx["product_loader"] = DataLoader(load_fn=batch_load_products, max_batch_size=50)
    return ctx


app, logger = create_service_app(
    title="Happy Kids - GraphQL Gateway",
    service_name="graphql_gateway",
    log_level=settings.log_level,
    lifespan=lifespan,
    health_checks={"vault": secret_provider.health_check},
)

graphql_router = GraphQLRouter(schema, context_getter=get_context, graphql_ide=None)
app.include_router(graphql_router, prefix="/graphql", dependencies=[Depends(require_gateway)])