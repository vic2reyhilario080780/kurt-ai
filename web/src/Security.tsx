import { FormEvent, useEffect, useState } from 'react';
import { KurtClient } from './api-client/client';

/**
 * TOTP two-factor authentication: enroll (scan/enter secret + confirm with
 * a code), view one-time backup codes once, or disable with a current code.
 * See kurt/saas/totp.py and the /v1/mfa/* routes in kurt/saas/app.py.
 */
export default function Security({ client }: { client: KurtClient }) {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [enrollment, setEnrollment] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [confirmCode, setConfirmCode] = useState('');
  const [backupCodes, setBackupCodes] = useState<string[] | null>(null);
  const [disableCode, setDisableCode] = useState('');
  const [busy, setBusy] = useState(false);

  async function refresh() {
    try {
      setEnabled((await client.mfaStatus()).enabled);
    } catch {
      setError('Hindi ma-check ang 2FA status.');
    }
  }

  useEffect(() => { refresh(); }, [client]);

  async function startEnroll() {
    setError(null);
    setBusy(true);
    try {
      setEnrollment(await client.mfaEnroll());
    } catch {
      setError('Hindi makapagsimula ng 2FA enrollment.');
    } finally {
      setBusy(false);
    }
  }

  async function confirmEnroll(event: FormEvent) {
    event.preventDefault();
    if (!confirmCode.trim() || busy) return;
    setError(null);
    setBusy(true);
    try {
      const result = await client.mfaConfirm(confirmCode.trim());
      setBackupCodes(result.backup_codes);
      setEnrollment(null);
      setConfirmCode('');
      await refresh();
    } catch {
      setError('Maling code — subukan ulit.');
    } finally {
      setBusy(false);
    }
  }

  async function disable(event: FormEvent) {
    event.preventDefault();
    if (!disableCode.trim() || busy) return;
    setError(null);
    setBusy(true);
    try {
      await client.mfaDisable(disableCode.trim());
      setDisableCode('');
      setBackupCodes(null);
      await refresh();
    } catch {
      setError('Maling code — hindi na-disable ang 2FA.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="kurt-devices">
      <div className="kurt-topbar">
        <span>Two-factor authentication (2FA)</span>
      </div>
      {error && <div className="kurt-error">{error}</div>}
      {backupCodes && (
        <div className="kurt-device-row">
          <p>
            <strong>Na-enable ang 2FA.</strong> I-save ang mga backup code na ito sa ligtas na lugar — minsan lang
            magagamit ang bawat isa kung mawala ang authenticator device mo:
          </p>
          <pre>{backupCodes.join('\n')}</pre>
          <button type="button" className="kurt-link-button" onClick={() => setBackupCodes(null)}>Tapos na</button>
        </div>
      )}
      {enabled === null ? null : enabled ? (
        <div className="kurt-device-row">
          <p>Naka-enable ang 2FA para sa account mo.</p>
          <form onSubmit={disable}>
            <input
              className="kurt-field"
              placeholder="Current 2FA code o backup code"
              value={disableCode}
              onChange={(event) => setDisableCode(event.target.value)}
              disabled={busy}
            />
            <button className="kurt-button" type="submit" disabled={busy || !disableCode.trim()}>
              {busy ? 'Naghihintay…' : 'I-disable ang 2FA'}
            </button>
          </form>
        </div>
      ) : enrollment ? (
        <div className="kurt-device-row">
          <p>Idagdag ang secret na ito sa authenticator app mo (Google Authenticator, Authy, atbp.):</p>
          <p className="kurt-device-code"><code>{enrollment.secret}</code></p>
          <p>O i-scan/paste ang URI: <code>{enrollment.otpauth_uri}</code></p>
          <form onSubmit={confirmEnroll}>
            <input
              className="kurt-field"
              placeholder="6-digit code mula sa app"
              value={confirmCode}
              onChange={(event) => setConfirmCode(event.target.value)}
              disabled={busy}
            />
            <button className="kurt-button" type="submit" disabled={busy || !confirmCode.trim()}>
              {busy ? 'Naghihintay…' : 'Kumpirmahin'}
            </button>
          </form>
        </div>
      ) : (
        <div className="kurt-device-row">
          <p>Wala pang 2FA sa account mo.</p>
          <button type="button" className="kurt-button" onClick={startEnroll} disabled={busy}>
            I-enable ang 2FA
          </button>
        </div>
      )}
    </div>
  );
}
