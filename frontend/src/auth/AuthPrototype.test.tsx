// Negative tests for the auth flow UI: client-side field rejection (no API call
// on invalid input) and server-error → UI mapping. Traces to
// docs/test-plans/auth-frontend-negative-tests.md.
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

// Mock the API client but keep the real ApiError class (the component branches on
// err.status / err.message / err.fieldErrors). scheduleRefresh/setAccessToken/
// setOnRefreshFailure are stubbed so the component mounts without side effects.
vi.mock('../api/auth', async (importActual) => {
  const actual = await importActual<typeof import('../api/auth')>();
  return {
    ...actual,
    authApi: {
      login: vi.fn(),
      register: vi.fn(),
      verifyEmail: vi.fn(),
      resendVerification: vi.fn(),
      requestPasswordReset: vi.fn(),
      confirmPasswordReset: vi.fn(),
      refresh: vi.fn(),
      logout: vi.fn(),
      me: vi.fn(),
    },
    scheduleRefresh: vi.fn(),
    setAccessToken: vi.fn(),
    setOnRefreshFailure: vi.fn(),
    stopRefresh: vi.fn(),
  };
});

import { ApiError, authApi } from '../api/auth';
import { AuthPrototype } from './AuthPrototype';

const STRONG_PW = 'Str0ng!Pass';

function resetUrl(path = '/', search = '') {
  window.history.pushState({}, '', `${path}${search}`);
}

beforeEach(() => {
  resetUrl();
});

afterEach(() => {
  vi.clearAllMocks();
});

async function gotoRegister(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByText('Create an account'));
}

// --------------------------------------------------------------------------- //
// Register — client-side rejection (no API call)
// --------------------------------------------------------------------------- //
describe('Register screen — field-level rejection', () => {
  it('blocks submit and shows an inline error for an invalid email', async () => {
    // NEG-AUTH-FE-010 (AC-001-01) — "a@b" is accepted by the input's native
    // type=email check but rejected by the app's stricter validEmail (which
    // requires a dotted domain), so the component's own guard is what fires.
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await gotoRegister(user);

    await user.type(screen.getByLabelText(/Email address/), 'a@b');
    await user.type(screen.getByLabelText(/^Password/), STRONG_PW);
    await user.type(screen.getByLabelText(/Confirm password/), STRONG_PW);
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(screen.getByText('Enter a valid email address.')).toBeTruthy();
    expect(authApi.register).not.toHaveBeenCalled();
  });

  it('blocks submit and shows an inline error for a weak password', async () => {
    // NEG-AUTH-FE-011 (AC-001-03)
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await gotoRegister(user);

    await user.type(screen.getByLabelText(/Email address/), 'new@example.com');
    await user.type(screen.getByLabelText(/^Password/), 'weak');
    await user.type(screen.getByLabelText(/Confirm password/), 'weak');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(screen.getByText(/Use 8\+ characters/)).toBeTruthy();
    expect(authApi.register).not.toHaveBeenCalled();
  });

  it('blocks submit when confirm does not match', async () => {
    // NEG-AUTH-FE-012 (AC-001-01)
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await gotoRegister(user);

    await user.type(screen.getByLabelText(/Email address/), 'new@example.com');
    await user.type(screen.getByLabelText(/^Password/), STRONG_PW);
    await user.type(screen.getByLabelText(/Confirm password/), 'Different1!');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(screen.getByText(/Passwords don.t match/)).toBeTruthy();
    expect(authApi.register).not.toHaveBeenCalled();
  });

  it('treats a whitespace-only email as invalid', async () => {
    // NEG-AUTH-FE-013
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await gotoRegister(user);

    await user.type(screen.getByLabelText(/Email address/), '   ');
    await user.type(screen.getByLabelText(/^Password/), STRONG_PW);
    await user.type(screen.getByLabelText(/Confirm password/), STRONG_PW);
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(screen.getByText('Enter a valid email address.')).toBeTruthy();
    expect(authApi.register).not.toHaveBeenCalled();
  });
});

