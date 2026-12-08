"""
Suite automatizada E2E, seguridad, Sagas, concurrencia y GraphQL de Happy Kids.
Ejecutar desde la raíz del proyecto con Docker levantado y seed aplicado:
    pytest -v tests/test_happykids_e2e.py
"""
import asyncio
import json
from pathlib import Path
import subprocess
import uuid

import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
GATEWAY = "http://localhost:8000"
SANDBOX = "http://localhost:8090"
DEMO_FILE = ROOT / ".runtime" / "seed" / "demo_accounts.json"


def _load_accounts() -> dict:
    if not DEMO_FILE.exists():
        pytest.fail("Falta .runtime/seed/demo_accounts.json. Ejecuta primero el seed.")
    return json.loads(DEMO_FILE.read_text(encoding="utf-8"))


async def _login(client: httpx.AsyncClient, email: str, password: str) -> dict:
    r = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login falló para {email}: {r.text}"
    return r.json()


@pytest.mark.asyncio
async def test_01_catalogo_publico_y_permisos_admin():
    accounts = _load_accounts()
    async with httpx.AsyncClient(base_url=GATEWAY, timeout=10.0) as client:
        r = await client.get("/api/v1/inventory/products")
        assert r.status_code == 200
        toys = r.json()
        assert len(toys) >= 8
        assert "stockDisponible" in toys[0]
        assert "stockReservado" not in toys[0]

        cli_auth = await _login(client, accounts["cliente1"]["email"], accounts["cliente1"]["password"])
        r_forb = await client.post(
            "/api/v1/inventory/products",
            headers={"Authorization": f"Bearer {cli_auth['access_token']}"},
            json={"nombre": "Juguete Prohibido", "precio": 5000, "stockFisico": 5, "categoria": "Test"},
        )
        assert r_forb.status_code == 403

        adm_auth = await _login(client, accounts["admin"]["email"], accounts["admin"]["password"])
        slug = f"toy-qa-{uuid.uuid4().hex[:6]}"
        r_create = await client.post(
            "/api/v1/inventory/products",
            headers={"Authorization": f"Bearer {adm_auth['access_token']}"},
            json={
                "id_prod": slug,
                "nombre": "Cubo Didáctico QA",
                "precio": 9500,
                "stockFisico": 4,
                "categoria": "Lógica",
            },
        )
        assert r_create.status_code == 201
        assert r_create.json()["stockFisico"] == 4


@pytest.mark.asyncio
async def test_02_registro_auth_refresh_y_fuerza_bruta():
    email = f"nuevo.{uuid.uuid4().hex[:8]}@happykids.cl"
    async with httpx.AsyncClient(base_url=GATEWAY, timeout=10.0) as client:
        reg = await client.post(
            "/api/v1/clients/register",
            json={
                "nombre": "Camila QA",
                "email": email,
                "password": "ClaveSegura2026!",
                "telefono": "+56987654321",
                "direccion": {"direccion": "Los Leones 450", "comuna": "Providencia", "ciudad": "Santiago"},
            },
        )
        assert reg.status_code == 201
        assert reg.json()["clientId"]

        tok = await _login(client, email, "ClaveSegura2026!")
        assert tok["access_token"].count(".") == 2

        ref1 = await client.post("/api/v1/auth/refresh", json={"refresh_token": tok["refresh_token"]})
        assert ref1.status_code == 200
        new_rt = ref1.json()["refresh_token"]
        assert new_rt != tok["refresh_token"]

        reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": tok["refresh_token"]})
        assert reuse.status_code == 401
        assert reuse.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

        after_reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": new_rt})
        assert after_reuse.status_code == 401

        codes = []
        for _ in range(5):
            bad = await client.post("/api/v1/auth/login", json={"email": email, "password": "incorrecta"})
            codes.append(bad.status_code)
        assert codes == [401, 401, 401, 401, 429]


