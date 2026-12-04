#!/bin/sh
set -eu

# Fail the release if either tool required by assembly/export is missing.
svn --version --quiet
svnmucc --version

# Render Free has ephemeral storage. Recreate only a missing synthetic repository.
if [ ! -d /app/sandbox-repo ]; then
    python /app/sandbox/svn/create_repo.py --path /app/sandbox-repo
fi

# Fail fast if PostgreSQL is missing or the schema cannot be initialized.
python -c 'from app.rev.router import get_repository; get_repository()'

exec uvicorn deploy.web:app --host 0.0.0.0 --port "${PORT:-10000}" --workers 1
