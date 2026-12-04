# Hosted synthetic demo

This packages the React page and FastAPI API as one Docker service on Render.
It uses a managed PostgreSQL database for durable Review Package state.
It uses a local synthetic SVN repository and simulated Jenkins evidence.

## Deploy

1. Merge this deployment configuration into `main` after teammate review.
2. Sign in at https://dashboard.render.com and select **New > Blueprint**.
3. Select `olehzu/RevView-OMNI`, branch `main`, and the root `render.yaml`.
4. Confirm the web service and managed PostgreSQL database plans, then deploy.
5. Wait for the service to become Live and open its assigned HTTPS URL.

The image installs Debian's `subversion` package, including `svn`, `svnadmin`, and `svnmucc`.
The startup script creates the synthetic SVN repository if it is missing and verifies PostgreSQL connectivity before serving traffic.

For local development, copy `.env.example` to `.env` and run `docker compose up --build`.
Open http://localhost:10000/ after the app becomes healthy.

## Verify the deployed release

- `/api/v1/health` returns `{"status":"ok"}`.
- Review the deployment logs for the `svn` and `svnmucc` version checks and successful sandbox creation.

## Demo limitations

This deployment uses synthetic Jira, SVN, and Jenkins data.
Render supplies the PostgreSQL connection string through the managed database binding.
Do not add production credentials to Render configuration committed in this repository.
