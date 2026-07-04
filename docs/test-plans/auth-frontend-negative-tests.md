# UC-1 Auth — Frontend Negative Test Plan

**Target under test:** the auth flow component `frontend/src/auth/AuthPrototype.tsx`, the typed
API client `frontend/src/api/auth.ts` (`request`, `toApiError`, `ApiError`, silent-refresh
scheduling), and the design-system input helpers `frontend/src/ds/PasswordInput.tsx`
(`scorePassword`).

**Scope:** *Negative* paths only — invalid/empty/whitespace field input, password-policy and
confirm-mismatch messaging, disabled/loading button behaviour (double-submit), error/alert
rendering on failed API calls, and network/4xx/5xx/non-JSON handling in the API client. Happy
paths appear only as the baseline a negative assertion needs.

**Runner status (action required before Phase 2):** the frontend has **no test runner
installed** (`package.json` has only `dev`/`build`/`preview`/`typecheck`; deps are React 19 +
Vite + TS). To automate these cases I propose adding, as devDependencies, **`vitest` +
`@testing-library/react` + `@testing-library/user-event` + `jsdom`**, a minimal
`vitest.config.ts` (jsdom environment), and a `"test": "vitest run"` script. This is Vite-native
and the lightest-footprint option. **I will not add any dependency or config until you approve
it.** If you decline the runner, I will fall back to what `npm run typecheck` can verify
(type-level contracts on `ApiError`/`authApi`) and pure-function assertions I can wire in only
once a runner exists — several cases below (anything rendering a component) simply can't be
automated without it, and I'll mark them as blocked rather than fake them.

**How the eventual tests run:** from `frontend/`, `npm test` (once the runner is added) and
`npm run typecheck`.

---

## Approval

- [ ] **Reviewer approval to proceed to Phase 2 (implementation):** ______________________
- [ ] **Approval to add devDependencies** `vitest`, `@testing-library/react`,
  `@testing-library/user-event`, `jsdom` + a `test` script: ______________________

(If the second box is unchecked, only the type-level / pure-function subset is automatable — see
the "Automatable without a runner?" column.)

---

## Test cases

