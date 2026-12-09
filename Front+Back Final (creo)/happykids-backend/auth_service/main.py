"""
Happy Kids - Auth Service
Autenticación persistente en MongoDB (hk_auth), hash bcrypt con sal,
JWT RS256 + JWKS pública, refresh tokens rotativos con detección de reúso,
bloqueo temporal por fuerza bruta y mantenedor administrativo de cuentas.
"""
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets
import uuid
from typing import Literal, Optional

import bcrypt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
from fastapi import Depends, Request
from pydantic import BaseModel, EmailStr, Field
from pymongo.errors import DuplicateKeyError

from shared.app_factory import create_service_app
from shared.config import ServiceSettings
from shared.db import MongoManager
from shared.errors import AppError
from shared.secrets import VaultSecretProvider
from shared.security import JWKSVerifier, make_service_auth_dependency, make_user_dependency, UserPrincipal

ACCESS_TTL_SECONDS = 15 * 60
REFRESH_TTL_DAYS = 7
MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15
BCRYPT_ROUNDS = 12
STAFF_ROLES = {"ADMIN", "DESPACHO"}

DUMMY_BCRYPT_HASH = bcrypt.hashpw(b"happykids-dummy-password-check", bcrypt.gensalt(rounds=BCRYPT_ROUNDS))

settings = ServiceSettings(service_name="auth_service", port=8100, vault_secret_path="happykids/auth")
secret_provider = VaultSecretProvider(
    vault_addr=settings.vault_addr,
    role_id_file=settings.vault_role_id_file,
    secret_id_file=settings.vault_secret_id_file,
    secret_path=settings.vault_secret_path,
)

mongo: Optional[MongoManager] = None
private_key = None
public_jwk: dict = {}
key_kid: str = ""
jwks_verifier: Optional[JWKSVerifier] = None


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("utf-8")


def _verify_password(password: str, password_hash: Optional[str]) -> bool:
    if not password_hash:
        bcrypt.checkpw(password.encode("utf-8"), DUMMY_BCRYPT_HASH)
        return False
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def _build_jwk_from_private(pem_str: str):
    priv = serialization.load_pem_private_key(pem_str.encode("utf-8"), password=None)
    assert isinstance(priv, rsa.RSAPrivateKey)
    pub_jwk_str = jwt.algorithms.RSAAlgorithm.to_jwk(priv.public_key())
    jwk_dict = json.loads(pub_jwk_str)
    kid = _sha256(json.dumps(jwk_dict, sort_keys=True))[:16]
    jwk_dict.update({"kid": kid, "alg": "RS256", "use": "sig"})
    return priv, jwk_dict, kid


def _issue_access_token(account: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": account["userId"],
        "roles": account["roles"],
        "nombre": account["nombre"],
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ACCESS_TTL_SECONDS)).timestamp()),
    }
    return jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": key_kid})


async def _issue_refresh_token(session, user_id: str, family_id: str) -> str:
    raw = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    await mongo.db["refresh_tokens"].insert_one(
        {
            "tokenHash": _sha256(raw),
            "userId": user_id,
            "familyId": family_id,
            "expiresAt": now + timedelta(days=REFRESH_TTL_DAYS),
            "revoked": False,
            "createdAt": now,
        },
        session=session,
    )
    return raw


@asynccontextmanager
async def lifespan(_app):
    global mongo, private_key, public_jwk, key_kid, jwks_verifier
    secrets_map = await secret_provider.load_all()
    private_key, public_jwk, key_kid = _build_jwk_from_private(secrets_map["jwt_private_key"])
    mongo = MongoManager(secrets_map["db_uri"], "hk_auth")
    mongo.connect()
    await mongo.db["accounts"].create_index("email", unique=True)
    await mongo.db["accounts"].create_index("userId", unique=True)
    await mongo.db["refresh_tokens"].create_index("tokenHash", unique=True)
    await mongo.db["refresh_tokens"].create_index("familyId")
    await mongo.db["refresh_tokens"].create_index("userId")
    jwks_verifier = JWKSVerifier(
        jwks_url=f"http://127.0.0.1:{settings.port}/.well-known/jwks.json",
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
    )
    yield
    mongo.close()


async def _health_db() -> bool:
    return await mongo.health_check() if mongo else False


async def _health_vault() -> bool:
    return await secret_provider.health_check()


app, logger = create_service_app(
    title="Happy Kids - Auth Service",
    service_name="auth_service",
    log_level=settings.log_level,
    lifespan=lifespan,
    health_checks={"mongodb": _health_db, "vault": _health_vault},
)

require_gateway = make_service_auth_dependency(secret_provider.load_all, {"gateway": "gw_auth_secret"})
require_clients_service = make_service_auth_dependency(secret_provider.load_all, {"clients": "clients_auth_secret"})


async def require_admin(request: Request) -> UserPrincipal:
    dep = make_user_dependency(jwks_verifier, required_roles=["ADMIN"])
    return await dep(request, request.headers.get("X-User-Token"))


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=16, max_length=200)


class InternalAccountCreateIn(BaseModel):
    email: EmailStr
    nombre: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=200)


