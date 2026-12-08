"""
Happy Kids - Payments Service
- No acepta monto del consumidor: obtiene el total oficial desde orders_service.
- Verifica propiedad del pedido antes de iniciar o consultar un pago.
- Integra pasarela simulada (payment_sandbox) + webhook firmado HMAC-SHA256.
- Idempotencia en inicio de pago (Idempotency-Key) y en webhook (processed_webhooks).
- Outbox persistente para confirmar el estado PAID en orders_service ante fallos temporales.
"""
import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import secrets
from typing import Literal, Optional
import uuid

from fastapi import Depends, Header, Request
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

WEBHOOK_TOLERANCE_SECONDS = 300
OUTBOX_INTERVAL_SECONDS = int(os.getenv("OUTBOX_SWEEP_SECONDS", "10"))

settings = ServiceSettings(service_name="payments_service", port=8003, vault_secret_path="happykids/payments")
secret_provider = VaultSecretProvider(
    vault_addr=settings.vault_addr,
    role_id_file=settings.vault_role_id_file,
    secret_id_file=settings.vault_secret_id_file,
    secret_path=settings.vault_secret_path,
)

mongo: Optional[MongoManager] = None
jwks_verifier: Optional[JWKSVerifier] = None
_outbox_task: Optional[asyncio.Task] = None


def _verify_hmac_signature(secret: str, raw_body: bytes, sig_header: Optional[str]) -> bool:
    if not sig_header:
        return False
    parts = dict(item.split("=", 1) for item in sig_header.split(",") if "=" in item)
    ts_str = parts.get("t")
    v1_sig = parts.get("v1")
    if not ts_str or not v1_sig or not ts_str.isdigit():
        return False
    if abs(datetime.now(timezone.utc).timestamp() - int(ts_str)) > WEBHOOK_TOLERANCE_SECONDS:
        return False
    signed_payload = f"{ts_str}.{raw_body.decode('utf-8')}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
    return secrets.compare_digest(expected, v1_sig)


async def _notify_order_paid(payment_id: str, order_id: str) -> bool:
    secrets_map = await secret_provider.load_all()
    try:
        resp = await call_service(
            "PATCH",
            f"{settings.orders_url}/internal/orders/{order_id}/payment-confirmation",
            service_token=secrets_map["payments_orders_secret"],
            timeout=settings.http_timeout_seconds,
        )
    except AppError as exc:
        print ("ERROR _notify_order_paid:", exc.code, exc.message, flush=True)
        return False

    if resp.status_code == 200:
        await mongo.db["payment_outbox"].update_one(
            {"paymentId": payment_id},
            {"$set": {"processed": True, "processedAt": datetime.now(timezone.utc)}},
        )
        return True

    if resp.status_code == 409:
        now = datetime.now(timezone.utc)
        await mongo.db["payments"].update_one(
            {"paymentId": payment_id},
            {"$set": {"status": "REQUIRES_REFUND", "updatedAt": now}},
        )
        await mongo.db["payment_outbox"].update_one(
            {"paymentId": payment_id},
            {"$set": {"processed": True, "conflict": True, "processedAt": now}},
        )
        return True
    print ("ERROR _notify_order_paid: STATUS", resp.status_code, resp.text, flush=True)
    return False


