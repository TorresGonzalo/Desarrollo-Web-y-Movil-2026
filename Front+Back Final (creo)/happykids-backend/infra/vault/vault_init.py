"""
Inicializa HashiCorp Vault (KV v2 + AppRole) con secretos diferenciados por servicio,
políticas ACL de mínimo privilegio y generación del par RSA-2048 para JWT RS256.
"""
import json
import os
import secrets
import sys
import time
from pathlib import Path
import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

VAULT_ADDR = os.getenv("VAULT_ADDR", "http://vault:8200").rstrip("/")
VAULT_ROOT_TOKEN = os.environ["VAULT_DEV_ROOT_TOKEN"]
MONGO_HOST = os.getenv("MONGO_HOST", "mongo")
MONGO_PORT = int(os.getenv("MONGO_PORT", "27017"))
DB_SECRETS_FILE = os.getenv("DB_SECRETS_FILE", "/run/seed/db_secrets.json")
VAULT_CREDS_OUT = Path(os.getenv("VAULT_CREDS_OUT", "/out/vault"))


def wait_for_vault(client: httpx.Client, retries: int = 30) -> None:
    for attempt in range(1, retries + 1):
        try:
            r = client.get("/v1/sys/health")
            if r.status_code in (200, 429, 472, 473):
                print("[vault-init] Vault disponible.")
                return
        except httpx.RequestError as exc:
            print(f"[vault-init] Esperando Vault ({attempt}/{retries}): {exc}")
        time.sleep(1)
    raise RuntimeError("Vault no respondió a tiempo")


def ensure_approle_enabled(client: httpx.Client) -> None:
    r = client.get("/v1/sys/auth")
    r.raise_for_status()
    if "approle/" not in r.json():
        res = client.post("/v1/sys/auth/approle", json={"type": "approle"})
        res.raise_for_status()
        print("[vault-init] Método AppRole habilitado.")


def generate_rsa_private_pem() -> str:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")


def build_db_uri(user: str, password: str, db_name: str) -> str:
    return (
        f"mongodb://{user}:{password}@{MONGO_HOST}:{MONGO_PORT}/{db_name}"
        f"?authSource={db_name}&replicaSet=rs0"
    )


