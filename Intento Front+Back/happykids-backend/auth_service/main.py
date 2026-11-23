from datetime import datetime, timedelta, timezone
import os
import secrets
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel

app = FastAPI(title="Happy Kids - Auth Service", description="Servicio centralizado de autenticación")

USERS = {
    "cliente": {"password": "1234", "user_id": "USR-CLI-001", "roles": ["user"]},
    "admin": {"password": "admin123", "user_id": "USR-ADM-001", "roles": ["user", "admin"]}
}

SESSIONS = {}
TOKEN_LIFETIME_MINUTES = 60
AUTH_INTROSPECTION_SECRET = os.getenv("AUTH_INTROSPECTION_SECRET", "demo-introspection-secret")

class LoginRequest(BaseModel):
    username: str
    password: str
    
class IntrospectionRequest(BaseModel):
    token: str
    
@app.post("/login")
def login(request: LoginRequest, x_gateway_auth_secret: str = Header(default="")):
    print(f"[AUTH SERVICE - SEGURIDAD] Validando secreto X-Gateway-Auth-Secret en /login...", flush=True)
    if not secrets.compare_digest(x_gateway_auth_secret, AUTH_INTROSPECTION_SECRET):
        print("[AUTH SERVICE - SEGURIDAD] BLOQUEO (403): Secreto de Gateway inválido.", flush=True)
        raise HTTPException(status_code=403, detail="Gateway no autorizado")
        
    user = USERS.get(request.username)
    if user is None or user["password"] != request.password:
        print(f"[AUTH SERVICE - LOGIN] FALLO (401): Credenciales inválidas para '{request.username}'.", flush=True)
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")
        
    access_token = secrets.token_urlsafe(32)
    expiration = (datetime.now(timezone.utc) + timedelta(minutes=TOKEN_LIFETIME_MINUTES))
    
    SESSIONS[access_token] = {
        "user_id": user["user_id"],
        "username": request.username,
        "roles": user["roles"],
        "expires_at": expiration
    }
    print(f"[AUTH SERVICE - LOGIN] ÉXITO: Usuario '{request.username}' ({user['user_id']}) autenticado. Token Bearer emitido.", flush=True)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": TOKEN_LIFETIME_MINUTES * 60
    }

@app.post("/introspect")
def introspect(request: IntrospectionRequest, x_gateway_auth_secret: str = Header(default="")):
    print("[AUTH SERVICE - INTROSPECT] Petición de validación de sesión recibida desde API Gateway.", flush=True)
    if not secrets.compare_digest(x_gateway_auth_secret, AUTH_INTROSPECTION_SECRET):
        print("[AUTH SERVICE - SEGURIDAD] BLOQUEO (403): Secreto de Gateway inválido.", flush=True)
        raise HTTPException(status_code=403, detail="Gateway no autorizado")
        
    session = SESSIONS.get(request.token)
    if session is None or (datetime.now(timezone.utc) > session["expires_at"]):
        SESSIONS.pop(request.token, None)
        print("[AUTH SERVICE - INTROSPECT] Token inactivo o expirado.", flush=True)
        return {"active": False}
        
    print(f"[AUTH SERVICE - INTROSPECT] AUTORIZADO: Token activo confirmado para '{session['username']}' ({session['user_id']}).", flush=True)
    return {
        "active": True,
        "user_id": session["user_id"],
        "username": session["username"],
        "roles": session["roles"],
        "expires_at": session["expires_at"].isoformat()
    }
    
@app.post("/logout")
def logout(request: IntrospectionRequest, x_gateway_auth_secret: str = Header(default="")):
    if not secrets.compare_digest(x_gateway_auth_secret, AUTH_INTROSPECTION_SECRET):
        raise HTTPException(status_code=403, detail="Gateway no autorizado")
    SESSIONS.pop(request.token, None)
    return {"message": "Sesión finalizada"}
    
@app.get("/health")
def health(x_gateway_auth_secret: str = Header(default="")):
    if not secrets.compare_digest(x_gateway_auth_secret, AUTH_INTROSPECTION_SECRET):
        raise HTTPException(status_code=403, detail="Gateway no autorizado")
    return {"status": "ok", "service": "Authentication Service"}