@pytest.mark.asyncio
async def test_03_precios_oficiales_rollback_stock_y_propiedad():
    accounts = _load_accounts()
    async with httpx.AsyncClient(base_url=GATEWAY, timeout=10.0) as client:
        c1 = await _login(client, accounts["cliente1"]["email"], accounts["cliente1"]["password"])
        c2 = await _login(client, accounts["cliente2"]["email"], accounts["cliente2"]["password"])
        adm = await _login(client, accounts["admin"]["email"], accounts["admin"]["password"])

        h1 = {"Authorization": f"Bearer {c1['access_token']}"}
        h2 = {"Authorization": f"Bearer {c2['access_token']}"}
        hadm = {"Authorization": f"Bearer {adm['access_token']}"}

        t_a = f"toy-a-{uuid.uuid4().hex[:6]}"
        t_b = f"toy-b-{uuid.uuid4().hex[:6]}"
        await client.post("/api/v1/inventory/products", headers=hadm, json={"id_prod": t_a, "nombre": "Juguete A", "precio": 10000, "stockFisico": 5, "categoria": "Test"})
        await client.post("/api/v1/inventory/products", headers=hadm, json={"id_prod": t_b, "nombre": "Juguete B", "precio": 5000, "stockFisico": 1, "categoria": "Test"})

        bad_price = await client.post(
            "/api/v1/orders",
            headers={**h1, "Idempotency-Key": str(uuid.uuid4())},
            json={
                "items": [{"id_prod": t_a, "cantidad": 1, "precio": 1}],
                "shippingDetails": {"direccion": "Calle 1", "ciudad": "Santiago"},
            },
        )
        assert bad_price.status_code == 400

        fail_order = await client.post(
            "/api/v1/orders",
            headers={**h1, "Idempotency-Key": str(uuid.uuid4())},
            json={
                "items": [{"id_prod": t_a, "cantidad": 2}, {"id_prod": t_b, "cantidad": 3}],
                "shippingDetails": {"direccion": "Calle 1", "ciudad": "Santiago"},
            },
        )
        assert fail_order.status_code == 409
        probe_a = (await client.get(f"/api/v1/inventory/products/{t_a}")).json()
        assert probe_a["stockDisponible"] == 5

        idem = str(uuid.uuid4())
        payload = {
            "items": [{"id_prod": t_a, "cantidad": 2}, {"id_prod": t_b, "cantidad": 1}],
            "shippingDetails": {"direccion": "Av. Irarrázaval 500", "ciudad": "Santiago"},
        }
        ok1 = await client.post("/api/v1/orders", headers={**h1, "Idempotency-Key": idem}, json=payload)
        assert ok1.status_code == 201
        order_data = ok1.json()
        assert order_data["total"] == 25000.0
        assert order_data["status"] == "PENDING_PAYMENT"

        ok_replay = await client.post("/api/v1/orders", headers={**h1, "Idempotency-Key": idem}, json=payload)
        assert ok_replay.status_code == 200
        assert ok_replay.json()["orderId"] == order_data["orderId"]
        assert ok_replay.headers.get("Idempotent-Replayed") == "true"

        assert (await client.get(f"/api/v1/inventory/products/{t_a}")).json()["stockDisponible"] == 3

        assert (await client.get(f"/api/v1/orders/{order_data['orderId']}", headers=h2)).status_code == 403
        assert (
            await client.post(
                f"/api/v1/orders/{order_data['orderId']}/cancel",
                headers=h2,
                json={"motivo": "Intento ajeno"},
            )
        ).status_code == 403
        assert (await client.get("/api/v1/orders/ord-no-existe-123", headers=h1)).status_code == 404

        r_cancel = await client.post(
            f"/api/v1/orders/{order_data['orderId']}/cancel",
            headers=h1,
            json={"motivo": "Cambio de producto antes de pagar"},
        )
        assert r_cancel.status_code == 200
        assert r_cancel.json()["status"] == "CANCELLED"
        assert r_cancel.json()["cancellationReason"] == "Cambio de producto antes de pagar"
        assert (await client.get(f"/api/v1/inventory/products/{t_a}")).json()["stockDisponible"] == 5


