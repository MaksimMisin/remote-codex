FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DISPLAY=:99
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
ENV PLAYWRIGHT_MCP_HEADLESS=false
ENV PWTEST_CLI_GLOBAL_CONFIG=/root

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates gnupg \
    && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends \
        nodejs \
        novnc \
        openbox \
        websockify \
        x11-utils \
        x11vnc \
        xvfb \
    && npm install -g @openai/codex @playwright/cli@0.1.4 \
    && playwright-cli install-browser chromium --with-deps \
    && curl -LsSf https://astral.sh/uv/install.sh | sh \
    && rm -rf /var/lib/apt/lists/*

ENV PATH="/root/.local/bin:${PATH}"

WORKDIR /app

COPY pyproject.toml uv.lock README.md /app/
COPY src /app/src
COPY skills /etc/codex/skills
COPY docker/playwright-cli.config.json /root/.playwright/cli.config.json
COPY docker/entrypoint.sh /usr/local/bin/remote-codex-entrypoint

RUN chmod +x /usr/local/bin/remote-codex-entrypoint \
    && uv sync --frozen --no-dev

EXPOSE 8080
EXPOSE 4517
EXPOSE 6080

ENTRYPOINT ["/usr/local/bin/remote-codex-entrypoint"]
CMD ["uv", "run", "--no-dev", "codex-remote-proto"]