class InternalAccountStatusIn(BaseModel):
    status: Literal["ACTIVE", "DISABLED"]


class StaffUserCreateIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    role: Literal["ADMIN", "DESPACHO"]


class StaffUserPatchIn(BaseModel):
    role: Optional[Literal["ADMIN", "DESPACHO"]] = None
    status: Optional[Literal["ACTIVE", "DISABLED"]] = None


def _account_dto(doc: dict) -> dict:
    return {
        "userId": doc["userId"],
        "email": doc["email"],
        "nombre": doc["nombre"],
        "roles": doc["roles"],
        "status": doc["status"],
        "createdAt": doc["createdAt"].isoformat(),
    }


@app.get("/.well-known/jwks.json", tags=["JWKS"])
async def jwks():
    return {"keys": [public_jwk]}


@app.post("/login", dependencies=[Depends(require_gateway)], tags=["Auth"])
async def login(body: LoginIn):
    email = body.email.lower().strip()
    account = await mongo.db["accounts"].find_one({"email": email})
    now = datetime.now(timezone.utc)

    if account and account.get("lockedUntil"):
        locked_until = account["lockedUntil"]
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            raise AppError(429, "ACCOUNT_LOCKED", "Cuenta bloqueada temporalmente por intentos fallidos.")

    valid = _verify_password(body.password, account.get("passwordHash") if account else None)
    if not account or not valid:
        if account:
            attempts = int(account.get("failedAttempts", 0)) + 1
            if attempts >= MAX_FAILED_ATTEMPTS:
                await mongo.db["accounts"].update_one(
                    {"userId": account["userId"]},
                    {"$set": {"failedAttempts": 0, "lockedUntil": now + timedelta(minutes=LOCK_MINUTES), "updatedAt": now}},
                )
                raise AppError(429, "ACCOUNT_LOCKED", "Cuenta bloqueada temporalmente por intentos fallidos.")
            await mongo.db["accounts"].update_one(
                {"userId": account["userId"]},
                {"$set": {"failedAttempts": attempts, "updatedAt": now}},
            )
        raise AppError(401, "INVALID_CREDENTIALS", "Credenciales inválidas")

    if account.get("status") != "ACTIVE":
        raise AppError(403, "ACCOUNT_DISABLED", "Cuenta deshabilitada")

    await mongo.db["accounts"].update_one(
        {"userId": account["userId"]},
        {"$set": {"failedAttempts": 0, "lockedUntil": None, "updatedAt": now}},
    )

    family_id = str(uuid.uuid4())
    refresh_token = await mongo.run_transaction(lambda s: _issue_refresh_token(s, account["userId"], family_id))
    access_token = _issue_access_token(account)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TTL_SECONDS,
        "user_id": account["userId"],
        "roles": account["roles"],
        "nombre": account["nombre"],
    }


@app.post("/refresh", dependencies=[Depends(require_gateway)], tags=["Auth"])
async def refresh_session(body: RefreshIn):
    token_hash = _sha256(body.refresh_token)
    now = datetime.now(timezone.utc)

    async def _tx(session):
        doc = await mongo.db["refresh_tokens"].find_one({"tokenHash": token_hash}, session=session)
        if not doc:
            raise AppError(401, "INVALID_REFRESH_TOKEN", "Refresh token inválido")

        if doc.get("revoked"):
            await mongo.db["refresh_tokens"].update_many(
                {"familyId": doc["familyId"]},
                {"$set": {"revoked": True}},
                session=session,
            )
            return {"reused": True}

        exp = doc["expiresAt"]
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= now:
            raise AppError(401, "REFRESH_TOKEN_EXPIRED", "Refresh token expirado")

        account = await mongo.db["accounts"].find_one({"userId": doc["userId"]}, session=session)
        if not account or account.get("status") != "ACTIVE":
            raise AppError(401, "SESSION_INVALID", "Cuenta inactiva o inexistente")

        await mongo.db["refresh_tokens"].update_one(
            {"tokenHash": token_hash},
            {"$set": {"revoked": True}},
            session=session,
        )
        new_refresh = await _issue_refresh_token(session, account["userId"], doc["familyId"])
        return {"reused": False, "account": account, "refresh_token": new_refresh}

    result = await mongo.run_transaction(_tx)
    if result.get("reused"):
        raise AppError(401, "TOKEN_REUSE_DETECTED", "Sesión revocada por reutilización de refresh token")

    account = result["account"]
    return {
        "access_token": _issue_access_token(account),
        "refresh_token": result["refresh_token"],
        "token_type": "bearer",
        "expires_in": ACCESS_TTL_SECONDS,
        "user_id": account["userId"],
        "roles": account["roles"],
    }


@app.post("/logout", dependencies=[Depends(require_gateway)], tags=["Auth"])
async def logout(body: RefreshIn):
    await mongo.db["refresh_tokens"].update_one(
        {"tokenHash": _sha256(body.refresh_token)},
        {"$set": {"revoked": True}},
    )
    return {"message": "Sesión finalizada"}


