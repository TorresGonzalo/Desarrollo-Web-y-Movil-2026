"""
Happy Kids - Clients Service
Autoridad sobre el perfil del cliente y sus direcciones de envío de juguetes.
Coordina el registro con auth_service aplicando compensación si falla la escritura local.
"""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Literal, Optional
import uuid

from fastapi import Depends, Query, Request
from pydantic import BaseModel, EmailStr, Field

from shared.app_factory import create_service_app
from shared.config import ServiceSettings
from shared.db import MongoManager
from shared.errors import AppError
from shared.http_client import call_service
from shared.secrets import VaultSecretProvider
from shared.security import JWKSVerifier, UserPrincipal, make_service_auth_dependency, make_user_dependency

settings = ServiceSettings(service_name="clients_service", port=8005, vault_secret_path="happykids/clients")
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
    mongo = MongoManager(secrets_map["db_uri"], "hk_clients")
    mongo.connect()
    await mongo.db["clients"].create_index("clientId", unique=True)
    await mongo.db["clients"].create_index("email", unique=True)
    await mongo.db["addresses"].create_index("addressId", unique=True)
    await mongo.db["addresses"].create_index("clientId")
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
    title="Happy Kids - Clients Service",
    service_name="clients_service",
    log_level=settings.log_level,
    lifespan=lifespan,
    health_checks={"mongodb": _health_db},
)

require_gateway = make_service_auth_dependency(secret_provider.load_all, {"gateway": "gw_clients_secret"})
require_orders = make_service_auth_dependency(secret_provider.load_all, {"orders": "orders_clients_secret"})


async def require_client_or_admin(request: Request) -> UserPrincipal:
    return await make_user_dependency(jwks_verifier, required_roles=["CLIENTE", "ADMIN"])(
        request, request.headers.get("X-User-Token")
    )


async def require_admin(request: Request) -> UserPrincipal:
    return await make_user_dependency(jwks_verifier, required_roles=["ADMIN"])(
        request, request.headers.get("X-User-Token")
    )


class AddressIn(BaseModel):
    direccion: str = Field(min_length=4, max_length=150)
    comuna: str = Field(min_length=2, max_length=80)
    ciudad: str = Field(min_length=2, max_length=80)
    referencia: Optional[str] = Field(default=None, max_length=150)


class ClientRegisterIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    telefono: str = Field(min_length=8, max_length=20, pattern=r"^\+?[\d\s\-]{8,20}$")
    direccion: AddressIn


class ClientStatusPatchIn(BaseModel):
    status: Literal["ACTIVE", "DISABLED"]


def _mask_phone(phone: str) -> str:
    clean = phone.strip()
    if len(clean) <= 4:
        return "****"
    return f"{'*' * (len(clean) - 4)}{clean[-4:]}"


def _client_summary_dto(doc: dict) -> dict:
    return {
        "clientId": doc["clientId"],
        "nombre": doc["nombre"],
        "email": doc["email"],
        "telefonoEnmascarado": _mask_phone(doc["telefono"]),
        "status": doc["status"],
        "createdAt": doc["createdAt"].isoformat(),
    }


def _address_dto(doc: dict) -> dict:
    return {
        "addressId": doc["addressId"],
        "direccion": doc["direccion"],
        "comuna": doc["comuna"],
        "ciudad": doc["ciudad"],
        "referencia": doc.get("referencia"),
        "isDefault": doc.get("isDefault", False),
    }


@app.post("/clients/register", status_code=201, dependencies=[Depends(require_gateway)], tags=["Clientes"])
async def register_client(body: ClientRegisterIn):
    secrets_map = await secret_provider.load_all()
    auth_resp = await call_service(
        "POST",
        f"{settings.auth_url}/internal/accounts",
        service_token=secrets_map["clients_auth_secret"],
        json_body={
            "email": body.email.lower().strip(),
            "nombre": body.nombre.strip(),
            "password": body.password,
        },
        timeout=settings.http_timeout_seconds,
    )
    if auth_resp.status_code == 409:
        raise AppError(409, "EMAIL_EXISTS", "No fue posible registrar con ese correo")
    if auth_resp.status_code != 201:
        raise AppError(503, "AUTH_UNAVAILABLE", "No fue posible crear la cuenta del cliente")

    user_id = auth_resp.json()["userId"]
    now = datetime.now(timezone.utc)
    address_id = str(uuid.uuid4())

    client_doc = {
        "clientId": user_id,
        "nombre": body.nombre.strip(),
        "email": body.email.lower().strip(),
        "telefono": body.telefono.strip(),
        "status": "ACTIVE",
        "createdAt": now,
        "updatedAt": now,
    }
    addr_doc = {
        "addressId": address_id,
        "clientId": user_id,
        "direccion": body.direccion.direccion.strip(),
        "comuna": body.direccion.comuna.strip(),
        "ciudad": body.direccion.ciudad.strip(),
        "referencia": body.direccion.referencia.strip() if body.direccion.referencia else None,
        "isDefault": True,
        "createdAt": now,
    }

    try:
        async def _tx(session):
            await mongo.db["clients"].insert_one(client_doc, session=session)
            await mongo.db["addresses"].insert_one(addr_doc, session=session)

        await mongo.run_transaction(_tx)
    except Exception as exc:
        try:
            await call_service(
                "DELETE",
                f"{settings.auth_url}/internal/accounts/{user_id}",
                service_token=secrets_map["clients_auth_secret"],
                timeout=settings.http_timeout_seconds,
            )
        except Exception:
            logger.error("compensation_failed", extra={"extra_data": {"client_id": user_id}})
        raise AppError(500, "REGISTRATION_FAILED", "No fue posible completar el registro") from exc

    return {
        "clientId": user_id,
        "nombre": client_doc["nombre"],
        "email": client_doc["email"],
        "defaultAddressId": address_id,
        "status": "ACTIVE",
    }


