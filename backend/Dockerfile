FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
ARG REQUIRE_LOCKS=0
COPY requirements*.txt ./
RUN if [ -f requirements.lock.txt ]; then pip install --no-cache-dir --require-hashes -r requirements.lock.txt && pip install --no-index --dry-run --no-deps -r requirements.txt && pip check; elif [ "$REQUIRE_LOCKS" = "1" ]; then echo "Missing requirements.lock.txt" >&2; exit 1; else pip install --no-cache-dir -r requirements.txt; fi
RUN groupadd --gid 10001 canary && useradd --uid 10001 --gid 10001 --no-create-home canary
COPY --chown=10001:10001 app ./app
COPY --chown=10001:10001 migrations ./migrations
COPY --chown=10001:10001 alembic.ini ./
RUN mkdir /media && chown 10001:10001 /media
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log","--no-server-header"]
