import os
import httpx
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Happy Kids - API Gateway (Zero Trust)")

# Habilitar CORS para permitir peticiones desde el Frontend en XAMPP
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

security = HTTPBearer(auto_error=False)

AUTH_SERVICE_URL = "http://127.0.0.1:8100"
INVENTORY_URL = "http://127.0.0.1:8001"
ORDERS_URL = "http://127.0.0.1:8002"
PAYMENTS_URL = "http://127.0.0.1:8003"
GRAPHQL_URL = "http://127.0.0.1:8004"

VAULT_ADDR = os.getenv("VAULT_ADDR", "http://127.0.0.1:8200")
VAULT_TOKEN = os.getenv("VAULT_TOKEN")

async def get_gateway_secrets():
    if not VAULT_TOKEN:
        raise RuntimeError("VAULT_TOKEN no está configurado. Revisa tu terminal.")
        
    url = f"{VAULT_ADDR}/v1/secret/data/gateway"
    headers = {"X-Vault-Token": VAULT_TOKEN}
    print(f"[API GATEWAY -> VAULT] Solicitando secretos dinámicos a {VAULT_ADDR}...", flush=True)
    
    async with httpx.AsyncClient(timeout=5.0) as client:
        response = await client.get(url, headers=headers)
        if response.status_code != 200:
            print("[API GATEWAY -> VAULT] ERROR: No se pudo acceder a HashiCorp Vault.", flush=True)
            raise HTTPException(status_code=500, detail="No fue posible acceder a HashiCorp Vault")
            
        print("[API GATEWAY -> VAULT] Secretos obtenidos correctamente desde Vault.", flush=True)
        vault_response = response.json()
        return vault_response["data"]["data"]

async def authenticate_client(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if credentials is None:
        print("[API GATEWAY - ZERO TRUST] BLOQUEO (401): Petición rechazada por falta de Bearer Token.", flush=True)
        raise HTTPException(status_code=401, detail="Bearer token requerido. Inicia sesión para continuar.")
        
    gateway_secrets = await get_gateway_secrets()
    introspection_secret = gateway_secrets["auth_introspection_secret"]
    
    print(f"[API GATEWAY -> AUTH SERVICE] Solicitando validación de token en {AUTH_SERVICE_URL}/introspect...", flush=True)
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                f"{AUTH_SERVICE_URL}/introspect",
                json={"token": credentials.credentials},
                headers={"X-Gateway-Auth-Secret": introspection_secret}
            )
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Auth Service no disponible")
        
    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Error consultando Auth Service")
        
    identity = response.json()
    if not identity.get("active", False):
        print("[API GATEWAY -> AUTH SERVICE] BLOQUEO (401): Token inválido o expirado.", flush=True)
        raise HTTPException(status_code=401, detail="Token inválido o expirado")
        
    print(f"[API GATEWAY -> AUTH SERVICE] Token aprobado. Usuario: '{identity['username']}' | Roles: {identity['roles']}", flush=True)
    return {
        "user_id": identity["user_id"],
        "username": identity["username"],
        "roles": identity["roles"],
        "backend_secret": gateway_secrets["backend_shared_secret"]
    }

# --- RUTAS PROXY ---

@app.api_route("/api/v1/inventory/{path:path}", methods=["GET"])
async def proxy_inventory(path: str, request: Request):
    gateway_secrets = await get_gateway_secrets()
    target_url = f"{INVENTORY_URL}/api/v1/inventory/{path}" if path else f"{INVENTORY_URL}/api/v1/inventory"
    print(f"[API GATEWAY -> INVENTORY] Enrutando {request.method} hacia {target_url} con X-Gateway-Secret.", flush=True)
    
    gateway_headers = {"X-Gateway-Secret": gateway_secrets["backend_shared_secret"]}
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            upstream = await client.request(method=request.method, url=target_url, params=request.query_params, headers=gateway_headers)
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Inventory Service (8001) no disponible")
    response_headers = {k: v for k, v in upstream.headers.items() if k.lower() != 'content-length'}
    return Response(content=upstream.content, status_code=upstream.status_code, headers=response_headers)

