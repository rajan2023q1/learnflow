# LearnFlow frontend — UI test cases

Generated from Playwright specs. 50 test cases.

## Reset-password link (/reset-password?token=…)

### renders the set-new-password form from the link
- **Automation:** `e2e/auth/email-links.spec.ts:12`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-reset-password-link-reset-password-token
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Open `/reset-password?token=abc123`
  3. Then the "Set a new password" screen is shown

### validates password strength and confirmation
- **Automation:** `e2e/auth/email-links.spec.ts:20`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-reset-password-link-reset-password-token
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Open `/reset-password?token=abc123`
  3. Enter "weak" in the New password field
  4. Enter "different" in the Confirm new password field
  5. Click the "Reset password" button
  6. Then "Use 8+ characters with an uppercase letter, a number, and a symbol." is visible
  7. Then "Passwords don’t match." is visible
  8. Then no request is sent to `/auth/password-reset/confirm`

### resets the password and returns to login
- **Automation:** `e2e/auth/email-links.spec.ts:31`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-reset-password-link-reset-password-token
- **Steps:**
  1. Given `POST /auth/password-reset/confirm` returns HTTP 200
  2. Open `/reset-password?token=abc123`
  3. Enter "<strong password>" in the New password field
  4. Enter "<strong password>" in the Confirm new password field
  5. Click the "Reset password" button
  6. Then the "Welcome to LearnFlow" screen is shown
  7. Then the message "Password updated. Please log in." is shown

### expired link (410) bounces to the forgot screen with a warning
- **Automation:** `e2e/auth/email-links.spec.ts:41`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-reset-password-link-reset-password-token
- **Steps:**
  1. Given `POST /auth/password-reset/confirm` returns HTTP 410
  2. Open `/reset-password?token=expired`
  3. Enter "<strong password>" in the New password field
  4. Enter "<strong password>" in the Confirm new password field
  5. Click the "Reset password" button
  6. Then the "Reset your password" screen is shown
  7. Then the message "This link has expired — request a new one." is shown

### invalid link (400) bounces to the forgot screen with the server message
- **Automation:** `e2e/auth/email-links.spec.ts:51`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-reset-password-link-reset-password-token
- **Steps:**
  1. Given `POST /auth/password-reset/confirm` returns HTTP 400
  2. Open `/reset-password?token=bad`
  3. Enter "<strong password>" in the New password field
  4. Enter "<strong password>" in the Confirm new password field
  5. Click the "Reset password" button
  6. Then the "Reset your password" screen is shown
  7. Then the message "Malformed token" is shown

### maps a 422 to the password fields
- **Automation:** `e2e/auth/email-links.spec.ts:61`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-reset-password-link-reset-password-token
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Open `/reset-password?token=abc123`
  3. Enter "<strong password>" in the New password field
  4. Enter "<strong password>" in the Confirm new password field
  5. Click the "Reset password" button
  6. Then "Too weak server-side" is visible
  7. Then "Mismatch server-side" is visible

### 422 without password fields clears the field errors (defensive fallback)
- **Automation:** `e2e/auth/email-links.spec.ts:79`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-reset-password-link-reset-password-token
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Open `/reset-password?token=abc123`
  3. Enter "<strong password>" in the New password field
  4. Enter "<strong password>" in the Confirm new password field
  5. Click the "Reset password" button
  6. Then the "Set a new password" screen is shown
  7. Then no such element is present

### shows a generic alert on an unexpected error
- **Automation:** `e2e/auth/email-links.spec.ts:93`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-reset-password-link-reset-password-token
- **Steps:**
  1. Given `POST /auth/password-reset/confirm` returns HTTP 500
  2. Open `/reset-password?token=abc123`
  3. Enter "<strong password>" in the New password field
  4. Enter "<strong password>" in the Confirm new password field
  5. Click the "Reset password" button
  6. Then the message "kaboom" is shown

## Verify-email link (/verify-email?token=…)

### verifies successfully then shows the login success alert
- **Automation:** `e2e/auth/email-links.spec.ts:104`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-verify-email-link-verify-email-token
- **Steps:**
  1. Given `POST /auth/verify-email` returns HTTP 200
  2. Open `/verify-email?token=goodtoken`
  3. Then the "Welcome to LearnFlow" screen is shown
  4. Then the message "Email verified — you can log in now." is shown