@app.get("/users", dependencies=[Depends(require_gateway)], tags=["Admin Usuarios"])
async def list_staff_users(admin: UserPrincipal = Depends(require_admin)):
    _ = admin
    cursor = mongo.db["accounts"].find({"roles": {"$in": list(STAFF_ROLES)}}).sort("createdAt", -1)
    users = [_account_dto(doc) async for doc in cursor]
    return {"items": users}


@app.post("/users", status_code=201, dependencies=[Depends(require_gateway)], tags=["Admin Usuarios"])
async def create_staff_user(body: StaffUserCreateIn, admin: UserPrincipal = Depends(require_admin)):
    _ = admin
    now = datetime.now(timezone.utc)
    doc = {
        "userId": str(uuid.uuid4()),
        "email": body.email.lower().strip(),
        "nombre": body.nombre.strip(),
        "passwordHash": _hash_password(body.password),
        "roles": [body.role],
        "status": "ACTIVE",
        "failedAttempts": 0,
        "lockedUntil": None,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        await mongo.db["accounts"].insert_one(doc)
    except DuplicateKeyError as exc:
        raise AppError(409, "EMAIL_EXISTS", "Ya existe una cuenta con ese correo") from exc
    return _account_dto(doc)


@app.patch("/users/{user_id}", dependencies=[Depends(require_gateway)], tags=["Admin Usuarios"])
async def update_staff_user(user_id: str, body: StaffUserPatchIn, admin: UserPrincipal = Depends(require_admin)):
    if user_id == admin.user_id:
        raise AppError(409, "SELF_MODIFICATION_FORBIDDEN", "No puedes modificar o deshabilitar tu propia cuenta")
    if body.role is None and body.status is None:
        raise AppError(400, "BAD_REQUEST", "Debes especificar role o status")

    async def _tx(session):
        doc = await mongo.db["accounts"].find_one(
            {"userId": user_id, "roles": {"$in": list(STAFF_ROLES)}},
            session=session,
        )
        if not doc:
            raise AppError(404, "USER_NOT_FOUND", "Usuario no encontrado")

        new_roles = [body.role] if body.role else doc["roles"]
        new_status = body.status or doc["status"]

        if "ADMIN" in doc["roles"] and ("ADMIN" not in new_roles or new_status != "ACTIVE"):
            other_admins = await mongo.db["accounts"].count_documents(
                {"roles": "ADMIN", "status": "ACTIVE", "userId": {"$ne": user_id}},
                session=session,
            )
            if other_admins == 0:
                raise AppError(409, "LAST_ADMIN", "Debe permanecer al menos un administrador activo")

        now = datetime.now(timezone.utc)
        await mongo.db["accounts"].update_one(
            {"userId": user_id},
            {"$set": {"roles": new_roles, "status": new_status, "updatedAt": now}},
            session=session,
        )
        if new_status != "ACTIVE" or new_roles != doc["roles"]:
            await mongo.db["refresh_tokens"].update_many(
                {"userId": user_id, "revoked": False},
                {"$set": {"revoked": True}},
                session=session,
            )
        doc["roles"] = new_roles
        doc["status"] = new_status
        return doc

    updated = await mongo.run_transaction(_tx)
    return _account_dto(updated)


@app.post("/internal/accounts", status_code=201, dependencies=[Depends(require_clients_service)], tags=["Interno"])
async def internal_create_client_account(body: InternalAccountCreateIn):
    now = datetime.now(timezone.utc)
    doc = {
        "userId": str(uuid.uuid4()),
        "email": body.email.lower().strip(),
        "nombre": body.nombre.strip(),
        "passwordHash": _hash_password(body.password),
        "roles": ["CLIENTE"],
        "status": "ACTIVE",
        "failedAttempts": 0,
        "lockedUntil": None,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        await mongo.db["accounts"].insert_one(doc)
    except DuplicateKeyError as exc:
        raise AppError(409, "EMAIL_EXISTS", "Ya existe una cuenta registrada con ese correo") from exc
    return {"userId": doc["userId"], "email": doc["email"], "status": doc["status"]}


@app.delete("/internal/accounts/{user_id}", status_code=204, dependencies=[Depends(require_clients_service)], tags=["Interno"])
async def internal_compensate_account(user_id: str):
    await mongo.db["accounts"].delete_one({"userId": user_id, "roles": ["CLIENTE"]})
    await mongo.db["refresh_tokens"].delete_many({"userId": user_id})


@app.patch("/internal/accounts/{user_id}/status", dependencies=[Depends(require_clients_service)], tags=["Interno"])
async def internal_set_account_status(user_id: str, body: InternalAccountStatusIn):
    res = await mongo.db["accounts"].update_one(
        {"userId": user_id, "roles": ["CLIENTE"]},
        {"$set": {"status": body.status, "updatedAt": datetime.now(timezone.utc)}},
    )
    if res.matched_count == 0:
        raise AppError(404, "USER_NOT_FOUND", "Cuenta no encontrada")
    if body.status != "ACTIVE":
        await mongo.db["refresh_tokens"].update_many(
            {"userId": user_id, "revoked": False},
            {"$set": {"revoked": True}},
        )
    return {"userId": user_id, "status": body.status}