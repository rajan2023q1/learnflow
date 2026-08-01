# UC-1 Auth — Backend Negative Test Plan

**Target under test:** FastAPI auth router (`backend/app/routers/auth.py`), request/response
schemas (`backend/app/schemas.py`), JWT guard (`backend/app/deps.py`, `backend/app/jwt_service.py`),
and password/token helpers (`backend/app/security.py`).

**Scope:** *Negative* paths only — malformed/missing/oversized input, wrong types, boundary
values, auth failures, expired/tampered/reused tokens, duplicate/out-of-order state, abuse
(lockout, throttling), and account-enumeration resistance. Happy-path calls appear only as the
baseline a negative assertion needs.

**How the eventual tests run:** from `backend/`, `python -m pytest -q` (optionally
`-k neg_` or a target file `tests/test_auth_negative.py`). Async tests need no decorator
(`asyncio_mode = "auto"`). They reuse `tests/conftest.py` fixtures `client`, `outbox`, and
helpers `register_user`, `register_and_verify`, `GOOD_PASSWORD`. New shared negative helpers
(e.g. a JWT-minting helper for the guard cases) would be added to `conftest.py` only if several
tests need them; otherwise kept local, mirroring `_mint()` in `test_coverage_edges.py`.

**Note on existing coverage:** Some negative paths are already covered in `test_auth.py` /
`test_coverage_edges.py` (duplicate email, weak password, wrong-password 401, unverified 403,
5-failure lockout, tampered token, refresh reuse, reset expiry, throttle). Cases below marked
*(extends existing)* deepen or parametrize those; the rest are new. During Phase 2 we will not
duplicate an assertion already covered unless we are strengthening it.

---

## Approval

- [ ] **Reviewer approval to proceed to Phase 2 (implementation):** ______________________

Please review the cases, priorities, and the **Open questions / observations** section at the
end (which flags a couple of possible defects and a spec tension) before approving.

---

## Test cases