### shows the error message when verification fails
- **Automation:** `e2e/auth/email-links.spec.ts:111`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-verify-email-link-verify-email-token
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Open `/verify-email?token=badtoken`
  3. Then the "Welcome to LearnFlow" screen is shown
  4. Then the message "This verification link is invalid or has expired." is shown

## Forgot password

### validates the email before sending
- **Automation:** `e2e/auth/forgot-and-verify.spec.ts:16`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-forgot-password
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Enter "user@example" in the Email address field
  3. Click the "Send reset link" button
  4. Then "Enter a valid email address." is visible
  5. Then no request is sent to `/auth/password-reset/request`

### sends the reset link and shows the confirmation (204 no-content)
- **Automation:** `e2e/auth/forgot-and-verify.spec.ts:24`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-forgot-password
- **Steps:**
  1. Given `POST /auth/password-reset/request` returns HTTP 204
  2. Enter "you@example.com" in the Email address field
  3. Click the "Send reset link" button
  4. Then the "Check your inbox" screen is shown
  5. Then "you@example.com" is visible
  6. Then "The link expires in 1 hour." is visible

### surfaces a server error
- **Automation:** `e2e/auth/forgot-and-verify.spec.ts:34`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-forgot-password
- **Steps:**
  1. Given `POST /auth/password-reset/request` returns HTTP 500
  2. Enter "you@example.com" in the Email address field
  3. Click the "Send reset link" button
  4. Then the message "mailer down" is shown

### returns to login from the confirmation screen
- **Automation:** `e2e/auth/forgot-and-verify.spec.ts:41`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-forgot-password
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Enter "you@example.com" in the Email address field
  3. Click the "Send reset link" button
  4. Click the "Back to log in" button
  5. Then the "Welcome to LearnFlow" screen is shown

### returns to login via the back link on the request form
- **Automation:** `e2e/auth/forgot-and-verify.spec.ts:49`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-forgot-password
- **Steps:**
  1. Click the "Back to log in" link
  2. Then the "Welcome to LearnFlow" screen is shown

## Email verification screen

### resends the verification email successfully
- **Automation:** `e2e/auth/forgot-and-verify.spec.ts:70`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-email-verification
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Click the "Resend verification email" button
  3. Then the message "Verification email re-sent." is shown

### shows an error if the resend fails
- **Automation:** `e2e/auth/forgot-and-verify.spec.ts:80`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-email-verification
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Click the "Resend verification email" button
  3. Then the message "Please wait before requesting again." is shown

### returns to login from the verify screen
- **Automation:** `e2e/auth/forgot-and-verify.spec.ts:89`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-email-verification
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Click the "Back to log in" link
  3. Then the "Welcome to LearnFlow" screen is shown

## Login screen

### renders the login form by default
- **Automation:** `e2e/auth/login.spec.ts:15`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Then the "Welcome to LearnFlow" screen is shown
  2. Then the Email address field is visible
  3. Then the Password field is visible
  4. Then the expected element is visible
  5. Then the checkbox is checked

### rejects invalid email and empty password client-side (no API call)
- **Automation:** `e2e/auth/login.spec.ts:23`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Enter "user@example" in the Email address field
  3. Click the "Log in" button
  4. Then "Enter a valid email address." is visible
  5. Then "Enter your password." is visible
  6. Then no request is sent to `/auth/login`

### clears the field error as the user types
- **Automation:** `e2e/auth/login.spec.ts:34`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Click the "Log in" button
  3. Then "Enter a valid email address." is visible
  4. Enter "you@example.com" in the Email address field
  5. Then "Enter a valid email address." is no longer shown

### logs in successfully and shows the welcome alert
- **Automation:** `e2e/auth/login.spec.ts:42`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Enter "you@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Click the "Log in" button
  5. Then the message "Welcome back" is shown
  6. Then the message "You" is shown

