
import asyncio
from typing import Awaitable, Callable, Optional, TypeVar

from motor.motor_asyncio import (
    AsyncIOMotorClient,
    AsyncIOMotorClientSession,
    AsyncIOMotorDatabase,
)
from pymongo.errors import PyMongoError

T = TypeVar("T")


class MongoManager:
    def __init__(self, uri: str, db_name: str) -> None:
        self.uri = uri
        self.db_name = db_name
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Optional[AsyncIOMotorDatabase] = None

    def connect(self) -> None:
        self.client = AsyncIOMotorClient(
            self.uri,
            uuidRepresentation="standard",
            serverSelectionTimeoutMS=5000,
        )
        self.db = self.client[self.db_name]

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None
            self.db = None

    async def run_transaction(
        self,
        fn: Callable[[AsyncIOMotorClientSession], Awaitable[T]]
    ) -> T:
        if self.client is None:
            raise RuntimeError("MongoManager no inicializado")

        for attempt in range(5):
            async with await self.client.start_session() as session:
                try:
                    async with session.start_transaction():
                        result = await fn(session)
                    return result
                    
                except PyMongoError as exc:
                    labels = getattr(exc, "details", {}) or {}
                    has_transient =  (
                        exc.has_error_label("TransientTransactionError") 
                        or exc.has_error_label("UnknownTransactionCommitResult")
                        or getattr(labels, "Code", None) in (112,251)
                    )
                    if has_transient and attempt < 4:
                        await asyncio.sleep(0.05 * (attempt +1)) 
                        continue
                    raise

    async def health_check(self) -> bool:
        if self.client is None or self.db is None:
            return False

        try:
            await self.db.command("ping")
            return True
        except PyMongoError:
            return False