| ID | Title | Endpoint | Precondition | Input / Action | Expected result | AC ref | Priority |
|----|-------|----------|--------------|----------------|-----------------|--------|----------|
| **Registration — input validation & duplicates** |
| NEG-AUTH-BE-001 | Duplicate email is rejected, case-insensitively | POST /auth/register | `learner@example.com` already registered | Register again with `Learner@Example.com` (mixed case + same address) | HTTP 409, `detail` = "An account with this email already exists"; no second user row created | AC-002-01 | High |
| NEG-AUTH-BE-002 | Password below min length rejected | POST /auth/register | none | password `Ab1!x` (5 chars), confirm matches | HTTP 422; error references password policy | AC-001-03 | High |
| NEG-AUTH-BE-003 | Password missing uppercase rejected | POST /auth/register | none | password `abcdef1!` | HTTP 422 | AC-001-03 | High |
| NEG-AUTH-BE-004 | Password missing digit rejected | POST /auth/register | none | password `Abcdefg!` | HTTP 422 | AC-001-03 | High |
| NEG-AUTH-BE-005 | Password missing special char rejected | POST /auth/register | none | password `Abcdefg1` | HTTP 422 | AC-001-03 | High |
| NEG-AUTH-BE-006 | Password / confirm mismatch rejected | POST /auth/register | none | valid password, `confirm_password` different | HTTP 422, "Passwords do not match." | AC-001-01 | High |
| NEG-AUTH-BE-007 | Malformed email rejected | POST /auth/register | none | Parametrized: `plainaddress`, `a@@b.com`, `a@b`, `@b.com`, `a b@c.com`, `""` | HTTP 422 for each | AC-001-01 | High |
| NEG-AUTH-BE-008 | Missing required field rejected | POST /auth/register | none | Body omits `confirm_password` (and separately omits `password`) | HTTP 422 | — | Medium |
| NEG-AUTH-BE-009 | Wrong field type rejected | POST /auth/register | none | `password` sent as an integer / `email` as a list | HTTP 422 | — | Medium |
| NEG-AUTH-BE-010 | Empty / non-JSON body rejected | POST /auth/register | none | `{}` body; separately a non-JSON string body | HTTP 422 (and no 500) | — | Medium |
| NEG-AUTH-BE-011 | Off-by-one length boundary | POST /auth/register | none | 7-char compliant-otherwise password → reject; 8-char compliant → baseline accept | 7 chars → 422; 8 chars → 201 | AC-001-03 | Medium |
| NEG-AUTH-BE-012 | Oversized password handled gracefully (no bcrypt 72-byte crash) | POST /auth/register | none | password of ~5,000 chars, still policy-compliant | HTTP 201 (SHA-256 pre-hash prevents truncation/error); no 500 | FR-10 | Medium |
| NEG-AUTH-BE-013 | Response never echoes the password | POST /auth/register | none | Successful register | 201 body contains only `message`/`email_verified`; no password/hash present | AC-002-02 | Medium |
| **Email verification (US-003)** |
| NEG-AUTH-BE-020 | Unknown verification token rejected | POST /auth/verify-email | none | `token` = "nope" | HTTP 400, "This verification link is invalid." | AC-003-01 | High |
| NEG-AUTH-BE-021 | Expired verification token → 410 and deleted | POST /auth/verify-email | user registered, token aged past 24h | Submit token | HTTP 410; token row removed (re-submitting → 400) | AC-003-02 | High |
| NEG-AUTH-BE-022 | Reused (already-consumed) verification token rejected | POST /auth/verify-email | token already verified once | Submit same token again | HTTP 400 (single-use) | AC-003-01 | High |
| NEG-AUTH-BE-023 | Empty token string rejected | POST /auth/verify-email | none | `token` = "" | HTTP 400 (hash lookup miss), not 500 | — | Low |
| NEG-AUTH-BE-024 | Missing token field rejected | POST /auth/verify-email | none | Body `{}` | HTTP 422 | — | Low |
| NEG-AUTH-BE-025 | Resend for unknown email is uniform, sends nothing | POST /auth/verify-email/resend | none | Unknown email | HTTP 200, uniform message, `outbox` empty (no enumeration) | FR-09 | High |
| NEG-AUTH-BE-026 | Resend for already-verified account is uniform, sends nothing | POST /auth/verify-email/resend | verified user exists | Verified email | HTTP 200, uniform message, no email sent | FR-09 | Medium |
| NEG-AUTH-BE-027 | Resend endpoint is throttled | POST /auth/verify-email/resend | none | 6 requests from one IP within window | first 5 → 200, 6th → 429 | FR-09 | Medium |
| **Login — credentials, verification, enumeration (US-004)** |
| NEG-AUTH-BE-030 | Wrong password → generic 401 | POST /auth/login | verified user | correct email, wrong password | HTTP 401, `detail` = "Invalid email or password" | AC-004-02 | High |
| NEG-AUTH-BE-031 | Unknown email is indistinguishable from wrong password | POST /auth/login | no such account | unknown email + any password | HTTP 401, **identical** status + body to NEG-AUTH-BE-030 | AC-004-02, FR-09 | High |
| NEG-AUTH-BE-032 | Correct password but unverified → 403 | POST /auth/login | registered, not verified | correct credentials | HTTP 403, "Please verify your email before logging in" | AC-004-03 | High |
| NEG-AUTH-BE-033 | Malformed email on login rejected | POST /auth/login | none | `email` = "not-an-email" | HTTP 422 | — | Medium |
| NEG-AUTH-BE-034 | Missing password field rejected | POST /auth/login | none | Body omits `password` | HTTP 422 | — | Medium |
| NEG-AUTH-BE-035 | Invalid `remember` type rejected | POST /auth/login | verified user | `remember` = "maybe" (non-coercible) | HTTP 422 | — | Low |
| NEG-AUTH-BE-036 | Empty password string → 401 (not 422) | POST /auth/login | verified user | `password` = "" | HTTP 401 generic (schema allows empty str; treated as bad creds) | AC-004-02 | Low |
| **Lockout & abuse (US-004 / FR-06)** |
| NEG-AUTH-BE-040 | Lockout after 5 failures; 6th (even correct) → 429 + warning email | POST /auth/login | verified user | 5 wrong-password attempts, then 1 correct | attempts 1–5 → 401; 6th → 429; a "locked" email in `outbox` | AC-004-04 | High |
| NEG-AUTH-BE-041 | Already-locked account rejects correct creds | POST /auth/login | user `locked_until` in future | correct credentials | HTTP 429, `LOCKED_MESSAGE` | AC-004-04 | Medium |
| NEG-AUTH-BE-042 | Lockout threshold does not leak account existence | POST /auth/login | no such account | 6 failed attempts on an **unknown** email | 6th → 429, same status/body as a real locked account (no enumeration) | FR-09 | High |
| NEG-AUTH-BE-043 | Off-by-one: 4 failures then correct still logs in | POST /auth/login | verified user | 4 wrong attempts, then correct | 5th (correct) → 200; ledger cleared | AC-004-04 | Medium |
| **JWT guard on protected route (US-005 / US-007)** |
| NEG-AUTH-BE-070 | Missing Authorization header → 401 | GET /auth/me | none | No header | HTTP 401 | AC-007-02 | High |
| NEG-AUTH-BE-071 | Malformed / non-Bearer header → 401 | GET /auth/me | none | `Authorization: Bearer ` (empty), and a non-Bearer scheme | HTTP 401 | AC-007-02 | Medium |
| NEG-AUTH-BE-072 | Tampered signature → 401 | GET /auth/me | valid token minted | flip/append a char to the token | HTTP 401 | AC-007-02 | High |
| NEG-AUTH-BE-073 | Expired access token → 401 | GET /auth/me | mint token with `exp` in past | send it | HTTP 401 | AC-007-02 | High |
| NEG-AUTH-BE-074 | Algorithm-confusion (HS256 forged with public key) → 401 | GET /auth/me | attacker signs HS256 using the RS256 public key as secret | send it | HTTP 401 (RS256-only decode) | AC-007-02, NFR-04 | High |
| NEG-AUTH-BE-075 | `alg: none` unsigned token → 401 | GET /auth/me | craft unsigned token | send it | HTTP 401 | AC-007-02 | High |
| NEG-AUTH-BE-076 | Wrong issuer → 401 | GET /auth/me | RS256 token with `iss` ≠ configured | send it | HTTP 401 | AC-007-02 | Medium |
| NEG-AUTH-BE-077 | Wrong audience → 401 | GET /auth/me | RS256 token with `aud` ≠ configured | send it | HTTP 401 | AC-007-02 | Medium |
| NEG-AUTH-BE-078 | Missing required claim (`exp`/`iat`/`sub`) → 401 | GET /auth/me | RS256 token missing a required claim | send it | HTTP 401 | AC-007-02 | Medium |
| NEG-AUTH-BE-079 | Non-UUID `sub` → 401 *(extends existing)* | GET /auth/me | RS256 token with `sub` = "not-a-uuid" | send it | HTTP 401 | AC-007-02 | Low |
| NEG-AUTH-BE-080 | Valid signature, unknown user → 401 *(extends existing)* | GET /auth/me | RS256 token for a random UUID | send it | HTTP 401 | AC-007-02 | Low |
| **Refresh rotation & reuse detection (US-008)** |
| NEG-AUTH-BE-060 | Missing refresh cookie → 401 | POST /auth/refresh | no cookie | call | HTTP 401, "Missing refresh token" | AC-008-01 | High |
| NEG-AUTH-BE-061 | Unknown/garbage cookie → 401, cookie cleared | POST /auth/refresh | none | `lf_refresh` = "bogus" | HTTP 401; response clears the cookie | AC-008-01 | High |
| NEG-AUTH-BE-062 | Reuse of rotated token → whole family revoked + alert | POST /auth/refresh | logged in, token rotated once | replay the old (revoked) token | HTTP 401; a "security" email sent; the current rotated token is now also dead (401) | AC-008-02 | High |
| NEG-AUTH-BE-063 | Expired refresh token → 401 | POST /auth/refresh | refresh row aged past expiry | call | HTTP 401 | FR-04 | Medium |
| NEG-AUTH-BE-064 | Refresh after logout → 401 | POST /auth/refresh | logged in then logged out | call | HTTP 401 | AC-006-01 | High |
| **Logout (US-006)** |
| NEG-AUTH-BE-085 | Logout with no cookie is idempotent | POST /auth/logout | no cookie | call | HTTP 200 (never errors) | AC-006-01 | Low |
| NEG-AUTH-BE-086 | Double logout stays 200; token stays revoked | POST /auth/logout | logged in | logout twice | both → 200; refresh → 401 | AC-006-01 | Low |
| **Password reset (US-009/010/011)** |
| NEG-AUTH-BE-050 | Reset request for unknown email → uniform 200, no email | POST /auth/password-reset/request | none | unknown email | HTTP 200, uniform message, `outbox` empty | AC-009-01, FR-09 | High |
| NEG-AUTH-BE-051 | Reset request is throttled *(extends existing)* | POST /auth/password-reset/request | none | 6 requests from one IP | first 5 → 200, 6th → 429 | FR-09 | Medium |
| NEG-AUTH-BE-052 | Confirm with unknown token → 400 | POST /auth/password-reset/confirm | none | bogus token + valid new password | HTTP 400, "invalid or has already been used" | AC-010-01 | High |
| NEG-AUTH-BE-053 | Confirm with expired token → 410 and deleted | POST /auth/password-reset/confirm | reset token aged past 1h | submit | HTTP 410; token removed | AC-011-01 | High |
| NEG-AUTH-BE-054 | Confirm reuse (already-used token) → 400 | POST /auth/password-reset/confirm | token used once successfully | submit same token again | HTTP 400 (single-use) | AC-010-01 | High |
| NEG-AUTH-BE-055 | Confirm with mismatched passwords → 422 *(extends existing)* | POST /auth/password-reset/confirm | none | password ≠ confirm_password | HTTP 422 | AC-010-01 | Medium |
| NEG-AUTH-BE-056 | Confirm with weak new password → 422 | POST /auth/password-reset/confirm | none | valid token + `weak` password | HTTP 422 (policy enforced before token check) | AC-010-01 | Medium |
| NEG-AUTH-BE-057 | Successful reset revokes all existing sessions | POST /auth/password-reset/confirm → /auth/refresh | logged in, reset completed | try the pre-reset refresh token | refresh → 401 (all sessions invalidated) | AC-010-02, FR-08 | High |
| NEG-AUTH-BE-058 | Confirm with missing fields → 422 | POST /auth/password-reset/confirm | none | omit `token` / `confirm_password` | HTTP 422 | — | Low |

