# ORBIT — AI Automation Scan
# Flask + WeasyPrint (needs Pango/Cairo system libs) served by gunicorn.
FROM python:3.11-slim

# System libraries required by WeasyPrint (PDF rendering) + curl for healthcheck.
# fonts-dejavu-core gives the PDF a usable default font set in a slim image.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 \
    libpangoft2-1.0-0 \
    libpangocairo-1.0-0 \
    libcairo2 \
    libharfbuzz0b \
    libharfbuzz-subset0 \
    libgdk-pixbuf-2.0-0 \
    libffi8 \
    shared-mime-info \
    fonts-dejavu-core \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root user
RUN useradd --create-home --uid 1000 orbit

WORKDIR /app

# Install Python deps first for layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code (.dockerignore excludes tests, docs, PDFs, caches)
COPY . .

# Writable output dir for generated PDFs (ephemeral unless a volume is mounted)
RUN mkdir -p /tmp/scans && chown -R orbit:orbit /tmp/scans /app

USER orbit

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://localhost:8000/ > /dev/null || exit 1

CMD ["gunicorn", "--config", "gunicorn.conf.py", "webapp:app"]
