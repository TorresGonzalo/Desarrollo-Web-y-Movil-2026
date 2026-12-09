"""
Happy Kids - External Payment Sandbox
Aislado de backend_net y data_net.
Emite webhooks firmados con HMAC-SHA256 hacia el API Gateway al aprobar o rechazar pagos.
"""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import secrets
from typing import Literal, Optional

import httpx
from fastapi import Header
from pydantic import BaseModel, Field

from fastapi.middleware.cors import CORSMiddleware
from shared.app_factory import create_service_app
from shared.config import ServiceSettings
from shared.errors import AppError
from shared.secrets import VaultSecretProvider

GATEWAY_WEBHOOK_URL = os.getenv(
    "GATEWAY_WEBHOOK_URL",
    "http://api_gateway:8000/api/v1/payments/webhooks/provider",
)
SANDBOX_PUBLIC_URL = os.getenv("SANDBOX_PUBLIC_URL", "http://localhost:8090")

settings = ServiceSettings(service_name="payment_sandbox", port=8090, vault_secret_path="happykids/sandbox")
secret_provider = VaultSecretProvider(
    vault_addr=settings.vault_addr,
    role_id_file=settings.vault_role_id_file,
    secret_id_file=settings.vault_secret_id_file,
    secret_path=settings.vault_secret_path,
)

_TRANSACTIONS: dict[str, dict] = {}


@asynccontextmanager
async def lifespan(_app):
    await secret_provider.load_all()
    yield


app, logger = create_service_app(
    title="Happy Kids - External Payment Sandbox",
    service_name="payment_sandbox",
    log_level=settings.log_level,
    lifespan=lifespan,
    docs_enabled=True,
)

_cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost,http://127.0.0.1,http://localhost:8080,http://127.0.0.1:8080,http://localhost:8008,http://127.0.0.1:8008,http://localhost:5500,http://127.0.0.1:5500",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Correlation-Id"],
    expose_headers=["X-Correlation-Id"],
)

class TransactionCreateIn(BaseModel):
    paymentId: str = Field(min_length=4, max_length=80)
    orderId: str = Field(min_length=4, max_length=80)
    monto: float = Field(gt=0)
    metodoPago: str = Field(min_length=2, max_length=40)


class SimulateActionIn(BaseModel):
    overrideMonto: Optional[float] = None


@app.post("/api/transactions", status_code=201, tags=["Sandbox Proveedor"])
async def create_transaction(
    body: TransactionCreateIn,
    x_provider_api_key: str = Header(default=""),
):
    secrets_map = await secret_provider.load_all()
    if not x_provider_api_key or not secrets.compare_digest(x_provider_api_key, secrets_map["provider_api_key"]):
        raise AppError(401, "INVALID_API_KEY", "API key del comercio inválida")

    token = secrets.token_hex(12)
    tx_id = f"sbx-tx-{secrets.token_hex(6)}"
    _TRANSACTIONS[token] = {
        "token": token,
        "providerTxId": tx_id,
        "paymentId": body.paymentId,
        "orderId": body.orderId,
        "monto": float(body.monto),
        "metodoPago": body.metodoPago,
        "status": "CREATED",
    }
    return {
        "token": token,
        "providerTxId": tx_id,
        "checkoutUrl": f"{SANDBOX_PUBLIC_URL}/transactions/{token}",
    }


@app.get("/transactions/{token}", tags=["Sandbox Proveedor"])
async def get_transaction(token: str):
    tx = _TRANSACTIONS.get(token)
    if not tx:
        raise AppError(404, "TRANSACTION_NOT_FOUND", "Transacción no encontrada en sandbox")
    return tx


async def _send_signed_webhook(tx: dict, estado: Literal["APPROVED", "REJECTED"], override_monto: Optional[float] = None) -> tuple[int, dict]:
    secrets_map = await secret_provider.load_all()
    payload = {
        "providerTxId": tx["providerTxId"],
        "paymentId": tx["paymentId"],
        "monto": float(override_monto) if override_monto is not None else tx["monto"],
        "estado": estado,
    }
    raw_body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    sig = hmac.new(
        secrets_map["provider_webhook_secret"].encode("utf-8"),
        f"{ts}.{raw_body.decode('utf-8')}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.post(
            GATEWAY_WEBHOOK_URL,
            content=raw_body,
            headers={
                "Content-Type": "application/json",
                "X-Signature": f"t={ts},v1={sig}",
            },
        )
    resp_json = {}
    try:
        resp_json = resp.json()
    except Exception:
        resp_json = {"raw": resp.text}
    return resp.status_code, resp_json


@app.post("/transactions/{token}/{action}", tags=["Sandbox Proveedor"])
async def resolve_transaction(token: str, action: Literal["approve", "reject"], body: Optional[SimulateActionIn] = None):
    tx = _TRANSACTIONS.get(token)
    if not tx:
        raise AppError(404, "TRANSACTION_NOT_FOUND", "Transacción no encontrada en sandbox")

    estado: Literal["APPROVED", "REJECTED"] = "APPROVED" if action == "approve" else "REJECTED"
    tx["status"] = estado
    override = body.overrideMonto if body else None
    wh_status, wh_body = await _send_signed_webhook(tx, estado, override_monto=override)
    return {
        "providerTxId": tx["providerTxId"],
        "estado": estado,
        "webhookStatus": wh_status,
        "webhookResponse": wh_body,
    }