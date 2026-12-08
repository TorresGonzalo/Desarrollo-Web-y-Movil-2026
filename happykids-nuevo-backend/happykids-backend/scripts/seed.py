"""
Carga inicial idempotente de Happy Kids:
- Catálogo de 8 juguetes didácticos en hk_inventory.products (con stock numérico real).
- Cuentas base en hk_auth.accounts + perfiles en hk_clients (ADMIN, DESPACHO y 2 CLIENTES).
Las contraseñas se generan aleatoriamente y se guardan en /run/seed/demo_accounts.json
(archivo local excluido de git) para pruebas y demostración.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import secrets
import uuid

import bcrypt
from pymongo import MongoClient

MONGO_HOST = os.getenv("MONGO_HOST", "mongo")
MONGO_PORT = int(os.getenv("MONGO_PORT", "27017"))
DB_SECRETS_FILE = Path(os.getenv("DB_SECRETS_FILE", "/run/seed/db_secrets.json"))
DEMO_ACCOUNTS_FILE = DB_SECRETS_FILE.parent / "demo_accounts.json"

TOYS_CATALOG = [
    {
        "id_prod": "1",
        "nombre": "Puzzle de Animales en Madera",
        "precio": 8990.0,
        "stockFisico": 25,
        "stockReservado": 0,
        "imagen": "img/puzzle-animales.png",
        "detalles": "Puzzle didáctico de madera natural para desarrollar asociación visual y motricidad fina.",
        "categoria": "Puzzles",
        "edadRecomendada": "2+ años",
        "activo": True,
    },
    {
        "id_prod": "2",
        "nombre": "Bloques Creativos 60 Piezas",
        "precio": 14990.0,
        "stockFisico": 18,
        "stockReservado": 0,
        "imagen": "img/bloques-creativos.webp",
        "detalles": "Set de 60 bloques geométricos de colores para construcción libre y lógica espacial.",
        "categoria": "Construcción",
        "edadRecomendada": "3+ años",
        "activo": True,
    },
    {
        "id_prod": "3",
        "nombre": "Ábaco Montessori Arcoíris",
        "precio": 11500.0,
        "stockFisico": 12,
        "stockReservado": 0,
        "imagen": "img/abaco-montessori.png",
        "detalles": "Ábaco de madera de 10 filas para aprendizaje temprano de conteo, sumas y restas.",
        "categoria": "Matemáticas",
        "edadRecomendada": "3+ años",
        "activo": True,
    },
    {
        "id_prod": "4",
        "nombre": "Tangram Magnético de Viaje",
        "precio": 6990.0,
        "stockFisico": 30,
        "stockReservado": 0,
        "imagen": "img/tangram-magnetico.png",
        "detalles": "Juego de 7 piezas imantadas con libro de 48 desafíos geométricos progresivos.",
        "categoria": "Lógica",
        "edadRecomendada": "5+ años",
        "activo": True,
    },
    {
        "id_prod": "5",
        "nombre": "Memorice de Emociones y Fauna",
        "precio": 7490.0,
        "stockFisico": 20,
        "stockReservado": 0,
        "imagen": "img/memorice-fauna.png",
        "detalles": "36 fichas resistentes para estimular memoria de trabajo y vocabulario.",
        "categoria": "Memoria",
        "edadRecomendada": "3+ años",
        "activo": True,
    },
    {
        "id_prod": "6",
        "nombre": "Kit Laboratorio Ciencias Junior",
        "precio": 19990.0,
        "stockFisico": 8,
        "stockReservado": 0,
        "imagen": "img/kit-ciencias.png",
        "detalles": "Set seguro de experimentos con lupa, tubos graduados y guía ilustrada.",
        "categoria": "Ciencias",
        "edadRecomendada": "6+ años",
        "activo": True,
    },
    {
        "id_prod": "7",
        "nombre": "Caja de Letras y Sílabas",
        "precio": 12990.0,
        "stockFisico": 15,
        "stockReservado": 0,
        "imagen": "img/caja-letras.png",
        "detalles": "Abecedario móvil en madera con tarjetas de lectoescritura inicial.",
        "categoria": "Lenguaje",
        "edadRecomendada": "4+ años",
        "activo": True,
    },
    {
        "id_prod": "8",
        "nombre": "Set Engranajes Mecánicos",
        "precio": 16490.0,
        "stockFisico": 10,
        "stockReservado": 0,
        "imagen": "img/engranajes.png",
        "detalles": "Juego STEM de causa-efecto con engranajes acoplables.",
        "categoria": "STEM",
        "edadRecomendada": "5+ años",
        "activo": True,
    },
]


def _uri(user: str, password: str, db: str) -> str:
    return f"mongodb://{user}:{password}@{MONGO_HOST}:{MONGO_PORT}/{db}?authSource={db}&replicaSet=rs0"


def _hash_pw(pw: str) -> str:
    return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def main() -> None:
    db_secrets = json.loads(DB_SECRETS_FILE.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)

    inv_client = MongoClient(_uri("hk_inventory_user", db_secrets["inventory"], "hk_inventory"))
    inv_db = inv_client["hk_inventory"]
    inv_db["products"].create_index("id_prod", unique=True)
    for toy in TOYS_CATALOG:
        existing = inv_db["products"].find_one({"id_prod": toy["id_prod"]})
        if not existing:
            inv_db["products"].insert_one({**toy, "createdAt": now, "updatedAt": now})
    inv_client.close()

    if DEMO_ACCOUNTS_FILE.exists():
        accounts_cfg = json.loads(DEMO_ACCOUNTS_FILE.read_text(encoding="utf-8"))
    else:
        accounts_cfg = {
            "admin": {"email": "admin@happykids.cl", "nombre": "Admin Happy Kids", "password": f"Adm-{secrets.token_hex(6)}", "roles": ["ADMIN"]},
            "despacho": {"email": "despacho@happykids.cl", "nombre": "Despacho Happy Kids", "password": f"Desp-{secrets.token_hex(6)}", "roles": ["DESPACHO"]},
            "cliente1": {"email": "cliente1@happykids.cl", "nombre": "Sofía Martínez", "password": f"Cli1-{secrets.token_hex(6)}", "roles": ["CLIENTE"]},
            "cliente2": {"email": "cliente2@happykids.cl", "nombre": "Matías Vega", "password": f"Cli2-{secrets.token_hex(6)}", "roles": ["CLIENTE"]},
        }
        DEMO_ACCOUNTS_FILE.write_text(json.dumps(accounts_cfg, indent=2), encoding="utf-8")

    auth_client = MongoClient(_uri("hk_auth_user", db_secrets["auth"], "hk_auth"))
    auth_db = auth_client["hk_auth"]
    auth_db["accounts"].create_index("email", unique=True)
    auth_db["accounts"].create_index("userId", unique=True)

    cli_client = MongoClient(_uri("hk_clients_user", db_secrets["clients"], "hk_clients"))
    cli_db = cli_client["hk_clients"]
    cli_db["clients"].create_index("clientId", unique=True)

    for key, info in accounts_cfg.items():
        email = info["email"].lower()
        acc = auth_db["accounts"].find_one({"email": email})
        if not acc:
            uid = str(uuid.uuid4())
            auth_db["accounts"].insert_one(
                {
                    "userId": uid,
                    "email": email,
                    "nombre": info["nombre"],
                    "passwordHash": _hash_pw(info["password"]),
                    "roles": info["roles"],
                    "status": "ACTIVE",
                    "failedAttempts": 0,
                    "lockedUntil": None,
                    "createdAt": now,
                    "updatedAt": now,
                }
            )
            info["userId"] = uid
        else:
            info["userId"] = acc["userId"]

        if "CLIENTE" in info["roles"] and not cli_db["clients"].find_one({"clientId": info["userId"]}):
            cli_db["clients"].insert_one(
                {
                    "clientId": info["userId"],
                    "nombre": info["nombre"],
                    "email": email,
                    "telefono": "+56912345678",
                    "status": "ACTIVE",
                    "createdAt": now,
                    "updatedAt": now,
                }
            )
            cli_db["addresses"].insert_one(
                {
                    "addressId": str(uuid.uuid4()),
                    "clientId": info["userId"],
                    "direccion": "Av. Providencia 1234",
                    "comuna": "Providencia",
                    "ciudad": "Santiago",
                    "referencia": "Depto 301",
                    "isDefault": True,
                    "createdAt": now,
                }
            )

    DEMO_ACCOUNTS_FILE.write_text(json.dumps(accounts_cfg, indent=2), encoding="utf-8")
    auth_client.close()
    cli_client.close()
    print(f"[seed] Catálogo ({len(TOYS_CATALOG)} juguetes) y cuentas de prueba listos.")


if __name__ == "__main__":
    main()