"""
Happy Kids - Inventory Service
Autoridad del catálogo de juguetes didácticos, precios oficiales y stock numérico.
Implementa reservas atómicas con transacciones ACID en MongoDB Replica Set (rs0)
y un worker explícito de expiración/liberación de reservas (no depende de TTL).
"""
import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timedelta, timezone
import os
from typing import List, Optional
import uuid

from fastapi import Depends, Query, Request
from pydantic import BaseModel, Field
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from shared.app_factory import create_service_app
from shared.config import ServiceSettings
from shared.db import MongoManager
from shared.errors import AppError
from shared.http_client import call_service
from shared.secrets import VaultSecretProvider
from shared.security import JWKSVerifier, UserPrincipal, make_service_auth_dependency, make_user_dependency

DEFAULT_RESERVATION_TTL_SECONDS = int(os.getenv("RESERVATION_TTL_SECONDS", "900"))
SWEEP_INTERVAL_SECONDS = int(os.getenv("RESERVATION_SWEEP_SECONDS", "15"))

settings = ServiceSettings(service_name="inventory_service", port=8001, vault_secret_path="happykids/inventory")
secret_provider = VaultSecretProvider(
    vault_addr=settings.vault_addr,
    role_id_file=settings.vault_role_id_file,
    secret_id_file=settings.vault_secret_id_file,
    secret_path=settings.vault_secret_path,
)

mongo: Optional[MongoManager] = None
jwks_verifier: Optional[JWKSVerifier] = None
_sweep_task: Optional[asyncio.Task] = None


async def sweep_expired_reservations() -> dict:
    if mongo is None or mongo.db is None:
        return {"expiredCount": 0, "expiredOrderIds": []}

    now = datetime.now(timezone.utc)
    cursor = mongo.db["stock_reservations"].find(
        {"status": "ACTIVE", "expiresAt": {"$lte": now}},
        {"orderId": 1, "reservationId": 1},
    ).limit(50)
    candidates = [doc async for doc in cursor]
    expired_order_ids: list[str] = []

    for cand in candidates:
        order_id = cand["orderId"]

        async def _expire_tx(session):
            res_doc = await mongo.db["stock_reservations"].find_one_and_update(
                {"orderId": order_id, "status": "ACTIVE", "expiresAt": {"$lte": now}},
                {"$set": {"status": "EXPIRED", "expiredAt": now}},
                return_document=ReturnDocument.AFTER,
                session=session,
            )
            if not res_doc:
                return False
            for it in res_doc["items"]:
                await mongo.db["products"].update_one(
                    {"id_prod": it["id_prod"], "stockReservado": {"$gte": it["cantidad"]}},
                    {"$inc": {"stockReservado": -it["cantidad"]}, "$set": {"updatedAt": now}},
                    session=session,
                )
            return True

        changed = await mongo.run_transaction(_expire_tx)
        if changed:
            expired_order_ids.append(order_id)
            try:
                secrets_map = await secret_provider.load_all()
                await call_service(
                    "PATCH",
                    f"{settings.orders_url}/internal/orders/{order_id}/expire",
                    service_token=secrets_map["inventory_orders_secret"],
                    timeout=settings.http_timeout_seconds,
                )
            except Exception as exc:
                logger.warning(
                    "order_expire_notify_failed",
                    extra={"extra_data": {"order_id": order_id, "error": str(exc)}},
                )

    return {"expiredCount": len(expired_order_ids), "expiredOrderIds": expired_order_ids}


