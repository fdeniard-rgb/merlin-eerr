FROM python:3.12-slim

WORKDIR /app

# System deps for pdfplumber / Pillow
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpoppler-cpp-dev \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code
COPY dashboard/ ./dashboard/
# auth_config_cloudrun.py tiene solo env vars (sin secrets hardcodeados)
RUN cp /app/dashboard/auth_config_cloudrun.py /app/dashboard/auth_config.py

# datos/ se monta desde GCS en Cloud Run — no se incluye en la imagen.
# Para tests locales con Docker, montá el directorio:
#   docker run -v $(pwd)/datos:/app/datos ...
RUN mkdir -p /app/datos

ENV PORT=8080

CMD ["python", "dashboard/server.py"]
