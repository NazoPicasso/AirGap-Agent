FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 airgap \
 && mkdir -p /var/lib/airgap /app/data \
 && chown airgap /var/lib/airgap
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY bench/fixtures ./bench/fixtures
RUN pip install --no-cache-dir . \
 && python -c "from pathlib import Path; from airgap.benchenv import build_db; build_db(Path('bench/fixtures/seed.sql'), Path('data/demo.sqlite'))" \
 && chmod -R a+rX /app
VOLUME /var/lib/airgap
USER airgap
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"
CMD ["uvicorn", "airgap.gateway.main:create_app_from_env", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
