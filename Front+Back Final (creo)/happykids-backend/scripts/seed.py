"""
Carga inicial idempotente de Happy Kids:
- Catálogo oficial de 12 juguetes didácticos (6 categorías x 2 productos).
- Desactivación lógica de productos legados y transitorios QA (preserva historial de pedidos).
- Separación de autoridad: no sobrescribe stock ni precios de productos existentes.
- Políticas de detención estricta ante anomalías en IDs canónicos.
- Cuentas base en hk_auth.accounts + perfiles en hk_clients.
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
    # 9 ORIGINALES RECUPERADOS (E1) CON FOTOS REALES
    {
        "id_prod": "hk-toy-01",
        "nombre": "Puzzle de Animales",
        "categoria": "Puzzles",
        "precioInicial": 8990.0,
        "stockInicial": 25,
        "imagen": "img/puzzle-animales.png",
        "detalles": "Un entretenido puzzle de animales diseñado para desarrollar la concentración, la memoria y la capacidad de asociación mientras los niños juegan.",
        "edadRecomendada": "3+ años",
    },
    {
        "id_prod": "hk-toy-02",
        "nombre": "Bloques Creativos",
        "categoria": "Construcción",
        "precioInicial": 12990.0,
        "stockInicial": 20,
        "imagen": "img/bloques-creativos.webp",
        "detalles": "Set de bloques que permite construir diferentes figuras y estructuras, estimulando la creatividad y la imaginación.",
        "edadRecomendada": "5+ años",
    },
    {
        "id_prod": "hk-toy-03",
        "nombre": "Osito de Aventuras",
        "categoria": "Peluches",
        "precioInicial": 10990.0,
        "stockInicial": 15,
        "imagen": "img/osito-aventuras.png",
        "detalles": "Un suave compañero para acompañar a los pequeños durante sus juegos y aventuras, incentivando la imaginación.",
        "edadRecomendada": "2+ años",
    },
    {
        "id_prod": "hk-toy-04",
        "nombre": "Letras Magnéticas",
        "categoria": "Educativos",
        "precioInicial": 7990.0,
        "stockInicial": 30,
        "imagen": "img/letras-magneticas.jpeg",
        "detalles": "Letras magnéticas ideales para comenzar a reconocer palabras y familiarizarse con el alfabeto de una manera entretenida.",
        "edadRecomendada": "4+ años",
    },
    {
        "id_prod": "hk-toy-05",
        "nombre": "Set de Pintura Creativa",
        "categoria": "Manualidades",
        "precioInicial": 9990.0,
        "stockInicial": 18,
        "imagen": "img/set-pintura.jpg",
        "detalles": "Un set pensado para que los niños puedan experimentar con colores y crear sus propias obras mientras desarrollan su creatividad.",
        "edadRecomendada": "4+ años",
    },
    {
        "id_prod": "hk-toy-06",
        "nombre": "Memorama de Animales",
        "categoria": "Juegos de mesa",
        "precioInicial": 6990.0,
        "stockInicial": 22,
        "imagen": "img/memorama-animales.jpg",
        "detalles": "Juego de memoria basado en animales que ayuda a desarrollar la concentración y la capacidad de recordar imágenes.",
        "edadRecomendada": "4+ años",
    },
    {
        "id_prod": "hk-toy-07",
        "nombre": "Puzzle del Espacio",
        "categoria": "Puzzles",
        "precioInicial": 9490.0,
        "stockInicial": 16,
        "imagen": "img/puzzle-espacio.jpg",
        "detalles": "Un puzzle inspirado en el espacio para descubrir planetas, estrellas y otros elementos mientras se desarrolla la paciencia.",
        "edadRecomendada": "5+ años",
    },
    {
        "id_prod": "hk-toy-08",
        "nombre": "Torre de Construcción",
        "categoria": "Construcción",
        "precioInicial": 11490.0,
        "stockInicial": 14,
        "imagen": "img/torre-construccion.png",
        "detalles": "Piezas de diferentes formas y tamaños para construir torres y estructuras mientras se desarrolla la coordinación.",
        "edadRecomendada": "3+ años",
    },
    {
        "id_prod": "hk-toy-09",
        "nombre": "Dinosaurio de Peluche",
        "categoria": "Peluches",
        "precioInicial": 11990.0,
        "stockInicial": 12,
        "imagen": "img/dinosaurio-peluche.jpg",
        "detalles": "Un divertido dinosaurio de peluche pensado para acompañar juegos, historias y grandes aventuras.",
        "edadRecomendada": "3+ años",
    },
    # 3 EXTENSIONES
    {
        "id_prod": "hk-toy-10",
        "nombre": "Cubos Conectables Matemáticos",
        "categoria": "Educativos",
        "precioInicial": 11500.0,
        "stockInicial": 15,
        "imagen": "img/bloques-matematicas.jpg",
        "detalles": "Set de 100 bloques conectables de colores para aprender conteo, operaciones matemáticas y lógica espacial.",
        "edadRecomendada": "3+ años",
    },
    {
        "id_prod": "hk-toy-11",
        "nombre": "Set de Modelado en Plastilina",
        "categoria": "Manualidades",
        "precioInicial": 8490.0,
        "stockInicial": 20,
        "imagen": "img/set-plastilina.jpeg",
        "detalles": "Masa no tóxica de colores vibrantes con rodillos y moldes para modelar figuras, ejercitando la motricidad fina y la expresión artística.",
        "edadRecomendada": "3+ años",
    },
    {
        "id_prod": "hk-toy-12",
        "nombre": "Dominó Didáctico Infantil",
        "categoria": "Juegos de mesa",
        "precioInicial": 7990.0,
        "stockInicial": 25,
        "imagen": "img/domino-infantil.jpeg",
        "detalles": "Juego clásico de dominó adaptado con figuras e ilustraciones infantiles para aprender turnos de juego y asociación visual.",
        "edadRecomendada": "4+ años",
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
    inv_db["products"].create_index("categoria")

    OFFICIAL_IDS = [toy["id_prod"] for toy in TOYS_CATALOG]
    official_set = set(OFFICIAL_IDS)

    # 1. Validación de seguridad: detectar duplicados en la lista oficial
    if len(OFFICIAL_IDS) != len(official_set):
        raise RuntimeError("[seed-abort] La lista TOYS_CATALOG contiene identificadores duplicados.")

    # 2. Validación de seguridad: detectar IDs con prefijo canónico no reconocidos en la BD
    unexpected_canonical = list(inv_db["products"].find(
        {"id_prod": {"$regex": "^hk-toy-", "$nin": OFFICIAL_IDS}},
        {"id_prod": 1, "_id": 0}
    ))
    if unexpected_canonical:
        anomalies = [doc["id_prod"] for doc in unexpected_canonical]
        raise RuntimeError(
            f"[seed-abort] Se encontraron IDs con prefijo canónico no reconocidos: {anomalies}. "
            "Depure o clasifique estos registros antes de sincronizar el catálogo."
        )

    # 3. Control estricto de productos oficiales inactivos o con estado ausente/inválido
    problematic_officials = list(inv_db["products"].find(
        {"id_prod": {"$in": OFFICIAL_IDS}, "activo": {"$ne": True}},
        {"id_prod": 1, "nombre": 1, "activo": 1, "_id": 0}
    ))
    if problematic_officials:
        detalles = ", ".join([f"{d['id_prod']} (activo={d.get('activo')})" for d in problematic_officials])
        raise RuntimeError(
            f"[seed-abort] Se detuvo la sincronización: los siguientes productos oficiales están administrativamente inactivos o con estado inválido: {detalles}. "
            "Para preservar la autoridad administrativa, no se reactivan automáticamente. "
            "Debe decidir explícitamente si reactivarlos vía panel de administración antes de continuar."
        )

    # 4. Desactivar estrictamente cualquier registro que NO pertenezca a los 12 oficiales
    deact_res = inv_db["products"].update_many(
        {"id_prod": {"$nin": OFFICIAL_IDS}, "activo": {"$ne": False}},
        {"$set": {"activo": False, "updatedAt": now}}
    )
    if deact_res.modified_count > 0:
        print(f"[seed] Registros legados y transitorios desactivados lógicamente: {deact_res.modified_count}")

    # 5. Sincronización idempotente con separación estricta de autoridad
    for toy in TOYS_CATALOG:
        inv_db["products"].update_one(
            {"id_prod": toy["id_prod"]},
            {
                "$set": {
                    "nombre": toy["nombre"],
                    "categoria": toy["categoria"],
                    "edadRecomendada": toy["edadRecomendada"],
                    "detalles": toy["detalles"],
                    "imagen": toy["imagen"],
                    "updatedAt": now,
                },
                "$setOnInsert": {
                    "id_prod": toy["id_prod"],
                    "precio": float(toy["precioInicial"]),
                    "stockFisico": int(toy["stockInicial"]),
                    "stockReservado": 0,
                    "activo": True,
                    "createdAt": now,
                },
            },
            upsert=True,
        )

    # 6. Reporte verificado contra la base de datos (conteos reales)
    conteo_oficiales = inv_db["products"].count_documents({"id_prod": {"$in": OFFICIAL_IDS}})
    conteo_activos = inv_db["products"].count_documents({"id_prod": {"$in": OFFICIAL_IDS}, "activo": True})
    conteo_inactivos = inv_db["products"].count_documents({"id_prod": {"$in": OFFICIAL_IDS}, "activo": False})
    conteo_legados_inactivos = inv_db["products"].count_documents({"id_prod": {"$nin": OFFICIAL_IDS}, "activo": False})

    print(
        f"[seed] Sincronización completada. Recuento real en MongoDB: "
        f"Oficiales registrados: {conteo_oficiales}/12 | Activos: {conteo_activos} | Inactivos: {conteo_inactivos} | "
        f"Legados conservados inactivos: {conteo_legados_inactivos}"
    )

    inv_client.close()

    # 7. Cuentas demo (se conservan intactas)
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
    print("[seed] Cuentas de prueba verificadas y listas.")


if __name__ == "__main__":
    main()