---

## Defects found during automation

- **DEF-BE-01 (surfaced by NEG-AUTH-BE-061) — refresh 401 error paths do not clear the
  refresh cookie.** `POST /auth/refresh` calls `_clear_refresh_cookie(response)` and then
  `raise HTTPException(...)` on the invalid / expired / reuse-detected branches. FastAPI
  discards the injected `Response` object's `Set-Cookie` header when the handler raises, so
  no cookie-deletion header is emitted (verified: the 401 carries no `Set-Cookie`). The
  documented "return 401 and clear the cookie" behaviour is therefore a no-op on the wire.
  Impact is low (the stale cookie is rejected server-side anyway) but it contradicts the
  endpoint's contract and the session-hygiene intent. The test asserts the intended behaviour
  and is left **failing** per the negative-testing policy; fix is a product decision (e.g.
  attach the deletion header to the error response via a custom handler or a returned
  `JSONResponse`). This same pattern affects the expired and reuse-detected branches too.

## Open questions / observations for the reviewer

1. **Registration duplicate-email enumeration vs. FR-09 (spec tension, not a test defect).**
   `AC-002-01` mandates a 409 "An account with this email already exists", which *does* let an
   attacker enumerate registered emails via `/auth/register` — directly at odds with the
   blanket enumeration-resistance goal in `FR-09`. The tests will assert the 409 per the AC
   (NEG-AUTH-BE-001); I am flagging the design tension, not asserting against it. Do you want a
   dedicated case documenting this as an accepted risk?