@pytest.mark.asyncio
async def test_04_concurrencia_stock_y_expiracion_explicita():
    accounts = _load_accounts()
    async with httpx.AsyncClient(base_url=GATEWAY, timeout=15.0) as client:
        c1 = await _login(client, accounts["cliente1"]["email"], accounts["cliente1"]["password"])
        c2 = await _login(client, accounts["cliente2"]["email"], accounts["cliente2"]["password"])
        adm = await _login(client, accounts["admin"]["email"], accounts["admin"]["password"])
        hadm = {"Authorization": f"Bearer {adm['access_token']}"}

        t_conc = f"toy-conc-{uuid.uuid4().hex[:6]}"
        await client.post("/api/v1/inventory/products", headers=hadm, json={"id_prod": t_conc, "nombre": "Juguete Limitado", "precio": 12000, "stockFisico": 2, "categoria": "Edición Limitada"})

        async def _try_buy(tok: str):
            return await client.post(
                "/api/v1/orders",
                headers={"Authorization": f"Bearer {tok}", "Idempotency-Key": str(uuid.uuid4())},
                json={"items": [{"id_prod": t_conc, "cantidad": 1}], "shippingDetails": {"direccion": "Calle 2", "ciudad": "Santiago"}},
            )

        responses = await asyncio.gather(
            _try_buy(c1["access_token"]),
            _try_buy(c2["access_token"]),
            _try_buy(c1["access_token"]),
            _try_buy(c2["access_token"]),
            _try_buy(c1["access_token"]),
        )
        statuses = [r.status_code for r in responses]
        assert statuses.count(201) == 2
        assert statuses.count(409) == 3
        assert (await client.get(f"/api/v1/inventory/products/{t_conc}")).json()["stockDisponible"] == 0

        t_exp = f"toy-exp-{uuid.uuid4().hex[:6]}"
        await client.post("/api/v1/inventory/products", headers=hadm, json={"id_prod": t_exp, "nombre": "Juguete Expiración", "precio": 8000, "stockFisico": 3, "categoria": "Test"})
        ord_exp = await client.post(
            "/api/v1/orders",
            headers={"Authorization": f"Bearer {c1['access_token']}", "Idempotency-Key": str(uuid.uuid4())},
            json={"items": [{"id_prod": t_exp, "cantidad": 2}], "shippingDetails": {"direccion": "Calle 3", "ciudad": "Santiago"}, "reservationTtlSeconds": 1},
        )
        assert ord_exp.status_code == 201
        assert (await client.get(f"/api/v1/inventory/products/{t_exp}")).json()["stockDisponible"] == 1

        await asyncio.sleep(1.5)
        sweep = await client.post("/api/v1/inventory/reservations/expire", headers=hadm)
        assert sweep.status_code == 200
        assert ord_exp.json()["orderId"] in sweep.json()["expiredOrderIds"]
        assert (await client.get(f"/api/v1/inventory/products/{t_exp}")).json()["stockDisponible"] == 3
        ord_after = await client.get(f"/api/v1/orders/{ord_exp.json()['orderId']}", headers={"Authorization": f"Bearer {c1['access_token']}"})
        assert ord_after.json()["status"] == "CANCELLED"
        assert ord_after.json()["cancellationReason"] == "RESERVATION_EXPIRED"


