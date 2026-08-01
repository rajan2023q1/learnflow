import type { Page, Route, Request } from '@playwright/test';

/**
 * Deterministic stub for the FastAPI auth backend.
 *
 * The frontend calls `${VITE_API_BASE_URL}/auth/*` (default
 * `http://localhost:8000`), which is cross-origin from the Vite dev server on
 * `:5173`. Because the client sends `Content-Type: application/json` with
 * `credentials: 'include'`, the browser issues a CORS pre-flight; the handler
 * below answers `OPTIONS` and echoes the caller's origin with
 * `Access-Control-Allow-Credentials` so `fetch` resolves normally.
 *
 * Every endpoint has a success default; pass `overrides` to force a specific
 * response and drive a particular UI branch. An override may be a static
 * `MockResponse` or a function `(request, callIndex) => MockResponse`, letting a
 * single endpoint return different results across successive calls (e.g. a
 * failed then a successful resend).
 */

export type MockResponse = {
  status: number;
  /** JSON body; omit for 204. Strings/arrays are serialised as-is. */
  body?: unknown;
};

export type Endpoint =
  | 'register'
  | 'verify-email'
  | 'verify-email/resend'
  | 'login'
  | 'refresh'
  | 'logout'
  | 'password-reset/request'
  | 'password-reset/confirm'
  | 'me';

type Responder = MockResponse | ((request: Request, callIndex: number) => MockResponse);
export type AuthMockOverrides = Partial<Record<Endpoint, Responder>>;

const STRONG = 'Str0ng!Pass';

/** Success responses used when a spec does not override an endpoint. */
const defaults: Record<Endpoint, MockResponse> = {
  register: { status: 201, body: { message: 'Account created. Check your email.', email_verified: false } },
  'verify-email': { status: 200, body: { message: 'Email verified.' } },
  'verify-email/resend': { status: 200, body: { message: 'Verification email sent.' } },
  login: { status: 200, body: { access_token: 'fake.jwt.token', token_type: 'bearer', expires_in: 900 } },
  refresh: { status: 200, body: { access_token: 'fake.jwt.token2', token_type: 'bearer', expires_in: 900 } },
  logout: { status: 200, body: { message: 'Logged out.' } },
  'password-reset/request': { status: 200, body: { message: 'If an account exists, a link is on its way.' } },
  'password-reset/confirm': { status: 200, body: { message: 'Password updated.' } },
  me: {
    status: 200,
    body: { id: 'u1', email: 'you@example.com', email_verified: true, roles: ['learner'], created_at: '2026-01-01T00:00:00Z' },
  },
};

/** A ready-made FastAPI 422 validation body for register/reset field errors. */
export function validationBody(fields: Array<{ field: string; msg: string }>) {
  return {
    detail: fields.map((f) => ({ loc: ['body', f.field], msg: f.msg, type: 'value_error' })),
  };
}

function corsHeaders(request: Request): Record<string, string> {
  const origin = request.headers()['origin'] ?? 'http://localhost:5173';
  return {
    'Access-Control-Allow-Origin': origin,
    'Access-Control-Allow-Credentials': 'true',
    'Access-Control-Allow-Methods': 'GET,POST,OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type,Authorization',
  };
}

function endpointOf(url: string): Endpoint | null {
  const path = new URL(url).pathname.replace(/\/+$/, '');
  const known: Endpoint[] = [
    'register',
    'verify-email/resend',
    'verify-email',
    'login',
    'refresh',
    'logout',
    'password-reset/request',
    'password-reset/confirm',
    'me',
  ];
  return known.find((e) => path.endsWith(`/auth/${e}`)) ?? null;
}

/**
 * Register the `**\/auth\/**` interceptor on `page`. Returns a small controller
 * so a spec can swap responses partway through, or inspect how many times each
 * endpoint was called.
 */
export async function installAuthMock(page: Page, overrides: AuthMockOverrides = {}) {
  const active: AuthMockOverrides = { ...overrides };
  const calls: Partial<Record<Endpoint, number>> = {};

  // Match only real API calls, whose path starts with `/auth/` (e.g.
  // http://localhost:8000/auth/login). A glob like `**\/auth\/**` would also
  // catch the app's OWN source module `/src/auth/AuthPrototype.tsx` on the Vite
  // dev server and break the boot when the mock is installed before navigation.
  await page.route((url) => url.pathname.startsWith('/auth/'), async (route: Route, request: Request) => {
    if (request.method() === 'OPTIONS') {
      await route.fulfill({ status: 204, headers: corsHeaders(request), body: '' });
      return;
    }

    const endpoint = endpointOf(request.url());
    if (!endpoint) {
      await route.fulfill({ status: 404, headers: corsHeaders(request), contentType: 'application/json', body: JSON.stringify({ detail: 'Not found' }) });
      return;
    }

    const callIndex = calls[endpoint] ?? 0;
    calls[endpoint] = callIndex + 1;

    const responder = active[endpoint] ?? defaults[endpoint];
    const res = typeof responder === 'function' ? responder(request, callIndex) : responder;

    if (res.status === 204 || res.body === undefined) {
      await route.fulfill({ status: res.status, headers: corsHeaders(request), body: '' });
      return;
    }
    await route.fulfill({
      status: res.status,
      headers: corsHeaders(request),
      contentType: 'application/json',
      body: JSON.stringify(res.body),
    });
  });

  return {
    /** Replace the responder for one endpoint mid-test. */
    set(endpoint: Endpoint, responder: Responder) {
      active[endpoint] = responder;
    },
    /** How many non-preflight requests hit an endpoint. */
    count(endpoint: Endpoint) {
      return calls[endpoint] ?? 0;
    },
  };
}

export const strongPassword = STRONG;
