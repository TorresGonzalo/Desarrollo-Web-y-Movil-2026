
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_file_encoding="utf-8"
    )

    service_name: str = "happykids-service"
    environment: str = "development"
    log_level: str = "INFO"
    port: int = 8000
    http_timeout_seconds: float = 4.0

    # Vault AppRole
    vault_addr: str = "http://vault:8200"
    vault_role_id_file: str = "/run/vault/role_id"
    vault_secret_id_file: str = "/run/vault/secret_id"
    vault_secret_path: str = ""

    # URLs internas
    auth_url: str = "http://auth_service:8100"
    clients_url: str = "http://clients_service:8005"
    inventory_url: str = "http://inventory_service:8001"
    orders_url: str = "http://orders_service:8002"
    payments_url: str = "http://payments_service:8003"
    graphql_url: str = "http://graphql_gateway:8004"
    sandbox_url: str = "http://payment_sandbox:8090"

    # JWT
    jwt_issuer: str = "happykids-auth"
    jwt_audience: str = "happykids-api"
    jwks_cache_ttl_seconds: int = 600
