# Frontend UI test suite (Playwright)

End-to-end UI tests for the LearnFlow auth frontend, driving the real app in
Chromium against a deterministic, mocked auth API. The suite is engineered for
**full code coverage** of `src/**` and reports V8 coverage via
[monocart-reporter](https://github.com/cenfun/monocart-reporter).

## Running

```bash
npm run test:e2e          # run the whole suite (headless) + coverage report
npm run test:e2e:ui       # Playwright UI mode (watch/debug)
npm run test:e2e:headed   # headed browser
npm run test:e2e:report   # open the last HTML report
```

Playwright starts its own Vite dev server on a **dedicated port (`:5187`,
`--strictPort`)** so the run always owns a fresh server and never reuses an
unrelated service that may be listening on Vite's default `:5173`. No backend is
required — every test stubs the API (see below).

### Against a deployed (Cloud Run) frontend

```bash
npm run test:e2e:cloud            # runs against the deployed frontend
npm run test:e2e:cloud:headed     # same, headed browser
# override the target:
E2E_BASE_URL=https://your-frontend.run.app npm run test:e2e:cloud
```

Set **`E2E_BASE_URL`** to any running frontend and the config switches to
*deployed mode*: it starts no local server, points the browser at that URL, and
uses the standard Playwright HTML report. The API is still stubbed per test, so
the same error-mapping specs stay deterministic against the production bundle.
The default target is the current Cloud Run service
(`learnflow-frontend-ic4ebcthmq-uc.a.run.app`).

Differences from local mode:

| | Local (default) | Deployed (`E2E_BASE_URL`) |
| --- | --- | --- |
| Server | Vite dev on `:5187` | none — hits the URL |
| Build | unminified + source maps | production (minified) |
| Coverage | ✅ V8 → `src/**` | ❌ (no `src` maps) |
| DS gallery specs | run | auto-skipped (harness not in the prod bundle) |
| Retries | 0 | 2 (network variance) |

This validates the *deployed artifact* end-to-end at the UI layer. It is not an
integration test against the real backend — the auth API is mocked either way
(the error paths, e.g. 429 lockout, can't be produced on demand against a live
backend). A true backend-integration suite would need separate, seeded specs.

Reports are written to `playwright-report/`:

- `playwright-report/index.html` — test report
- `playwright-report/coverage/index.html` — V8 coverage report
- `playwright-report/coverage/lcov.info`, `coverage.json` — machine-readable

## Layout

```
e2e/
├── support/
│   ├── fixtures.ts     # auto-fixture that collects V8 coverage → monocart
│   ├── mockApi.ts      # installAuthMock(): intercepts /auth/* with CORS + presets
│   └── selectors.ts    # accessible-name locators for the auth forms
├── auth/
│   ├── login.spec.ts             # login: validation, 200/401/403/429/500/network
│   ├── register.spec.ts          # register: validation, strength, 201/409/422/500
│   ├── forgot-and-verify.spec.ts # forgot-password + resend-verification flows
│   ├── email-links.spec.ts       # /reset-password + /verify-email landings
│   └── session-refresh.spec.ts   # silent-refresh timer success/failure
├── ds/
│   └── gallery.spec.ts # drives the design-system gallery harness
└── harness/
    ├── gallery.html    # test-only page (served by Vite dev)
    └── gallery.tsx     # renders every DS variant + the unused API-client methods
```

## How the API is mocked

The app calls `${VITE_API_BASE_URL}/auth/*` (default `http://localhost:8000`).
`installAuthMock(page, overrides)` registers a route that matches only requests
whose path **starts with** `/auth/` — importantly *not* the app's own source
module `/src/auth/AuthPrototype.tsx` on the dev server. It answers the CORS
pre-flight and returns per-endpoint JSON, so any HTTP-status → UI mapping can be
driven deterministically. Overrides may be static or a
`(request, callIndex) => response` function for multi-call sequences.

## Coverage strategy & the 100% question

This repo is an auth SPA **plus** a design-system library (`src/ds/*`) and a
typed API client (`src/api/auth.ts`). The auth screens don't exercise every DS
variant or every client method, so clicking through the app alone cannot reach
100%. Two layers close that gap under one coverage report:

1. **E2E specs** (`auth/`) — all seven screens and every branch.
2. **DS gallery** (`harness/` + `ds/`) — renders the DS variants and calls the
   client methods (`authApi.me` / `logout`, `getAccessToken`) the UI never
   invokes, driven through real user actions.

Coverage is collected per test via `page.coverage` (Chromium/CDP) and merged by
monocart. The gallery harness lives under `/e2e` and is **excluded** from the
coverage source set; the `src/ds/*` components it renders are included.

### Current coverage

| Metric | Result |
| --- | --- |
| Statements | **100%** (368/368) |
| Functions | **100%** (68/68) |
| Lines | **99.93%** (1353/1354) |
| Branches | **99.23%** (257/259) |

### The two remaining branches (provably unreachable)

Both are defensive guards that cannot execute through the UI:

- **`AuthPrototype.tsx` — `sentTo || email.trim()`** in `onResend`. The resend
  button only exists on the verify screen, which always sets `sentTo` first, so
  the `email.trim()` fallback is dead.
- **`Button.tsx` — the `if (!isDisabled)` path in `onMouseDown`.** Browsers/React
  withhold mouse events from disabled buttons, so the handler never runs while
  `isDisabled === true`.

These are intentionally left uncovered rather than papered over with contrived
event dispatch. (The pure-logic client in `src/api/auth.ts` also has a Vitest
unit suite in `src/**/*.test.ts` — run with `npm test` — which covers it
independently.)
