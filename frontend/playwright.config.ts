import { defineConfig, devices } from '@playwright/test';

/**
 * Playwright configuration for the LearnFlow frontend UI suite.
 *
 * Two run modes, selected by the E2E_BASE_URL env var:
 *
 *  • Local (default) — starts a Vite dev server on :5187 and measures V8
 *    coverage against src/** via monocart-reporter.
 *  • Deployed — set E2E_BASE_URL to a running frontend (e.g. the Cloud Run
 *    service). No dev server is started and coverage is disabled, because the
 *    production build is minified with no src source maps. The DS gallery specs
 *    self-skip (their harness is only served by the dev server).
 *
 * In both modes the API is stubbed per-test via installAuthMock, so the error
 * mappings (401/403/429/410/422/…) stay deterministic and no backend is needed.
 */
const deployedBaseURL = process.env.E2E_BASE_URL;
const isDeployed = !!deployedBaseURL;
const baseURL = deployedBaseURL ?? 'http://localhost:5187';

const reporter: NonNullable<Parameters<typeof defineConfig>[0]['reporter']> = isDeployed
  ? [['list'], ['html', { outputFolder: 'playwright-report', open: 'never' }]]
  : [
      ['list'],
      [
        'monocart-reporter',
        {
          name: 'LearnFlow Frontend — UI + Coverage',
          outputFile: './playwright-report/index.html',
          coverage: {
            entryFilter: (entry: { url: string }) =>
              entry.url.includes('/src/') && !entry.url.includes('/styles/'),
            sourceFilter: (sourcePath: string) =>
              /\.(t|j)sx?$/.test(sourcePath) && !sourcePath.includes('.test.'),
            reports: [
              ['v8'],
              ['console-summary'],
              ['lcovonly', { file: 'lcov.info' }],
              ['json', { file: 'coverage.json' }],
            ],
          },
        },
      ],
    ];

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  // The deployed service adds real network latency/variance, so allow retries.
  retries: isDeployed ? 2 : process.env.CI ? 1 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter,
  use: {
    baseURL,
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  // Local mode owns a fresh Vite dev server on a dedicated port (:5187,
  // --strictPort) so it never reuses an unrelated service on Vite's default
  // :5173. Deployed mode targets E2E_BASE_URL directly and starts nothing.
  webServer: isDeployed
    ? undefined
    : {
        command: 'npm run dev -- --port 5187 --strictPort',
        url: 'http://localhost:5187',
        reuseExistingServer: false,
        timeout: 120_000,
      },
});
