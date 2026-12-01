import { FormEvent, useEffect, useState } from 'react';
import { KurtClient } from './api-client/client';

interface Toolkit {
  slug: string;
  name: string;
}

/**
 * Real, clickable Composio toolkit directory (1,633 actual connectable
 * apps -- see kurt/hub/composio.py's toolkit_catalog(), sourced from
 * Composio's own public toolkit list, not kurt/skills/*.py's much larger
 * but unrelated app-name directory). Clicking one calls
 * /v1/composio/connect, which asks Composio's COMPOSIO_MANAGE_CONNECTIONS
 * tool to start a connection and opens the returned link -- Composio's own
 * hosted page then handles OAuth or an API-key/token form, whichever that
 * app needs, exactly like `kurt connect <app>` does locally.
 */
export default function Connectors({ client }: { client: KurtClient }) {
  const [connected, setConnected] = useState<boolean | null>(null);
  const [keyInput, setKeyInput] = useState('');
  const [composioError, setComposioError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [query, setQuery] = useState('');
  const [items, setItems] = useState<Toolkit[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [connectingSlug, setConnectingSlug] = useState<string | null>(null);

  useEffect(() => {
    client.composioStatus().then(({ connected: isConnected }) => setConnected(isConnected)).catch(() => setConnected(false));
  }, [client]);

  useEffect(() => {
    const timeout = setTimeout(() => {
      client.searchComposioToolkits(query, 60)
        .then(({ items: found, total: count }) => { setItems(found); setTotal(count); setError(null); })
        .catch(() => setError('Hindi ma-search ang toolkit directory.'));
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

  async function connectToolkit(slug: string) {
    if (!connected || connectingSlug) return;
    setConnectingSlug(slug);
    setError(null);
    try {
      const { redirect_url: redirectUrl } = await client.connectComposioToolkit(slug);
      window.open(redirectUrl, '_blank', 'noopener,noreferrer');
    } catch {
      setError(`Hindi na-initiate ang connect para sa ${slug}.`);
    } finally {
      setConnectingSlug(null);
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
          (MCP consumer key) para magamit ni Kurt ang mga apps na ikonekta mo sa ibaba.
        </p>
        {composioError && <div className="kurt-error">{composioError}</div>}
        {connected === null ? null : connected ? (
          <div className="kurt-device-row">
            <p>✅ Konektado. I-click ang kahit anong app sa ibaba para ikonekta ito.</p>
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
          {connected
            ? <>I-click ang isang app para simulan ang koneksyon — magbubukas ito sa bagong tab, doon mo tatapusin ang login o API key.</>
            : <>Ikonekta muna ang Composio sa itaas bago ma-click ang mga app na ito.</>}
          {' '}({total.toLocaleString()} apps kung walang filter)
        </p>
        {error && <div className="kurt-error">{error}</div>}
        <input
          className="kurt-field"
          placeholder="Maghanap ng app (hal. Stripe, GitHub, Gmail)…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <div className="kurt-connector-list">
          {items.map((item) => (
            <button
              key={item.slug}
              type="button"
              className="kurt-connector-row kurt-connector-button"
              onClick={() => connectToolkit(item.slug)}
              disabled={!connected || connectingSlug !== null}
            >
              <strong>{item.name}</strong>
              <span className="kurt-subtle">{connectingSlug === item.slug ? 'Nagbubukas…' : item.slug}</span>
            </button>
          ))}
        </div>
        {total > items.length && (
          <p className="kurt-subtle">Nagpapakita ng {items.length} sa {total.toLocaleString()}. Paghusayin ang paghahanap para makita ang iba.</p>
        )}
      </div>
    </div>
  );
}
