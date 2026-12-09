(function (global) {
    "use strict";

    const CFG = global.HappyKidsConfig;
    if (!CFG) {
        throw new Error("HappyKidsConfig debe cargarse antes de api.js");
    }

    const SESSION_EVENT = "hk:session-changed";
    let refreshInFlight = null;

    class ApiError extends Error {
        constructor({ status, code, message, details = null, correlationId = null }) {
            super(message || "Error al comunicarse con el servidor");
            this.name = "ApiError";
            this.status = status;
            this.code = code || "API_ERROR";
            this.details = details;
            this.correlationId = correlationId;
        }
    }

    function generateUuid() {
        if (global.crypto && typeof global.crypto.randomUUID === "function") {
            return global.crypto.randomUUID();
        }
        return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
            const r = (Math.random() * 16) | 0;
            const v = c === "x" ? r : (r & 0x3) | 0x8;
            return v.toString(16);
        });
    }

    function getSession() {
        try {
            const raw = global.sessionStorage.getItem(CFG.SESSION_STORAGE_KEY);
            if (!raw) return null;
            const parsed = JSON.parse(raw);
            if (!parsed || !parsed.accessToken || !parsed.user) return null;
            return parsed;
        } catch (_err) {
            return null;
        }
    }

    function setSession(sessionData) {
        if (!sessionData) {
            clearSession("cleared");
            return null;
        }
        const normalized = {
            accessToken: sessionData.accessToken,
            refreshToken: sessionData.refreshToken || null,
            expiresAt: sessionData.expiresAt || (Date.now() + (Number(sessionData.expiresIn || 900) * 1000)),
            user: {
                userId: sessionData.user.userId,
                nombre: sessionData.user.nombre || "Usuario",
                roles: Array.isArray(sessionData.user.roles) ? sessionData.user.roles : []
            }
        };
        global.sessionStorage.setItem(CFG.SESSION_STORAGE_KEY, JSON.stringify(normalized));
        global.dispatchEvent(new CustomEvent(SESSION_EVENT, { detail: { session: normalized, reason: "updated" } }));
        return normalized;
    }

    function clearSession(reason = "logout") {
        global.sessionStorage.removeItem(CFG.SESSION_STORAGE_KEY);
        global.dispatchEvent(new CustomEvent(SESSION_EVENT, { detail: { session: null, reason } }));
    }

    function hasRole(role) {
        const session = getSession();
        return Boolean(session && session.user && Array.isArray(session.user.roles) && session.user.roles.includes(role));
    }

    function saveLoginPayload(payload) {
        return setSession({
            accessToken: payload.access_token,
            refreshToken: payload.refresh_token,
            expiresIn: payload.expires_in,
            user: {
                userId: payload.user_id,
                nombre: payload.nombre || "Usuario",
                roles: payload.roles || []
            }
        });
    }

    async function parseResponseBody(response) {
        const contentType = (response.headers.get("content-type") || "").toLowerCase();
        if (response.status === 204) return null;
        const text = await response.text();
        if (!text) return null;
        if (contentType.includes("application/json")) {
            try {
                return JSON.parse(text);
            } catch (_err) {
                return { raw: text };
            }
        }
        try {
            return JSON.parse(text);
        } catch (_err) {
            return { raw: text };
        }
    }

    function buildApiError(status, body, correlationId) {
        if (body && body.error && typeof body.error === "object") {
            return new ApiError({
                status,
                code: body.error.code || "API_ERROR",
                message: body.error.message || "Solicitud rechazada",
                details: body.error.details || null,
                correlationId
            });
        }
        if (body && typeof body.detail === "string") {
            return new ApiError({
                status,
                code: "HTTP_" + status,
                message: body.detail,
                correlationId
            });
        }
        return new ApiError({
            status,
            code: "HTTP_" + status,
            message: status >= 500
                ? "El servicio no está disponible temporalmente. Intenta nuevamente."
                : "No se pudo completar la solicitud.",
            correlationId
        });
    }

    async function fetchWithTimeout(url, options, timeoutMs) {
        const controller = new AbortController();
        const timer = global.setTimeout(() => controller.abort(), timeoutMs);
        try {
            return await global.fetch(url, { ...options, signal: controller.signal });
        } catch (err) {
            if (err && err.name === "AbortError") {
                throw new ApiError({
                    status: 504,
                    code: "CLIENT_TIMEOUT",
                    message: "Tiempo de espera agotado al contactar el servidor.",
                    correlationId: options.headers ? options.headers["X-Correlation-Id"] : null
                });
            }
            throw new ApiError({
                status: 0,
                code: "NETWORK_ERROR",
                message: "No fue posible conectar con el servidor. Verifica que el backend esté activo.",
                correlationId: options.headers ? options.headers["X-Correlation-Id"] : null
            });
        } finally {
            global.clearTimeout(timer);
        }
    }

    async function refreshSession() {
        if (refreshInFlight) {
            return refreshInFlight;
        }

        const current = getSession();
        if (!current || !current.refreshToken) {
            clearSession("expired");
            return null;
        }

        refreshInFlight = (async () => {
            const corrId = generateUuid();
            const response = await fetchWithTimeout(
                `${CFG.GATEWAY_URL}/api/v1/auth/refresh`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-Correlation-Id": corrId
                    },
                    body: JSON.stringify({ refresh_token: current.refreshToken })
                },
                CFG.REQUEST_TIMEOUT_MS
            );

            const data = await parseResponseBody(response);
            if (!response.ok || !data || !data.access_token) {
                clearSession("expired");
                return null;
            }

            return setSession({
                accessToken: data.access_token,
                refreshToken: data.refresh_token,
                expiresIn: data.expires_in,
                user: {
                    userId: data.user_id || current.user.userId,
                    nombre: current.user.nombre,
                    roles: data.roles || current.user.roles
                }
            });
        })().finally(() => {
            refreshInFlight = null;
        });

        return refreshInFlight;
    }

    async function request(path, options = {}) {
        const {
            method = "GET",
            body = undefined,
            headers = {},
            auth = "optional", // "none" | "optional" | "required"
            idempotencyKey = null,
            timeoutMs = CFG.REQUEST_TIMEOUT_MS,
            _retried = false
        } = options;

        let session = getSession();
        if (auth === "required" && !session) {
            throw new ApiError({
                status: 401,
                code: "UNAUTHORIZED",
                message: "Debes iniciar sesión para realizar esta operación."
            });
        }

        const reqHeaders = {
            "X-Correlation-Id": generateUuid(),
            ...headers
        };

        if (body !== undefined && !reqHeaders["Content-Type"]) {
            reqHeaders["Content-Type"] = "application/json";
        }
        if (idempotencyKey) {
            reqHeaders["Idempotency-Key"] = idempotencyKey;
        }
        if (auth !== "none" && session && session.accessToken) {
            reqHeaders["Authorization"] = `Bearer ${session.accessToken}`;
        }

        const fetchOptions = { method, headers: reqHeaders };
        if (body !== undefined) {
            fetchOptions.body = typeof body === "string" ? body : JSON.stringify(body);
        }

        const url = `${CFG.GATEWAY_URL}${path.startsWith("/") ? path : `/${path}`}`;
        const response = await fetchWithTimeout(url, fetchOptions, timeoutMs);
        const respCorrId = response.headers.get("X-Correlation-Id") || reqHeaders["X-Correlation-Id"];
        const parsed = await parseResponseBody(response);

        if (
            response.status === 401 &&
            !_retried &&
            auth !== "none" &&
            !path.includes("/auth/login") &&
            !path.includes("/auth/refresh") &&
            session &&
            session.refreshToken
        ) {
            const renewed = await refreshSession();
            if (renewed) {
                return request(path, { ...options, _retried: true });
            }
            throw new ApiError({
                status: 401,
                code: "SESSION_EXPIRED",
                message: "Tu sesión expiró. Vuelve a iniciar sesión.",
                correlationId: respCorrId
            });
        }

        if (!response.ok) {
            throw buildApiError(response.status, parsed, respCorrId);
        }

        return {
            data: parsed,
            status: response.status,
            correlationId: respCorrId,
            idempotentReplayed: response.headers.get("Idempotent-Replayed") === "true"
        };
    }

    async function graphql(query, variables = {}) {
        const res = await request("/graphql", {
            method: "POST",
            auth: "required",
            body: { query, variables }
        });

        const payload = res.data || {};
        return {
            data: payload.data || null,
            errors: Array.isArray(payload.errors) ? payload.errors : [],
            extensions: payload.extensions || null,
            correlationId: res.correlationId
        };
    }

    async function sandboxRequest(path, options = {}) {
        const {
            method = "GET",
            body = undefined,
            timeoutMs = CFG.REQUEST_TIMEOUT_MS
        } = options;

        const corrId = generateUuid();
        const headers = { "X-Correlation-Id": corrId };
        if (body !== undefined) {
            headers["Content-Type"] = "application/json";
        }

        const fetchOptions = { method, headers };
        if (body !== undefined) {
            fetchOptions.body = JSON.stringify(body);
        }

        const url = `${CFG.SANDBOX_URL}${path.startsWith("/") ? path : `/${path}`}`;
        const response = await fetchWithTimeout(url, fetchOptions, timeoutMs);
        const respCorrId = response.headers.get("X-Correlation-Id") || corrId;
        const parsed = await parseResponseBody(response);

        if (!response.ok) {
            throw buildApiError(response.status, parsed, respCorrId);
        }

        return {
            data: parsed,
            status: response.status,
            correlationId: respCorrId
        };
    }

    async function logout() {
        const current = getSession();
        try {
            if (current && current.accessToken && current.refreshToken) {
                await request("/api/v1/auth/logout", {
                    method: "POST",
                    auth: "required",
                    body: { refresh_token: current.refreshToken }
                });
            }
        } finally {
            clearSession("logout");
        }
    }

    global.HappyKidsApi = Object.freeze({
        ApiError,
        SESSION_EVENT,
        generateIdempotencyKey: generateUuid,
        getSession,
        setSession,
        clearSession,
        hasRole,
        saveLoginPayload,
        refreshSession,
        logout,
        request,
        graphql,
        sandboxRequest
    });
})(window);