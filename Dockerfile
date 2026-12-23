FROM python:3.12-slim

ENV DOCKER=true \
    LUMIHOST=true \
    GIT_PYTHON_REFRESH=quiet \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-warn-script-location --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080
RUN mkdir -p /data /app/modules

CMD ["python3", "-u", "-m", "nightmare"]
