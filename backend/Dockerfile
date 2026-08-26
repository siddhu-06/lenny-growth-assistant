FROM node:22-bookworm-slim AS pi
RUN npm install -g --ignore-scripts @earendil-works/pi-coding-agent

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY --from=pi /usr/local/bin/node /usr/local/bin/node
COPY --from=pi /usr/local/bin/pi /usr/local/bin/pi
COPY --from=pi /usr/local/lib/node_modules /usr/local/lib/node_modules

COPY pyproject.toml ./
COPY app ./app
COPY docker ./docker
RUN pip install . && chmod +x /app/docker/entrypoint.sh

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=12 CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
