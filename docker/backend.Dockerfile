FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ULTRON_HOST=0.0.0.0 \
    ULTRON_PORT=8000 \
    ULTRON_DATA_DIR=/app/data \
    ULTRON_TEMP_DIR=/app/temp

WORKDIR /app

# g++ is needed only at image build time to compile the optional pybind11 kernel.
RUN apt-get update && apt-get install -y --no-install-recommends g++ \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY native /app/native

# Optional acceleration: if compilation fails on a platform, the Python/NumPy
# fallback in backend/app/core/native.py remains fully functional.
RUN python native/build_native.py || echo "Native extension unavailable; Python fallback active"

RUN mkdir -p /app/data /app/temp
EXPOSE 8000
CMD ["python", "backend/run_server.py"]
