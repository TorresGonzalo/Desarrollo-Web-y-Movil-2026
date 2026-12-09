"""
Happy Kids - Orders Service
Autoridad del ciclo de vida del pedido.
- Precios oficiales y reserva atómica de stock vía Saga con inventory_service.
- Propiedad estricta del recurso: 403 Forbidden si pertenece a otro usuario, 404 si no existe.
- Prohibido pasar manualmente a PAID desde rutas públicas (exclusivo de payments_service).
- Anulación lógica conservando historial, motivo, responsable y liberación de stock.
"""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import hashlib
import json
from typing import List, Literal, Optional
import uuid

from fastapi import Depends, Header, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import DuplicateKeyError

from shared.app_factory import create_service_app
from shared.config import ServiceSettings
from shared.db import MongoManager
from shared.errors import AppError
from shared.http_client import call_service
from shared.secrets import VaultSecretProvider
from shared.security import JWKSVerifier, UserPrincipal, make_service_auth_dependency, make_user_dependency

LOGISTIC_TRANSITIONS = {
    "PAID": ["PREPARING"],
    "PREPARING": ["SHIPPED"],
    "SHIPPED": ["DELIVERED"],
}

settings = ServiceSettings(service_name="orders_service", port=8002, vault_secret_path="happykids/orders")
secret_provider = VaultSecretProvider(
    vault_addr=settings.vault_addr,
    role_id_file=settings.vault_role_id_file,
    secret_id_file=settings.vault_secret_id_file,
    secret_path=settings.vault_secret_path,
)

mongo: Optional[MongoManager] = None
jwks_verifier: Optional[JWKSVerifier] = None


@asynccontextmanager
async def lifespan(_app):
    global mongo, jwks_verifier
    secrets_map = await secret_provider.load_all()
    mongo = MongoManager(secrets_map["db_uri"], "hk_orders")
    mongo.connect()
    await mongo.db["orders"].create_index("orderId", unique=True)
    await mongo.db["orders"].create_index([("userId", 1), ("createdAt", -1)])
    await mongo.db["orders"].create_index(
        [("userId", 1), ("idempotencyKey", 1)],
        unique=True,
        partialFilterExpression={"idempotencyKey": {"$type": "string"}},
    )
    jwks_verifier = JWKSVerifier(
        jwks_url=f"{settings.auth_url}/.well-known/jwks.json",
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        ttl_seconds=settings.jwks_cache_ttl_seconds,
    )
    yield
    mongo.close()


async def _health_db() -> bool:
    return await mongo.health_check() if mongo else False


app, logger = create_service_app(
    title="Happy Kids - Orders Service",
    service_name="orders_service",
    log_level=settings.log_level,
    lifespan=lifespan,
    health_checks={"mongodb": _health_db},
)

require_gateway = make_service_auth_dependency(secret_provider.load_all, {"gateway": "gw_orders_secret"})
require_gateway_or_graphql = make_service_auth_dependency(
    secret_provider.load_all,
    {"gateway": "gw_orders_secret", "graphql": "gql_orders_read"},
)
require_payments = make_service_auth_dependency(secret_provider.load_all, {"payments": "payments_orders_secret"})
require_inventory = make_service_auth_dependency(secret_provider.load_all, {"inventory": "inventory_orders_secret"})


async def require_user(request: Request) -> UserPrincipal:
    return await make_user_dependency(jwks_verifier)(request, request.headers.get("X-User-Token"))


async def require_cliente(request: Request) -> UserPrincipal:
    return await make_user_dependency(jwks_verifier, required_roles=["CLIENTE", "ADMIN"])(
        request, request.headers.get("X-User-Token")
    )


async def require_staff(request: Request) -> UserPrincipal:
    return await make_user_dependency(jwks_verifier, required_roles=["ADMIN", "DESPACHO"])(
        request, request.headers.get("X-User-Token")
    )


class ItemPedidoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id_prod: str = Field(min_length=1, max_length=64)
    cantidad: int = Field(ge=1, le=50)


class ShippingDetails(BaseModel):
    direccion: str = Field(min_length=4, max_length=150)
    ciudad: str = Field(min_length=2, max_length=80)
    comuna: Optional[str] = Field(default=None, max_length=80)


class PedidoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: List[ItemPedidoIn] = Field(min_length=1, max_length=30)
    addressId: Optional[str] = Field(default=None, max_length=80)
    shippingDetails: Optional[ShippingDetails] = None
    reservationTtlSeconds: Optional[int] = Field(default=None, ge=1, le=3600)


class CancelOrderIn(BaseModel):
    motivo: str = Field(min_length=5, max_length=250)


class LogisticStatusIn(BaseModel):
    status: Literal["PAID", "PREPARING", "SHIPPED", "DELIVERED"]


