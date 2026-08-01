import { test, expect } from '../support/fixtures';
import { installAuthMock, strongPassword } from '../support/mockApi';
import { ui } from '../support/selectors';

/**
 * Forgot-password request flow, the "reset link sent" confirmation, and the
 * post-registration email-verification screen (resend + navigation).
 */
test.describe('Forgot password', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await page.getByRole('link', { name: 'Forgot password?' }).click();
    await expect(page.getByRole('heading', { name: 'Reset your password' })).toBeVisible();
  });

  test('validates the email before sending', async ({ page }) => {
    const mock = await installAuthMock(page);
    await ui.email(page).fill('user@example');
    await page.getByRole('button', { name: 'Send reset link' }).click();
    await expect(page.getByText('Enter a valid email address.')).toBeVisible();
    expect(mock.count('password-reset/request')).toBe(0);
  });

  test('sends the reset link and shows the confirmation (204 no-content)', async ({ page }) => {
    // 204 exercises the request() no-content branch (res.status === 204 → null).
    await installAuthMock(page, { 'password-reset/request': { status: 204 } });
    await ui.email(page).fill('you@example.com');
    await page.getByRole('button', { name: 'Send reset link' }).click();
    await expect(page.getByRole('heading', { name: 'Check your inbox' })).toBeVisible();
    await expect(page.getByText('you@example.com')).toBeVisible();
    await expect(page.getByText('The link expires in 1 hour.')).toBeVisible();
  });

  test('surfaces a server error', async ({ page }) => {
    await installAuthMock(page, { 'password-reset/request': { status: 500, body: { detail: 'mailer down' } } });
    await ui.email(page).fill('you@example.com');
    await page.getByRole('button', { name: 'Send reset link' }).click();
    await expect(ui.alert(page)).toContainText('mailer down');
  });

  test('returns to login from the confirmation screen', async ({ page }) => {
    await installAuthMock(page);
    await ui.email(page).fill('you@example.com');
    await page.getByRole('button', { name: 'Send reset link' }).click();
    await page.getByRole('button', { name: 'Back to log in' }).click();
    await expect(page.getByRole('heading', { name: 'Welcome to LearnFlow' })).toBeVisible();
  });

  test('returns to login via the back link on the request form', async ({ page }) => {
    await page.getByRole('link', { name: 'Back to log in' }).click();
    await expect(page.getByRole('heading', { name: 'Welcome to LearnFlow' })).toBeVisible();
  });
});

test.describe('Email verification screen', () => {
  // Reached by registering an account that still needs verification.
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await page.getByRole('link', { name: 'Create an account' }).click();
  });

  async function register(page: import('@playwright/test').Page) {
    await ui.email(page).fill('newbie@example.com');
    await ui.password(page).fill(strongPassword);
    await ui.confirmPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page.getByRole('heading', { name: 'Check your inbox' })).toBeVisible();
  }

  test('resends the verification email successfully', async ({ page }) => {
    const mock = await installAuthMock(page, {
      'verify-email/resend': { status: 200, body: { message: 'Verification email re-sent.' } },
    });
    await register(page);
    await page.getByRole('button', { name: 'Resend verification email' }).click();
    await expect(ui.alert(page)).toContainText('Verification email re-sent.');
    expect(mock.count('verify-email/resend')).toBe(1);
  });

  test('shows an error if the resend fails', async ({ page }) => {
    await installAuthMock(page, {
      'verify-email/resend': { status: 429, body: { detail: 'Please wait before requesting again.' } },
    });
    await register(page);
    await page.getByRole('button', { name: 'Resend verification email' }).click();
    await expect(ui.alert(page)).toContainText('Please wait before requesting again.');
  });

  test('returns to login from the verify screen', async ({ page }) => {
    await installAuthMock(page);
    await register(page);
    await page.getByRole('link', { name: 'Back to log in' }).click();
    await expect(page.getByRole('heading', { name: 'Welcome to LearnFlow' })).toBeVisible();
  });
});
