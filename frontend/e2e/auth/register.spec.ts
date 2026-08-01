import { test, expect } from '../support/fixtures';
import { installAuthMock, strongPassword, validationBody } from '../support/mockApi';
import { ui } from '../support/selectors';

/**
 * UC-1 registration screen: client validation (email regex, password strength,
 * confirm match), the strength meter, both success shapes (auto-verified vs
 * needs-verification), and the 409 / 422 / other error mappings.
 */
test.describe('Register screen', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await page.getByRole('link', { name: 'Create an account' }).click();
    await expect(page.getByRole('heading', { name: 'Create your account' })).toBeVisible();
  });

  test('navigates from login and back', async ({ page }) => {
    await page.getByRole('link', { name: 'Log in' }).click();
    await expect(page.getByRole('heading', { name: 'Welcome to LearnFlow' })).toBeVisible();
  });

  test('rejects a weak password, mismatched confirm, and bad email', async ({ page }) => {
    const mock = await installAuthMock(page);
    await ui.email(page).fill('user@example'); // native-valid, app-invalid
    await ui.password(page).fill('weak');
    await ui.confirmPassword(page).fill('different');
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page.getByText('Enter a valid email address.')).toBeVisible();
    await expect(page.getByText('Use 8+ characters with an uppercase letter, a number, and a symbol.')).toBeVisible();
    await expect(page.getByText('Passwords don’t match.')).toBeVisible();
    expect(mock.count('register')).toBe(0);
  });

  test('shows the strength meter as the password improves', async ({ page }) => {
    await installAuthMock(page);
    await ui.password(page).fill('a');
    await expect(page.getByText('Too weak')).toBeVisible();
    await ui.password(page).fill('Password'); // length + uppercase → score 2
    await expect(page.getByText('Fair')).toBeVisible();
    await ui.password(page).fill(strongPassword); // all four rules → score 4
    await expect(page.getByText('Strong')).toBeVisible();
  });

  test('auto-verified account (dev) goes straight to login', async ({ page }) => {
    await installAuthMock(page, {
      register: { status: 201, body: { message: 'ok', email_verified: true } },
    });
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await ui.confirmPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page.getByRole('heading', { name: 'Welcome to LearnFlow' })).toBeVisible();
    await expect(ui.alert(page)).toContainText('Account created — you can log in now.');
  });

  test('unverified account lands on the verify screen', async ({ page }) => {
    await installAuthMock(page); // default register → email_verified:false
    await ui.email(page).fill('newbie@example.com');
    await ui.password(page).fill(strongPassword);
    await ui.confirmPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page.getByRole('heading', { name: 'Check your inbox' })).toBeVisible();
    await expect(page.getByText('newbie@example.com')).toBeVisible();
  });

  test('maps 409 duplicate email to an inline field error', async ({ page }) => {
    await installAuthMock(page, {
      register: { status: 409, body: { detail: 'An account with this email already exists.' } },
    });
    await ui.email(page).fill('taken@example.com');
    await ui.password(page).fill(strongPassword);
    await ui.confirmPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page.getByText('An account with this email already exists.')).toBeVisible();
  });

  test('maps 422 validation errors to their fields', async ({ page }) => {
    await installAuthMock(page, {
      register: {
        status: 422,
        body: validationBody([
          { field: 'email', msg: 'Value error, invalid email' },
          { field: 'password', msg: 'Password too common' },
          { field: 'confirm_password', msg: 'Passwords do not match' },
        ]),
      },
    });
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await ui.confirmPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(page.getByText('invalid email')).toBeVisible(); // "Value error," is stripped
    await expect(page.getByText('Password too common')).toBeVisible();
    await expect(page.getByText('Passwords do not match')).toBeVisible();
  });

  test('shows a form-level alert for a 422 with no recognised field', async ({ page }) => {
    await installAuthMock(page, {
      register: { status: 422, body: validationBody([{ field: 'captcha', msg: 'Captcha failed' }]) },
    });
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await ui.confirmPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(ui.alert(page)).toContainText('Captcha failed');
  });

  test('handles a 422 whose detail items carry no loc/msg', async ({ page }) => {
    // Exercises toApiError's defensive fallbacks: `item.loc ?? []`,
    // empty-loc field, `item.msg ?? ''`, and `first || <generic>`.
    await installAuthMock(page, { register: { status: 422, body: { detail: [{}] } } });
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await ui.confirmPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(ui.alert(page)).toContainText('Please check the form and try again.');
  });

  test('shows a generic alert on an unexpected error', async ({ page }) => {
    await installAuthMock(page, { register: { status: 500, body: { detail: 'boom' } } });
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await ui.confirmPassword(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Create account' }).click();
    await expect(ui.alert(page)).toContainText('boom');
  });
});
