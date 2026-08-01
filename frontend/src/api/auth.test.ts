// Negative tests for the typed auth API client: network/4xx/5xx/non-JSON
// handling and silent-refresh failure. Traces to
// docs/test-plans/auth-frontend-negative-tests.md.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  ApiError,
  authApi,
  getAccessToken,
  scheduleRefresh,
  setAccessToken,
  setOnRefreshFailure,
  stopRefresh,
} from './auth';

/** Build a Response-like stub with a controllable json() outcome. */
function fakeResponse(opts: {
  ok: boolean;
  status: number;
  json?: () => Promise<unknown>;
}): Response {
  return {
    ok: opts.ok,
    status: opts.status,
    json: opts.json ?? (async () => ({})),
  } as unknown as Response;
}

afterEach(() => {
  stopRefresh();
  setAccessToken(null);
  setOnRefreshFailure(null);
  vi.restoreAllMocks();
});

describe('request() error normalisation', () => {
  it('maps a network failure to ApiError(0)', async () => {
    // NEG-AUTH-FE-040 — fetch throws (server unreachable).
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('network down')));
    await expect(authApi.login('a@b.com', 'x')).rejects.toMatchObject({
      status: 0,
    });
    try {
      await authApi.login('a@b.com', 'x');
    } catch (e) {
      expect(e).toBeInstanceOf(ApiError);
      expect((e as ApiError).message).toContain('Could not reach the server');
    }
  });

  it('handles a non-JSON error body without a secondary throw', async () => {
    // NEG-AUTH-FE-041 — 500 whose body is not JSON → guarded to a generic message.
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        fakeResponse({
          ok: false,
          status: 500,
          json: async () => {
            throw new SyntaxError('Unexpected token < in JSON');
          },
        }),
      ),
    );
    await expect(authApi.login('a@b.com', 'x')).rejects.toMatchObject({
      status: 500,
      message: 'Something went wrong. Please try again.',
    });
  });

  it('maps a FastAPI 422 detail array to field errors and strips "Value error,"', async () => {
    // NEG-AUTH-FE-042 (AC-001-03)
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        fakeResponse({
          ok: false,
          status: 422,
          json: async () => ({
            detail: [
              { loc: ['body', 'password'], msg: 'Value error, too weak' },
              { loc: ['body', 'email'], msg: 'value is not a valid email address' },
            ],
          }),
        }),
      ),
    );
    try {
      await authApi.register('a@b.com', 'x', 'x');
      throw new Error('expected rejection');
    } catch (e) {
      const err = e as ApiError;
      expect(err.status).toBe(422);
      expect(err.fieldErrors.password).toBe('too weak');
      expect(err.fieldErrors.email).toBe('value is not a valid email address');
      expect(err.message).toBe('too weak'); // first message, prefix stripped
    }
  });

  it('uses a string detail verbatim as the message', async () => {
    // NEG-AUTH-FE-043
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        fakeResponse({ ok: false, status: 409, json: async () => ({ detail: 'Nope' }) }),
      ),
    );
    try {
      await authApi.register('a@b.com', 'x', 'x');
      throw new Error('expected rejection');
    } catch (e) {
      const err = e as ApiError;
      expect(err.status).toBe(409);
      expect(err.message).toBe('Nope');
      expect(err.fieldErrors).toEqual({});
    }
  });

  it('falls back to a safe generic message for a missing/odd detail', async () => {
    // NEG-AUTH-FE-044
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(fakeResponse({ ok: false, status: 400, json: async () => ({}) })),
    );
    await expect(authApi.login('a@b.com', 'x')).rejects.toMatchObject({
      status: 400,
      message: 'Something went wrong. Please try again.',
    });
  });

  it('rejects (does not resolve) a 4xx even with a JSON body', async () => {
    // NEG-AUTH-FE-045 — !res.ok must throw, not return the parsed body.
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        fakeResponse({ ok: false, status: 401, json: async () => ({ detail: 'Invalid email or password' }) }),
      ),
    );
    await expect(authApi.login('a@b.com', 'x')).rejects.toBeInstanceOf(ApiError);
  });
});

describe('scheduleRefresh (silent refresh, AC-005-02)', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it('clears the token and fires the failure callback when refresh fails', async () => {
    // NEG-AUTH-FE-050 — a failed silent refresh ends the session cleanly.
    setAccessToken('current-token');
    const onFail = vi.fn();
    setOnRefreshFailure(onFail);
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')));

    scheduleRefresh(70); // delay = max(70-60, 5) = 10s
    await vi.advanceTimersByTimeAsync(10_000);

    expect(getAccessToken()).toBeNull();
    expect(onFail).toHaveBeenCalledTimes(1);
  });

  it('floors the refresh delay at 5s for tiny/negative TTLs', () => {
    // NEG-AUTH-FE-051 — never schedule an immediate or negative-delay refresh.
    const setTimeoutSpy = vi.spyOn(globalThis, 'setTimeout');

    scheduleRefresh(10); // max(10-60, 5) = 5s
    scheduleRefresh(-100); // max(-160, 5) = 5s

    const delays = setTimeoutSpy.mock.calls.map((c) => c[1]);
    expect(delays.every((d) => d === 5000)).toBe(true);
  });
});