2. **Possible defect — lockout threshold uses `>=` before recording the current attempt.**
   In `login`, the failure counts are read *before* the current attempt is recorded, and the
   guard is `ip_failures >= max_failed_logins` (5). So the block engages on the **6th** attempt
   (5 stored failures). The existing `test_account_lockout_after_five_failures` treats this as
   correct ("6th attempt … is locked"), but `AC-004-04` says lock *"When a sixth attempt is
   made"* — so the current behaviour matches the AC's wording (5 failures allowed, 6th blocked),
   which some readers expect to be "locked on the 5th failure". NEG-AUTH-BE-043 pins the
   off-by-one so any future change is caught. Please confirm the AC reading you want the tests
   to enforce.

3. **Possible defect — `remember` accepts loose truthy values.** `LoginRequest.remember` is a
   plain `bool`; Pydantic v2 lax mode coerces `"true"/"false"/0/1/"yes"`(varies) to bool.
   NEG-AUTH-BE-035 asserts a clearly non-boolean value (`"maybe"`) is a 422. If you'd rather
   enforce strict boolean typing, that's a product change (out of my scope) — I'll only assert
   the current contract.

4. **Enumeration via the 403 unverified branch (accepted per AC-004-03).** A correct password on
   an unverified account returns 403 (vs 401 for wrong password), which reveals both that the
   account exists *and* that the password is correct. This is exactly what `AC-004-03` specifies,
   so no test asserts against it; noting it as an ASVS/OWASP observation only.

5. **Throttle window is shared per bucket, keyed by client IP.** In the test client all requests
   share one IP, so the throttle (`email_throttle_max = 5`) trips after 5 send-type calls per
   endpoint bucket **within a single test**. Cases NEG-AUTH-BE-025/026/050 that expect multiple
   200s must stay under that limit or reset state; I'll keep each throttle-sensitive test to a
   single send so unrelated cases don't accidentally 429. Flagging so the expectations above are
   read with that constraint in mind.

6. **Scope confirmation.** Anything you want *excluded* (e.g. the `alg:none` / algorithm-confusion
   cases if you consider PyJWT's defaults sufficiently trusted), or *added* (e.g. concurrent
   double-refresh race, SQL-injection-style payloads in the email field, extremely long email
   DoS)? These are easy to add before I automate.
