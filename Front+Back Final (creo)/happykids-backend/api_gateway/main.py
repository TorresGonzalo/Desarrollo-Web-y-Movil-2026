"""
Happy Kids - API Gateway (Zero Trust)
- Lista explícita de rutas HK-R01..HK-R26 (cualquier ruta fuera de lista -> 404, verbo no permitido -> 405).
- Valida JWT RS256 contra JWKS de auth_service y verifica roles por ruta.
- Descarta cabeceras internas aportadas por el cliente antes de propagar contexto.
- Rate limiting en memoria, límites de tamaño, timeouts, HMAC en webhooks y secretos diferenciados por destino.
"""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import os
from fastapi.middleware.cors import CORSMiddleware
import hashlib
import hmac
import secrets
import time
from typing import Optional
from urllib.parse import quote

from fastapi import Depends, Request, Response
from fastapi.security import HTTPBearer
import httpx

from shared.app_factory import create_service_app
from shared.config import ServiceSettings
from shared.errors import AppError
from shared.logging import correlation_id_ctx
from shared.secrets import VaultSecretProvider
from shared.security import JWKSVerifier, UserPrincipal

from .routes import ROUTES, RouteDef

settings = ServiceSettings(service_name="api_gateway", port=8000, vault_secret_path="happykids/gateway")
secret_provider = VaultSecretProvider(
    vault_addr=settings.vault_addr,
    role_id_file=settings.vault_role_id_file,
    secret_id_file=settings.vault_secret_id_file,
    secret_path=settings.vault_secret_path,
)

TARGETS = {
    "auth": settings.auth_url,
    "clients": settings.clients_url,
    "inventory": settings.inventory_url,
    "orders": settings.orders_url,
    "payments": settings.payments_url,
    "graphql": settings.graphql_url,
}

FORBIDDEN_INBOUND_HEADERS = {
    "x-service-token",
    "x-user-token",
    "x-authenticated-user",
    "x-authenticated-roles",
    "x-gateway-secret",
    "x-gateway-auth-secret",
    "x-caller-service",
}

WEBHOOK_TOLERANCE_SECONDS = 300
jwks_verifier: Optional[JWKSVerifier] = None
_rate_windows: dict[str, tuple[int, float]] = {}
bearer_scheme = HTTPBearer(auto_error=False)


def _allow_rate(key: str, limit: int, window_sec: int) -> bool:
    now = time.monotonic()
    count, reset_at = _rate_windows.get(key, (0, now + window_sec))
    if now > reset_at:
        _rate_windows[key] = (1, now + window_sec)
        return True
    count += 1
    _rate_windows[key] = (count, reset_at)
    return count <= limit


def _verify_webhook_hmac(secret: str, raw_body: bytes, sig_header: Optional[str]) -> bool:
    if not sig_header:
        return False
    parts = dict(item.split("=", 1) for item in sig_header.split(",") if "=" in item)
    ts_str = parts.get("t")
    v1_sig = parts.get("v1")
    if not ts_str or not v1_sig or not ts_str.isdigit():
        return False
    if abs(datetime.now(timezone.utc).timestamp() - int(ts_str)) > WEBHOOK_TOLERANCE_SECONDS:
        return False
    signed = f"{ts_str}.{raw_body.decode('utf-8')}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return secrets.compare_digest(expected, v1_sig)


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


app, logger = create_service_app(
    title="Happy Kids - API Gateway (Zero Trust)",
    service_name="api_gateway",
    log_level=settings.log_level,
    lifespan=lifespan,
    health_checks={"vault": secret_provider.health_check},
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
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Correlation-Id"],
    expose_headers=["X-Correlation-Id", "Idempotent-Replayed", "Retry-After"],
)

