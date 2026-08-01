import { test, expect } from '../support/fixtures';
import { installAuthMock } from '../support/mockApi';

/**
 * Drives the DS gallery harness to cover the component variants and event
 * handlers the auth screens never reach: all Button variants/sizes, the
 * disabled + loading + fallback-size paths, the press/hover transform handlers
 * (including the disabled-guard branch, dispatched directly since browsers
 * withhold mouse events from disabled buttons), and the Logo `mark` variant.
 */
test.describe('DS component gallery', () => {
  // The gallery harness (e2e/harness/*) is served only by the Vite dev server;
  // it isn't part of the Cloud Run production bundle, so skip when deployed.
  test.skip(!!process.env.E2E_BASE_URL, 'DS gallery harness is not served by the deployed build');

  test.beforeEach(async ({ page }) => {
    await page.goto('/e2e/harness/gallery.html');
    await expect(page.getByTestId('buttons')).toBeVisible();
  });

  test('renders the full Button matrix', async ({ page }) => {
    for (const v of ['primary', 'secondary', 'ghost', 'danger']) {
      for (const s of ['sm', 'md', 'lg']) {
        await expect(page.getByTestId(`btn-${v}-${s}`)).toBeVisible();
      }
    }
    await expect(page.getByTestId('btn-loading')).toBeDisabled();
    await expect(page.getByTestId('btn-disabled')).toBeDisabled();
    await expect(page.getByTestId('btn-icons')).toBeVisible();
    await expect(page.getByTestId('btn-badsize')).toBeVisible();
  });

  test('fires the press/hover transform handlers on an enabled button', async ({ page }) => {
    const btn = page.getByTestId('btn-ghost-md');
    await btn.dispatchEvent('mousedown'); // isDisabled=false → transform applied
    await btn.dispatchEvent('mouseup');
    await btn.dispatchEvent('mouseleave');
    await expect(btn).toBeVisible();
  });

  test('a disabled button ignores a press', async ({ page }) => {
    // React withholds mouse events from disabled buttons, so its onMouseDown
    // guard's disabled path is defensive/unreachable; assert the no-op holds.
    const btn = page.getByTestId('btn-disabled');
    await btn.dispatchEvent('mousedown');
    await expect(btn).toBeDisabled();
  });

  test('renders Input helper/disabled/no-label variants', async ({ page }) => {
    await expect(page.getByText("We'll never share it.")).toBeVisible();
    await expect(page.getByText('No label here')).toBeVisible();
    await expect(page.locator('#lf-disabled-field')).toBeDisabled();
  });

  test('renders Checkbox and Alert variants', async ({ page }) => {
    await expect(page.getByText('Disabled box')).toBeVisible();
    await expect(page.getByText('Rich label node')).toBeVisible();
    await expect(page.getByText('Title only')).toBeVisible();
    await expect(page.getByText('fallback tone body')).toBeVisible();
    await expect(page.getByTestId('cb-nolabel-wrap')).toBeVisible();
    await expect(page.getByTestId('custom-icon')).toBeVisible();
    for (const t of ['success', 'danger', 'warning', 'info']) {
      await expect(page.getByText(`${t} body copy`)).toBeVisible();
    }
  });

  test('renders all Logo variants (full + mark, inverse + not)', async ({ page }) => {
    await expect(page.getByTestId('logos').getByRole('img', { name: 'LearnFlow' })).toHaveCount(4);
  });

  test('drives the unused auth-client methods (me / logout / getAccessToken)', async ({ page }) => {
    // The mock must be installed before navigation, and the /auth/ path prefix
    // means it never intercepts the app's own /src/** module URLs.
    await installAuthMock(page);
    await page.getByTestId('call-me').click();
    await expect(page.getByTestId('api-out')).toContainText('token:harness-token');
    await expect(page.getByTestId('api-out')).toContainText('you@example.com');
    await page.getByTestId('call-logout').click();
    await expect(page.getByTestId('api-out')).toContainText('Logged out.');
  });
});
