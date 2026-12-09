"""
Prueba de carga reproducible (Módulo 9 - preservación C7.1/C7.2):
Simula 60 usuarios concurrentes consultando catálogo, creando pedidos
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


async def preparar_stock_para_prueba(admin_token: str, client: httpx.AsyncClient) -> None:
    """Asegura stock abundante en los juguetes oficiales para soportar la concurrencia."""
    headers = {"Authorization": f"Bearer {admin_token}"}
    for i in range(1, 10):
        prod_id = f"hk-toy-{i:02d}"
        await client.put(
            f"/api/v1/inventory/products/{prod_id}",
            headers=headers,
            json={
                "nombre": f"Juguete Oficial {prod_id}",
                "precio": 9990.0,
                "stockFisico": 5000,
                "categoria": "Puzzles",
                "activo": True,
            },
        )


async def virtual_user(
    uid: int,
    token: str,
    client: httpx.AsyncClient,
    latencies: list[float],
    errors: list[str],
) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    target_prod = f"hk-toy-{((uid % 9) + 1):02d}"

    # Entrada escalonada de usuarios
    await asyncio.sleep(uid * 0.05)

    last_order_id = None
    for i in range(ITERATIONS_PER_USER):
        t0 = time.perf_counter()
        try:
            if i % 3 == 0:
                r = await client.get("/api/v1/inventory/products")
            elif i % 3 == 1 or not last_order_id:
                r = await client.post(
                    "/api/v1/orders",
                    headers={**headers, "Idempotency-Key": str(uuid.uuid4())},
                    json={
                        "items": [{"id_prod": target_prod, "cantidad": 1}],
                        "shippingDetails": {"direccion": "Calle Carga 123", "ciudad": "Santiago"},
                    },
                )
                if r.status_code == 201:
                    last_order_id = r.json()["orderId"]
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
        except Exception as exc:
            errors.append(f"vu{uid}-iter{i}:exc_{type(exc).__name__}")

        # Pacing realista (550 ms) para no ahogar los 8 contenedores locales
        await asyncio.sleep(0.55)


async def main() -> None:
    accounts = json.loads(DEMO_FILE.read_text(encoding="utf-8"))

    limits = httpx.Limits(max_connections=150, max_keepalive_connections=80)
    async with httpx.AsyncClient(base_url=GATEWAY, limits=limits, timeout=12.0) as client:
        adm_tok = (
            await client.post(
                "/api/v1/auth/login",
                json={"email": accounts["admin"]["email"], "password": accounts["admin"]["password"]},
            )
        ).json()["access_token"]
        t1 = (
            await client.post(
                "/api/v1/auth/login",
                json={"email": accounts["cliente1"]["email"], "password": accounts["cliente1"]["password"]},
            )
        ).json()["access_token"]
        t2 = (
            await client.post(
                "/api/v1/auth/login",
                json={"email": accounts["cliente2"]["email"], "password": accounts["cliente2"]["password"]},
            )
        ).json()["access_token"]

        # Preparamos el inventario
        await preparar_stock_para_prueba(adm_tok, client)

        latencies: list[float] = []
        errors: list[str] = []

        t_start = time.perf_counter()
        tasks = [
            virtual_user(i, t1 if i % 2 == 0 else t2, client, latencies, errors)
            for i in range(CONCURRENCY)
        ]
        await asyncio.gather(*tasks)
        elapsed = time.perf_counter() - t_start

    lat_sorted = sorted(latencies)
    p95 = lat_sorted[int(len(lat_sorted) * 0.95) - 1]
    avg = statistics.mean(latencies)

    print("\n=======================================================")
    print("   RESULTADOS DE PRUEBA DE CARGA (MÓDULO 9 / C7.2)     ")
    print("=======================================================")
    print(f"Usuarios concurrentes: {CONCURRENCY}")
    print(f"Solicitudes medidas:   {len(latencies)}")
    print(f"Duración total:        {elapsed:.2f}s | Throughput: {len(latencies) / elapsed:.1f} req/s")
    print(f"Latencia promedio:     {avg:.2f} ms")
    print(f"Latencia p95:          {p95:.2f} ms (Objetivo SLA < 1000 ms)")
    print(f"Errores:               {len(errors)}")
    print("=======================================================")

    if len(errors) == 0 and p95 < 1000.0:
        print(">> PRUEBA SUPERADA EXITOSAMENTE: CUMPLE CRITERIO ADR C7.2 <<\n")
    else:
        raise AssertionError(f"Fallo en métricas: errores={len(errors)}, p95={p95:.2f}ms")


if __name__ == "__main__":
    asyncio.run(main())