import { test, expect } from '../support/fixtures';
import { installAuthMock, strongPassword } from '../support/mockApi';
import { ui } from '../support/selectors';

/**
 * Silent-refresh scheduling (AC-005-02) in src/api/auth.ts. Logging in with a
 * tiny `expires_in` makes `scheduleRefresh` fire on its 5s floor, so both the
 * success (re-schedule) and failure (session-ended) branches of the timer are
 * exercised through the real UI. These two specs deliberately wait on the timer,
 * so they get a longer budget.
 */
test.describe('Silent token refresh', () => {
  test.setTimeout(30_000);

  async function login(page: import('@playwright/test').Page) {
    await page.goto('/');
    await ui.email(page).fill('you@example.com');
    await ui.password(page).fill(strongPassword);
    await page.getByRole('button', { name: 'Log in' }).click();
    await expect(ui.alert(page)).toContainText('Welcome back');
  }

  test('re-schedules after a successful silent refresh', async ({ page }) => {
    const mock = await installAuthMock(page, {
      login: { status: 200, body: { access_token: 't1', token_type: 'bearer', expires_in: 61 } },
      refresh: { status: 200, body: { access_token: 't2', token_type: 'bearer', expires_in: 900 } },
    });
    await login(page);
    await expect.poll(() => mock.count('refresh'), { timeout: 12_000 }).toBeGreaterThanOrEqual(1);
    // Session stays alive — no "session expired" notice.
    await expect(page.getByText('Your session expired.')).toHaveCount(0);
  });

  test('ends the session and returns to login when refresh fails', async ({ page }) => {
    await installAuthMock(page, {
      login: { status: 200, body: { access_token: 't1', token_type: 'bearer', expires_in: 61 } },
      refresh: { status: 401, body: { detail: 'refresh token expired' } },
    });
    await login(page);
    await expect(ui.alert(page)).toContainText('Your session expired. Please log in again.', { timeout: 12_000 });
    await expect(page.getByRole('heading', { name: 'Welcome to LearnFlow' })).toBeVisible();
  });
});
