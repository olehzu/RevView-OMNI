# Supabase demo sign-in setup

1. Create a Free Supabase project for synthetic OMNI demo data.
2. Enable email/password sign-in. Disable public user signup in Supabase Auth.
   OMNI provides sign-in/sign-out only; there is no registration endpoint/page.
3. In Authentication > Users, privately create the shared test account with a
   unique password and mark it confirmed. Share its login with the team privately.
4. Copy the test user's ID. Access is checked by ID, not by typed email.
5. Configure the backend/Render environment:

   ```text
   SUPABASE_URL=https://YOUR-PROJECT.supabase.co
   SUPABASE_PUBLISHABLE_KEY=YOUR-PUBLISHABLE-KEY
   REVVIEW_DEMO_USER_ID=YOUR-TEST-USER-ID
   ```

   Use the publishable key, never a secret/service-role key. Never commit actual
   config, passwords or tokens, or put them in public PRs/screenshots.
6. Restart/redeploy after the integration PRs and closure implementation merge.
   Locally, export the variables before Uvicorn starts. `.env.example` documents
   them; `.env` is not loaded automatically. Missing settings stop startup.

## Live verification

- Signed out: sign-in page only, no signup link; direct API calls return 401.
- Shared account: sign in, open tickets, create/assemble/export a review and
  download each file. Creation's Author/Audit Event use its verified user ID.
- Sign out: review data disappears. Reload: sign-in is required again.
- Any other pre-created synthetic account gets 403 with no demo session.
- Wrong password, provider outage and expired token show safe errors. Download
  requests carry the same bearer token as JSON API requests.
- After assessment/findings integration, protect assessment_router with
  `require_review_access`; its role identities remain synthetic for this demo.

Review data still uses the in-memory store. Corporate SSO remains `OI-23`. Shared
login cannot identify individual teammates. Password reset and persistent
sessions/automatic refresh are outside this scope.

Scope: [review of #77](https://github.com/olehzu/RevView-OMNI/pull/77#issuecomment-7446743081).
