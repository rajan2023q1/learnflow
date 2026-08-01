import { test, expect } from '../support/fixtures';
import { installAuthMock, strongPassword, validationBody } from '../support/mockApi';
import { ui } from '../support/selectors';

/**
 * Screens reached by landing on an emailed link:
 *  • /reset-password?token=… → "Set a new password" form
 *  • /verify-email?token=…   → auto-verify, then bounce to login
 * The mock is installed before goto so the on-mount API calls are intercepted.
 */
test.describe('Reset-password link (/reset-password?token=…)', () => {
  test('renders the set-new-password form from the link', async ({ page }) => {
    await installAuthMock(page);
    await page.goto('/reset-password?token=abc123');
    await expect(page.getByRole('heading', { name: 'Set a new password' })).toBeVisible();
    // URL is cleaned back to '/'.
    await expect.poll(() => new URL(page.url()).pathname).toBe('/');
  });

  test('validates password strength and confirmation', async ({ page }) => {
    const mock = await installAuthMock(page);
    await page.goto('/reset-password?token=abc123');
    await ui.newPassword(page).fill('weak');
    await ui.confirmNewPassword(page).fill('different');
    await page.getByRole('button', { name: 'Reset password' }).click();
    await expect(page.getByText('Use 8+ characters with an uppercase letter, a number, and a symbol.')).toBeVisible();
    await expect(page.getByText('Passwords don’t match.')).toBeVisible();
    expect(mock.count('password-reset/confirm')).toBe(0);
  });

  test('resets the password and returns to login', async ({ page }) => {
    await installAuthMock(page, { 'password-reset/confirm': { status: 200, body: { message: 'done' } } });
    await page.goto('/reset-password?token=abc123');
    await ui.newPassword(page).fill(strongPassword);
    await ui.confirmNewPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Reset password' }).click();
    await expect(page.getByRole('heading', { name: 'Welcome to LearnFlow' })).toBeVisible();
    await expect(ui.alert(page)).toContainText('Password updated. Please log in.');
  });

  test('expired link (410) bounces to the forgot screen with a warning', async ({ page }) => {
    await installAuthMock(page, { 'password-reset/confirm': { status: 410, body: { detail: 'expired' } } });
    await page.goto('/reset-password?token=expired');
    await ui.newPassword(page).fill(strongPassword);
    await ui.confirmNewPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Reset password' }).click();
    await expect(page.getByRole('heading', { name: 'Reset your password' })).toBeVisible();
    await expect(ui.alert(page)).toContainText('This link has expired — request a new one.');
  });

  test('invalid link (400) bounces to the forgot screen with the server message', async ({ page }) => {
    await installAuthMock(page, { 'password-reset/confirm': { status: 400, body: { detail: 'Malformed token' } } });
    await page.goto('/reset-password?token=bad');
    await ui.newPassword(page).fill(strongPassword);
    await ui.confirmNewPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Reset password' }).click();
    await expect(page.getByRole('heading', { name: 'Reset your password' })).toBeVisible();
    await expect(ui.alert(page)).toContainText('Malformed token');
  });

  test('maps a 422 to the password fields', async ({ page }) => {
    await installAuthMock(page, {
      'password-reset/confirm': {
        status: 422,
        body: validationBody([
          { field: 'password', msg: 'Too weak server-side' },
          { field: 'confirm_password', msg: 'Mismatch server-side' },
        ]),
      },
    });
    await page.goto('/reset-password?token=abc123');
    await ui.newPassword(page).fill(strongPassword);
    await ui.confirmNewPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Reset password' }).click();
    await expect(page.getByText('Too weak server-side')).toBeVisible();
    await expect(page.getByText('Mismatch server-side')).toBeVisible();
  });

  test('422 without password fields clears the field errors (defensive fallback)', async ({ page }) => {
    // fieldErrors has neither `password` nor `confirm_password`, so the app's
    // `?? ''` fallbacks are taken; the form stays put with no error surfaced.
    await installAuthMock(page, {
      'password-reset/confirm': { status: 422, body: validationBody([{ field: 'token', msg: 'bad token' }]) },
    });
    await page.goto('/reset-password?token=abc123');
    await ui.newPassword(page).fill(strongPassword);
    await ui.confirmNewPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Reset password' }).click();
    await expect(page.getByRole('heading', { name: 'Set a new password' })).toBeVisible();
    await expect(ui.alert(page)).toHaveCount(0);
  });

  test('shows a generic alert on an unexpected error', async ({ page }) => {
    await installAuthMock(page, { 'password-reset/confirm': { status: 500, body: { detail: 'kaboom' } } });
    await page.goto('/reset-password?token=abc123');
    await ui.newPassword(page).fill(strongPassword);
    await ui.confirmNewPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Reset password' }).click();
    await expect(ui.alert(page)).toContainText('kaboom');
  });
});

test.describe('Verify-email link (/verify-email?token=…)', () => {
  test('verifies successfully then shows the login success alert', async ({ page }) => {
    await installAuthMock(page, { 'verify-email': { status: 200, body: { message: 'ok' } } });
    await page.goto('/verify-email?token=goodtoken');
    await expect(page.getByRole('heading', { name: 'Welcome to LearnFlow' })).toBeVisible();
    await expect(ui.alert(page)).toContainText('Email verified — you can log in now.');
  });

  test('shows the error message when verification fails', async ({ page }) => {
    await installAuthMock(page, {
      'verify-email': { status: 400, body: { detail: 'This verification link is invalid or has expired.' } },
    });
    await page.goto('/verify-email?token=badtoken');
    await expect(page.getByRole('heading', { name: 'Welcome to LearnFlow' })).toBeVisible();
    await expect(ui.alert(page)).toContainText('This verification link is invalid or has expired.');
  });
});