async def _outbox_loop():
    while True:
        try:
            if mongo and mongo.db is not None:
                cursor = mongo.db["payment_outbox"].find({"processed": False, "attempts": {"$lt": 30}}).limit(20)
                async for ev in cursor:
                    ok = await _notify_order_paid(ev["paymentId"], ev["orderId"])
                    if not ok:
                        await mongo.db["payment_outbox"].update_one(
                            {"eventId": ev["eventId"]},
                            {"$inc": {"attempts": 1}},
                        )
        except Exception as exc:
            logger.error("outbox_loop_error", extra={"extra_data": {"error": str(exc)}})
        await asyncio.sleep(OUTBOX_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(_app):
    global mongo, jwks_verifier, _outbox_task
    secrets_map = await secret_provider.load_all()
    mongo = MongoManager(secrets_map["db_uri"], "hk_payments")
    mongo.connect()
    await mongo.db["payments"].create_index("paymentId", unique=True)
    await mongo.db["payments"].create_index([("userId", 1), ("idempotencyKey", 1)], unique=True)
    await mongo.db["payments"].create_index("orderId")
    await mongo.db["processed_webhooks"].create_index("providerTxId", unique=True)
    await mongo.db["receipts"].create_index("paymentId", unique=True)
    await mongo.db["payment_outbox"].create_index([("processed", 1), ("attempts", 1)])
    jwks_verifier = JWKSVerifier(
        jwks_url=f"{settings.auth_url}/.well-known/jwks.json",
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        ttl_seconds=settings.jwks_cache_ttl_seconds,
    )
    _outbox_task = asyncio.create_task(_outbox_loop())
    yield
    if _outbox_task:
        _outbox_task.cancel()
        with suppress(asyncio.CancelledError):
            await _outbox_task
    mongo.close()


async def _health_db() -> bool:
    return await mongo.health_check() if mongo else False


app, logger = create_service_app(
    title="Happy Kids - Payments Service",
    service_name="payments_service",
    log_level=settings.log_level,
    lifespan=lifespan,
    health_checks={"mongodb": _health_db},
)

require_gateway = make_service_auth_dependency(secret_provider.load_all, {"gateway": "gw_payments_secret"})
require_graphql = make_service_auth_dependency(secret_provider.load_all, {"graphql": "gql_payments_read"})


async def require_user(request: Request) -> UserPrincipal:
    return await make_user_dependency(jwks_verifier)(request, request.headers.get("X-User-Token"))


async def require_cliente(request: Request) -> UserPrincipal:
    return await make_user_dependency(jwks_verifier, required_roles=["CLIENTE", "ADMIN"])(
        request, request.headers.get("X-User-Token")
    )


class PagoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    orderId: str = Field(min_length=4, max_length=80)
    metodoPago: Literal["WEBPAY_SANDBOX", "TRANSFERENCIA_SANDBOX"]


class WebhookPayload(BaseModel):
    providerTxId: str = Field(min_length=4, max_length=100)
    paymentId: str = Field(min_length=4, max_length=80)
    monto: float = Field(gt=0)
    estado: Literal["APPROVED", "REJECTED"]


def _payment_dto(doc: dict) -> dict:
    return {
        "paymentId": doc["paymentId"],
        "orderId": doc["orderId"],
        "userId": doc["userId"],
        "monto": float(doc["montoOficial"]),
        "metodoPago": doc["metodoPago"],
        "status": doc["status"],
        "providerTxId": doc.get("providerTxId"),
        "providerToken": doc.get("providerToken"),
        "checkoutUrl": doc.get("checkoutUrl"),
        "receiptNumber": doc.get("receiptNumber"),
        "createdAt": doc["createdAt"].isoformat(),
    }


@app.post("/api/v1/payments", status_code=201, dependencies=[Depends(require_gateway)], tags=["Pagos"])
async def iniciar_pago(
    body: PagoIn,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: UserPrincipal = Depends(require_cliente),
):
    if not idempotency_key or len(idempotency_key.strip()) < 8:
        raise AppError(400, "IDEMPOTENCY_KEY_REQUIRED", "Cabecera Idempotency-Key es obligatoria")
    idem_key = idempotency_key.strip()

    req_hash = hashlib.sha256(
        json.dumps({"orderId": body.orderId, "metodoPago": body.metodoPago}, sort_keys=True).encode("utf-8")
    ).hexdigest()

    prev = await mongo.db["payments"].find_one({"userId": user.user_id, "idempotencyKey": idem_key})
    if prev:
        if prev["requestHash"] != req_hash:
            raise AppError(409, "IDEMPOTENCY_CONFLICT", "Idempotency-Key reutilizada con otro pago")
        return JSONResponse(status_code=200, content=_payment_dto(prev), headers={"Idempotent-Replayed": "true"})

    secrets_map = await secret_provider.load_all()
    ord_resp = await call_service(
        "GET",
        f"{settings.orders_url}/internal/orders/{body.orderId}",
        service_token=secrets_map["payments_orders_secret"],
        timeout=settings.http_timeout_seconds,
    )
    if ord_resp.status_code == 404:
        raise AppError(404, "ORDER_NOT_FOUND", "Pedido no encontrado")
    if ord_resp.status_code != 200:
        raise AppError(503, "ORDERS_UNAVAILABLE", "No fue posible consultar el pedido oficial")

    order = ord_resp.json()
    if "ADMIN" not in user.roles and order["userId"] != user.user_id:
        raise AppError(403, "FORBIDDEN", "No puedes pagar un pedido de otro usuario")
    if order["status"] != "PENDING_PAYMENT":
        raise AppError(409, "ORDER_NOT_PAYABLE", f"El pedido no está pendiente de pago (estado: {order['status']})")

    paid_exists = await mongo.db["payments"].find_one({"orderId": body.orderId, "status": "PAID"})
    if paid_exists:
        raise AppError(409, "ORDER_ALREADY_PAID", "El pedido ya posee un pago aprobado")

    official_amount = float(order["total"])
    payment_id = f"pay-{uuid.uuid4()}"

    sb_resp = await call_service(
        "POST",
        f"{settings.sandbox_url}/api/transactions",
        extra_headers={"X-Provider-Api-Key": secrets_map["provider_api_key"]},
        json_body={
            "paymentId": payment_id,
            "orderId": body.orderId,
            "monto": official_amount,
            "metodoPago": body.metodoPago,
        },
        timeout=settings.http_timeout_seconds,
    )
    if sb_resp.status_code != 201:
        raise AppError(502, "PAYMENT_GATEWAY_ERROR", "La pasarela de pago no respondió correctamente")

    sb_data = sb_resp.json()
    now = datetime.now(timezone.utc)
    doc = {
        "paymentId": payment_id,
        "orderId": body.orderId,
        "userId": user.user_id,
        "montoOficial": official_amount,
        "metodoPago": body.metodoPago,
        "status": "PENDING",
        "providerToken": sb_data["token"],
        "checkoutUrl": sb_data["checkoutUrl"],
        "idempotencyKey": idem_key,
        "requestHash": req_hash,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        await mongo.db["payments"].insert_one(doc)
    except DuplicateKeyError:
        winner = await mongo.db["payments"].find_one({"userId": user.user_id, "idempotencyKey": idem_key})
        if winner and winner["requestHash"] == req_hash:
            return _payment_dto(winner)
        raise AppError(409, "IDEMPOTENCY_CONFLICT", "Conflicto de idempotencia en pagos")

    return _payment_dto(doc)


@app.post("/api/v1/payments/webhooks/provider", dependencies=[Depends(require_gateway)], tags=["Webhooks"])
async def recibir_webhook_proveedor(request: Request):
    raw_body = await request.body()
    secrets_map = await secret_provider.load_all()
    if not _verify_hmac_signature(secrets_map["provider_webhook_secret"], raw_body, request.headers.get("X-Signature")):
        raise AppError(401, "INVALID_WEBHOOK_SIGNATURE", "Firma HMAC del proveedor inválida o expirada")

    try:
        payload = WebhookPayload.model_validate_json(raw_body)
    except Exception as exc:
        raise AppError(400, "INVALID_WEBHOOK_PAYLOAD", "Payload de webhook mal formado") from exc

    now = datetime.now(timezone.utc)

    async def _tx(session):
        

        payment = await mongo.db["payments"].find_one({"paymentId": payload.paymentId}, session=session)
        if not payment:
            raise AppError(404, "PAYMENT_NOT_FOUND", "Pago referido no existe")

        if round(float(payment["montoOficial"]), 2) != round(float(payload.monto), 2):
            raise AppError(409, "AMOUNT_MISMATCH", "El monto informado por el webhook no coincide con el oficial")

        if payment["status"] == "PAID":
            return {"duplicate": True, "orderId": payment["orderId"]}

        if payload.estado == "REJECTED":
            await mongo.db["payments"].update_one(
                {"paymentId": payload.paymentId, "status": "PENDING"},
                {"$set": {"status": "REJECTED", "providerTxId": payload.providerTxId, "updatedAt": now}},
                session=session,
            )
            return {"duplicate": False, "approved": False, "orderId": payment["orderId"]}

        other_paid = await mongo.db["payments"].find_one(
            {"orderId": payment["orderId"], "status": "PAID"},
            session=session,
        )
        if other_paid:
            raise AppError(409, "ORDER_ALREADY_PAID", "El pedido ya tiene otro pago aprobado")

        receipt_num = f"HK-{uuid.uuid4().hex[:8].upper()}"
        await mongo.db["payments"].update_one(
            {"paymentId": payload.paymentId, "status": "PENDING"},
            {
                "$set": {
                    "status": "PAID",
                    "providerTxId": payload.providerTxId,
                    "receiptNumber": receipt_num,
                    "updatedAt": now,
                }
            },
            session=session,
        )
        await mongo.db["receipts"].insert_one(
            {
                "receiptNumber": receipt_num,
                "paymentId": payload.paymentId,
                "orderId": payment["orderId"],
                "userId": payment["userId"],
                "total": payment["montoOficial"],
                "metodoPago": payment["metodoPago"],
                "issuedAt": now,
            },
            session=session,
        )
        await mongo.db["payment_outbox"].insert_one(
            {
                "eventId": f"ev-{uuid.uuid4()}",
                "paymentId": payload.paymentId,
                "orderId": payment["orderId"],
                "attempts": 0,
                "processed": False,
                "createdAt": now,
            },
            session=session,
        )
        return {"duplicate": False, "approved": True, "orderId": payment["orderId"], "receiptNumber": receipt_num}

    try:
        await mongo.db["processed_webhooks"].insert_one(
            {"providerTxId": payload.providerTxId, "receivedAt": now}
        )
    except DuplicateKeyError:
        return {"received": True, "idempotent": True}

    try:
        tx_result = await mongo.run_transaction(_tx)
    except Exception:
        await mongo.db["processed_webhooks"].delete_one({"providerTxId": payload.providerTxId})
        raise
    
   
    
    if tx_result.get("duplicate"):
        return {"received": True, "idempotent": True}

    if tx_result.get("approved"):
        await _notify_order_paid(payload.paymentId, tx_result["orderId"])

    return {"received": True, "idempotent": False, "receiptNumber": tx_result.get("receiptNumber")}


@app.get("/api/v1/payments/{payment_id}", dependencies=[Depends(require_gateway)], tags=["Pagos"])
async def consultar_pago(payment_id: str, user: UserPrincipal = Depends(require_user)):
    doc = await mongo.db["payments"].find_one({"paymentId": payment_id})
    if not doc:
        raise AppError(404, "PAYMENT_NOT_FOUND", "Transacción de pago no encontrada")
    if "ADMIN" not in user.roles and doc["userId"] != user.user_id:
        raise AppError(403, "FORBIDDEN", "No tienes permiso para consultar pagos de otro usuario")
    return _payment_dto(doc)


@app.get("/internal/payments/by-order/{order_id}", dependencies=[Depends(require_graphql)], tags=["Interno GraphQL"])
async def internal_payment_by_order(order_id: str, user: UserPrincipal = Depends(require_user)):
    cursor = mongo.db["payments"].find({"orderId": order_id}).sort("createdAt", -1).limit(5)
    docs = [doc async for doc in cursor]
    if not docs:
        return None
    doc = next((d for d in docs if d["status"] == "PAID"), docs[0])
    if "ADMIN" not in user.roles and doc["userId"] != user.user_id:
        raise AppError(403, "FORBIDDEN", "No tienes permiso para consultar pagos de otro usuario")
    return _payment_dto(doc)