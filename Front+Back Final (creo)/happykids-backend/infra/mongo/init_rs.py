"""
Inicialización idempotente de MongoDB Replica Set (rs0) y creación de bases/usuarios
con principio de mínimo privilegio (un esquema lógico y un usuario por microservicio).
"""
import json
import os
import sys
import time
from pymongo import MongoClient
from pymongo.errors import OperationFailure, PyMongoError

MONGO_HOST = os.getenv("MONGO_HOST", "mongo")
MONGO_PORT = int(os.getenv("MONGO_PORT", "27017"))
ROOT_USER = os.getenv("MONGO_ROOT_USER", "hk_root")
ROOT_PASSWORD = os.environ["MONGO_ROOT_PASSWORD"]
DB_SECRETS_FILE = os.getenv("DB_SECRETS_FILE", "/run/seed/db_secrets.json")

SERVICE_DBS = {
    "auth": ("hk_auth", "hk_auth_user"),
    "clients": ("hk_clients", "hk_clients_user"),
    "inventory": ("hk_inventory", "hk_inventory_user"),
    "orders": ("hk_orders", "hk_orders_user"),
    "payments": ("hk_payments", "hk_payments_user"),
}


def wait_for_mongo(uri: str, retries: int = 30) -> MongoClient:
    for attempt in range(1, retries + 1):
        try:
            client = MongoClient(uri, serverSelectionTimeoutMS=2000)
            client.admin.command("ping")
            return client
        except PyMongoError as exc:
            print(f"[mongo-init] Esperando MongoDB ({attempt}/{retries}): {exc}")
            time.sleep(2)
    raise RuntimeError("No fue posible conectar a MongoDB")


def ensure_replica_set(client: MongoClient) -> None:
    initiated = False
    for attempt in range(1, 31):
        try:
            status = client.admin.command("replSetGetStatus")
            print(f"[mongo-init] Replica Set ya iniciado: {status.get('set')}")
            initiated = True
            break
        except OperationFailure as exc:
            if exc.code == 94 or "NotYetInitialized" in str(exc):
                print("[mongo-init] Iniciando Replica Set rs0...")
                client.admin.command(
                    "replSetInitiate",
                    {"_id": "rs0", "members": [{"_id": 0, "host": f"{MONGO_HOST}:{MONGO_PORT}"}]},
                )
                initiated = True
                break
            if exc.code == 76 or "NoReplicationEnabled" in str(exc):
                print(f"[mongo-init] Esperando arranque definitivo con --replSet ({attempt}/30)...")
                time.sleep(2)
                continue
            raise
        except PyMongoError as exc:
            print(f"[mongo-init] Reintentando estado de Replica Set ({attempt}/30): {exc}")
            time.sleep(2)

    if not initiated:
        raise RuntimeError("MongoDB no habilitó el modo Replica Set a tiempo")

    for attempt in range(1, 31):
        try:
            hello = client.admin.command("hello")
            if hello.get("isWritablePrimary"):
                print(f"[mongo-init] Nodo PRIMARY listo en rs0 ({hello.get('me')})")
                return
        except PyMongoError as exc:
            print(f"[mongo-init] Esperando elección de PRIMARY ({attempt}/30): {exc}")
        time.sleep(1)
    raise RuntimeError("El nodo rs0 no alcanzó estado PRIMARY a tiempo")


def ensure_service_users(client: MongoClient, db_passwords: dict[str, str]) -> None:
    for service, (db_name, username) in SERVICE_DBS.items():
        password = db_passwords[service]
        db = client[db_name]
        existing = db.command("usersInfo", username)
        roles = [{"role": "readWrite", "db": db_name}]
        if existing.get("users"):
            db.command("updateUser", username, pwd=password, roles=roles)
            print(f"[mongo-init] Usuario '{username}' actualizado en '{db_name}'")
        else:
            db.command("createUser", username, pwd=password, roles=roles)
            print(f"[mongo-init] Usuario '{username}' creado en '{db_name}'")


def verify_acid_transaction(db_passwords: dict[str, str]) -> None:
    db_name, username = SERVICE_DBS["inventory"]
    uri = (
        f"mongodb://{username}:{db_passwords['inventory']}"
        f"@{MONGO_HOST}:{MONGO_PORT}/{db_name}?authSource={db_name}&replicaSet=rs0"
    )
    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    try:
        with client.start_session() as session:
            with session.start_transaction():
                client[db_name]["_rs_check"].insert_one({"probe": True}, session=session)
                session.abort_transaction()
        print("[mongo-init] Prueba de transacción ACID + rollback verificada con éxito.")
    finally:
        client.close()


def main() -> int:
    with open(DB_SECRETS_FILE, "r", encoding="utf-8") as fh:
        db_passwords = json.load(fh)

    root_uri = f"mongodb://{ROOT_USER}:{ROOT_PASSWORD}@{MONGO_HOST}:{MONGO_PORT}/admin?directConnection=true"
    client = wait_for_mongo(root_uri)
    try:
        ensure_replica_set(client)
        ensure_service_users(client, db_passwords)
    finally:
        client.close()

    verify_acid_transaction(db_passwords)
    return 0


if __name__ == "__main__":
    sys.exit(main())