FROM python:3.15.3-slim
ARG TARGETARCH
RUN apt-get update && apt-get install -y --no-install-recommends postgresql postgresql-client make curl ca-certificates procps \
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir fastapi==0.169.1 uvicorn==0.58.0 httpx==0.29.0 "psycopg[binary]==3.3.11" pytest==9.2.0 pyyaml==6.0.5
RUN curl -fsSL https://get.helm.sh/helm-v4.3.3-linux-${TARGETARCH}.tar.gz | tar -xz -C /tmp \
 && mv /tmp/linux-${TARGETARCH}/helm /usr/local/bin/helm && rm -rf /tmp/linux-${TARGETARCH}
COPY start-pg.sh /usr/local/bin/start-pg
ENV PGHOST=localhost PGUSER=postgres DATABASE_URL=postgresql://postgres@localhost:5432/app PYTHONDONTWRITEBYTECODE=1
WORKDIR /workspace
CMD ["sh", "-c", "start-pg && sleep infinity"]