@app.get("/clients/me", dependencies=[Depends(require_gateway)], tags=["Clientes"])
async def get_my_profile(user: UserPrincipal = Depends(require_client_or_admin)):
    doc = await mongo.db["clients"].find_one({"clientId": user.user_id})
    if not doc:
        raise AppError(404, "CLIENT_NOT_FOUND", "Perfil de cliente no encontrado")
    addrs = [_address_dto(a) async for a in mongo.db["addresses"].find({"clientId": user.user_id}).sort("createdAt", 1)]
    return {
        "clientId": doc["clientId"],
        "nombre": doc["nombre"],
        "email": doc["email"],
        "telefono": doc["telefono"],
        "status": doc["status"],
        "direcciones": addrs,
    }


@app.post("/clients/me/addresses", status_code=201, dependencies=[Depends(require_gateway)], tags=["Clientes"])
async def add_my_address(body: AddressIn, user: UserPrincipal = Depends(require_client_or_admin)):
    doc = await mongo.db["clients"].find_one({"clientId": user.user_id})
    if not doc:
        raise AppError(404, "CLIENT_NOT_FOUND", "Perfil de cliente no encontrado")

    addr_doc = {
        "addressId": str(uuid.uuid4()),
        "clientId": user.user_id,
        "direccion": body.direccion.strip(),
        "comuna": body.comuna.strip(),
        "ciudad": body.ciudad.strip(),
        "referencia": body.referencia.strip() if body.referencia else None,
        "isDefault": False,
        "createdAt": datetime.now(timezone.utc),
    }
    await mongo.db["addresses"].insert_one(addr_doc)
    return _address_dto(addr_doc)


@app.get("/clients", dependencies=[Depends(require_gateway)], tags=["Admin Clientes"])
async def list_clients(
    page: int = Query(default=1, ge=1, le=1000),
    size: int = Query(default=20, ge=1, le=50),
    admin: UserPrincipal = Depends(require_admin),
):
    _ = admin
    skip = (page - 1) * size
    total = await mongo.db["clients"].count_documents({})
    cursor = mongo.db["clients"].find({}).sort("createdAt", -1).skip(skip).limit(size)
    items = [_client_summary_dto(doc) async for doc in cursor]
    return {"items": items, "page": page, "size": size, "total": total}


@app.get("/clients/{client_id}", dependencies=[Depends(require_gateway)], tags=["Clientes"])
async def get_client_detail(client_id: str, user: UserPrincipal = Depends(require_client_or_admin)):
    doc = await mongo.db["clients"].find_one({"clientId": client_id})
    if not doc:
        raise AppError(404, "CLIENT_NOT_FOUND", "Cliente no encontrado")
    if "ADMIN" not in user.roles and doc["clientId"] != user.user_id:
        raise AppError(403, "FORBIDDEN", "No puedes consultar el perfil de otro cliente")
    addrs = [_address_dto(a) async for a in mongo.db["addresses"].find({"clientId": client_id}).sort("createdAt", 1)]
    return {**_client_summary_dto(doc), "direcciones": addrs}


@app.patch("/clients/{client_id}/status", dependencies=[Depends(require_gateway)], tags=["Admin Clientes"])
async def patch_client_status(client_id: str, body: ClientStatusPatchIn, admin: UserPrincipal = Depends(require_admin)):
    _ = admin
    doc = await mongo.db["clients"].find_one({"clientId": client_id})
    if not doc:
        raise AppError(404, "CLIENT_NOT_FOUND", "Cliente no encontrado")

    secrets_map = await secret_provider.load_all()
    resp = await call_service(
        "PATCH",
        f"{settings.auth_url}/internal/accounts/{client_id}/status",
        service_token=secrets_map["clients_auth_secret"],
        json_body={"status": body.status},
        timeout=settings.http_timeout_seconds,
    )
    if resp.status_code != 200:
        raise AppError(503, "AUTH_UNAVAILABLE", "No fue posible actualizar el estado en auth_service")

    await mongo.db["clients"].update_one(
        {"clientId": client_id},
        {"$set": {"status": body.status, "updatedAt": datetime.now(timezone.utc)}},
    )
    return {"clientId": client_id, "status": body.status}


@app.get("/internal/clients/{client_id}/addresses/{address_id}", dependencies=[Depends(require_orders)], tags=["Interno"])
async def internal_get_client_address(client_id: str, address_id: str):
    addr = await mongo.db["addresses"].find_one({"clientId": client_id, "addressId": address_id})
    if not addr:
        raise AppError(404, "ADDRESS_NOT_FOUND", "Dirección no encontrada para este cliente")
    return _address_dto(addr)