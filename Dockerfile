FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src/ ./src/

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

ENV PYTHONUNBUFFERED=1
ENV TELEGRAM_MCP_TRANSPORT=stdio

ENTRYPOINT ["tg-mcp-pro", "serve"]
