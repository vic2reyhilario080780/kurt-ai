import { useEffect, useState } from 'react';
import { Connector, KurtClient } from './api-client/client';

/**
 * Read-only directory of ~6,600 third-party app/service names from the
 * CLI's kurt/skills/*.py catalogs (see kurt/skills/manager.py's
 * all_connectors()). Discovery only, on purpose: none of these have a
 * working integration yet -- using one for real needs its own API key or
 * OAuth app, which only the account owner can set up (see kurt cloud mfa
 * for the pattern this would follow: bring-your-own-credential, encrypted
 * server-side storage, never created on the user's behalf).
 */
export default function Connectors({ client }: { client: KurtClient }) {
  const [query, setQuery] = useState('');
  const [items, setItems] = useState<Connector[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timeout = setTimeout(() => {
      client.searchConnectors(query, 50)
        .then(({ items: found, total: count }) => { setItems(found); setTotal(count); setError(null); })
        .catch(() => setError('Hindi ma-search ang connectors directory.'));
    }, 200);
    return () => clearTimeout(timeout);
  }, [client, query]);

  return (
    <div className="kurt-devices">
      <p>
        Direktoryo lang ito ng mga app/service na kilala ni Kurt ({total.toLocaleString()} kung walang filter) —{' '}
        <strong>hindi pa ito mga totoong koneksyon</strong>. Para talagang gamitin ang isa sa mga ito, kailangan muna
        ng sarili mong API key o account doon.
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
  );
}
