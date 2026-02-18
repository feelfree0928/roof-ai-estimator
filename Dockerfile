FROM python:3.11-slim

# WeasyPrint system deps (Pango, Cairo, GDK-Pixbuf, fontconfig)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf2.0-0 libffi-dev shared-mime-info \
    libcairo2 libgirepository1.0-dev pkg-config libfontconfig1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ backend/
COPY frontend/ frontend/
COPY templates/ templates/
COPY data/ data/

# Ensure cache dir exists (runtime volume can override)
RUN mkdir -p /app/backend/cache

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV KERAS_BACKEND=tensorflow

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
