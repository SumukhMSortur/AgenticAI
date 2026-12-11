FROM python:3.12-slim

ARG INSTALL_LOCAL_DEPS=false
ARG INSTALL_TENSORFLOW=true

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LEARNLENS_ENV=hosted \
    OLLAMA_HOST=http://host.docker.internal:11434 \
    PORT=8501 \
    HOME=/home/learnlens
WORKDIR /app

COPY packages.txt requirements.txt requirements-local.txt ./
RUN apt-get update \
    && xargs -a packages.txt apt-get install -y --no-install-recommends ffmpeg tesseract-ocr \
    && rm -rf /var/lib/apt/lists/* \
    && if [ "$INSTALL_LOCAL_DEPS" = "true" ]; then \
        pip install --no-cache-dir -r requirements-local.txt; \
    else \
        pip install --no-cache-dir -r requirements.txt; \
    fi \
    && if [ "$INSTALL_TENSORFLOW" = "true" ]; then \
        pip install --no-cache-dir "tensorflow>=2.16,<3"; \
    fi \
    && useradd --create-home --uid 1000 learnlens

COPY --chown=1000:1000 . .
RUN chown learnlens:learnlens /app
USER learnlens

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/_stcore/health', timeout=3)" || exit 1

CMD ["sh", "-c", "exec streamlit run app.py --server.address=0.0.0.0 --server.port=\"$PORT\" --server.headless=true"]
