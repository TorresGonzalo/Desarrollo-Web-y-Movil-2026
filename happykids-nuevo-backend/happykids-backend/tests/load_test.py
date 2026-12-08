"""
Prueba de carga reproducible (Módulo 9 - preservación C7.1/C7.2):
Simula 60 usuarios concurrentes consultando catálogo, creando/anulando pedidos
y consultando GraphQL a través del API Gateway, midiendo latencia p95 y tasa de error.
Uso:
    python tests/load_test.py
"""
import asyncio
import json
from pathlib import Path
import statistics
import time
import uuid

import httpx

ROOT = Path(__file__).resolve().parent.parent
GATEWAY = "http://localhost:8000"
DEMO_FILE = ROOT / ".runtime" / "seed" / "demo_accounts.json"
CONCURRENCY = 60
ITERATIONS_PER_USER = 6


async def virtual_user(uid: int, token: str, latencies: list[float], errors: list[str]) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(base_url=GATEWAY, timeout=10.0) as client:
        last_order_id = None
        for i in range(ITERATIONS_PER_USER):
            t0 = time.perf_counter()
            if i % 3 == 0:
                r = await client.get("/api/v1/inventory/products")
            elif i % 3 == 1 or not last_order_id:
                r = await client.post(
                    "/api/v1/orders",
                    headers={**headers, "Idempotency-Key": str(uuid.uuid4())},
                    json={"items": [{"id_prod": "1", "cantidad": 1}], "shippingDetails": {"direccion": "Test 100", "ciudad": "Santiago"}},
                )
                if r.status_code == 201:
                    last_order_id = r.json()["orderId"]
                    await client.post(f"/api/v1/orders/{last_order_id}/cancel", headers=headers, json={"motivo": "Prueba de carga"})
            else:
                r = await client.post(
                    "/graphql",
                    headers=headers,
                    json={
                        "query": "query ($id: String!) { pedidoResumen(orderId: $id) { orderId status total items { cantidad producto { nombre } } } }",
                        "variables": {"id": last_order_id},
                    },
                )
            ms = (time.perf_counter() - t0) * 1000
            latencies.append(ms)
            if r.status_code not in (200, 201):
                errors.append(f"vu{uid}-iter{i}:{r.status_code}")
            await asyncio.sleep(0.1)


async def main() -> None:
    accounts = json.loads(DEMO_FILE.read_text(encoding="utf-8"))
    async with httpx.AsyncClient(base_url=GATEWAY, timeout=10.0) as client:
        t1 = (await client.post("/api/v1/auth/login", json={"email": accounts["cliente1"]["email"], "password": accounts["cliente1"]["password"]})).json()["access_token"]
        t2 = (await client.post("/api/v1/auth/login", json={"email": accounts["cliente2"]["email"], "password": accounts["cliente2"]["password"]})).json()["access_token"]

    latencies: list[float] = []
    errors: list[str] = []

    t_start = time.perf_counter()
    tasks = [
        virtual_user(i, t1 if i % 2 == 0 else t2, latencies, errors)
        for i in range(CONCURRENCY)
    ]
    await asyncio.gather(*tasks)
    elapsed = time.perf_counter() - t_start

    lat_sorted = sorted(latencies)
    p95 = lat_sorted[int(len(lat_sorted) * 0.95) - 1]
    avg = statistics.mean(latencies)
    print(f"Usuarios concurrentes: {CONCURRENCY}")
    print(f"Solicitudes medidas:   {len(latencies)}")
    print(f"Duración total:        {elapsed:.2f}s | Throughput: {len(latencies) / elapsed:.1f} req/s")
    print(f"Latencia promedio:     {avg:.2f} ms")
    print(f"Latencia p95:          {p95:.2f} ms (Objetivo ADR < 500 ms)")
    print(f"Errores:               {len(errors)} -> {errors[:5]}")
    assert len(errors) == 0, "Se detectaron errores durante la prueba de carga"
    assert p95 < 500.0, f"Latencia p95 ({p95:.2f} ms) superó el umbral de 500 ms"


if __name__ == "__main__":
    asyncio.run(main())