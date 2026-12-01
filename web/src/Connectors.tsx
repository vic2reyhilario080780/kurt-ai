import { FormEvent, useEffect, useState } from 'react';
import { Connector, KurtClient } from './api-client/client';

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

  // Zapier's MCP gateway is a real OAuth 2.0 + PKCE server (kurt/saas/zapier_oauth.py),
  // not a bring-your-own key -- the callback lands server-side in a new tab
  // (kurt/saas/app.py's /v1/zapier/callback), so this page polls /v1/zapier/status
  // after opening the authorize URL to notice when that tab finishes.
  const [zapierConnected, setZapierConnected] = useState<boolean | null>(null);
  const [zapierBusy, setZapierBusy] = useState(false);
  const [zapierError, setZapierError] = useState<string | null>(null);
  const [zapierTools, setZapierTools] = useState<{ name: string; description: string }[]>([]);
  const [showZapierTools, setShowZapierTools] = useState(false);

  useEffect(() => {
    client.zapierStatus()
      .then(({ connected: isConnected, tools }) => { setZapierConnected(isConnected); setZapierTools(tools); })
      .catch(() => setZapierConnected(false));
  }, [client]);

  async function connectZapier() {
    if (zapierBusy) return;
    setZapierBusy(true);
    setZapierError(null);
    try {
      const { authorize_url: authorizeUrl } = await client.connectZapier();
      window.open(authorizeUrl, '_blank', 'noopener,noreferrer');
      let attempts = 0;
      const poll = setInterval(async () => {
        attempts += 1;
        try {
          const { connected: isConnected, tools } = await client.zapierStatus();
          if (isConnected) {
            setZapierConnected(true);
            setZapierTools(tools);
            setZapierBusy(false);
            clearInterval(poll);
          } else if (attempts >= 60) {
            setZapierBusy(false);
            clearInterval(poll);
          }
        } catch {
          setZapierBusy(false);
          clearInterval(poll);
        }
      }, 2000);
    } catch {
      setZapierError('Hindi na-initiate ang koneksyon kay Zapier.');
      setZapierBusy(false);
    }
  }

  async function disconnectZapier() {
    setZapierBusy(true);
    setZapierError(null);
    try {
      await client.disconnectZapier();
      setZapierConnected(false);
      setZapierTools([]);
    } catch {
      setZapierError('Hindi na-disconnect.');
    } finally {
      setZapierBusy(false);
    }
  }

  // n8n has no single hosted gateway (unlike Composio/Zapier) -- each tenant
  // exposes their own via an MCP Server Trigger node in their own n8n
  // instance, so this is bring-your-own URL *and* optional bearer token
  // (see kurt/saas/app.py's /v1/n8n/connect, SSRF-checked server-side).
  const [n8nConnected, setN8nConnected] = useState<boolean | null>(null);
  const [n8nUrl, setN8nUrl] = useState('');
  const [n8nToken, setN8nToken] = useState('');
  const [n8nError, setN8nError] = useState<string | null>(null);
  const [n8nBusy, setN8nBusy] = useState(false);

  useEffect(() => {
    client.n8nStatus().then(({ connected: isConnected }) => setN8nConnected(isConnected)).catch(() => setN8nConnected(false));
  }, [client]);

  async function connectN8n(event: FormEvent) {
    event.preventDefault();
    if (!n8nUrl.trim() || n8nBusy) return;
    setN8nBusy(true);
    setN8nError(null);
    try {
      await client.connectN8n(n8nUrl.trim(), n8nToken.trim());
      setN8nConnected(true);
      setN8nUrl('');
      setN8nToken('');
    } catch {
      setN8nError('Hindi na-reach ang MCP server URL na iyan — siguraduhing tama ang URL mula sa MCP Server Trigger node mo at naka-enable ang N8N_MCP_ACCESS_ENABLED sa n8n instance mo.');
    } finally {
      setN8nBusy(false);
    }
  }

  async function disconnectN8n() {
    setN8nBusy(true);
    setN8nError(null);
    try {
      await client.disconnectN8n();
      setN8nConnected(false);
    } catch {
      setN8nError('Hindi na-disconnect.');
    } finally {
      setN8nBusy(false);
    }
  }

  const PAGE_SIZE = 60;
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(0);
  const [items, setItems] = useState<Toolkit[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [connectingSlug, setConnectingSlug] = useState<string | null>(null);

  useEffect(() => {
    client.composioStatus().then(({ connected: isConnected }) => setConnected(isConnected)).catch(() => setConnected(false));
  }, [client]);

  useEffect(() => { setPage(0); }, [query]);

  useEffect(() => {
    const timeout = setTimeout(() => {
      client.searchComposioToolkits(query, PAGE_SIZE, page * PAGE_SIZE)
        .then(({ items: found, total: count }) => { setItems(found); setTotal(count); setError(null); })
        .catch(() => setError('Hindi ma-search ang toolkit directory.'));
    }, 200);
    return () => clearTimeout(timeout);
  }, [client, query, page]);

  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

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

  // Secondary, browse-only directory (n8n's 2,635 integrations plus the
  // ~6,600 kurt/skills/*.py names) -- unlike the Composio list above, none
  // of these have a working connect flow yet (n8n is self-hosted, so there's
  // no single fixed gateway the way Composio/Zapier NLA have).
  const [showDirectory, setShowDirectory] = useState(false);
  const [dirQuery, setDirQuery] = useState('');
  const [dirPage, setDirPage] = useState(0);
  const [dirItems, setDirItems] = useState<Connector[]>([]);
  const [dirTotal, setDirTotal] = useState(0);
  const [dirError, setDirError] = useState<string | null>(null);

  useEffect(() => { setDirPage(0); }, [dirQuery]);

  useEffect(() => {
    if (!showDirectory) return;
    const timeout = setTimeout(() => {
      client.searchConnectors(dirQuery, PAGE_SIZE, dirPage * PAGE_SIZE)
        .then(({ items: found, total: count }) => { setDirItems(found); setDirTotal(count); setDirError(null); })
        .catch(() => setDirError('Hindi ma-search ang direktoryo.'));
    }, 200);
    return () => clearTimeout(timeout);
  }, [client, showDirectory, dirQuery, dirPage]);

  const dirPageCount = Math.max(1, Math.ceil(dirTotal / PAGE_SIZE));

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

      <div className="kurt-devices" style={{ marginBottom: 20 }}>
        <div className="kurt-topbar">
          <span>Zapier</span>
        </div>
        <p>
          Ikonekta ang <a href="https://zapier.com" target="_blank" rel="noreferrer">Zapier</a> account mo para magamit ni
          Kurt ang 9,000+ apps na nakonekta mo na dun (Gmail, Sheets, Slack, atbp.).
        </p>
        {zapierError && <div className="kurt-error">{zapierError}</div>}
        {zapierConnected === null ? null : zapierConnected ? (
          <>
            <div className="kurt-device-row">
              <p>✅ Konektado sa Zapier — {zapierTools.length} apps/tools ang magagamit ni Kurt.</p>
              <button type="button" className="kurt-link-button" onClick={() => setShowZapierTools((prev) => !prev)}>
                {showZapierTools ? 'Itago' : 'Tingnan ang mga apps'}
              </button>
              <button type="button" className="kurt-link-button" onClick={disconnectZapier} disabled={zapierBusy}>
                I-disconnect
              </button>
            </div>
            {showZapierTools && (
              <div className="kurt-connector-list">
                {zapierTools.map((tool) => (
                  <div key={tool.name} className="kurt-connector-row">
                    <strong>{tool.name}</strong>
                    {tool.description && <span className="kurt-subtle">{tool.description}</span>}
                  </div>
                ))}
              </div>
            )}
          </>
        ) : (
          <div className="kurt-device-row">
            <button className="kurt-button" type="button" onClick={connectZapier} disabled={zapierBusy}>
              {zapierBusy ? 'Hinihintay ang login sa bagong tab…' : 'Ikonekta sa Zapier'}
            </button>
          </div>
        )}
      </div>

      <div className="kurt-devices" style={{ marginBottom: 20 }}>
        <div className="kurt-topbar">
          <span>n8n</span>
        </div>
        <p>
          Walang iisang hosted gateway ang n8n (self-hosted), kaya i-setup muna ang
          {' '}<a href="https://docs.n8n.io/build/ways-of-building-workflows/connect-to-n8n-mcp-server" target="_blank" rel="noreferrer">MCP Server Trigger node</a> sa
          sarili mong n8n workflow, tapos i-paste dito ang URL na nabuo nito (hal. <code>https://your-n8n:5678/mcp/abc123</code>)
          kasama ang Bearer token kung meron.
        </p>
        {n8nError && <div className="kurt-error">{n8nError}</div>}
        {n8nConnected === null ? null : n8nConnected ? (
          <div className="kurt-device-row">
            <p>✅ Konektado sa n8n MCP server mo.</p>
            <button type="button" className="kurt-link-button" onClick={disconnectN8n} disabled={n8nBusy}>
              I-disconnect
            </button>
          </div>
        ) : (
          <form className="kurt-device-row" onSubmit={connectN8n} style={{ flexDirection: 'column', alignItems: 'stretch' }}>
            <input
              className="kurt-field"
              placeholder="MCP server URL (hal. https://your-n8n:5678/mcp/abc123)"
              value={n8nUrl}
              onChange={(event) => setN8nUrl(event.target.value)}
              disabled={n8nBusy}
            />
            <input
              className="kurt-field"
              placeholder="Bearer token (optional, kung na-configure sa node mo)"
              value={n8nToken}
              onChange={(event) => setN8nToken(event.target.value)}
              disabled={n8nBusy}
            />
            <button className="kurt-button" type="submit" disabled={n8nBusy || !n8nUrl.trim()}>
              {n8nBusy ? 'Sinusubukan…' : 'Ikonekta'}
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
        {total > PAGE_SIZE && (
          <div className="kurt-customize-badge">
            <button type="button" className="kurt-link-button" onClick={() => setPage((p) => Math.max(0, p - 1))} disabled={page === 0}>
              ← Nauna
            </button>
            <span className="kurt-subtle">
              Pahina {page + 1} sa {pageCount} — {items.length} sa {total.toLocaleString()} na apps
            </span>
            <button type="button" className="kurt-link-button" onClick={() => setPage((p) => Math.min(pageCount - 1, p + 1))} disabled={page >= pageCount - 1}>
              Susunod →
            </button>
          </div>
        )}
      </div>

      <div className="kurt-devices" style={{ marginTop: 20 }}>
        <div className="kurt-topbar">
          <span>Iba pang direktoryo (n8n, atbp.)</span>
          <button type="button" className="kurt-link-button" onClick={() => setShowDirectory((prev) => !prev)}>
            {showDirectory ? 'Itago' : 'Ipakita'}
          </button>
        </div>
        {showDirectory && (
          <>
            <p className="kurt-subtle">
              Browse lang ito — kasama ang 2,635 n8n integrations na pwede mong gawan ng workflow sa n8n mismo.
              Para magamit ni Kurt ang mga ito, gawan mo ng n8n workflow gamit ang integration na gusto mo, i-expose
              via MCP Server Trigger, tapos ikonekta sa "n8n" card sa itaas.
            </p>
            {dirError && <div className="kurt-error">{dirError}</div>}
            <input
              className="kurt-field"
              placeholder="Maghanap sa direktoryo…"
              value={dirQuery}
              onChange={(event) => setDirQuery(event.target.value)}
            />
            <div className="kurt-connector-list">
              {dirItems.map((item, index) => (
                <div key={`${item.module}-${item.name}-${index}`} className="kurt-connector-row">
                  <strong>{item.name}</strong>
                  <span className="kurt-subtle">{item.category.replace(/_/g, ' ')} · {item.module}</span>
                </div>
              ))}
            </div>
            {dirTotal > PAGE_SIZE && (
              <div className="kurt-customize-badge">
                <button type="button" className="kurt-link-button" onClick={() => setDirPage((p) => Math.max(0, p - 1))} disabled={dirPage === 0}>
                  ← Nauna
                </button>
                <span className="kurt-subtle">
                  Pahina {dirPage + 1} sa {dirPageCount} — {dirTotal.toLocaleString()} total
                </span>
                <button type="button" className="kurt-link-button" onClick={() => setDirPage((p) => Math.min(dirPageCount - 1, p + 1))} disabled={dirPage >= dirPageCount - 1}>
                  Susunod →
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