@app.api_route("/api/v1/orders/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def proxy_orders(path: str, request: Request, auth=Depends(authenticate_client)):
    target_url = f"{ORDERS_URL}/api/v1/orders/{path}" if path else f"{ORDERS_URL}/api/v1/orders"
    print(f"[API GATEWAY -> ORDERS] Enrutando {request.method} hacia {target_url} (Usuario: {auth['username']}).", flush=True)
    
    body = await request.body()
    gateway_headers = {
        "X-Gateway-Secret": auth["backend_secret"],
        "X-Authenticated-User": auth["username"],
        "X-Authenticated-Roles": ",".join(auth["roles"])
    }
    content_type = request.headers.get("content-type")
    if content_type:
        gateway_headers["Content-Type"] = content_type
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            upstream = await client.request(method=request.method, url=target_url, params=request.query_params, content=body, headers=gateway_headers)
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Orders Service (8002) no disponible")
    response_headers = {k: v for k, v in upstream.headers.items() if k.lower() != 'content-length'}
    return Response(content=upstream.content, status_code=upstream.status_code, headers=response_headers)

@app.api_route("/api/v1/payments/{path:path}", methods=["GET", "POST"])
async def proxy_payments(path: str, request: Request, auth=Depends(authenticate_client)):
    target_url = f"{PAYMENTS_URL}/api/v1/payments/{path}" if path else f"{PAYMENTS_URL}/api/v1/payments"
    print(f"[API GATEWAY -> PAYMENTS] Enrutando {request.method} hacia {target_url} (Usuario: {auth['username']}).", flush=True)
    
    body = await request.body()
    gateway_headers = {
        "X-Gateway-Secret": auth["backend_secret"],
        "X-Authenticated-User": auth["username"],
        "X-Authenticated-Roles": ",".join(auth["roles"])
    }
    content_type = request.headers.get("content-type")
    if content_type:
        gateway_headers["Content-Type"] = content_type
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            upstream = await client.request(method=request.method, url=target_url, params=request.query_params, content=body, headers=gateway_headers)
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Payments Service (8003) no disponible")
    response_headers = {k: v for k, v in upstream.headers.items() if k.lower() != 'content-length'}
    return Response(content=upstream.content, status_code=upstream.status_code, headers=response_headers)

@app.api_route("/api/v1/auth/{path:path}", methods=["POST"])
async def proxy_auth(path: str, request: Request):
    gateway_secrets = await get_gateway_secrets()
    target_url = f"{AUTH_SERVICE_URL}/{path}" if path else f"{AUTH_SERVICE_URL}"
    print(f"[API GATEWAY -> AUTH SERVICE] Enrutando autenticación {request.method} hacia {target_url}.", flush=True)
    
    body = await request.body()
    gateway_headers = {"X-Gateway-Auth-Secret": gateway_secrets["auth_introspection_secret"]}
    content_type = request.headers.get("content-type")
    if content_type:
        gateway_headers["Content-Type"] = content_type
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            upstream = await client.request(method=request.method, url=target_url, content=body, headers=gateway_headers)
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Auth Service (8100) no disponible")
    response_headers = {k: v for k, v in upstream.headers.items() if k.lower() != 'content-length'}
    return Response(content=upstream.content, status_code=upstream.status_code, headers=response_headers)

@app.api_route("/graphql", methods=["GET", "POST"])
async def proxy_graphql(request: Request, auth=Depends(authenticate_client)):
    target_url = f"{GRAPHQL_URL}/graphql"
    print(f"[API GATEWAY -> GRAPHQL] Enrutando consulta agregada hacia {target_url}.", flush=True)
    body = await request.body()
    gateway_headers = {
        "X-Gateway-Secret": auth["backend_secret"],
        "X-Authenticated-User": auth["username"],
        "X-Authenticated-Roles": ",".join(auth["roles"])
    }
    content_type = request.headers.get("content-type")
    if content_type:
        gateway_headers["Content-Type"] = content_type
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            upstream = await client.request(method=request.method, url=target_url, content=body, headers=gateway_headers)
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="GraphQL Gateway (8004) no disponible")
    response_headers = {k: v for k, v in upstream.headers.items() if k.lower() != 'content-length'}
    return Response(content=upstream.content, status_code=upstream.status_code, headers=response_headers)