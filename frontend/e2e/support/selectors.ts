import type { Page } from '@playwright/test';

/**
 * Accessible-name locators for the auth forms. Required fields render the label
 * as `"<label> *"` (an asterisk span), so the exact accessible name is e.g.
 * `"Password*"`. Anchored regexes match that while still distinguishing
 * "Password" from "Confirm password" / "New password".
 */
export const ui = {
  email: (p: Page) => p.getByLabel(/^Email address/),
  password: (p: Page) => p.getByLabel(/^Password/),
  confirmPassword: (p: Page) => p.getByLabel(/^Confirm password/),
  newPassword: (p: Page) => p.getByLabel(/^New password/),
  confirmNewPassword: (p: Page) => p.getByLabel(/^Confirm new password/),
  alert: (p: Page) => p.getByRole('alert'),
  submit: (p: Page, name: string | RegExp) => p.getByRole('button', { name }),
};
