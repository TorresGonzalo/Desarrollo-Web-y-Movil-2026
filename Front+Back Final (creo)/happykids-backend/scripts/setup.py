"""
Genera .env y semillas locales de contraseñas de BD en .runtime/seed/db_secrets.json.
No sobrescribe credenciales existentes salvo que se pase --reset.
"""
import argparse
import json
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_EXAMPLE = ROOT / ".env.example"
ENV_FILE = ROOT / ".env"
SEED_DIR = ROOT / ".runtime" / "seed"
DB_SECRETS_FILE = SEED_DIR / "db_secrets.json"
VAULT_OUT_DIR = ROOT / ".runtime" / "vault"

SERVICES_WITH_DB = ["auth", "clients", "inventory", "orders", "payments"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Setup local de infraestructura Happy Kids")
    parser.add_argument("--reset", action="store_true", help="Regenera .env y credenciales de BD")
    args = parser.parse_args()

    SEED_DIR.mkdir(parents=True, exist_ok=True)
    VAULT_OUT_DIR.mkdir(parents=True, exist_ok=True)
    for svc in ["auth", "clients", "inventory", "orders", "payments", "graphql", "gateway", "sandbox"]:
        (VAULT_OUT_DIR / svc).mkdir(parents=True, exist_ok=True)

    if args.reset or not ENV_FILE.exists():
        template = ENV_EXAMPLE.read_text(encoding="utf-8")
        mongo_root_pw = secrets.token_urlsafe(24)
        # Cadena alfanumérica pura (Vault 1.18 rechaza prefijos reservados como 'hvs.' en modo -dev)
        vault_root_tok = f"hkroot{secrets.token_hex(16)}"
        content = (
            template.replace("MONGO_ROOT_PASSWORD=CAMBIAR_EN_SETUP", f"MONGO_ROOT_PASSWORD={mongo_root_pw}")
            .replace("VAULT_DEV_ROOT_TOKEN=CAMBIAR_EN_SETUP", f"VAULT_DEV_ROOT_TOKEN={vault_root_tok}")
        )
        ENV_FILE.write_text(content, encoding="utf-8")
        print(f"[setup] Archivo .env generado en {ENV_FILE}")
    else:
        print("[setup] .env ya existe (se conserva). Usa --reset para regenerarlo.")

    if args.reset or not DB_SECRETS_FILE.exists():
        db_secrets = {svc: secrets.token_urlsafe(24) for svc in SERVICES_WITH_DB}
        DB_SECRETS_FILE.write_text(json.dumps(db_secrets, indent=2), encoding="utf-8")
        print(f"[setup] Credenciales de BD generadas en {DB_SECRETS_FILE}")
    else:
        print("[setup] db_secrets.json ya existe (se conserva).")

    print("[setup] Preparación lista. Ejecuta: docker compose up -d --build")


if __name__ == "__main__":
    main()