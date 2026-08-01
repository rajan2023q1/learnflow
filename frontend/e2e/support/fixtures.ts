import { test as base, expect } from '@playwright/test';
import { addCoverageReport } from 'monocart-reporter';

/**
 * Test fixture that collects V8 JS coverage for every spec and feeds it to
 * monocart-reporter. Coverage is a Chromium/CDP feature, so it is skipped on
 * other browsers (the suite only configures Chromium). `resetOnNavigation:
 * false` keeps coverage accumulating across the in-page navigations some specs
 * perform (e.g. landing on `/verify-email?token=…`).
 */
export const test = base.extend<{ autoCoverage: void }>({
  autoCoverage: [
    async ({ page, browserName }, use) => {
      // Coverage needs Chromium/CDP and only maps meaningfully against the local
      // dev server; a deployed (E2E_BASE_URL) run serves minified assets, so skip.
      const canCover = browserName === 'chromium' && !process.env.E2E_BASE_URL;
      if (canCover) {
        await page.coverage.startJSCoverage({ resetOnNavigation: false });
      }
      await use();
      if (canCover) {
        const coverage = await page.coverage.stopJSCoverage();
        await addCoverageReport(coverage, test.info());
      }
    },
    { auto: true },
  ],
});

export { expect };
