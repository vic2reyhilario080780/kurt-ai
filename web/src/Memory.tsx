import { useEffect, useState } from 'react';
import { KurtClient } from './api-client/client';

const MAX_BYTES = 4000;

/**
 * Persistent, always-on facts about the user, injected into every real chat
 * turn (see kurt/saas/app.py) -- the hosted analog of the CLI's
 * kurt/persona/memory.md. Unlike the Customize page's skill_id, this isn't a
 * per-turn choice: once saved, it applies to every conversation until edited.
 */
export default function Memory({ client }: { client: KurtClient }) {
  const [text, setText] = useState('');
  const [saved, setSaved] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    client.getMemory().then(({ text: loaded }) => { setText(loaded); setSaved(true); }).catch(() => setError('Hindi ma-load ang memory.'));
  }, [client]);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await client.setMemory(text);
      setSaved(true);
    } catch {
      setError('Hindi na-save ang memory.');
    } finally {
      setBusy(false);
    }
  }

  const bytes = new TextEncoder().encode(text).length;

  return (
    <div className="kurt-devices">
      <p>
        Ilagay dito ang mga gustong tandaan ni Kurt tungkol sa iyo — pangalan, paraan ng pakikipag-usap, konteksto ng
        negosyo mo, atbp. Kasama ito sa <strong>bawat</strong> chat mo mula ngayon, hindi lang sa isang mensahe.
      </p>
      {error && <div className="kurt-error">{error}</div>}
      <textarea
        className="kurt-field kurt-memory-field"
        value={text}
        onChange={(event) => { setText(event.target.value); setSaved(false); }}
        rows={10}
        placeholder="Hal. Gusto kong Taglish ang usapan. Mac user ako. May negosyo akong..."
      />
      <div className="kurt-customize-badge">
        <span className="kurt-subtle">{bytes} / {MAX_BYTES} bytes</span>
        <button type="button" className="kurt-button" style={{ width: 'auto' }} onClick={save} disabled={busy || saved || bytes > MAX_BYTES}>
          {busy ? 'Naghihintay…' : saved ? 'Naka-save' : 'I-save'}
        </button>
      </div>
    </div>
  );
}