| ID | Title | Component / Unit | Precondition | Input / Action | Expected result | AC ref | Priority | Automatable without a runner? |
|----|-------|------------------|--------------|----------------|-----------------|--------|----------|------------------------------|
| **Client validation — pure helpers** |
| NEG-AUTH-FE-001 | `scorePassword` scores empty as 0 | PasswordInput.scorePassword | none | `scorePassword("")` | returns 0 | AC-001-03 | High | Yes (pure fn) |
| NEG-AUTH-FE-002 | `scorePassword` under 4 for non-compliant inputs | scorePassword | none | Parametrized: `"password"`→1, `"Password"`→2, `"Password1"`→3, `"short1!"`→3 | each `< 4` | AC-001-03 | High | Yes |
| NEG-AUTH-FE-003 | `scorePassword` reaches 4 only when all rules met | scorePassword | none | `"Str0ng!Pass"` | returns 4 (baseline for the "≥4" gate) | AC-001-03 | Medium | Yes |
| **Register screen — field-level rejection (no API call)** |
| NEG-AUTH-FE-010 | Invalid email blocks submit with inline error | AuthPrototype (register) | on register screen | email `bad@@x`, valid pw+confirm, submit | inline "Enter a valid email address."; `authApi.register` **not** called | AC-001-01 | High | No (render) |
| NEG-AUTH-FE-011 | Weak password blocks submit with inline error | AuthPrototype (register) | register screen | valid email, pw `weak`, confirm `weak` | inline password policy error; no API call | AC-001-03 | High | No |
| NEG-AUTH-FE-012 | Confirm mismatch blocks submit with inline error | AuthPrototype (register) | register screen | valid email+pw, confirm differs | inline "Passwords don’t match."; no API call | AC-001-01 | High | No |
| NEG-AUTH-FE-013 | Whitespace-only email treated as invalid | AuthPrototype (register) | register screen | email = "   " | inline invalid-email error; no API call | AC-001-01 | Medium | No |
| **Register screen — server-error mapping** |
| NEG-AUTH-FE-014 | 409 duplicate → inline email error, password not echoed | AuthPrototype (register) | `authApi.register` mocked to reject `ApiError(409, ...)` | submit valid form | email field shows the 409 message; pw/confirm state cleared (not re-rendered as values) | AC-002-02 | High | No |
| NEG-AUTH-FE-015 | 422 → maps field errors onto the right inputs | AuthPrototype (register) | mock rejects `ApiError(422, ..., {password:'…'})` | submit | password field shows its message; unrelated fields stay clean | AC-001-03 | Medium | No |
| NEG-AUTH-FE-016 | 422 with no field map → generic alert shown | AuthPrototype (register) | mock rejects `ApiError(422, 'msg', {})` | submit | danger `Alert` with the message | — | Low | No |
| **Login screen — validation & server-error mapping** |
| NEG-AUTH-FE-020 | Empty password blocks submit | AuthPrototype (login) | login screen | valid email, empty password, submit | inline "Enter your password."; no API call | AC-004-02 | High | No |
| NEG-AUTH-FE-021 | Invalid email blocks submit | AuthPrototype (login) | login screen | email `nope`, some password | inline invalid-email error; no API call | — | Medium | No |
| NEG-AUTH-FE-022 | 401 → generic "Invalid email or password." alert | AuthPrototype (login) | mock rejects `ApiError(401)` | submit valid-looking creds | danger alert exactly "Invalid email or password."; access token stays null; not routed away | AC-004-02 | High | No |
| NEG-AUTH-FE-023 | 403 unverified → jumps to verify screen | AuthPrototype (login) | mock rejects `ApiError(403, msg)` | submit | screen switches to `verify`, warning alert with server msg | AC-004-03 | High | No |
| NEG-AUTH-FE-024 | 429 lockout → warning alert, stays on login | AuthPrototype (login) | mock rejects `ApiError(429, msg)` | submit | warning "Account temporarily locked" alert; no token set | AC-004-04 | High | No |
| NEG-AUTH-FE-025 | Button shows loading / prevents double submit | AuthPrototype (login) | mock returns a pending promise | click submit twice quickly | `authApi.login` invoked once; button in loading state while pending | — | Medium | No |
| **Reset-confirm screen** |
| NEG-AUTH-FE-030 | Weak new password blocks submit | AuthPrototype (reset-confirm) | reset-confirm screen | pw `weak` | inline policy error; no API call | AC-010-01 | Medium | No |
| NEG-AUTH-FE-031 | Confirm mismatch blocks submit | AuthPrototype (reset-confirm) | reset-confirm screen | pw ≠ confirm | inline mismatch error; no API call | AC-010-01 | Medium | No |
| NEG-AUTH-FE-032 | 410 expired link → routes to forgot with expiry message | AuthPrototype (reset-confirm) | mock rejects `ApiError(410)` | submit valid-looking pw | screen → `forgot`; warning "This link has expired — request a new one." | AC-011-01 | High | No |
| NEG-AUTH-FE-033 | 400 invalid/used link → routes to forgot with error | AuthPrototype (reset-confirm) | mock rejects `ApiError(400, msg)` | submit | screen → `forgot`; danger alert with msg | AC-010-01 | Medium | No |
| **API client `request` / `toApiError` (api/auth.ts)** |
| NEG-AUTH-FE-040 | Network failure → `ApiError(0)` friendly message | authApi via mocked `fetch` | `fetch` throws | call `authApi.login(...)` | rejects with `ApiError`, `status === 0`, "Could not reach the server…" | — | High | Yes (mock fetch) |
| NEG-AUTH-FE-041 | Non-JSON error body → generic message, no throw-in-throw | authApi | `fetch` resolves 500 with body that fails `.json()` | call | rejects `ApiError(500, 'Something went wrong. Please try again.')` (json parse guarded to null) | — | High | Yes |
| NEG-AUTH-FE-042 | FastAPI 422 array detail → field map + stripped "Value error," | toApiError | 422 body `{detail:[{loc:['body','password'],msg:'Value error, weak'}]}` | call | `ApiError.fieldErrors.password === 'weak'`; `.message` = first msg | AC-001-03 | High | Yes |
| NEG-AUTH-FE-043 | String detail → used verbatim as message | toApiError | body `{detail:'Nope'}`, status 409 | call | `ApiError(409, 'Nope')`, empty fieldErrors | — | Medium | Yes |
| NEG-AUTH-FE-044 | Missing/odd detail → safe generic message | toApiError | body `{}` / `null` | call | `ApiError(status, 'Something went wrong. Please try again.')`, no crash | — | Medium | Yes |
| NEG-AUTH-FE-045 | 4xx without `ok` still rejects (not resolved) | request | `fetch` resolves 401 with JSON | call | promise **rejects** (not resolves) with `ApiError(401)` | — | Medium | Yes |
| **Silent refresh scheduling (AC-005-02)** |
| NEG-AUTH-FE-050 | Failed silent refresh clears token and fires failure callback | scheduleRefresh / setOnRefreshFailure | fake timers; `authApi.refresh` mocked to reject | schedule then advance timer | `getAccessToken()` becomes null; `onRefreshFailure` invoked once | AC-005-02 | Medium | Yes (fake timers) |
| NEG-AUTH-FE-051 | Refresh delay floors at 5s for tiny/negative TTL | scheduleRefresh | fake timers | `scheduleRefresh(10)` and `scheduleRefresh(-100)` | timer scheduled with the `max(expiresIn-60, 5)` floor (no immediate/negative fire) | AC-005-02 | Low | Yes |

---

## Open questions / observations for the reviewer

1. **Runner decision gates most of this plan.** Every row marked "No" under *Automatable without a
   runner?* renders a React component and needs Vitest + Testing Library + jsdom. If you decline
   those devDependencies, I can only implement the "Yes" rows (the pure `scorePassword` helper and
   the `fetch`-mocked API-client cases) and will mark the rest **blocked-on-runner** rather than
   skip them silently.

2. **`validEmail` is not exported.** The register/login/forgot validation regex lives module-local
   in `AuthPrototype.tsx`, so its behaviour can only be exercised through the rendered component
   (NEG-AUTH-FE-010/013/021), not as a unit. If you'd like it unit-tested directly, that needs a
   one-line `export` in product code — which is outside my remit; I'll test it via the UI instead
   unless you make that change.

3. **Client vs. server policy divergence (observation).** The client gate is
   `scorePassword(pw) < 4`, i.e. all four rules — same as the backend `password_is_compliant`. No
   divergence today, but NEG-AUTH-FE-002/003 pin the client side so a future drift is caught.

4. **`toApiError` strips only a leading `"Value error, "`.** Pydantic v2 prefixes custom validator
   messages with exactly that; NEG-AUTH-FE-042 asserts the strip. If backend error formatting
   changes, this is where the UI copy would regress — worth a case, included above.

5. **Scope confirmation.** Want anything added (e.g. accessibility assertions that error text is
   associated to inputs via `aria-describedby`, or that the alert has an appropriate role), or
   removed? The DS `Input`/`Alert` components would need a quick read to assert their a11y wiring;
   say the word and I'll add those before automating.
