# ---- TypeScript 画面のビルド ----
FROM node:24-slim AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- 検索 API (Ubuntu + Python) ----
FROM ubuntu:24.04
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv ca-certificates \
 && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 HF_HOME=/models
# GPU なし前提。CPU 版 torch を先に入れて CUDA 一式の取得を避ける
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY search-api/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
WORKDIR /srv
COPY search-api/app ./app
COPY --from=frontend /build/dist ./static
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
