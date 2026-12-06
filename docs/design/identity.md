# Synthetic demo identity

**Project:** RevView/OMNI. **Owner:** Ethan Nguyen. **Last checked:** 2026-12-05.

Realizes `SEC-authenticated-access` for the synthetic demo. Ethan reported team
agreement to use Supabase and confirmed that only one shared test account may
access the demo. Corporate sign-on (`OI-23`) remains open.

## Key decisions

- Use Supabase's HTTPS Auth REST API through `SupabaseIdentity`, with no new SDK.
- Require `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `REVVIEW_DEMO_USER_ID` at
  startup. Reject missing settings, non-HTTPS origins and secret/service-role
  keys. OMNI forwards passwords to Supabase but never stores or logs them.
- Provide sign-in and sign-out only; account creation is performed privately in
  the Supabase dashboard. Only the verified configured user ID can access the
  demo. No client-supplied role or Author is accepted.
- Verify each protected request through `/auth/v1/user`, not JWT decoding or a
  frontend flag. Provider outages never grant access.
- Hold access tokens in browser memory only. Do not return/store refresh tokens.
  Reload or expiry requires sign-in again. Authentication rejection clears the
  session and unmounts review data; an outage allows retry.
- Creation and its Audit Event use the verified user ID. Existing synthetic
  fixtures with no Author or `Synthetic Author` belong to the shared demo user.
  Refuse read/assembly/export for an explicitly different Author.
- Protect API routes by default, including tickets, reviews, export and metrics.
  Assessment/findings routes use the same review-access dependency. Their ASS
  caller identity and role forms remain synthetic for this shared-account demo,
  as agreed in the review; individual role enforcement remains future work.
  Health and credential submission remain public. Static assets remain public;
  generated API documentation endpoints are disabled.
- Logout calls the provider and always clears local credentials. If it fails,
  explain that the provider session may remain valid until expiry. Supabase's
  access-token expiry/revocation semantics still apply.

## Sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as React
    participant API as FastAPI
    participant Auth as Supabase Auth
    User->>UI: Email and password
    UI->>API: POST /api/v1/auth/sign-in
    API->>Auth: POST /token?grant_type=password
    alt Provider rejects credentials or is unavailable
        API-->>UI: Safe 401, 429 or 503 error
    else Token issued
        Auth-->>API: Access token
        API->>Auth: GET /user with token
        alt User ID differs from shared test account
            API-->>UI: 403 DEMO_ACCESS_DENIED
        else Shared account verified
            API-->>UI: Session with no-store
            UI->>UI: Hold token in memory
            UI->>API: Workflow request with Bearer token
            API->>Auth: GET /user with token
            alt Invalid token, wrong user or provider outage
                API-->>UI: Safe 401, 403 or 503; no workflow execution
            else Shared account verified
                API->>API: Check ownership and execute workflow
                API-->>UI: Existing result or workflow error
            end
        end
    end
```

## API and error contracts

| Endpoint | Success | Failure |
|---|---|---|
| POST `/api/v1/auth/sign-in` | `data: {access_token, user_id}` | Bad credentials/token: 401 `AUTH_REJECTED`; other user: 403 `DEMO_ACCESS_DENIED`; malformed provider result/outage: 503 `AUTH_UNAVAILABLE` |
| POST `/api/v1/auth/sign-out` | `data: {signed_out: true}` | Requires shared-account token; client clears its session even on failure |
| Protected API routes | Existing contract | Missing/malformed bearer: 401 `AUTH_REQUIRED`; invalid/expired: 401; wrong user/owner: 403; outage: 503 |
| Credential endpoints | Password handled only in transit | Invalid/extra fields: 422 `VALIDATION_FAILED`; provider throttle: 429 `AUTH_RATE_LIMITED` |

## Tests

| Case | Evidence |
|---|---|
| Anonymous API areas refused; shared user allowed; other/expired token refused | `backend/tests/test_identity.py` |
| Assessment/findings and download routes deny anonymous/foreign-owner access | `backend/tests/test_identity.py` |
| Sign-in returns only the approved session; logout calls provider | `backend/tests/test_identity.py` |
| Missing/secret settings rejected; outage/throttle errors safe | `backend/tests/test_identity.py` |
| Foreign-owner read/assembly/export refused; verified creation Author | `backend/tests/test_identity.py` and creation tests |
| Bearer attached to API/export, expiry clears session, outage permits retry | `frontend/src/auth/session.test.ts` |
| Actual downloadFile sends bearer, preserves bytes and clears expired sessions | `frontend/src/cls/exportArtifacts.test.ts` |
| Sign-in markup and workspace visibility | React server-render checks |
| Form interaction, real provider and deployment | Pending Supabase project/test-user setup and browser checks |

Workflow tests explicitly override authentication with a synthetic principal in
`tests/conftest.py`. Auth tests remove those overrides and exercise actual guards
with fake Supabase transport. No tests contact a real project.
Setup: [Supabase demo](../supabase-demo.md).

Sign-in-only scope follows [review of #77](https://github.com/olehzu/RevView-OMNI/pull/77#issuecomment-7446743081).
