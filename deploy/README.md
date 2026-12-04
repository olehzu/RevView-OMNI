# Hosted synthetic demo

This packages the existing React page and FastAPI API as one Docker service on
Render Free. It uses only Synthetic Data and a local SVN repository. Jenkins
remains simulated. No production integration credentials are needed.

## Deploy

1. Merge this deployment configuration into `main` after teammate review.
2. Sign in at https://dashboard.render.com and select **New > Blueprint**.
3. Select `olehzu/RevView-OMNI`, branch `main`, and the root `render.yaml`.
4. Confirm that the service is **Free**, then deploy. Do not add a database or
   select a paid instance for this demo.
5. Wait for the service to become Live and open its assigned HTTPS URL.

The image installs Debian's `subversion` package, including `svn`, `svnadmin`,
and `svnmucc`. The image build and startup verify the required executables.
The startup script creates the synthetic SVN repository if it is missing.
One application worker keeps the current in-memory package store consistent.

## Verify the deployed release

- `/api/v1/health` returns `{"status":"ok"}`.
- `/?review=rev-1001`: press **Load**, then **Assemble**. Expect real synthetic
  SVN diffs and status **Materials assembled**.
- `rev-1002`: expect **Pending build validation**, because no build matches.
- `rev-1003` and `rev-1004`: expect an assembly gap for no branch and multiple
  matching branches respectively.
- Check the deployment logs for the `svn` and `svnmucc` version checks and
  successful sandbox creation.

The repository's `file:///app/sandbox-repo` links are local to the server and
cannot be opened in a visitor's browser. Diffs remain visible in the page.

## Updates and rollback

The Blueprint tracks `main` and redeploys after its checks pass. Check the
deployed commit in Render, then repeat the smoke checks above. If necessary,
use Render's rollback to the previous successful deployment.

## Demo limitations

This is a public, synthetic demo, not the client's production deployment. The
current API has no authentication. Review state is held in memory; both it and
SVN writes are disposable. Render Free sleeps after inactivity, and local files
are lost when the service restarts, redeploys, or sleeps. Startup recreates the
original sandbox; it does not preserve export commits. Export itself is not
implemented on the current baseline. Durable storage and access control require
separate work before using real data.

See https://render.com/docs/free for free-plan limits and
https://render.com/docs/blueprint-spec for the service configuration.
