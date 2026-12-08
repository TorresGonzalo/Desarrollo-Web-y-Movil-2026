FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY shared ./shared
COPY infra ./infra
COPY scripts ./scripts
COPY auth_service ./auth_service
COPY clients_service ./clients_service
COPY inventory_service ./inventory_service
COPY orders_service ./orders_service
COPY payments_service ./payments_service
COPY graphql_gateway ./graphql_gateway
COPY api_gateway ./api_gateway
COPY payment_sandbox ./payment_sandbox

RUN groupadd --gid 1000 appuser \
    && useradd --uid 1000 --gid appuser --shell /bin/bash --create-home appuser \
    && chown -R appuser:appuser /app

USER appuser

CMD ["python", "--version"]