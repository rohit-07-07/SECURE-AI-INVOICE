FROM node:24-slim AS assets
WORKDIR /src
COPY package*.json app.* ./
RUN npm ci && npm run build
FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt && useradd -u 10001 -m folio
COPY --from=assets /src/static static
COPY core core
COPY ledger ledger
COPY fixture_pdf.py security_checks.py manage.py bootstrap.py demo.py media_server.py verify.py ./
RUN mkdir .services && chown folio .services
USER folio
CMD ["sh", "-c", "python bootstrap.py && python demo.py && exec uvicorn core.asgi:application --host 0.0.0.0 --port ${PORT:-8000} --workers 2 --ws websockets-sansio --ws-max-size 1024 --lifespan off --no-server-header --no-access-log"]
