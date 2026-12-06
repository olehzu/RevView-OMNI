FROM node:24-bookworm-slim AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    REVVIEW_SVN_ADAPTER=cli \
    REVVIEW_SVN_URL=file:///app/sandbox-repo
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends subversion \
    && rm -rf /var/lib/apt/lists/* \
    && svn --version --quiet \
    && svnmucc --version \
    && useradd --create-home --uid 10001 revview
COPY backend/pyproject.toml /app/backend/pyproject.toml
COPY backend/app/ /app/backend/app/
RUN pip install --no-cache-dir /app/backend
COPY sandbox/templates/create_templates.py /app/sandbox/templates/create_templates.py
RUN python /app/sandbox/templates/create_templates.py --out /app/templates
ENV REVVIEW_CHECKLIST_TEMPLATE=/app/templates/synthetic-review-checklist.xlsx \
    REVVIEW_RECORD_TEMPLATE=/app/templates/synthetic-review-record.docx
COPY --from=frontend /build/frontend/dist/ /app/frontend/dist/
COPY sandbox/svn/create_repo.py /app/sandbox/svn/create_repo.py
COPY deploy/ /app/deploy/
RUN chown -R revview:revview /app
USER revview
EXPOSE 10000
CMD ["sh", "/app/deploy/start.sh"]
