import { test, expect } from '../support/fixtures';
import { installAuthMock, strongPassword } from '../support/mockApi';
import { ui } from '../support/selectors';

/**
 * UC-1 login screen. Covers client validation, the happy path, and every
 * HTTP-status → UI mapping documented in AuthPrototype.tsx
 * (401 / 403 / 429 / other / network).
 */
test.describe('Login screen', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
  });

  test('renders the login form by default', async ({ page }) => {
    await expect(page.getByRole('heading', { name: 'Welcome to LearnFlow' })).toBeVisible();
    await expect(ui.email(page)).toBeVisible();
    await expect(ui.password(page)).toBeVisible();
    await expect(page.getByRole('button', { name: 'Log in' })).toBeVisible();
    await expect(page.getByRole('checkbox', { name: 'Remember me' })).toBeChecked();
  });

  test('rejects invalid email and empty password client-side (no API call)', async ({ page }) => {
    // `user@example` passes the browser's native type=email check (so the form
    // submits) but fails the app's stricter regex (no dot) → JS validation runs.
    const mock = await installAuthMock(page);
    await ui.email(page).fill('user@example');
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(page.getByText('Enter a valid email address.')).toBeVisible();
    await expect(page.getByText('Enter your password.')).toBeVisible();
    expect(mock.count('login')).toBe(0);
  });

  test('clears the field error as the user types', async ({ page }) => {
    await installAuthMock(page);
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(page.getByText('Enter a valid email address.')).toBeVisible();
    await ui.email(page).fill('you@example.com');
    await expect(page.getByText('Enter a valid email address.')).toBeHidden();
  });

  test('logs in successfully and shows the welcome alert', async ({ page }) => {
    await installAuthMock(page);
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(ui.alert(page)).toContainText('Welcome back');
    await expect(ui.alert(page)).toContainText("You're signed in");
  });

  test('shows a generic message on 401', async ({ page }) => {
    await installAuthMock(page, { login: { status: 401, body: { detail: 'Bad creds' } } });
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill('wrongpass');
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(ui.alert(page)).toContainText('Invalid email or password.');
  });

  test('routes an unverified (403) account to the verify screen', async ({ page }) => {
    await installAuthMock(page, {
      login: { status: 403, body: { detail: 'Email not verified. Please check your inbox.' } },
    });
    await ui.email(page).fill('unverified@example.com');
    await ui.password(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(page.getByRole('heading', { name: 'Check your inbox' })).toBeVisible();
    await expect(page.getByText('unverified@example.com')).toBeVisible();
    await expect(ui.alert(page)).toContainText('Verify your email');
  });

  test('shows the lockout warning on 429', async ({ page }) => {
    await installAuthMock(page, {
      login: { status: 429, body: { detail: 'Too many attempts. Try again in 15 minutes.' } },
    });
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(ui.alert(page)).toContainText('Account temporarily locked');
    await expect(ui.alert(page)).toContainText('Too many attempts');
  });

  test('shows the server message on an unexpected 500', async ({ page }) => {
    await installAuthMock(page, { login: { status: 500, body: { detail: 'Server on fire' } } });
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(ui.alert(page)).toContainText('Server on fire');
  });

  test('falls back to a generic message when the error body has no detail', async ({ page }) => {
    // 500 with no body → res.json() rejects → toApiError hits its final fallback.
    await installAuthMock(page, { login: { status: 500, body: undefined } });
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(ui.alert(page)).toContainText('Something went wrong. Please try again.');
  });

  test('surfaces a network failure (server unreachable)', async ({ page }) => {
    await page.route('**/auth/login', (route) => route.abort('failed'));
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(ui.alert(page)).toContainText('Could not reach the server');
  });

  test('dismisses the alert with the close button', async ({ page }) => {
    await installAuthMock(page, { login: { status: 401, body: { detail: 'nope' } } });
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill('wrongpass');
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(ui.alert(page)).toBeVisible();
    await page.getByRole('button', { name: 'Dismiss' }).click();
    await expect(ui.alert(page)).toBeHidden();
  });

  test('toggles "Remember me"', async ({ page }) => {
    await installAuthMock(page);
    const remember = page.getByRole('checkbox', { name: 'Remember me' });
    await expect(remember).toBeChecked();
    await page.getByText('Remember me').click();
    await expect(remember).not.toBeChecked();
  });

  test('reveals and hides the password', async ({ page }) => {
    await installAuthMock(page);
    const pw = ui.password(page);
    await pw.fill(strongPassword);
    await expect(pw).toHaveAttribute('type', 'password');
    await page.getByRole('button', { name: 'Show password' }).click();
    await expect(pw).toHaveAttribute('type', 'text');
    await page.getByRole('button', { name: 'Hide password' }).click();
    await expect(pw).toHaveAttribute('type', 'password');
  });
});
