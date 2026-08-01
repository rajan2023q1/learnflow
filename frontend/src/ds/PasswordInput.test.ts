// Negative tests for the client-side password strength gate.
// Traces to docs/test-plans/auth-frontend-negative-tests.md.
import { describe, expect, it } from 'vitest';
import { scorePassword } from './PasswordInput';

describe('scorePassword (client password policy, AC-001-03)', () => {
  it('scores an empty password as 0', () => {
    // NEG-AUTH-FE-001
    expect(scorePassword('')).toBe(0);
    expect(scorePassword()).toBe(0);
  });

  it.each([
    ['password', 1], // length only
    ['Password', 2], // + uppercase
    ['Password1', 3], // + digit, still no special
    ['short1!', 2], // 7 chars (fails length) + digit + special
  ])('scores %s below the required 4', (pw, expected) => {
    // NEG-AUTH-FE-002 — non-compliant inputs never reach the register gate (< 4).
    expect(scorePassword(pw)).toBe(expected);
    expect(scorePassword(pw)).toBeLessThan(4);
  });

  it('reaches 4 only when all four rules are met', () => {
    // NEG-AUTH-FE-003 — baseline: the exact boundary the register form requires.
    expect(scorePassword('Str0ng!Pass')).toBe(4);
  });
});
