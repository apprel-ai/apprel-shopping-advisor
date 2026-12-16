FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/var/cache/huggingface \
    PGSSLMODE=verify-full \
    PGSSLROOTCERT=/etc/ssl/certs/ca-certificates.crt

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --user-group --uid 10001 app \
    && install -d -o app -g app "$HF_HOME"

WORKDIR /app
COPY requirements.txt .

# Create a virtual environment to isolate dependencies
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# The pinned Linux/amd64 PyTorch wheels bundle the CUDA 12.4 runtime.
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check \
    && python -c "import cv2, faiss, torch, torchvision; assert torch.version.cuda == '12.4', torch.version.cuda"

COPY .env /app/.env
COPY main.py /app/main.py
COPY src/ /app/src/

USER app
VOLUME ["/var/cache/huggingface"]

EXPOSE 8080/tcp

# Startup downloads uncached models and loads the latest PostgreSQL snapshot.
HEALTHCHECK --start-period=15m --interval=30s --timeout=5s --retries=3 \
    CMD ["python", "-c", "from http.client import HTTPConnection; from src.core.config import settings; c = HTTPConnection('127.0.0.1', settings.API_PORT, timeout=3); c.request('GET', '/healthz'); raise SystemExit(c.getresponse().status != 200)"]

CMD ["python", "main.py"]
