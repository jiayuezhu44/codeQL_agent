FROM python:3.11.9-bookworm

ARG APP_UID=1000
ARG APP_GID=1000
ARG CODEQL_EXPECTED_VERSION=2.27.2

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl git gnupg procps unzip bubblewrap \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key \
       | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_22.x nodistro main" \
       > /etc/apt/sources.list.d/nodesource.list \
    && apt-get update && apt-get install -y --no-install-recommends nodejs \
    && npm install -g @openai/codex \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:/app/codeql_runtime/codeql:${PATH}"

COPY scripts/requirements-pilot.txt /tmp/requirements-pilot.txt
RUN pip install --no-cache-dir --timeout 180 --retries 10 -r /tmp/requirements-pilot.txt

RUN groupadd --gid "${APP_GID}" appuser \
    && useradd --uid "${APP_UID}" --gid "${APP_GID}" --create-home appuser \
    && mkdir -p /app /home/appuser/.codex \
    && chown -R appuser:appuser /app /home/appuser /opt/venv

# Copy the project into the image. Historical experiment output is excluded by
# .dockerignore, so every newly created container starts with an empty output.
COPY --chown=appuser:appuser . /app
RUN cd /app/tools/codeql-lsp-mcp && npm ci && npm run build
RUN cd /app/tools/pi-agent && npm ci && npm run check && npm test
# The host checkout contains Windows tools. Overlay the Linux bundle only in
# the image; never replace the host's Windows CodeQL installation.
RUN --mount=type=bind,from=codeql_linux,source=codeql-bundle-linux64.tar.gz,target=/tmp/codeql-linux.tar.gz \
    tar -xzf /tmp/codeql-linux.tar.gz -C /app/codeql_runtime --no-same-owner --exclude=codeql/qlpacks \
    && /app/codeql_runtime/codeql/codeql version \
    && test "$(/app/codeql_runtime/codeql/codeql version --format=terse)" = "$CODEQL_EXPECTED_VERSION" \
    && test -d /app/codeql_runtime/codeql/qlpacks/codeql/python-all/7.2.7 \
    && test -d /app/codeql_runtime/codeql/qlpacks/codeql/python-queries/1.8.12
RUN mkdir -p /app/output /home/appuser/.pi/agent \
    && chown -R appuser:appuser /app/output /home/appuser/.pi

ENV QLCODER_ROOT=/app
ENV PYTHONPATH=/app
ENV HOME=/home/appuser
ENV CODEX_HOME=/home/appuser/.codex

WORKDIR /app
USER appuser

CMD ["/bin/bash"]