def _order_dto(doc: dict) -> dict:
    return {
        "orderId": doc["orderId"],
        "userId": doc["userId"],
        "total": float(doc["total"]),
        "status": doc["status"],
        "reservationId": doc.get("reservationId"),
        "items": doc["items"],
        "shippingDetails": doc["shippingDetails"],
        "cancellationReason": doc.get("cancellationReason"),
        "cancelledAt": doc["cancelledAt"].isoformat() if doc.get("cancelledAt") else None,
        "cancelledBy": doc.get("cancelledBy"),
        "paidAt": doc["paidAt"].isoformat() if doc.get("paidAt") else None,
        "createdAt": doc["createdAt"].isoformat(),
    }


def _check_ownership(doc: Optional[dict], user: UserPrincipal) -> dict:
    if not doc:
        raise AppError(404, "ORDER_NOT_FOUND", "Pedido no encontrado")
    if "ADMIN" in user.roles:
        return doc
    if "DESPACHO" in user.roles and doc["status"] in ("PAID", "PREPARING", "SHIPPED", "DELIVERED"):
        return doc
    if doc["userId"] != user.user_id:
        raise AppError(403, "FORBIDDEN", "No tienes permiso para acceder a un pedido de otro usuario")
    return doc


def _compute_request_hash(items: list[ItemPedidoIn], address_id: Optional[str], shipping: Optional[ShippingDetails]) -> str:
    grouped: dict[str, int] = {}
    for it in items:
        grouped[it.id_prod] = grouped.get(it.id_prod, 0) + it.cantidad
    canonical = {
        "items": sorted(grouped.items()),
        "addressId": address_id,
        "shipping": shipping.model_dump() if shipping else None,
    }
    return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode("utf-8")).hexdigest()


@app.post("/api/v1/orders", status_code=201, dependencies=[Depends(require_gateway)], tags=["Pedidos"])
async def crear_pedido(
    body: PedidoIn,
    request: Request,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: UserPrincipal = Depends(require_cliente),
):
    if not idempotency_key or len(idempotency_key.strip()) < 8:
        raise AppError(400, "IDEMPOTENCY_KEY_REQUIRED", "Cabecera Idempotency-Key es obligatoria")
    idem_key = idempotency_key.strip()

    if not body.addressId and not body.shippingDetails:
        raise AppError(400, "SHIPPING_REQUIRED", "Debes indicar addressId o shippingDetails")

    req_hash = _compute_request_hash(body.items, body.addressId, body.shippingDetails)
    existing = await mongo.db["orders"].find_one({"userId": user.user_id, "idempotencyKey": idem_key})
    if existing:
        if existing.get("requestHash") != req_hash:
            raise AppError(409, "IDEMPOTENCY_CONFLICT", "La Idempotency-Key ya fue usada con otro pedido")
        return JSONResponse(status_code=200, content=_order_dto(existing), headers={"Idempotent-Replayed": "true"})

    secrets_map = await secret_provider.load_all()

    if body.addressId:
        cli_resp = await call_service(
            "GET",
            f"{settings.clients_url}/internal/clients/{user.user_id}/addresses/{body.addressId}",
            service_token=secrets_map["orders_clients_secret"],
            timeout=settings.http_timeout_seconds,
        )
        if cli_resp.status_code == 404:
            raise AppError(404, "ADDRESS_NOT_FOUND", "La dirección indicada no pertenece al cliente")
        if cli_resp.status_code != 200:
            raise AppError(503, "CLIENTS_UNAVAILABLE", "No fue posible validar la dirección del cliente")
        addr = cli_resp.json()
        shipping_dict = {"direccion": addr["direccion"], "comuna": addr["comuna"], "ciudad": addr["ciudad"]}
    else:
        shipping_dict = body.shippingDetails.model_dump()

    order_id = f"ord-{uuid.uuid4()}"
    reserve_payload = {
        "orderId": order_id,
        "items": [it.model_dump() for it in body.items],
    }
    if body.reservationTtlSeconds is not None:
        reserve_payload["ttlSeconds"] = body.reservationTtlSeconds

    inv_resp = await call_service(
        "POST",
        f"{settings.inventory_url}/internal/stock/quote-and-reserve",
        service_token=secrets_map["orders_inventory_secret"],
        json_body=reserve_payload,
        timeout=settings.http_timeout_seconds,
    )
    if inv_resp.status_code != 200:
        err_data = inv_resp.json().get("error", {}) if inv_resp.content else {}
        raise AppError(
            inv_resp.status_code,
            err_data.get("code", "RESERVATION_FAILED"),
            err_data.get("message", "No fue posible cotizar y reservar stock"),
        )

    res_data = inv_resp.json()
    official_items = res_data["items"]
    official_total = round(sum(float(it["subtotal"]) for it in official_items), 2)
    now = datetime.now(timezone.utc)

    order_doc = {
        "orderId": order_id,
        "userId": user.user_id,
        "items": official_items,
        "shippingDetails": shipping_dict,
        "total": official_total,
        "status": "PENDING_PAYMENT",
        "reservationId": res_data["reservationId"],
        "idempotencyKey": idem_key,
        "requestHash": req_hash,
        "statusHistory": [{"status": "PENDING_PAYMENT", "at": now.isoformat(), "by": user.user_id}],
        "createdAt": now,
        "updatedAt": now,
    }

    try:
        await mongo.db["orders"].insert_one(order_doc)
    except DuplicateKeyError:
        await call_service(
            "POST",
            f"{settings.inventory_url}/internal/stock/release",
            service_token=secrets_map["orders_inventory_secret"],
            json_body={"orderId": order_id, "reason": "IDEMPOTENCY_RACE"},
            timeout=settings.http_timeout_seconds,
        )
        winner = await mongo.db["orders"].find_one({"userId": user.user_id, "idempotencyKey": idem_key})
        if winner and winner.get("requestHash") == req_hash:
            return JSONResponse(status_code=200, content=_order_dto(winner), headers={"Idempotent-Replayed": "true"})
        raise AppError(409, "IDEMPOTENCY_CONFLICT", "Conflicto de idempotencia")
    except Exception as exc:
        try:
            await call_service(
                "POST",
                f"{settings.inventory_url}/internal/stock/release",
                service_token=secrets_map["orders_inventory_secret"],
                json_body={"orderId": order_id, "reason": "ORDER_PERSIST_FAILED"},
                timeout=settings.http_timeout_seconds,
            )
        except Exception:
            logger.error("saga_release_compensation_failed", extra={"extra_data": {"order_id": order_id}})
        raise AppError(500, "ORDER_CREATE_FAILED", "No fue posible registrar el pedido") from exc

    return _order_dto(order_doc)


