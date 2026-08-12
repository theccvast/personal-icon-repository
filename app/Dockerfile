FROM python:3.14-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates libcairo2 \
    && rm -rf /var/lib/apt/lists/*

LABEL org.opencontainers.image.title="Personal Icon Repository" \
      org.opencontainers.image.description="本地 Docker 部署的轻量图标仓库" \
      org.opencontainers.image.source="https://github.com/theccvast/personal-icon-repository" \
      org.opencontainers.image.licenses="MIT"

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/config /app/icons

COPY reset-password /usr/local/bin/reset-password
RUN chmod +x /usr/local/bin/reset-password

VOLUME /app/config
VOLUME /app/icons
EXPOSE 50560

CMD ["python", "app.py"]