async def _sweep_loop():
    while True:
        try:
            await sweep_expired_reservations()
        except Exception as exc:
            logger.error("reservation_sweep_error", extra={"extra_data": {"error": str(exc)}})
        await asyncio.sleep(SWEEP_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(_app):
    global mongo, jwks_verifier, _sweep_task
    secrets_map = await secret_provider.load_all()
    mongo = MongoManager(secrets_map["db_uri"], "hk_inventory")
    mongo.connect()
    await mongo.db["products"].create_index("id_prod", unique=True)
    await mongo.db["products"].create_index("categoria")
    await mongo.db["stock_reservations"].create_index("orderId", unique=True)
    await mongo.db["stock_reservations"].create_index([("status", 1), ("expiresAt", 1)])
    jwks_verifier = JWKSVerifier(
        jwks_url=f"{settings.auth_url}/.well-known/jwks.json",
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        ttl_seconds=settings.jwks_cache_ttl_seconds,
    )
    _sweep_task = asyncio.create_task(_sweep_loop())
    yield
    if _sweep_task:
        _sweep_task.cancel()
        with suppress(asyncio.CancelledError):
            await _sweep_task
    mongo.close()


async def _health_db() -> bool:
    return await mongo.health_check() if mongo else False


app, logger = create_service_app(
    title="Happy Kids - Inventory Service",
    service_name="inventory_service",
    log_level=settings.log_level,
    lifespan=lifespan,
    health_checks={"mongodb": _health_db},
)

require_gateway = make_service_auth_dependency(secret_provider.load_all, {"gateway": "gw_inventory_secret"})
require_orders = make_service_auth_dependency(secret_provider.load_all, {"orders": "orders_inventory_secret"})
require_graphql = make_service_auth_dependency(secret_provider.load_all, {"graphql": "gql_inventory_read"})
require_orders_or_gateway = make_service_auth_dependency(
    secret_provider.load_all,
    {"orders": "orders_inventory_secret", "gateway": "gw_inventory_secret"},
)


async def optional_user(request: Request) -> Optional[UserPrincipal]:
    return await make_user_dependency(jwks_verifier, optional=True)(request, request.headers.get("X-User-Token"))


async def require_admin(request: Request) -> UserPrincipal:
    return await make_user_dependency(jwks_verifier, required_roles=["ADMIN"])(
        request, request.headers.get("X-User-Token")
    )


class ProductoOut(BaseModel):
    id_prod: str
    nombre: str
    precio: float
    stock: int
    stockDisponible: int
    imagen: str
    detalles: Optional[str] = None
    categoria: Optional[str] = None
    edadRecomendada: Optional[str] = None
    activo: bool = True


class ProductoAdminOut(ProductoOut):
    stockFisico: int
    stockReservado: int


class ProductoIn(BaseModel):
    id_prod: Optional[str] = Field(default=None, min_length=1, max_length=64)
    nombre: str = Field(min_length=2, max_length=120)
    precio: float = Field(gt=0, le=10000000)
    stockFisico: int = Field(ge=0, le=100000)
    imagen: str = Field(default="img/juguete-default.png", min_length=1, max_length=250)
    detalles: Optional[str] = Field(default="", max_length=500)
    categoria: str = Field(min_length=2, max_length=60)
    edadRecomendada: Optional[str] = Field(default="3+ años", max_length=40)
    activo: bool = True


class StockItemRequest(BaseModel):
    id_prod: str = Field(min_length=1, max_length=64)
    cantidad: int = Field(ge=1, le=50)


class QuoteReserveRequest(BaseModel):
    orderId: str = Field(min_length=4, max_length=80)
    items: List[StockItemRequest] = Field(min_length=1, max_length=30)
    ttlSeconds: int = Field(default=DEFAULT_RESERVATION_TTL_SECONDS, ge=1, le=3600)


class OrderStockRef(BaseModel):
    orderId: str = Field(min_length=4, max_length=80)
    reason: Optional[str] = Field(default=None, max_length=120)


def _doc_to_public(doc: dict) -> ProductoOut:
    fisico = int(doc.get("stockFisico", 0))
    reservado = int(doc.get("stockReservado", 0))
    disponible = max(0, fisico - reservado)
    return ProductoOut(
        id_prod=doc["id_prod"],
        nombre=doc["nombre"],
        precio=float(doc["precio"]),
        stock=disponible,
        stockDisponible=disponible,
        imagen=doc.get("imagen", ""),
        detalles=doc.get("detalles", ""),
        categoria=doc.get("categoria", ""),
        edadRecomendada=doc.get("edadRecomendada", "3+ años"),
        activo=bool(doc.get("activo", True)),
    )


def _doc_to_admin(doc: dict) -> ProductoAdminOut:
    base = _doc_to_public(doc).model_dump()
    return ProductoAdminOut(
        **base,
        stockFisico=int(doc.get("stockFisico", 0)),
        stockReservado=int(doc.get("stockReservado", 0)),
    )


@app.get("/api/v1/inventory/products", response_model=List[ProductoOut], dependencies=[Depends(require_gateway)], tags=["Inventario"])
async def consultar_catalogo(
    category: Optional[str] = Query(default=None, max_length=60),
    available: Optional[bool] = Query(default=None),
    include_inactive: bool = Query(default=False),
    page: int = Query(default=1, ge=1, le=1000),
    size: int = Query(default=50, ge=1, le=50),
    user: Optional[UserPrincipal] = Depends(optional_user),
):
    is_admin = bool(user and "ADMIN" in user.roles)
    query: dict = {}
    if not (include_inactive and is_admin):
        query["activo"] = True
    if category:
        query["categoria"] = category.strip()
    if available is True:
        query["$expr"] = {"$gt": [{"$subtract": ["$stockFisico", "$stockReservado"]}, 0]}
    elif available is False:
        query["$expr"] = {"$lte": [{"$subtract": ["$stockFisico", "$stockReservado"]}, 0]}

    skip = (page - 1) * size
    cursor = mongo.db["products"].find(query).sort("id_prod", 1).skip(skip).limit(size)
    return [_doc_to_public(doc) async for doc in cursor]


@app.get("/api/v1/inventory/products/{id_prod}", response_model=ProductoOut, dependencies=[Depends(require_gateway)], tags=["Inventario"])
async def ver_detalle(id_prod: str, user: Optional[UserPrincipal] = Depends(optional_user)):
    is_admin = bool(user and "ADMIN" in user.roles)
    doc = await mongo.db["products"].find_one({"id_prod": id_prod})
    if not doc or (not doc.get("activo", True) and not is_admin):
        raise AppError(404, "PRODUCT_NOT_FOUND", "Producto no encontrado")
    return _doc_to_public(doc)


@app.post("/api/v1/inventory/products", response_model=ProductoAdminOut, status_code=201, dependencies=[Depends(require_gateway)], tags=["Admin Inventario"])
async def crear_producto(body: ProductoIn, admin: UserPrincipal = Depends(require_admin)):
    _ = admin
    now = datetime.now(timezone.utc)
    prod_id = body.id_prod.strip() if body.id_prod else f"toy-{uuid.uuid4().hex[:8]}"
    doc = {
        "id_prod": prod_id,
        "nombre": body.nombre.strip(),
        "precio": float(body.precio),
        "stockFisico": body.stockFisico,
        "stockReservado": 0,
        "imagen": body.imagen.strip(),
        "detalles": (body.detalles or "").strip(),
        "categoria": body.categoria.strip(),
        "edadRecomendada": (body.edadRecomendada or "3+ años").strip(),
        "activo": body.activo,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        await mongo.db["products"].insert_one(doc)
    except DuplicateKeyError as exc:
        raise AppError(409, "PRODUCT_EXISTS", "Ya existe un juguete con ese identificador") from exc
    return _doc_to_admin(doc)


@app.put("/api/v1/inventory/products/{id_prod}", response_model=ProductoAdminOut, dependencies=[Depends(require_gateway)], tags=["Admin Inventario"])
async def actualizar_producto(id_prod: str, body: ProductoIn, admin: UserPrincipal = Depends(require_admin)):
    _ = admin
    doc = await mongo.db["products"].find_one({"id_prod": id_prod})
    if not doc:
        raise AppError(404, "PRODUCT_NOT_FOUND", "Producto no encontrado")

    reservado = int(doc.get("stockReservado", 0))
    if body.stockFisico < reservado:
        raise AppError(
            409,
            "STOCK_BELOW_RESERVED",
            f"No puedes fijar stockFisico ({body.stockFisico}) menor al stock actualmente reservado ({reservado})",
        )

    now = datetime.now(timezone.utc)
    updated = await mongo.db["products"].find_one_and_update(
        {"id_prod": id_prod},
        {
            "$set": {
                "nombre": body.nombre.strip(),
                "precio": float(body.precio),
                "stockFisico": body.stockFisico,
                "imagen": body.imagen.strip(),
                "detalles": (body.detalles or "").strip(),
                "categoria": body.categoria.strip(),
                "edadRecomendada": (body.edadRecomendada or "3+ años").strip(),
                "activo": body.activo,
                "updatedAt": now,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    return _doc_to_admin(updated)


@app.post("/internal/stock/quote-and-reserve", dependencies=[Depends(require_orders)], tags=["Interno Stock"])
async def internal_quote_and_reserve(body: QuoteReserveRequest):
    grouped: dict[str, int] = {}
    for it in body.items:
        grouped[it.id_prod] = grouped.get(it.id_prod, 0) + it.cantidad

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=body.ttlSeconds)

    async def _tx(session):
        existing = await mongo.db["stock_reservations"].find_one({"orderId": body.orderId}, session=session)
        if existing:
            if existing["status"] == "ACTIVE":
                return existing
            raise AppError(409, "RESERVATION_CONFLICT", f"La orden ya tiene reserva en estado {existing['status']}")

        reserved_items = []
        for prod_id, qty in grouped.items():
            updated_prod = await mongo.db["products"].find_one_and_update(
                {
                    "id_prod": prod_id,
                    "activo": True,
                    "$expr": {"$gte": [{"$subtract": ["$stockFisico", "$stockReservado"]}, qty]},
                },
                {"$inc": {"stockReservado": qty}, "$set": {"updatedAt": now}},
                return_document=ReturnDocument.AFTER,
                session=session,
            )
            if not updated_prod:
                probe = await mongo.db["products"].find_one({"id_prod": prod_id}, session=session)
                if not probe:
                    raise AppError(404, "PRODUCT_NOT_FOUND", f"Juguete '{prod_id}' no encontrado")
                if not probe.get("activo", True):
                    raise AppError(422, "PRODUCT_INACTIVE", f"Juguete '{prod_id}' no está activo para la venta")
                disp = max(0, int(probe.get("stockFisico", 0)) - int(probe.get("stockReservado", 0)))
                raise AppError(
                    409,
                    "INSUFFICIENT_STOCK",
                    f"Stock insuficiente para '{probe['nombre']}'. Disponible: {disp}, solicitado: {qty}",
                )

            unit_price = float(updated_prod["precio"])
            reserved_items.append(
                {
                    "id_prod": prod_id,
                    "nombre": updated_prod["nombre"],
                    "precioUnitario": unit_price,
                    "cantidad": qty,
                    "subtotal": round(unit_price * qty, 2),
                }
            )

        reservation = {
            "reservationId": f"res-{uuid.uuid4()}",
            "orderId": body.orderId,
            "items": reserved_items,
            "status": "ACTIVE",
            "expiresAt": expires_at,
            "createdAt": now,
        }
        await mongo.db["stock_reservations"].insert_one(reservation, session=session)
        return reservation

    res_doc = await mongo.run_transaction(_tx)
    return {
        "reservationId": res_doc["reservationId"],
        "orderId": res_doc["orderId"],
        "status": res_doc["status"],
        "expiresAt": res_doc["expiresAt"].isoformat(),
        "items": res_doc["items"],
    }


@app.post("/internal/stock/confirm", dependencies=[Depends(require_orders)], tags=["Interno Stock"])
async def internal_confirm_stock(body: OrderStockRef):
    now = datetime.now(timezone.utc)

    async def _tx(session):
        res_doc = await mongo.db["stock_reservations"].find_one({"orderId": body.orderId}, session=session)
        if not res_doc:
            raise AppError(404, "RESERVATION_NOT_FOUND", "Reserva de stock no encontrada")
        if res_doc["status"] == "CONFIRMED":
            return {"orderId": body.orderId, "status": "CONFIRMED", "idempotent": True}
        if res_doc["status"] != "ACTIVE":
            raise AppError(409, "RESERVATION_NOT_ACTIVE", f"La reserva está en estado {res_doc['status']}")

        for it in res_doc["items"]:
            upd = await mongo.db["products"].update_one(
                {
                    "id_prod": it["id_prod"],
                    "stockFisico": {"$gte": it["cantidad"]},
                    "stockReservado": {"$gte": it["cantidad"]},
                },
                {
                    "$inc": {"stockFisico": -it["cantidad"], "stockReservado": -it["cantidad"]},
                    "$set": {"updatedAt": now},
                },
                session=session,
            )
            if upd.matched_count == 0:
                raise AppError(409, "STOCK_INCONSISTENCY", f"No fue posible confirmar descuento en {it['id_prod']}")

        await mongo.db["stock_reservations"].update_one(
            {"orderId": body.orderId, "status": "ACTIVE"},
            {"$set": {"status": "CONFIRMED", "confirmedAt": now}},
            session=session,
        )
        return {"orderId": body.orderId, "status": "CONFIRMED", "idempotent": False}

    return await mongo.run_transaction(_tx)


@app.post("/internal/stock/release", dependencies=[Depends(require_orders)], tags=["Interno Stock"])
async def internal_release_stock(body: OrderStockRef):
    now = datetime.now(timezone.utc)

    async def _tx(session):
        res_doc = await mongo.db["stock_reservations"].find_one({"orderId": body.orderId}, session=session)
        if not res_doc:
            return {"orderId": body.orderId, "status": "NO_RESERVATION", "idempotent": True}
        if res_doc["status"] in ("RELEASED", "EXPIRED"):
            return {"orderId": body.orderId, "status": res_doc["status"], "idempotent": True}
        if res_doc["status"] == "CONFIRMED":
            raise AppError(409, "RESERVATION_ALREADY_CONFIRMED", "La reserva ya fue confirmada y descontada del inventario")

        for it in res_doc["items"]:
            await mongo.db["products"].update_one(
                {"id_prod": it["id_prod"], "stockReservado": {"$gte": it["cantidad"]}},
                {"$inc": {"stockReservado": -it["cantidad"]}, "$set": {"updatedAt": now}},
                session=session,
            )

        await mongo.db["stock_reservations"].update_one(
            {"orderId": body.orderId, "status": "ACTIVE"},
            {"$set": {"status": "RELEASED", "releasedAt": now, "reason": body.reason or "CANCELLED"}},
            session=session,
        )
        return {"orderId": body.orderId, "status": "RELEASED", "idempotent": False}

    return await mongo.run_transaction(_tx)


@app.post("/internal/stock/expire-reservations", dependencies=[Depends(require_orders_or_gateway)], tags=["Interno Stock"])
async def trigger_expire_sweep(request: Request):
    if getattr(request.state, "caller_service", None) == "gateway":
        await require_admin(request)
    return await sweep_expired_reservations()


@app.get("/internal/products", dependencies=[Depends(require_graphql)], tags=["Interno GraphQL"])
async def internal_batch_products(ids: str = Query(min_length=1)):
    id_list = [i.strip() for i in ids.split(",") if i.strip()]
    if not id_list or len(id_list) > 50:
        raise AppError(400, "BAD_REQUEST", "Lista de ids inválida (1 a 50)")
    cursor = mongo.db["products"].find({"id_prod": {"$in": id_list}})
    return [_doc_to_public(doc).model_dump() async for doc in cursor]