@app.get("/api/v1/orders", dependencies=[Depends(require_gateway_or_graphql)], tags=["Pedidos"])
async def listar_pedidos(
    page: int = Query(default=1, ge=1, le=1000),
    size: int = Query(default=20, ge=1, le=50),
    user: UserPrincipal = Depends(require_user),
):
    query = {} if "ADMIN" in user.roles else {"userId": user.user_id}
    skip = (page - 1) * size
    total = await mongo.db["orders"].count_documents(query)
    cursor = mongo.db["orders"].find(query).sort("createdAt", -1).skip(skip).limit(size)
    return {"items": [_order_dto(doc) async for doc in cursor], "page": page, "size": size, "total": total}


@app.get("/api/v1/orders/{order_id}", dependencies=[Depends(require_gateway_or_graphql)], tags=["Pedidos"])
async def obtener_pedido(order_id: str, user: UserPrincipal = Depends(require_user)):
    doc = await mongo.db["orders"].find_one({"orderId": order_id})
    _check_ownership(doc, user)
    return _order_dto(doc)


@app.post("/api/v1/orders/{order_id}/cancel", dependencies=[Depends(require_gateway)], tags=["Pedidos"])
async def anular_pedido(order_id: str, body: CancelOrderIn, user: UserPrincipal = Depends(require_cliente)):
    doc = await mongo.db["orders"].find_one({"orderId": order_id})
    _check_ownership(doc, user)

    if doc["status"] == "CANCELLED":
        return _order_dto(doc)
    if doc["status"] == "DELIVERED":
        raise AppError(409, "INVALID_TRANSITION", "Un pedido ya entregado no puede anularse")
    if "ADMIN" not in user.roles and doc["status"] != "PENDING_PAYMENT":
        raise AppError(409, "INVALID_TRANSITION", "Solo un administrador puede anular pedidos ya pagados")

    secrets_map = await secret_provider.load_all()
    if doc["status"] == "PENDING_PAYMENT":
        rel_resp = await call_service(
            "POST",
            f"{settings.inventory_url}/internal/stock/release",
            service_token=secrets_map["orders_inventory_secret"],
            json_body={"orderId": order_id, "reason": "ORDER_CANCELLED"},
            timeout=settings.http_timeout_seconds,
        )
        if rel_resp.status_code not in (200, 404):
            raise AppError(503, "INVENTORY_UNAVAILABLE", "No fue posible liberar la reserva de stock")

    now = datetime.now(timezone.utc)
    await mongo.db["orders"].update_one(
        {"orderId": order_id},
        {
            "$set": {
                "status": "CANCELLED",
                "cancellationReason": body.motivo.strip(),
                "cancelledAt": now,
                "cancelledBy": user.user_id,
                "updatedAt": now,
            },
            "$push": {"statusHistory": {"status": "CANCELLED", "at": now.isoformat(), "by": user.user_id}},
        },
    )
    updated = await mongo.db["orders"].find_one({"orderId": order_id})
    return _order_dto(updated)