### shows a generic message on 401
- **Automation:** `e2e/auth/login.spec.ts:51`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given `POST /auth/login` returns HTTP 401
  2. Enter "you@example.com" in the Email address field
  3. Enter "wrongpass" in the Password field
  4. Click the "Log in" button
  5. Then the message "Invalid email or password." is shown

### routes an unverified (403) account to the verify screen
- **Automation:** `e2e/auth/login.spec.ts:59`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Enter "unverified@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Click the "Log in" button
  5. Then the "Check your inbox" screen is shown
  6. Then "unverified@example.com" is visible
  7. Then the message "Verify your email" is shown

### shows the lockout warning on 429
- **Automation:** `e2e/auth/login.spec.ts:71`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Enter "you@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Click the "Log in" button
  5. Then the message "Account temporarily locked" is shown
  6. Then the message "Too many attempts" is shown

### shows the server message on an unexpected 500
- **Automation:** `e2e/auth/login.spec.ts:82`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given `POST /auth/login` returns HTTP 500
  2. Enter "you@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Click the "Log in" button
  5. Then the message "Server on fire" is shown

### falls back to a generic message when the error body has no detail
- **Automation:** `e2e/auth/login.spec.ts:90`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given `POST /auth/login` returns HTTP 500
  2. Enter "you@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Click the "Log in" button
  5. Then the message "Something went wrong. Please try again." is shown

### surfaces a network failure (server unreachable)
- **Automation:** `e2e/auth/login.spec.ts:99`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given the auth request fails at the network layer
  2. Enter "you@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Click the "Log in" button
  5. Then the message "Could not reach the server" is shown

### dismisses the alert with the close button
- **Automation:** `e2e/auth/login.spec.ts:107`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given `POST /auth/login` returns HTTP 401
  2. Enter "you@example.com" in the Email address field
  3. Enter "wrongpass" in the Password field
  4. Click the "Log in" button
  5. Then the alert field is visible
  6. Click the "Dismiss" button
  7. Then the element is hidden

### toggles "Remember me"
- **Automation:** `e2e/auth/login.spec.ts:117`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Then the checkbox is checked
  3. Click "Remember me"
  4. Then the checkbox is unchecked

### reveals and hides the password
- **Automation:** `e2e/auth/login.spec.ts:125`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-login
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Then its type attribute is "password"
  3. Click the "Show password" button
  4. Then its type attribute is "text"
  5. Click the "Hide password" button
  6. Then its type attribute is "password"

## Register screen

### navigates from login and back
- **Automation:** `e2e/auth/register.spec.ts:17`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-register
- **Steps:**
  1. Click the "Log in" link
  2. Then the "Welcome to LearnFlow" screen is shown

### rejects a weak password, mismatched confirm, and bad email
- **Automation:** `e2e/auth/register.spec.ts:22`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-register
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Enter "user@example" in the Email address field
  3. Enter "weak" in the Password field
  4. Enter "different" in the Confirm password field
  5. Click the "Create account" button
  6. Then "Enter a valid email address." is visible
  7. Then "Use 8+ characters with an uppercase letter, a number, and a symbol." is visible
  8. Then "Passwords don’t match." is visible
  9. Then no request is sent to `/auth/register`

### shows the strength meter as the password improves
- **Automation:** `e2e/auth/register.spec.ts:34`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-register
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Enter "a" in the Password field
  3. Then "Too weak" is visible
  4. Enter "Password" in the Password field
  5. Then "Fair" is visible
  6. Enter "<strong password>" in the Password field
  7. Then "Strong" is visible

### auto-verified account (dev) goes straight to login
- **Automation:** `e2e/auth/register.spec.ts:44`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-register
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Enter "you@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Enter "<strong password>" in the Confirm password field
  5. Click the "Create account" button
  6. Then the "Welcome to LearnFlow" screen is shown
  7. Then the message "Account created — you can log in now." is shown

### unverified account lands on the verify screen
- **Automation:** `e2e/auth/register.spec.ts:56`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-register
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Enter "newbie@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Enter "<strong password>" in the Confirm password field
  5. Click the "Create account" button
  6. Then the "Check your inbox" screen is shown
  7. Then "newbie@example.com" is visible

