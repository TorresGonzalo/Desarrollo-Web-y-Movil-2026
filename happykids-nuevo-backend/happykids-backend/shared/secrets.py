"""
VaultSecretProvider: obtiene secretos por referencia desde HashiCorp Vault (KV v2)
autenticándose mediante AppRole aislado por servicio. Modo fail-closed: sin valores por defecto.
"""
import asyncio
import time
from pathlib import Path
from typing import Optional
import httpx


class VaultSecretProvider:
    def __init__(
        self,
        vault_addr: str,
        role_id_file: str,
        secret_id_file: str,
        secret_path: str,
        timeout: float = 5.0,
    ) -> None:
        self.vault_addr = vault_addr.rstrip("/")
        self.role_id_file = Path(role_id_file)
        self.secret_id_file = Path(secret_id_file)
        self.secret_path = secret_path.strip("/")
        self.timeout = timeout

        self._token: Optional[str] = None
        self._token_expires_at: float = 0.0
        self._cache: dict[str, str] = {}
        self._lock = asyncio.Lock()

    async def _login(self, client: httpx.AsyncClient) -> None:
        if not self.role_id_file.exists() or not self.secret_id_file.exists():
            raise RuntimeError(
                f"Credenciales AppRole de Vault no encontradas: {self.role_id_file} / {self.secret_id_file}"
            )
        role_id = self.role_id_file.read_text(encoding="utf-8").strip()
        secret_id = self.secret_id_file.read_text(encoding="utf-8").strip()
        res = await client.post(
            "/v1/auth/approle/login",
            json={"role_id": role_id, "secret_id": secret_id},
        )
        if res.status_code != 200:
            raise RuntimeError(f"Fallo autenticación AppRole en Vault (HTTP {res.status_code})")
        auth = res.json()["auth"]
        self._token = auth["client_token"]
        lease = float(auth.get("lease_duration", 3600))
        self._token_expires_at = time.monotonic() + lease * 0.8

    async def load_all(self, force_refresh: bool = False) -> dict[str, str]:
        async with self._lock:
            if self._cache and not force_refresh:
                return dict(self._cache)

            async with httpx.AsyncClient(base_url=self.vault_addr, timeout=self.timeout) as client:
                if not self._token or time.monotonic() >= self._token_expires_at:
                    await self._login(client)

                res = await client.get(
                    f"/v1/secret/data/{self.secret_path}",
                    headers={"X-Vault-Token": self._token or ""},
                )
                if res.status_code == 403:
                    await self._login(client)
                    res = await client.get(
                        f"/v1/secret/data/{self.secret_path}",
                        headers={"X-Vault-Token": self._token or ""},
                    )
                if res.status_code != 200:
                    raise RuntimeError(
                        f"No fue posible leer secretos en '{self.secret_path}' (HTTP {res.status_code})"
                    )
                raw_data = res.json()["data"]["data"]
                self._cache = {k: str(v) for k, v in raw_data.items()}
                return dict(self._cache)

    async def get(self, key: str) -> str:
        data = await self.load_all()
        if key not in data or not data[key]:
            raise RuntimeError(f"Secreto obligatorio '{key}' ausente en ruta Vault '{self.secret_path}'")
        return data[key]

    def invalidate_cache(self) -> None:
        self._cache.clear()
        self._token = None
        self._token_expires_at = 0.0

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(base_url=self.vault_addr, timeout=2.0) as client:
                r = await client.get("/v1/sys/health")
                return r.status_code in (200, 429, 472, 473)
        except httpx.RequestError:
            return False