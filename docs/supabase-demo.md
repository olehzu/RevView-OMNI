# Supabase demo setup

1. Create a Free Supabase project for synthetic OMNI demo data.
2. Enable email/password authentication. Keep email confirmation enabled.
   Signup follows provider policy; registration does not grant demo access.
   Supabase's built-in email service sends only to project-team addresses. Use
   those addresses for confirmation tests; sending to other addresses requires
   a separately agreed SMTP setup. See [Supabase SMTP](https://supabase.com/docs/guides/auth/auth-smtp).
3. In Authentication > Users, add the shared test account with an email you
   control and a unique password. Confirm its email using the dashboard's
   supported flow. Share the credentials privately with the team.
4. Copy the test user's ID. Access is checked by ID, not by typed email.
5. Configure the backend/Render environment:

   ```text
   SUPABASE_URL=https://YOUR-PROJECT.supabase.co
   SUPABASE_PUBLISHABLE_KEY=YOUR-PUBLISHABLE-KEY
   REVVIEW_DEMO_USER_ID=YOUR-TEST-USER-ID
   ```

   Use the project's publishable key, never a secret or service-role key. Never
   commit actual config, passwords or tokens, or put them in public PRs/screenshots.
6. Set Supabase Auth's Site URL and allowed redirect URL to OMNI's deployed HTTPS
   URL. Add the approved localhost URL for local confirmation testing if needed.
7. Restart/redeploy. For local runs, export these variables before Uvicorn starts.
   `.env.example` is documentation; the app does not load `.env` automatically.
   Missing settings stop startup; there is no anonymous fallback.

## Live verification

- Signed out: sign-in page only; direct API calls return 401.
- Shared account: sign in, open tickets, create/assemble and export a review.
  Creation's Author and Audit Event must contain the configured user ID.
- Sign out: review data disappears. Reload: sign-in is required again.
- Create account: check mismatched-password feedback. Register another synthetic
  account with an email you control, confirm it if required, and verify that
  sign-in returns 403 with no demo session.
- Wrong password, unconfirmed email, outage and expired token show safe errors.
  Password reset and persistent sessions/automatic refresh are outside this scope.

Supabase manages accounts, not OMNI review persistence. Review data still uses
the existing in-memory store. Corporate SSO remains `OI-23`. A shared account
cannot attribute actions to individual teammates.

References: https://supabase.com/docs/guides/auth/passwords and
https://supabase.com/docs/reference/self-hosting-auth .
