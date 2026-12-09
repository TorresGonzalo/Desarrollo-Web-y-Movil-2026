
from typing import Any, Optional

import httpx

from .errors import AppError
from .logging import correlation_id_ctx


async def call_service(
    method: str,
    url: str,
    *,
    service_token: Optional[str] = None,
    user_token: Optional[str] = None,
    json_body: Optional[Any] = None,
    params: Optional[dict[str, Any]] = None,
    extra_headers: Optional[dict[str, str]] = None,
    timeout: float = 4.0,
) -> httpx.Response:

    headers: dict[str, str] = {
        "X-Correlation-Id": correlation_id_ctx.get()
    }

    if service_token:
        headers["X-Service-Token"] = service_token

    if user_token:
        headers["X-User-Token"] = user_token

    if extra_headers:
        headers.update(extra_headers)

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            return await client.request(
                method=method,
                url=url,
                json=json_body,
                params=params,
                headers=headers,
            )

    except httpx.TimeoutException as exc:
        raise AppError(
            504,
            "UPSTREAM_TIMEOUT",
            "Tiempo de espera agotado al consultar servicio interno",
        ) from exc

    except httpx.RequestError as exc:
        raise AppError(
            503,
            "SERVICE_UNAVAILABLE",
            "Servicio interno no disponible",
        ) from exc
