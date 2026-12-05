# SVN sandbox (local demo)

A local SVN repository with Synthetic Data, read by the real `svn` client instead of the fake adapter. Demo only: nothing here is production content.

## Set up (once)

1. Install Subversion's command-line tools (`svn`, `svnadmin`, `svnmucc`), for example `winget install --id Slik.Subversion --exact`.
2. From the repository root: `python sandbox/svn/create_repo.py` (add `--force` to recreate it). It prints the URL to use.

Fake tickets: `TKT-1001` (main path), `TKT-1002` (beta only, no matching build), `TKT-1003` (no branch), `TKT-1004` (two branches), and the decoy `TKT-10010`.

## Run the page against it

PowerShell, from `backend/`:

```
$env:REVVIEW_SVN_ADAPTER = "cli"
$env:REVVIEW_SVN_URL = "file:///C:/Users/<you>/revview-sandbox/svn/repo"
uvicorn app.main:app --reload
```

Then `npm run dev` in `frontend/`, open http://localhost:5173/?review=rev-1001, and press **Load**, then **Assemble**. Also try `rev-1002`, `rev-1003`, and `rev-1004`. Restart the API to reset them.

## Pointing it at a company SVN

Only settings change; credentials stay in the environment, never in the repository:

| Setting | Sandbox | Company server |
|---|---|---|
| `REVVIEW_SVN_ADAPTER` | `cli` | `cli` |
| `REVVIEW_SVN_URL` | `file:///…/repo` | `https://svn.<company>/svn/<repo>` |
| `REVVIEW_SVN_USERNAME`, `REVVIEW_SVN_PASSWORD` | empty | a read-only account; the password goes to `svn` on stdin |
| `REVVIEW_SVN_LINK_BASE` | empty | the web address of the repository browser, for clickable links |
| `REVVIEW_SVN_BRANCH_ROOT` | `{category}/{platform}/branches` | where branches live, if the layout differs |

If the company layout is not `<category>/<platform>/branches/<branch>`, the assembly's path classification also needs changing, not only `REVVIEW_SVN_BRANCH_ROOT`. Leave `REVVIEW_SVN_ADAPTER` unset to use the fake.