def _build_handler(route: RouteDef):
    async def gateway_handler(request: Request) -> Response:
        secrets_map = await secret_provider.load_all()

        # 1. Autenticación y autorización por ruta
        principal: Optional[UserPrincipal] = None
        if route.access in ("jwt", "optional"):
            auth_header = request.headers.get("Authorization", "")
            token: Optional[str] = None
            if auth_header.lower().startswith("bearer "):
                token = auth_header[7:].strip()

            if token:
                principal = await jwks_verifier.verify_token(token)
            elif route.access == "jwt":
                raise AppError(401, "UNAUTHORIZED", "Bearer token requerido")

            if route.access == "jwt" and route.roles:
                if not principal or not any(r in principal.roles for r in route.roles):
                    raise AppError(403, "FORBIDDEN", "Rol sin permisos para esta ruta")

        # 2. Rate limiting
        client_ip = request.client.host if request.client else "unknown"
        rate_subject = principal.user_id if (route.rate_by == "user" and principal) else client_ip
        if not _allow_rate(f"{route.route_id}:{rate_subject}", route.rate_limit, route.rate_window_sec):
            return Response(
                content='{"error":{"code":"TOO_MANY_REQUESTS","message":"Demasiadas solicitudes"}}',
                status_code=429,
                media_type="application/json",
                headers={"Retry-After": str(route.rate_window_sec)},
            )

        # 3. Idempotency-Key obligatoria donde corresponda
        if route.require_idempotency and not request.headers.get("Idempotency-Key"):
            raise AppError(400, "IDEMPOTENCY_KEY_REQUIRED", "Cabecera Idempotency-Key es obligatoria")

        # 4. Lectura y límite de cuerpo
        raw_body = b""
        if route.method in ("POST", "PUT", "PATCH"):
            raw_body = await request.body()
            if len(raw_body) > route.max_body_bytes:
                raise AppError(413, "PAYLOAD_TOO_LARGE", "Tamaño de solicitud excede el límite permitido")

        # 5. Validación temprana de firma HMAC en webhooks
        if route.access == "webhook":
            if not _verify_webhook_hmac(
                secrets_map["provider_webhook_secret"],
                raw_body,
                request.headers.get("X-Signature"),
            ):
                raise AppError(401, "INVALID_WEBHOOK_SIGNATURE", "Firma HMAC inválida o expirada")

        # 6. Construcción segura de cabeceras internas (descarta cualquier cabecera falsificada)
        safe_params = {k: quote(str(v), safe="") for k, v in request.path_params.items()}
        target_path = route.target_path.format(**safe_params)
        target_url = f"{TARGETS[route.target]}{target_path}"

        forward_headers: dict[str, str] = {
            "X-Service-Token": secrets_map[route.secret_key],
            "X-Correlation-Id": correlation_id_ctx.get(),
        }
        if principal:
            forward_headers["X-User-Token"] = principal.raw_token
        if request.headers.get("Content-Type"):
            forward_headers["Content-Type"] = request.headers["Content-Type"]
        if request.headers.get("Idempotency-Key"):
            forward_headers["Idempotency-Key"] = request.headers["Idempotency-Key"][:128]
        if route.access == "webhook" and request.headers.get("X-Signature"):
            forward_headers["X-Signature"] = request.headers["X-Signature"]

        _ = [h for h in request.headers.keys() if h.lower() in FORBIDDEN_INBOUND_HEADERS]

        try:
            async with httpx.AsyncClient(timeout=route.timeout_sec) as client:
                upstream = await client.request(
                    method=route.method,
                    url=target_url,
                    params=request.query_params,
                    content=raw_body if route.method in ("POST", "PUT", "PATCH") else None,
                    headers=forward_headers,
                )
        except httpx.TimeoutException as exc:
            raise AppError(504, "GATEWAY_TIMEOUT", "Tiempo de espera agotado en servicio interno") from exc
        except httpx.RequestError as exc:
            raise AppError(503, "SERVICE_UNAVAILABLE", f"Servicio {route.target} no disponible") from exc

        resp_headers = {}
        if upstream.headers.get("Idempotent-Replayed"):
            resp_headers["Idempotent-Replayed"] = upstream.headers["Idempotent-Replayed"]
        return Response(
            content=upstream.content,
            status_code=upstream.status_code,
            media_type=upstream.headers.get("content-type", "application/json"),
            headers=resp_headers,
        )

    return gateway_handler


for _route in ROUTES:
    _deps = [Depends(bearer_scheme)] if _route.access in ("jwt", "optional") else []
    app.add_api_route(
        _route.external_path,
        _build_handler(_route),
        methods=[_route.method],
        name=_route.route_id,
        summary=f"[{_route.route_id}] {_route.summary}",
        tags=[_route.target],
        dependencies=_deps,
    )