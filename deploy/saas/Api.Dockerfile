ARG PYTHON_BASE
FROM ${PYTHON_BASE} AS build

WORKDIR /build
COPY pyproject.toml README.md ./
COPY kurt ./kurt
RUN python -m venv /opt/kurt/venv \
    && /opt/kurt/venv/bin/python -m pip install --no-cache-dir '.[saas]' \
    && /opt/kurt/venv/bin/python -m pip check

FROM ${PYTHON_BASE}
ENV PATH="/opt/kurt/venv/bin:${PATH}" \
    KURT_SAAS_STATE_DIR=/var/lib/kurt-saas \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp
COPY --from=build /opt/kurt/venv /opt/kurt/venv
RUN groupadd --gid 10001 kurt-api \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin kurt-api \
    && install -d -m 0700 -o kurt-api -g kurt-api /var/lib/kurt-saas
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=4s --start-period=10s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3).close()"]
CMD ["python", "-m", "uvicorn", "kurt.saas.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--forwarded-allow-ips", "127.0.0.1", "--limit-concurrency", "32", "--timeout-keep-alive", "5", "--no-access-log"]
