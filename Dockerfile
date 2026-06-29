# syntax=docker/dockerfile:1

# --------------------------------------------------------------------------- #
# MCP DevOps Server image.
# Runs the server over stdio by default. For containerized MCP usage, the
# client launches the container and speaks MCP over the container's stdio.
# --------------------------------------------------------------------------- #
FROM python:3.11-slim

# Avoid interactive prompts and keep Python output unbuffered for logs.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# Install the helm CLI so list_helm_releases works inside the container.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash \
    && apt-get purge -y curl \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install dependencies first to leverage Docker layer caching.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application source.
COPY server ./server
COPY tools ./tools
COPY pyproject.toml ./

# Run as a non-root user (least privilege).
RUN useradd --create-home --uid 10001 mcp
USER mcp

# Read-only by default; override at runtime to enable writes.
ENV MCP_ALLOW_WRITE=false

# Default to the stdio MCP transport.
ENTRYPOINT ["python", "-m", "server.main"]