// --------------------------------------------------------------------------- //
// Register — server error mapping
// --------------------------------------------------------------------------- //
describe('Register screen — server-error mapping', () => {
  async function submitValidRegister(user: ReturnType<typeof userEvent.setup>) {
    await gotoRegister(user);
    await user.type(screen.getByLabelText(/Email address/), 'new@example.com');
    await user.type(screen.getByLabelText(/^Password/), STRONG_PW);
    await user.type(screen.getByLabelText(/Confirm password/), STRONG_PW);
    await user.click(screen.getByRole('button', { name: 'Create account' }));
  }

  it('shows the 409 message inline on the email field', async () => {
    // NEG-AUTH-FE-014 (AC-002-02)
    vi.mocked(authApi.register).mockRejectedValue(
      new ApiError(409, 'An account with this email already exists'),
    );
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await submitValidRegister(user);

    expect(await screen.findByText('An account with this email already exists')).toBeTruthy();
    // No form-level danger banner — the error is inline (AC-002-02).
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('maps a 422 field error onto the password input', async () => {
    // NEG-AUTH-FE-015 (AC-001-03)
    vi.mocked(authApi.register).mockRejectedValue(
      new ApiError(422, 'first', { password: 'Password is too weak.' }),
    );
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await submitValidRegister(user);

    expect(await screen.findByText('Password is too weak.')).toBeTruthy();
  });

  it('shows a generic alert for a 422 with no field map', async () => {
    // NEG-AUTH-FE-016
    vi.mocked(authApi.register).mockRejectedValue(new ApiError(422, 'Please check the form.', {}));
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await submitValidRegister(user);

    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('Please check the form.');
  });
});

// --------------------------------------------------------------------------- //
// Login — validation and server-error mapping
// --------------------------------------------------------------------------- //
describe('Login screen', () => {
  it('blocks submit when the password is empty', async () => {
    // NEG-AUTH-FE-020 (AC-004-02)
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await user.type(screen.getByLabelText(/Email address/), 'user@example.com');
    await user.click(screen.getByRole('button', { name: 'Log in' }));

    expect(screen.getByText('Enter your password.')).toBeTruthy();
    expect(authApi.login).not.toHaveBeenCalled();
  });

  it('blocks submit for an invalid email', async () => {
    // NEG-AUTH-FE-021 — "a@b" passes the native type=email check but fails the
    // app's validEmail (no dotted domain), exercising the component's guard.
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await user.type(screen.getByLabelText(/Email address/), 'a@b');
    await user.type(screen.getByLabelText(/Password/), 'whatever');
    await user.click(screen.getByRole('button', { name: 'Log in' }));

    expect(screen.getByText('Enter a valid email address.')).toBeTruthy();
    expect(authApi.login).not.toHaveBeenCalled();
  });

  async function submitValidLogin(user: ReturnType<typeof userEvent.setup>) {
    await user.type(screen.getByLabelText(/Email address/), 'user@example.com');
    await user.type(screen.getByLabelText(/Password/), STRONG_PW);
    await user.click(screen.getByRole('button', { name: 'Log in' }));
  }

  it('renders the generic message on a 401', async () => {
    // NEG-AUTH-FE-022 (AC-004-02)
    vi.mocked(authApi.login).mockRejectedValue(new ApiError(401, 'Invalid email or password'));
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await submitValidLogin(user);

    expect(await screen.findByText('Invalid email or password.')).toBeTruthy();
  });

  it('routes to the verify screen on a 403 unverified response', async () => {
    // NEG-AUTH-FE-023 (AC-004-03)
    vi.mocked(authApi.login).mockRejectedValue(
      new ApiError(403, 'Please verify your email before logging in'),
    );
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await submitValidLogin(user);

    expect(await screen.findByText('Check your inbox')).toBeTruthy();
  });

  it('shows a lockout warning on a 429', async () => {
    // NEG-AUTH-FE-024 (AC-004-04)
    vi.mocked(authApi.login).mockRejectedValue(
      new ApiError(429, 'Account temporarily locked. Try again in 15 minutes.'),
    );
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await submitValidLogin(user);

    expect(await screen.findByText('Account temporarily locked')).toBeTruthy();
  });

  it('prevents a double submit while the request is pending', async () => {
    // NEG-AUTH-FE-025
    let resolve: ((v: { access_token: string; token_type: string; expires_in: number }) => void) | undefined;
    vi.mocked(authApi.login).mockReturnValue(
      new Promise((r) => {
        resolve = r;
      }),
    );
    const user = userEvent.setup();
    render(<AuthPrototype />);
    await user.type(screen.getByLabelText(/Email address/), 'user@example.com');
    await user.type(screen.getByLabelText(/Password/), STRONG_PW);

    const button = screen.getByRole('button', { name: 'Log in' });
    await user.click(button);
    await user.click(button); // second click while pending must be a no-op

    expect(authApi.login).toHaveBeenCalledTimes(1);
    expect((button as HTMLButtonElement).disabled).toBe(true);

    // Let the pending login resolve and settle its state updates inside act()
    // so the resolution doesn't leak past the test.
    resolve?.({ access_token: 't', token_type: 'bearer', expires_in: 900 });
    expect(await screen.findByText('Welcome back')).toBeTruthy();
  });
});

// --------------------------------------------------------------------------- //
// Reset-confirm screen (reached via the email link)
// --------------------------------------------------------------------------- //
describe('Reset-confirm screen', () => {
  function renderResetConfirm() {
    resetUrl('/reset-password', '?token=reset-tok');
    render(<AuthPrototype />);
  }

  it('blocks submit for a weak new password', async () => {
    // NEG-AUTH-FE-030 (AC-010-01)
    const user = userEvent.setup();
    renderResetConfirm();
    await user.type(screen.getByLabelText(/New password/), 'weak');
    await user.type(screen.getByLabelText(/Confirm new password/), 'weak');
    await user.click(screen.getByRole('button', { name: 'Reset password' }));

    expect(screen.getByText(/Use 8\+ characters/)).toBeTruthy();
    expect(authApi.confirmPasswordReset).not.toHaveBeenCalled();
  });

  it('blocks submit when confirmation does not match', async () => {
    // NEG-AUTH-FE-031 (AC-010-01)
    const user = userEvent.setup();
    renderResetConfirm();
    await user.type(screen.getByLabelText(/New password/), STRONG_PW);
    await user.type(screen.getByLabelText(/Confirm new password/), 'Different1!');
    await user.click(screen.getByRole('button', { name: 'Reset password' }));

    expect(screen.getByText(/Passwords don.t match/)).toBeTruthy();
    expect(authApi.confirmPasswordReset).not.toHaveBeenCalled();
  });

  it('routes to forgot with an expiry message on a 410', async () => {
    // NEG-AUTH-FE-032 (AC-011-01)
    vi.mocked(authApi.confirmPasswordReset).mockRejectedValue(new ApiError(410, 'gone'));
    const user = userEvent.setup();
    renderResetConfirm();
    await user.type(screen.getByLabelText(/New password/), STRONG_PW);
    await user.type(screen.getByLabelText(/Confirm new password/), STRONG_PW);
    await user.click(screen.getByRole('button', { name: 'Reset password' }));

    expect(await screen.findByText(/This link has expired/)).toBeTruthy();
    // Back on the forgot screen.
    await waitFor(() => expect(screen.getByRole('button', { name: 'Send reset link' })).toBeTruthy());
  });

  it('routes to forgot with the error on a 400', async () => {
    // NEG-AUTH-FE-033 (AC-010-01)
    vi.mocked(authApi.confirmPasswordReset).mockRejectedValue(
      new ApiError(400, 'This link is invalid or has already been used.'),
    );
    const user = userEvent.setup();
    renderResetConfirm();
    await user.type(screen.getByLabelText(/New password/), STRONG_PW);
    await user.type(screen.getByLabelText(/Confirm new password/), STRONG_PW);
    await user.click(screen.getByRole('button', { name: 'Reset password' }));

    expect(await screen.findByText('This link is invalid or has already been used.')).toBeTruthy();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Send reset link' })).toBeTruthy());
  });
});
