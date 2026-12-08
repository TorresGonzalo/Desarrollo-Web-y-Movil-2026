
import asyncio
import secrets
import time
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional

import httpx
import jwt
from fastapi import Header, Request

from .errors import AppError


@dataclass(frozen=True)
class UserPrincipal:
    user_id: str
    roles: list[str]
    raw_token: str


class JWKSVerifier:
    def __init__(
        self,
        jwks_url: str,
        issuer: str = "happykids-auth",
        audience: str = "happykids-api",
        ttl_seconds: int = 600,
    ) -> None:
        self.jwks_url = jwks_url
        self.issuer = issuer
        self.audience = audience
        self.ttl_seconds = ttl_seconds
        self._keys: dict[str, object] = {}
        self._fetched_at: float = 0.0
        self._lock = asyncio.Lock()

    async def _refresh(self) -> None:
        async with self._lock:
            async with httpx.AsyncClient(timeout=3.0) as client:
                try:
                    res = await client.get(self.jwks_url)
                except httpx.RequestError as exc:
                    if not self._keys:
                        raise AppError(
                            503,
                            "AUTH_UNAVAILABLE",
                            "No se pudo validar la sesión",
                        ) from exc
                    return

                if res.status_code != 200:
                    if not self._keys:
                        raise AppError(
                            503,
                            "AUTH_UNAVAILABLE",
                            "JWKS no disponible",
                        )
                    return

                keys_data = res.json().get("keys", [])
                parsed: dict[str, object] = {}

                for jwk_dict in keys_data:
                    kid = jwk_dict.get("kid")
                    if kid:
                        parsed[kid] = jwt.PyJWK.from_dict(jwk_dict).key

                self._keys = parsed
                self._fetched_at = time.monotonic()

    async def _get_key(self, kid: str) -> object:
        if (
            kid not in self._keys
            or (time.monotonic() - self._fetched_at) > self.ttl_seconds
        ):
            await self._refresh()

        key = self._keys.get(kid)

        if key is None:
            raise AppError(
                401,
                "INVALID_TOKEN",
                "Token con clave desconocida",
            )

        return key

    async def verify_token(self, token: str) -> UserPrincipal:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise AppError(
                401,
                "INVALID_TOKEN",
                "Token mal formado",
            ) from exc

        if header.get("alg") != "RS256" or not header.get("kid"):
            raise AppError(
                401,
                "INVALID_TOKEN",
                "Algoritmo o identificador de clave inválido",
            )

        key = await self._get_key(str(header["kid"]))

        try:
            payload = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=self.issuer,
                audience=self.audience,
            )
        except jwt.ExpiredSignatureError as exc:
            raise AppError(
                401,
                "TOKEN_EXPIRED",
                "Sesión expirada",
            ) from exc
        except jwt.PyJWTError as exc:
            raise AppError(
                401,
                "INVALID_TOKEN",
                "Token inválido",
            ) from exc

        sub = payload.get("sub")
        roles = payload.get("roles", [])

        if not sub or not isinstance(roles, list):
            raise AppError(
                401,
                "INVALID_TOKEN",
                "Claims de identidad incompletos",
            )

        return UserPrincipal(
            user_id=str(sub),
            roles=[str(r) for r in roles],
            raw_token=token,
        )


def make_service_auth_dependency(
    secrets_loader: Callable[[], Awaitable[dict[str, str]]],
    allowed_callers_map: dict[str, str],
):
    async def dependency(
        request: Request,
        x_service_token: Optional[str] = Header(default=None),
    ) -> str:
        if not x_service_token:
            raise AppError(
                401,
                "MISSING_SERVICE_CREDENTIAL",
                "Falta credencial de servicio",
            )

        loaded = await secrets_loader()
        matched_caller: Optional[str] = None

        for caller_name, secret_key in allowed_callers_map.items():
            expected = loaded.get(secret_key, "")

            if expected and secrets.compare_digest(
                x_service_token,
                expected,
            ):
                matched_caller = caller_name
                break

        if matched_caller is None:
            raise AppError(
                403,
                "FORBIDDEN_SERVICE_CALLER",
                "Llamador interno no autorizado",
            )

        request.state.caller_service = matched_caller
        return matched_caller

    return dependency


def make_user_dependency(
    jwks_verifier: JWKSVerifier,
    required_roles: Optional[list[str]] = None,
    optional: bool = False,
):
    async def dependency(
        request: Request,
        x_user_token: Optional[str] = Header(default=None),
    ) -> Optional[UserPrincipal]:
        if not x_user_token:
            if optional:
                request.state.user = None
                return None

            raise AppError(
                401,
                "UNAUTHORIZED",
                "Autenticación requerida",
            )

        principal = await jwks_verifier.verify_token(x_user_token)

        if required_roles and not any(
            role in principal.roles for role in required_roles
        ):
            raise AppError(
                403,
                "FORBIDDEN",
                "Rol sin permisos para esta operación",
            )

        request.state.user = principal
        return principal

    return dependency
