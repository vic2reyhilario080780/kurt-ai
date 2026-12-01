import { FormEvent, useEffect, useState } from 'react';
import { Connector, KurtClient } from './api-client/client';

/**
 * Read-only directory of ~6,600 third-party app/service names from the
 * CLI's kurt/skills/*.py catalogs (see kurt/skills/manager.py's
 * all_connectors()), plus the one connector that actually works: a
 * bring-your-own Composio consumer key (see kurt/saas/app.py's
 * /v1/composio/key), which plugs Kurt's hosted chat into Composio's MCP
 * gateway at https://connect.composio.dev/mcp for the ~6,600+ apps Composio
 * itself supports (Gmail, Slack, GitHub, ...).
 */
export default function Connectors({ client }: { client: KurtClient }) {
  const [connected, setConnected] = useState<boolean | null>(null);
  const [keyInput, setKeyInput] = useState('');
  const [composioError, setComposioError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [query, setQuery] = useState('');
  const [items, setItems] = useState<Connector[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    client.composioStatus().then(({ connected: isConnected }) => setConnected(isConnected)).catch(() => setConnected(false));
  }, [client]);

  useEffect(() => {
    const timeout = setTimeout(() => {
      client.searchConnectors(query, 50)
        .then(({ items: found, total: count }) => { setItems(found); setTotal(count); setError(null); })
        .catch(() => setError('Hindi ma-search ang connectors directory.'));
    }, 200);
    return () => clearTimeout(timeout);
  }, [client, query]);

  async function connectComposio(event: FormEvent) {
    event.preventDefault();
    if (!keyInput.trim() || busy) return;
    setBusy(true);
    setComposioError(null);
    try {
      await client.saveComposioKey(keyInput.trim());
      setConnected(true);
      setKeyInput('');
    } catch {
      setComposioError('Hindi gumana ang key na iyan — tingnan kung tama ang kinopya mo mula sa app.composio.dev.');
    } finally {
      setBusy(false);
    }
  }

  async function disconnectComposio() {
    setBusy(true);
    setComposioError(null);
    try {
      await client.disconnectComposio();
      setConnected(false);
    } catch {
      setComposioError('Hindi na-disconnect.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="kurt-devices" style={{ marginBottom: 20 }}>
        <div className="kurt-topbar">
          <span>Composio</span>
        </div>
        <p>
          Ikonekta ang sarili mong <a href="https://app.composio.dev" target="_blank" rel="noreferrer">Composio</a> account
          para magamit ni Kurt ang mga apps na totoong na-connect mo doon (Gmail, Slack, GitHub, atbp.) sa chat.
        </p>
        {composioError && <div className="kurt-error">{composioError}</div>}
        {connected === null ? null : connected ? (
          <div className="kurt-device-row">
            <p>✅ Konektado. Available na ngayon ang mga Composio tool sa Chat mode.</p>
            <button type="button" className="kurt-link-button" onClick={disconnectComposio} disabled={busy}>
              I-disconnect
            </button>
          </div>
        ) : (
          <form className="kurt-device-row" onSubmit={connectComposio}>
            <input
              className="kurt-field"
              placeholder="Paste ang Composio API key mo (app.composio.dev → Settings → API Keys)"
              value={keyInput}
              onChange={(event) => setKeyInput(event.target.value)}
              disabled={busy}
            />
            <button className="kurt-button" type="submit" disabled={busy || !keyInput.trim()}>
              {busy ? 'Sinusubukan…' : 'Ikonekta'}
            </button>
          </form>
        )}
      </div>

      <div className="kurt-devices">
        <p>
          Direktoryo lang ito ng mga app/service na kilala ni Kurt ({total.toLocaleString()} kung walang filter) —{' '}
          <strong>hindi pa ito mga totoong koneksyon</strong>. Ikonekta sa itaas ang Composio para talagang magamit ang
          mga ito.
        </p>
        {error && <div className="kurt-error">{error}</div>}
        <input
          className="kurt-field"
          placeholder="Maghanap ng app o service (hal. Stripe, GitHub, Gmail)…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <div className="kurt-connector-list">
          {items.map((item, index) => (
            <div key={`${item.name}-${index}`} className="kurt-connector-row">
              <strong>{item.name}</strong>
              <span className="kurt-subtle">{item.category.replace(/_/g, ' ')}</span>
            </div>
          ))}
        </div>
        {total > items.length && (
          <p className="kurt-subtle">Nagpapakita ng {items.length} sa {total.toLocaleString()}. Paghusayin ang paghahanap para makita ang iba.</p>
        )}
      </div>
    </div>
  );
}
