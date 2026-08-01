/**
 * Design-system gallery — a TEST-ONLY harness (never bundled into the product;
 * it lives under /e2e and is excluded from coverage source). It renders every
 * `src/ds/*` variant and prop combination the auth screens don't exercise, so
 * the component library can be driven to full coverage by gallery.spec.ts.
 */
import { StrictMode, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { authApi, getAccessToken, setAccessToken } from '../../src/api/auth';
import { Alert } from '../../src/ds/Alert';
import { Button } from '../../src/ds/Button';
import { Checkbox } from '../../src/ds/Checkbox';
import { Input } from '../../src/ds/Input';
import { Logo } from '../../src/ds/Logo';
import { PasswordInput } from '../../src/ds/PasswordInput';
import { MailIcon, SendIcon } from '../../src/ds/icons';

const variants = ['primary', 'secondary', 'ghost', 'danger'] as const;
const sizes = ['sm', 'md', 'lg'] as const;
const tones = ['success', 'danger', 'warning', 'info'] as const;

function ApiHarness() {
  // Drives the auth-client methods the UI ships but never calls itself
  // (authApi.me / authApi.logout / getAccessToken), so they are covered too.
  const [out, setOut] = useState('idle');
  return (
    <section data-testid="api-harness" style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
      <Button
        data-testid="call-me"
        onClick={async () => {
          setAccessToken('harness-token');
          const user = await authApi.me().catch((e) => e);
          setOut(`me:${JSON.stringify(user)} token:${getAccessToken()}`);
        }}
      >
        Call /auth/me
      </Button>
      <Button
        data-testid="call-logout"
        onClick={async () => {
          const res = await authApi.logout().catch((e) => e);
          setAccessToken(null);
          setOut(`logout:${JSON.stringify(res)}`);
        }}
      >
        Call /auth/logout
      </Button>
      <span data-testid="api-out">{out}</span>
    </section>
  );
}

function Gallery() {
  return (
    <div style={{ padding: 24, display: 'flex', flexDirection: 'column', gap: 24 }}>
      <ApiHarness />

      <section data-testid="buttons" style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
        {variants.map((v) =>
          sizes.map((s) => (
            <Button key={`${v}-${s}`} data-testid={`btn-${v}-${s}`} variant={v} size={s}>
              {v} {s}
            </Button>
          )),
        )}
        <Button data-testid="btn-loading" loading>
          Loading
        </Button>
        <Button data-testid="btn-disabled" disabled>
          Disabled
        </Button>
        <Button data-testid="btn-icons" iconLeft={<MailIcon />} iconRight={<SendIcon />} block>
          With icons
        </Button>
        {/* Unknown size → exercises the `sizes[size] || sizes.md` fallback. */}
        <Button data-testid="btn-badsize" size={'xl' as unknown as 'md'}>
          Fallback size
        </Button>
      </section>

      <section data-testid="inputs" style={{ display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 360 }}>
        <Input label="With helper" helper="We'll never share it." data-testid="inp-helper" />
        <Input label="Disabled field" disabled data-testid="inp-disabled" />
        <Input helper="No label here" data-testid="inp-nolabel" />
        <PasswordInput label="Gallery password" showStrength value="Password1" />
      </section>

      <section data-testid="checkboxes" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <Checkbox label="Unchecked box" />
        <Checkbox label="Disabled box" disabled />
        <Checkbox label={<em>Rich label node</em>} />
        {/* No label → exercises the `label && …` false branch. */}
        <span data-testid="cb-nolabel-wrap">
          <Checkbox />
        </span>
      </section>

      <section data-testid="alerts" style={{ display: 'flex', flexDirection: 'column', gap: 12, maxWidth: 420 }}>
        {tones.map((t) => (
          <Alert key={t} tone={t} title={`${t} title`}>
            {t} body copy
          </Alert>
        ))}
        <Alert tone="info" title="Title only" />
        <Alert tone="success" icon={<span data-testid="custom-icon">★</span>}>
          Custom icon alert
        </Alert>
        {/* Unknown tone → exercises the `tones[tone] || tones.info` and
            `defaultIcons[tone] || defaultIcons.info` fallbacks. */}
        <Alert tone={'neutral' as unknown as 'info'} title="Unknown tone">
          fallback tone body
        </Alert>
      </section>

      <section data-testid="logos" style={{ display: 'flex', gap: 16, alignItems: 'center' }}>
        <Logo />
        <Logo inverse />
        <Logo variant="mark" />
        <Logo variant="mark" inverse height={40} />
      </section>
    </div>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Gallery />
  </StrictMode>,
);