def main() -> int:
    with open(DB_SECRETS_FILE, "r", encoding="utf-8") as fh:
        db_passwords = json.load(fh)

    headers = {"X-Vault-Token": VAULT_ROOT_TOKEN}
    with httpx.Client(base_url=VAULT_ADDR, headers=headers, timeout=10.0) as client:
        wait_for_vault(client)
        ensure_approle_enabled(client)

        # Secretos diferenciados por enlace (ningún servicio comparte el secreto de otro)
        shared_links = {
            "gw_auth_secret": secrets.token_urlsafe(32),
            "gw_clients_secret": secrets.token_urlsafe(32),
            "gw_inventory_secret": secrets.token_urlsafe(32),
            "gw_orders_secret": secrets.token_urlsafe(32),
            "gw_payments_secret": secrets.token_urlsafe(32),
            "gw_graphql_secret": secrets.token_urlsafe(32),
            "clients_auth_secret": secrets.token_urlsafe(32),
            "orders_clients_secret": secrets.token_urlsafe(32),
            "orders_inventory_secret": secrets.token_urlsafe(32),
            "inventory_orders_secret": secrets.token_urlsafe(32),
            "payments_orders_secret": secrets.token_urlsafe(32),
            "gql_orders_read": secrets.token_urlsafe(32),
            "gql_inventory_read": secrets.token_urlsafe(32),
            "gql_payments_read": secrets.token_urlsafe(32),
            "provider_api_key": secrets.token_urlsafe(32),
            "provider_webhook_secret": secrets.token_urlsafe(32),
        }

        service_bundles = {
            "auth": {
                "jwt_private_key": generate_rsa_private_pem(),
                "gw_auth_secret": shared_links["gw_auth_secret"],
                "clients_auth_secret": shared_links["clients_auth_secret"],
                "db_uri": build_db_uri("hk_auth_user", db_passwords["auth"], "hk_auth"),
            },
            "clients": {
                "gw_clients_secret": shared_links["gw_clients_secret"],
                "clients_auth_secret": shared_links["clients_auth_secret"],
                "orders_clients_secret": shared_links["orders_clients_secret"],
                "db_uri": build_db_uri("hk_clients_user", db_passwords["clients"], "hk_clients"),
            },
            "inventory": {
                "gw_inventory_secret": shared_links["gw_inventory_secret"],
                "orders_inventory_secret": shared_links["orders_inventory_secret"],
                "inventory_orders_secret": shared_links["inventory_orders_secret"],
                "gql_inventory_read": shared_links["gql_inventory_read"],
                "db_uri": build_db_uri("hk_inventory_user", db_passwords["inventory"], "hk_inventory"),
            },
            "orders": {
                "gw_orders_secret": shared_links["gw_orders_secret"],
                "orders_inventory_secret": shared_links["orders_inventory_secret"],
                "orders_clients_secret": shared_links["orders_clients_secret"],
                "inventory_orders_secret": shared_links["inventory_orders_secret"],
                "payments_orders_secret": shared_links["payments_orders_secret"],
                "gql_orders_read": shared_links["gql_orders_read"],
                "db_uri": build_db_uri("hk_orders_user", db_passwords["orders"], "hk_orders"),
            },
            "payments": {
                "gw_payments_secret": shared_links["gw_payments_secret"],
                "payments_orders_secret": shared_links["payments_orders_secret"],
                "gql_payments_read": shared_links["gql_payments_read"],
                "provider_api_key": shared_links["provider_api_key"],
                "provider_webhook_secret": shared_links["provider_webhook_secret"],
                "db_uri": build_db_uri("hk_payments_user", db_passwords["payments"], "hk_payments"),
            },
            "graphql": {
                "gw_graphql_secret": shared_links["gw_graphql_secret"],
                "gql_orders_read": shared_links["gql_orders_read"],
                "gql_inventory_read": shared_links["gql_inventory_read"],
                "gql_payments_read": shared_links["gql_payments_read"],
            },
            "gateway": {
                "gw_auth_secret": shared_links["gw_auth_secret"],
                "gw_clients_secret": shared_links["gw_clients_secret"],
                "gw_inventory_secret": shared_links["gw_inventory_secret"],
                "gw_orders_secret": shared_links["gw_orders_secret"],
                "gw_payments_secret": shared_links["gw_payments_secret"],
                "gw_graphql_secret": shared_links["gw_graphql_secret"],
                "provider_webhook_secret": shared_links["provider_webhook_secret"],
            },
            "sandbox": {
                "provider_api_key": shared_links["provider_api_key"],
                "provider_webhook_secret": shared_links["provider_webhook_secret"],
            },
        }

        VAULT_CREDS_OUT.mkdir(parents=True, exist_ok=True)

        for svc, data in service_bundles.items():
            # 1) Guardar secretos en KV v2 aislados por ruta
            kv_res = client.post(f"/v1/secret/data/happykids/{svc}", json={"data": data})
            kv_res.raise_for_status()

            # 2) Política ACL de solo lectura únicamente sobre su propia ruta
            policy_hcl = f'path "secret/data/happykids/{svc}" {{\n  capabilities = ["read"]\n}}\n'
            pol_res = client.put(f"/v1/sys/policies/acl/happykids-{svc}", json={"policy": policy_hcl})
            pol_res.raise_for_status()

            # 3) AppRole propio por servicio
            role_res = client.post(
                f"/v1/auth/approle/role/{svc}",
                json={
                    "token_policies": [f"happykids-{svc}"],
                    "token_ttl": "1h",
                    "token_max_ttl": "4h",
                    "secret_id_ttl": "24h",
                },
            )
            role_res.raise_for_status()

            rid = client.get(f"/v1/auth/approle/role/{svc}/role-id").json()["data"]["role_id"]
            sid = client.post(f"/v1/auth/approle/role/{svc}/secret-id").json()["data"]["secret_id"]

            svc_dir = VAULT_CREDS_OUT / svc
            svc_dir.mkdir(parents=True, exist_ok=True)
            (svc_dir / "role_id").write_text(rid, encoding="utf-8")
            (svc_dir / "secret_id").write_text(sid, encoding="utf-8")
            print(f"[vault-init] AppRole y secretos configurados para '{svc}' ({len(data)} claves).")

    print("[vault-init] Inicialización de Vault completada correctamente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())