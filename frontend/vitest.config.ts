import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// Test-only config, kept separate from vite.config.ts (the build config) so the
// runner setup never touches product build behaviour. jsdom gives the React
// component tests a DOM; globals:true enables Testing Library's auto-cleanup.
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    globals: true,
    include: ['src/**/*.test.{ts,tsx}'],
    restoreMocks: true,
  },
});