@app.patch("/api/v1/orders/{order_id}/status", dependencies=[Depends(require_gateway)], tags=["Despacho / Admin"])
async def actualizar_estado_logistico(order_id: str, body: LogisticStatusIn, user: UserPrincipal = Depends(require_staff)):
    if body.status == "PAID":
        raise AppError(403, "DIRECT_PAID_FORBIDDEN", "No está permitido marcar un pedido como PAID directamente; debe confirmarse vía payments_service")

    doc = await mongo.db["orders"].find_one({"orderId": order_id})
    if not doc:
        raise AppError(404, "ORDER_NOT_FOUND", "Pedido no encontrado")

    allowed_next = LOGISTIC_TRANSITIONS.get(doc["status"], [])
    if body.status not in allowed_next:
        raise AppError(409, "INVALID_TRANSITION", f"Transición no permitida: {doc['status']} -> {body.status}")

    now = datetime.now(timezone.utc)
    await mongo.db["orders"].update_one(
        {"orderId": order_id},
        {
            "$set": {"status": body.status, "updatedAt": now},
            "$push": {"statusHistory": {"status": body.status, "at": now.isoformat(), "by": user.user_id}},
        },
    )
    updated = await mongo.db["orders"].find_one({"orderId": order_id})
    return _order_dto(updated)


@app.get("/internal/orders/{order_id}", dependencies=[Depends(require_payments)], tags=["Interno"])
async def internal_get_order(order_id: str):
    doc = await mongo.db["orders"].find_one({"orderId": order_id})
    if not doc:
        raise AppError(404, "ORDER_NOT_FOUND", "Pedido no encontrado")
    return _order_dto(doc)


@app.patch("/internal/orders/{order_id}/payment-confirmation", dependencies=[Depends(require_payments)], tags=["Interno"])
async def internal_confirm_payment(order_id: str):
    doc = await mongo.db["orders"].find_one({"orderId": order_id})
    if not doc:
        raise AppError(404, "ORDER_NOT_FOUND", "Pedido no encontrado")
    if doc["status"] == "PAID":
        return {"orderId": order_id, "status": "PAID", "idempotent": True}
    if doc["status"] == "CANCELLED":
        raise AppError(409, "ORDER_ALREADY_CANCELLED", "El pedido fue cancelado o su reserva expiró")
    if doc["status"] != "PENDING_PAYMENT":
        raise AppError(409, "INVALID_STATE", f"El pedido está en estado {doc['status']}")

    secrets_map = await secret_provider.load_all()
    conf_resp = await call_service(
        "POST",
        f"{settings.inventory_url}/internal/stock/confirm",
        service_token=secrets_map["orders_inventory_secret"],
        json_body={"orderId": order_id},
        timeout=settings.http_timeout_seconds,
    )
    if conf_resp.status_code == 409:
        raise AppError(409, "ORDER_RESERVATION_EXPIRED", "La reserva de stock ya no está activa")
    if conf_resp.status_code != 200:
        raise AppError(503, "INVENTORY_UNAVAILABLE", "No fue posible confirmar el descuento de stock")

    now = datetime.now(timezone.utc)
    res = await mongo.db["orders"].update_one(
        {"orderId": order_id, "status": "PENDING_PAYMENT"},
        {
            "$set": {"status": "PAID", "paidAt": now, "updatedAt": now},
            "$push": {"statusHistory": {"status": "PAID", "at": now.isoformat(), "by": "payments_service"}},
        },
    )
    if res.matched_count == 0:
        latest = await mongo.db["orders"].find_one({"orderId": order_id})
        if latest and latest["status"] == "PAID":
            return {"orderId": order_id, "status": "PAID", "idempotent": True}
        raise AppError(409, "ORDER_STATE_CHANGED", "El estado del pedido cambió concurrentemente")

    return {"orderId": order_id, "status": "PAID", "idempotent": False}


@app.patch("/internal/orders/{order_id}/expire", dependencies=[Depends(require_inventory)], tags=["Interno"])
async def internal_expire_order(order_id: str):
    now = datetime.now(timezone.utc)
    await mongo.db["orders"].update_one(
        {"orderId": order_id, "status": "PENDING_PAYMENT"},
        {
            "$set": {
                "status": "CANCELLED",
                "cancellationReason": "RESERVATION_EXPIRED",
                "cancelledAt": now,
                "cancelledBy": "inventory_service",
                "updatedAt": now,
            },
            "$push": {"statusHistory": {"status": "CANCELLED", "at": now.isoformat(), "by": "inventory_service"}},
        },
    )
    return {"orderId": order_id, "status": "CANCELLED"}