### maps 409 duplicate email to an inline field error
- **Automation:** `e2e/auth/register.spec.ts:66`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-register
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Enter "taken@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Enter "<strong password>" in the Confirm password field
  5. Click the "Create account" button
  6. Then "An account with this email already exists." is visible

### maps 422 validation errors to their fields
- **Automation:** `e2e/auth/register.spec.ts:77`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-register
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Enter "you@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Enter "<strong password>" in the Confirm password field
  5. Click the "Create account" button
  6. Then "invalid email" is visible
  7. Then "Password too common" is visible
  8. Then "Passwords do not match" is visible

### shows a form-level alert for a 422 with no recognised field
- **Automation:** `e2e/auth/register.spec.ts:97`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-register
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Enter "you@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Enter "<strong password>" in the Confirm password field
  5. Click the "Create account" button
  6. Then the message "Captcha failed" is shown

### handles a 422 whose detail items carry no loc/msg
- **Automation:** `e2e/auth/register.spec.ts:108`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-register
- **Steps:**
  1. Given `POST /auth/register` returns HTTP 422
  2. Enter "you@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Enter "<strong password>" in the Confirm password field
  5. Click the "Create account" button
  6. Then the message "Please check the form and try again." is shown

### shows a generic alert on an unexpected error
- **Automation:** `e2e/auth/register.spec.ts:119`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-register
- **Steps:**
  1. Given `POST /auth/register` returns HTTP 500
  2. Enter "you@example.com" in the Email address field
  3. Enter "<strong password>" in the Password field
  4. Enter "<strong password>" in the Confirm password field
  5. Click the "Create account" button
  6. Then the message "boom" is shown

## Silent token refresh

### re-schedules after a successful silent refresh
- **Automation:** `e2e/auth/session-refresh.spec.ts:23`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-silent-token-refresh
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Then no such element is present

### ends the session and returns to login when refresh fails
- **Automation:** `e2e/auth/session-refresh.spec.ts:34`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-silent-token-refresh
- **Steps:**
  1. Given the auth API is stubbed for this case
  2. Then the message "Your session expired. Please log in again." is shown
  3. Then the "Welcome to LearnFlow" screen is shown

## DS component gallery

### renders the full Button matrix
- **Automation:** `e2e/ds/gallery.spec.ts:21`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-ds-component-gallery
- **Steps:**
  1. Then the expected element is visible
  2. Then the expected element is visible
  3. Then the expected element is visible

### fires the press/hover transform handlers on an enabled button
- **Automation:** `e2e/ds/gallery.spec.ts:33`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-ds-component-gallery
- **Steps:**
  1. Press the button (mousedown)
  2. Then the expected element is visible

### a disabled button ignores a press
- **Automation:** `e2e/ds/gallery.spec.ts:41`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-ds-component-gallery
- **Steps:**
  1. Press the button (mousedown)

### renders Input helper/disabled/no-label variants
- **Automation:** `e2e/ds/gallery.spec.ts:49`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-ds-component-gallery
- **Steps:**
  1. Then "We" is visible
  2. Then "No label here" is visible

### renders Checkbox and Alert variants
- **Automation:** `e2e/ds/gallery.spec.ts:55`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-ds-component-gallery
- **Steps:**
  1. Then "Disabled box" is visible
  2. Then "Rich label node" is visible
  3. Then "Title only" is visible
  4. Then "fallback tone body" is visible
  5. Then the expected element is visible
  6. Then the expected element is visible
  7. Then the expected element is visible

### renders all Logo variants (full + mark, inverse + not)
- **Automation:** `e2e/ds/gallery.spec.ts:67`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-ds-component-gallery
- **Steps:**

### drives the unused auth-client methods (me / logout / getAccessToken)
- **Automation:** `e2e/ds/gallery.spec.ts:71`
- **Labels:** playwright, e2e, frontend, uc1-auth, screen-ds-component-gallery
- **Steps:**
  1. Given the auth API returns its default success responses
  2. Click element [call-me]
  3. Then the message "token:harness-token" is shown
  4. Then the message "you@example.com" is shown
  5. Click element [call-logout]
  6. Then the message "Logged out." is shown

