# RevView-OMNI
Senior design project for TCU class of 2027

## Hosted synthetic demo

See [deployment setup](deploy/README.md) for the free Render Docker service,
including the SVN sandbox, `svnmucc`, smoke checks, redeployment, and reset behavior.

## Run it locally

Configure [Supabase demo authentication](docs/supabase-demo.md) before starting
the backend. Its three authentication environment variables are required; there
is no anonymous fallback. Tests use isolated synthetic identity fixtures.

Backend (Python 3.13), from `backend/`:

```
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn app.main:app --reload   # http://127.0.0.1:8000/api/v1/health
```

Frontend (Node 20.19 or newer), from `frontend/`:

```
npm install
npm test
npm run dev
```

## Run the page

The review package page needs the API and the frontend running together, in two terminals:

1. From `backend/`, with the virtual environment active: `uvicorn app.main:app --reload`
2. From `frontend/`: `npm run dev`
3. Open http://localhost:5173/ to see the synthetic Jira ticket dashboard. Choose a tile,
   press Review, select one or more Platforms, and press Create. TKT-1001 has matching
   synthetic SVN and Jenkins evidence, so its package assembles automatically.

The frontend's development server forwards `/api` to the API on port 8000. The dashboard
shows seven Synthetic Data tickets with Owner and Status filters. New packages and their
creation audit events are kept in memory and are cleared when the backend restarts. The
existing `rev-0001` package can still be loaded at
http://localhost:5173/?review=rev-0001 by pressing Load.

## Preview shared UI components

From `frontend/`, run `npm run dev` and open [the component gallery](http://localhost:5173/?view=components).
The gallery runs in development with Synthetic Data and does not need the backend.
It includes shared control states and an interactive Ticket Dashboard preview.

Use the [frontend UI conventions](docs/design/architectural-design.md#8212-frontend-ui-conventions) when changing a screen or shared component.
Run `npm run lint` before committing a frontend change to check that JSX uses the shared controls.

## Checks before pushing

Pull requests to `main` run these checks (`.github/workflows/pull-request.yml`); run them first so a red run is never a surprise.

Backend, from `backend/` with the virtual environment active:

```
ruff format --check .
ruff check .
python scripts/check_module_docstrings.py
mypy app tests
pytest
```

Start each Python file with a nonempty module docstring describing its purpose.
The check covers Application code, tests, package initializers, and scripts throughout the repository.

Frontend, from `frontend/`:

```
npm run format:check
npm run lint
npm run typecheck
npm test
npm run build
```