@pytest.mark.asyncio
async def test_05_flujo_pago_seguro_sandbox_hmac_idempotencia_y_graphql():
    accounts = _load_accounts()
    async with httpx.AsyncClient(base_url=GATEWAY, timeout=15.0) as client, httpx.AsyncClient(base_url=SANDBOX, timeout=10.0) as sbx:
        c1 = await _login(client, accounts["cliente1"]["email"], accounts["cliente1"]["password"])
        c2 = await _login(client, accounts["cliente2"]["email"], accounts["cliente2"]["password"])
        adm = await _login(client, accounts["admin"]["email"], accounts["admin"]["password"])
        h1 = {"Authorization": f"Bearer {c1['access_token']}"}
        h2 = {"Authorization": f"Bearer {c2['access_token']}"}
        hadm = {"Authorization": f"Bearer {adm['access_token']}"}

        t_pay = f"toy-pay-{uuid.uuid4().hex[:6]}"
        await client.post("/api/v1/inventory/products", headers=hadm, json={"id_prod": t_pay, "nombre": "Juguete Pago", "precio": 15000, "stockFisico": 5, "categoria": "STEM"})

        ord_r = await client.post(
            "/api/v1/orders",
            headers={**h1, "Idempotency-Key": str(uuid.uuid4())},
            json={"items": [{"id_prod": t_pay, "cantidad": 2}, {"id_prod": "1", "cantidad": 1}], "shippingDetails": {"direccion": "Av. Apoquindo 3000", "ciudad": "Santiago"}},
        )
        assert ord_r.status_code == 201
        order_id = ord_r.json()["orderId"]
        official_total = ord_r.json()["total"]

        direct_paid = await client.patch(f"/api/v1/orders/{order_id}/status", headers=hadm, json={"status": "PAID"})
        assert direct_paid.status_code == 403

        bad_pay = await client.post(
            "/api/v1/payments",
            headers={**h1, "Idempotency-Key": str(uuid.uuid4())},
            json={"orderId": order_id, "metodoPago": "WEBPAY_SANDBOX", "monto": 1},
        )
        assert bad_pay.status_code == 400

        forb_pay = await client.post(
            "/api/v1/payments",
            headers={**h2, "Idempotency-Key": str(uuid.uuid4())},
            json={"orderId": order_id, "metodoPago": "WEBPAY_SANDBOX"},
        )
        assert forb_pay.status_code == 403

        pay_r = await client.post(
            "/api/v1/payments",
            headers={**h1, "Idempotency-Key": str(uuid.uuid4())},
            json={"orderId": order_id, "metodoPago": "WEBPAY_SANDBOX"},
        )
        assert pay_r.status_code == 201
        pay_data = pay_r.json()
        assert pay_data["monto"] == official_total
        assert pay_data["status"] == "PENDING"
        sbx_token = pay_data["providerToken"]

        no_sig = await client.post(
            "/api/v1/payments/webhooks/provider",
            json={"providerTxId": "fake", "paymentId": pay_data["paymentId"], "monto": 1, "estado": "APPROVED"},
        )
        assert no_sig.status_code == 401

        bad_amt = await sbx.post(f"/transactions/{sbx_token}/approve", json={"overrideMonto": 100})
        assert bad_amt.status_code == 200
        assert bad_amt.json()["webhookStatus"] == 409

        ok_sbx = await sbx.post(f"/transactions/{sbx_token}/approve")
        assert ok_sbx.status_code == 200
        assert ok_sbx.json()["webhookStatus"] == 200

        dup_sbx = await sbx.post(f"/transactions/{sbx_token}/approve")
        assert dup_sbx.status_code == 200
        assert dup_sbx.json()["webhookResponse"].get("idempotent") is True

        ord_paid = (await client.get(f"/api/v1/orders/{order_id}", headers=h1)).json()
        assert ord_paid["status"] == "PAID"
        assert (await client.get(f"/api/v1/inventory/products/{t_pay}")).json()["stockDisponible"] == 3

        pay_paid = (await client.get(f"/api/v1/payments/{pay_data['paymentId']}", headers=h1)).json()
        assert pay_paid["status"] == "PAID"
        assert pay_paid["receiptNumber"].startswith("HK-")
        assert (await client.get(f"/api/v1/payments/{pay_data['paymentId']}", headers=h2)).status_code == 403

        gql_query = """
        query ($id: String!) {
          pedidoResumen(orderId: $id) {
            orderId status total
            items { idProd cantidad subtotal producto { nombre precio } }
            pago { paymentId status receiptNumber }
          }
        }
        """
        g_ok = await client.post("/graphql", headers=h1, json={"query": gql_query, "variables": {"id": order_id}})
        assert g_ok.status_code == 200
        g_body = g_ok.json()
        assert g_body["data"]["pedidoResumen"]["status"] == "PAID"
        assert g_body["data"]["pedidoResumen"]["pago"]["receiptNumber"].startswith("HK-")
        assert len(g_body["data"]["pedidoResumen"]["items"]) == 2
        assert g_body["extensions"]["inventoryBatchCalls"] == 1

        g_forb = await client.post("/graphql", headers=h2, json={"query": gql_query, "variables": {"id": order_id}})
        assert g_forb.status_code == 200
        assert g_forb.json()["data"]["pedidoResumen"] is None
        assert g_forb.json()["errors"][0]["extensions"]["code"] == "FORBIDDEN"

        g_intro = await client.post("/graphql", headers=h1, json={"query": "{ __schema { types { name } } }"})
        assert any(e.get("extensions", {}).get("code") == "INTROSPECTION_DISABLED" for e in g_intro.json().get("errors", []))


@pytest.mark.asyncio
async def test_06_gateway_limites_y_aislamiento_servicios_internos():
    accounts = _load_accounts()
    async with httpx.AsyncClient(base_url=GATEWAY, timeout=10.0) as client:
        unauth = await client.post("/api/v1/orders", json={"items": []})
        assert unauth.status_code == 401
        corr_id = unauth.headers.get("X-Correlation-Id")
        assert corr_id

        assert (await client.post("/api/v1/auth/introspect", json={"token": "x"})).status_code == 404
        assert (await client.delete("/api/v1/inventory/products/1")).status_code == 405

        logs = subprocess.run(
            ["docker", "compose", "logs", "--no-color", "orders_service"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        ).stdout
        assert corr_id not in logs

        direct = subprocess.run(
            [
                "docker",
                "compose",
                "exec",
                "-T",
                "api_gateway",
                "python",
                "-c",
                "import urllib.request; "
                "req = urllib.request.Request('http://orders_service:8002/api/v1/orders'); "
                "print(urllib.request.urlopen(req).status)",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        assert "401" in direct.stderr or direct.returncode != 0

        c1 = await _login(client, accounts["cliente1"]["email"], accounts["cliente1"]["password"])
        spoof = await client.get("/api/v1/orders", headers={"X-User-Token": c1["access_token"]})
        assert spoof.status_code == 401