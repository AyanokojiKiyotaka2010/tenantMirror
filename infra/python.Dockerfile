FROM python:3.14-slim
RUN pip install --no-cache-dir uv && useradd -m app
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev -o /tmp/req.txt && uv pip install --system -r /tmp/req.txt
COPY apps/api apps/api
COPY apps/worker apps/worker
COPY demo demo
ENV PYTHONPATH=/app/apps/api:/app/apps/worker PYTHONUNBUFFERED=1
USER app
